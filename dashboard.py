import streamlit as st
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text, exc
import plotly.express as px
import plotly.graph_objects as go
import os
import requests  # <--- ADDED
from dotenv import load_dotenv

# ==========================================
# 1. CONFIGURATION
# ==========================================
st.set_page_config(page_title="CricStat Pro | Titan Edition", layout="wide")
load_dotenv()

THEME = {'primary': '#1E3A8A', 'secondary': '#3B82F6', 'bg': '#F8FAFC'}

PHASE_MAPPING = {
    'T20': {'1. Powerplay': 'd.over < 6', '2. Middle': 'd.over BETWEEN 6 AND 15', '3. Death': 'd.over >= 16'},
    'ODI': {'1. Powerplay': 'd.over < 10', '2. Middle': 'd.over BETWEEN 10 AND 40', '3. Death': 'd.over >= 40'},
    'Test': {'1. New Ball': 'd.over < 15', '2. Settled': 'd.over BETWEEN 15 AND 80', '3. Old Ball': 'd.over >= 80'}
}

FORMAT_DISPLAY_MAP = {
    'ipl_json': 'IPL',
    'it20s_male_json': 'T20 Int.',
    't20_wc_json': 'T20 WC',
    't20s_male_json': 'T20',
    'odis_male_json': 'ODI',
    'odi_wc_json': 'ODI WC',
    'odms_male_json': 'List A',
    'tests_male_json': 'Test',
    'mdms_male_json': 'First Class'
}

def clean_format(raw_fmt):
    """Converts 'ipl_json' to 'IPL'"""
    if not raw_fmt: return "Unknown"
    return FORMAT_DISPLAY_MAP.get(raw_fmt, raw_fmt.replace('_json', '').replace('_male', '').replace('_', ' ').title())

# ==========================================
# 2. DATABASE MANAGER
# ==========================================
class DatabaseManager:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
            # Default fallback for testing if no env var
            db_url = os.getenv("DATABASE_URL", "postgresql://santhosharun@localhost:5432/cricstat")
            cls._instance.engine = create_engine(db_url, pool_size=20, pool_pre_ping=True)
        return cls._instance

    def fetch(self, query, params=None):
        try:
            with self._instance.engine.connect() as conn:
                return pd.read_sql(text(query), conn, params=params)
        except Exception as e:
            st.error(f"Database Error: {e}")
            return pd.DataFrame()

    def check_metadata(self):
        try:
            self.fetch("SELECT 1 FROM player_meta LIMIT 1")
            return True
        except:
            return False

db = DatabaseManager()

# ==========================================
# 3. LIVE SCORE MANAGER (NEW)
# ==========================================
class LiveScoreManager:
    def __init__(self):
        # ⚠️ NOTE: In production, keep this key in st.secrets!
        self.api_key = os.getenv("RAPIDAPI_KEY", "")
        # We are using 'cricbuzz-cricket' as it is the most reliable free tier option usually
        self.host = "cricbuzz-cricket.p.rapidapi.com"
        self.url = "https://cricbuzz-cricket.p.rapidapi.com/matches/v1/live"

    def fetch_live_matches(self):
        headers = {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.host
        }
        try:
            response = requests.get(self.url, headers=headers)
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 403:
                st.error("API Key Invalid or Subscription Missing. Please check RapidAPI.")
            elif response.status_code == 429:
                st.warning("API Rate Limit Reached. Try again later.")
            else:
                st.error(f"API Error: {response.status_code}")
            return None
        except Exception as e:
            st.error(f"Connection Error: {e}")
            return None

# ==========================================
# 4. ANALYTICS ENGINE
# ==========================================
class AnalyticsEngine:
    def get_batting_stats(self, p, fmt_filter):
        q = f"""
        WITH Inn AS (
            SELECT m.format, m.match_id, d.inning, SUM(d.runs_off_bat) as r,
            COUNT(*) as b,
            MAX(CASE WHEN d.wicket IS NOT NULL THEN 1 ELSE 0 END) as out
            FROM deliveries d JOIN matches m ON d.match_id = m.match_id
            WHERE d.batter = :p {fmt_filter} GROUP BY 1,2,3
        )
        SELECT format as "Raw_Format", COUNT(DISTINCT match_id) as "Mat", COUNT(*) as "Inn",
        SUM(CASE WHEN out = 0 THEN 1 ELSE 0 END) as "NO", SUM(r) as "Runs", 
        MAX(r) as "HS", SUM(b) as "BF"
        FROM Inn GROUP BY 1
        """
        df = db.fetch(q, {'p': p})
        if not df.empty:
            df['Format'] = df['Raw_Format'].apply(clean_format)
            df['Ave'] = df.apply(lambda x: x['Runs'] / (x['Inn'] - x['NO']) if (x['Inn'] - x['NO']) > 0 else x['Runs'], axis=1).round(2)
            df['SR'] = (df['Runs'] / df['BF'] * 100).round(1)
            return df[['Format', 'Mat', 'Inn', 'NO', 'Runs', 'HS', 'Ave', 'SR', 'BF']]
        return df

    def get_phase_stats(self, p, fmt_type):
        m = PHASE_MAPPING.get(fmt_type, PHASE_MAPPING['T20'])
        case = "CASE " + " ".join([f"WHEN {v} THEN '{k}'" for k,v in m.items()]) + " ELSE 'Other' END"
        
        f_sql = ""
        if fmt_type == 'T20': f_sql = "AND (m.format LIKE '%t20%' OR m.format LIKE '%ipl%')"
        elif fmt_type == 'ODI': f_sql = "AND m.format LIKE '%odi%'"
        elif fmt_type == 'Test': f_sql = "AND (m.format LIKE '%test%' OR m.format LIKE '%mdms%')"
        
        q = f"""SELECT {case} as phase, SUM(runs_off_bat) as runs, COUNT(*) as bf 
                FROM deliveries d JOIN matches m ON d.match_id=m.match_id 
                WHERE batter=:p {f_sql} GROUP BY 1"""
        return db.fetch(q, {'p': p})

    def get_h2h_stats(self, batter, bowler):
        q = """
        SELECT m.format, SUM(runs_off_bat) as runs, COUNT(*) as balls, 
        SUM(CASE WHEN wicket IS NOT NULL THEN 1 ELSE 0 END) as outs
        FROM deliveries d JOIN matches m ON d.match_id = m.match_id
        WHERE d.batter=:b AND d.bowler=:bw GROUP BY 1
        """
        stats = db.fetch(q, {'b': batter, 'bw': bowler})
        
        q_out = """
        SELECT wicket as type, COUNT(*) as count 
        FROM deliveries d 
        WHERE batter=:b AND bowler=:bw AND wicket IS NOT NULL 
        GROUP BY 1
        """
        outs = db.fetch(q_out, {'b': batter, 'bw': bowler})
        return stats, outs

# ==========================================
# 5. UI COMPONENTS
# ==========================================
def render_kpi(label, value, sub=None):
    st.markdown(f"""<div style="background:white; padding:15px; border-radius:10px; border-left:4px solid {THEME['primary']}; box-shadow: 0 2px 4px rgba(0,0,0,0.05);">
        <div style="font-size:24px; font-weight:800; color:#0F172A;">{value}</div>
        <div style="font-size:11px; color:#64748B; font-weight:700; text-transform:uppercase;">{label}</div>
        <div style="font-size:11px; color:{THEME['secondary']};">{sub if sub else ''}</div>
    </div>""", unsafe_allow_html=True)

# ==========================================
# 6. MAIN APP
# ==========================================
def main():
    st.sidebar.title("🏏 Titan Engine")
    
    # --- GLOBAL PLAYER LIST ---
    if 'p_list' not in st.session_state:
        # Fallback if DB is empty or connection fails
        try:
            st.session_state.p_list = db.fetch("SELECT batter FROM deliveries GROUP BY 1 ORDER BY SUM(runs_off_bat) DESC LIMIT 1000")['batter'].tolist()
        except:
            st.session_state.p_list = ["V Kohli", "RG Sharma", "MS Dhoni"] # Fallback
    
    # Navigation updated with Live Scores
    nav = st.sidebar.radio("Navigation", ["👤 Player Deep Dive", "⚔️ Head-to-Head", "📜 Match Scorecards", "🔴 Live Scores"])

    # --- PAGE 1: DEEP DIVE ---
    if nav == "👤 Player Deep Dive":
        st.title("Player Intelligence")
        
        col1, col2 = st.columns([2, 1])
        with col1:
            default_idx = st.session_state.p_list.index("V Kohli") if "V Kohli" in st.session_state.p_list else 0
            sel_p = st.selectbox("Search Player", st.session_state.p_list, index=default_idx)
        
        eng = AnalyticsEngine()
        
        bat = eng.get_batting_stats(sel_p, "")
        if not bat.empty:
            c1, c2, c3, c4 = st.columns(4)
            with c1: render_kpi("Total Runs", f"{bat['Runs'].sum():,}")
            with c2: render_kpi("Matches", bat['Mat'].sum())
            with c3: render_kpi("Average", round(bat['Runs'].sum()/(bat['Inn'].sum()-bat['NO'].sum()), 2))
            with c4: render_kpi("Career SR", round(bat['Runs'].sum()/bat['BF'].sum()*100, 1))
            
            t1, t2, t3, t4 = st.tabs(["📊 Overview", "⚡ Phases", "🏟️ Venues", "🎯 Weaknesses"])
            
            with t1: 
                st.dataframe(bat[['Format', 'Mat', 'Inn', 'NO', 'Runs', 'HS', 'Ave', 'SR']].set_index("Format"), use_container_width=True)
            
            with t2:
                col_sel, col_chart = st.columns([1,3])
                with col_sel: pf = st.selectbox("Format", ["T20", "ODI", "Test"])
                ph = eng.get_phase_stats(sel_p, pf)
                if not ph.empty:
                    ph['SR'] = (ph['runs']/ph['bf']*100).round(1)
                    st.plotly_chart(px.bar(ph, x='phase', y='SR', text_auto=True, title=f"{pf} Strike Rate by Phase"), use_container_width=True)
                else: st.info("No data for this format.")
            
            with t3:
                vf = st.selectbox("Venue Format", ["T20", "ODI", "Test"])
                f_sql = ""
                if vf == 'T20': f_sql = "AND (m.format LIKE '%t20%' OR m.format LIKE '%ipl%')"
                elif vf == 'ODI': f_sql = "AND m.format LIKE '%odi%'"
                elif vf == 'Test': f_sql = "AND (m.format LIKE '%test%' OR m.format LIKE '%mdms%')"
                
                v = db.fetch(f"SELECT m.venue, SUM(runs_off_bat) as runs FROM deliveries d JOIN matches m ON d.match_id=m.match_id WHERE batter=:p {f_sql} GROUP BY 1 ORDER BY 2 DESC LIMIT 10", {'p': sel_p})
                if not v.empty:
                    st.plotly_chart(px.bar(v, x='runs', y='venue', orientation='h', title=f"Top {vf} Hunting Grounds"), use_container_width=True)
                else: st.info("No venue data.")

            with t4:
                if db.check_metadata():
                    wf = st.selectbox("Weakness Format", ["T20", "ODI", "Test"])
                    f_sql = ""
                    if wf == 'T20': f_sql = "AND (m.format LIKE '%t20%' OR m.format LIKE '%ipl%')"
                    elif wf == 'ODI': f_sql = "AND m.format LIKE '%odi%'"
                    elif wf == 'Test': f_sql = "AND (m.format LIKE '%test%' OR m.format LIKE '%mdms%')"

                    w = db.fetch(f"SELECT pm.bowling_style, SUM(runs_off_bat) as runs, COUNT(CASE WHEN wicket IS NOT NULL THEN 1 END) as outs FROM deliveries d JOIN matches m ON d.match_id=m.match_id LEFT JOIN player_meta pm ON d.bowler=pm.player_name WHERE batter=:p {f_sql} GROUP BY 1", {'p': sel_p})
                    if not w.empty:
                        w['Avg'] = (w['runs']/w['outs'].replace(0, 1)).round(1)
                        st.plotly_chart(px.scatter(w, x='runs', y='Avg', size='runs', color='bowling_style', title=f"{wf}: Performance vs Bowling Types"), use_container_width=True)
                    else: st.info("No matchup data found.")
                else:
                    st.warning("⚠️ Metadata (Bowling Styles) not found.")

    # --- PAGE 2: HEAD TO HEAD ---
    elif nav == "⚔️ Head-to-Head":
        st.title("Duel Simulator")
        c1, c2 = st.columns(2)
        if len(st.session_state.p_list) > 1:
            p1 = c1.selectbox("Batter", st.session_state.p_list, index=0)
            p2 = c2.selectbox("Bowler", st.session_state.p_list, index=1)
            
            if st.button("Simulate Matchup"):
                eng = AnalyticsEngine()
                stats, outs = eng.get_h2h_stats(p1, p2)
                
                if not stats.empty:
                    stats['Format'] = stats['format'].apply(clean_format)
                    stats['SR'] = (stats['runs']/stats['balls']*100).round(1)
                    
                    st.subheader("Statistical Breakdown")
                    st.dataframe(stats[['Format', 'runs', 'balls', 'outs', 'SR']], use_container_width=True)
                    
                    col_runs, col_outs = st.columns(2)
                    with col_runs:
                        fig = go.Figure(data=[go.Pie(labels=stats['Format'], values=stats['runs'], hole=.4)])
                        fig.update_layout(title="Runs by Format")
                        st.plotly_chart(fig, use_container_width=True)
                    
                    with col_outs:
                        if not outs.empty:
                            fig2 = go.Figure(data=[go.Pie(labels=outs['type'], values=outs['count'], hole=.4)])
                            fig2.update_layout(title="Dismissal Analysis")
                            st.plotly_chart(fig2, use_container_width=True)
                        else:
                            st.info("Batter has never been dismissed by this bowler.")
                else:
                    st.info("These two players have never faced each other.")

    # --- PAGE 3: SCORECARDS ---
    elif nav == "📜 Match Scorecards":
        st.title("Match Archives")
        c1, c2, c3 = st.columns(3)
        
        # Safe handling if DB is empty
        try:
            teams = sorted(db.fetch("SELECT DISTINCT team_a FROM matches")['team_a'].tolist())
            years = sorted(db.fetch("SELECT DISTINCT SPLIT_PART(season, '/', 1) as y FROM matches")['y'].tolist(), reverse=True)
        except:
            teams = ["India", "Australia"]
            years = ["2023"]

        with c1: t1 = st.selectbox("Team A", teams, index=teams.index("India") if "India" in teams else 0)
        with c2: t2 = st.selectbox("Team B", teams, index=teams.index("Australia") if "Australia" in teams else 1)
        with c3: yr = st.selectbox("Season", ["All Time"] + years)
        
        y_sql = f"AND season LIKE '{yr}%'" if yr != "All Time" else ""
        
        matches = db.fetch(f"""
            SELECT match_id, date, venue, winner, format 
            FROM matches 
            WHERE ((team_a=:t1 AND team_b=:t2) OR (team_a=:t2 AND team_b=:t1)) {y_sql}
            ORDER BY date DESC LIMIT 20
        """, {'t1':t1, 't2':t2})
        
        if not matches.empty:
            for _, m in matches.iterrows():
                fmt_nice = clean_format(m['format'])
                with st.expander(f"{m['date']} | {fmt_nice} | Winner: {m['winner']}"):
                    st.caption(f"Venue: {m['venue']}")
                    inns = db.fetch("SELECT DISTINCT inning FROM deliveries WHERE match_id=:m ORDER BY 1", {'m': m['match_id']})['inning'].tolist()
                    tabs = st.tabs([f"Inn {i}" for i in inns])
                    for i, tab in zip(inns, tabs):
                        with tab:
                            bat = db.fetch("""
                                SELECT batter, SUM(runs_off_bat) as r, COUNT(*) as b, 
                                SUM(CASE WHEN runs_off_bat=4 THEN 1 ELSE 0 END) as "4s",
                                SUM(CASE WHEN runs_off_bat=6 THEN 1 ELSE 0 END) as "6s",
                                MAX(wicket) as out 
                                FROM deliveries WHERE match_id=:m AND inning=:i 
                                GROUP BY 1 
                                ORDER BY MIN(over*6+ball) ASC
                            """, {'m': m['match_id'], 'i': i})
                            
                            bowl = db.fetch("""
                                SELECT bowler, COUNT(*) as balls, 
                                SUM(runs_off_bat+extras) as runs, 
                                COUNT(CASE WHEN wicket IS NOT NULL THEN 1 END) as wkts 
                                FROM deliveries WHERE match_id=:m AND inning=:i 
                                GROUP BY 1
                                ORDER BY MIN(over*6+ball) ASC
                            """, {'m': m['match_id'], 'i': i})
                            
                            if not bat.empty:
                                bat['SR'] = (bat['r']/bat['b']*100).round(1)
                                st.dataframe(bat, use_container_width=True)
                            
                            st.markdown("---")
                            if not bowl.empty:
                                bowl['Overs'] = bowl['balls'].apply(lambda x: f"{int(x//6)}.{x%6}")
                                bowl['Econ'] = (bowl['runs']/(bowl['balls']/6)).round(1)
                                st.dataframe(bowl[['bowler', 'Overs', 'runs', 'wkts', 'Econ']], use_container_width=True)
        else:
            st.warning("No matches found matching these filters.")

    # --- PAGE 4: LIVE SCORES (NEW) ---
    elif nav == "🔴 Live Scores":
        st.title("🔴 Live Action Center")
        st.markdown(f"**Source:** Cricbuzz (via RapidAPI)")
        
        # Manual refresh to save API credits
        if st.button("🔄 Refresh Scores"):
            with st.spinner("Connecting to Satellites..."):
                ls = LiveScoreManager()
                data = ls.fetch_live_matches()
                
                if data and 'typeMatches' in data:
                    # Cricbuzz usually groups by 'typeMatches' (International, League, etc)
                    for group in data['typeMatches']:
                        st.subheader(group.get('matchType', 'Matches'))
                        
                        if 'seriesMatches' in group:
                            for series in group['seriesMatches']:
                                if 'seriesAdWrapper' in series:
                                    series_name = series['seriesAdWrapper'].get('seriesName', 'Unknown Series')
                                    
                                    # Iterate matches in this series
                                    matches = series['seriesAdWrapper'].get('matches', [])
                                    for match in matches:
                                        match_info = match.get('matchInfo', {})
                                        match_score = match.get('matchScore', {})
                                        
                                        # Data extraction
                                        t1 = match_info.get('team1', {}).get('teamName', 'T1')
                                        t2 = match_info.get('team2', {}).get('teamName', 'T2')
                                        status = match_info.get('status', 'Upcoming')
                                        
                                        # Score extraction
                                        s1 = match_score.get('team1Score', {}).get('inngs1', {}).get('runs', '')
                                        w1 = match_score.get('team1Score', {}).get('inngs1', {}).get('wickets', '')
                                        o1 = match_score.get('team1Score', {}).get('inngs1', {}).get('overs', '')
                                        
                                        s2 = match_score.get('team2Score', {}).get('inngs1', {}).get('runs', '')
                                        w2 = match_score.get('team2Score', {}).get('inngs1', {}).get('wickets', '')
                                        o2 = match_score.get('team2Score', {}).get('inngs1', {}).get('overs', '')
                                        
                                        # Display Card
                                        with st.container():
                                            st.markdown(f"""
                                            <div style="background:white; padding:15px; border-radius:10px; border:1px solid #e0e0e0; margin-bottom:10px;">
                                                <div style="font-weight:bold; color:#555;">{series_name}</div>
                                                <div style="display:flex; justify-content:space-between; align-items:center; margin-top:10px;">
                                                    <div style="font-size:18px; font-weight:800; color:{THEME['primary']};">{t1}</div>
                                                    <div style="font-size:14px; font-weight:bold;">vs</div>
                                                    <div style="font-size:18px; font-weight:800; color:{THEME['secondary']};">{t2}</div>
                                                </div>
                                                <div style="display:flex; justify-content:space-between; margin-top:5px; color:#333;">
                                                    <div>{s1}/{w1} ({o1} ov)</div>
                                                    <div>{s2}/{w2} ({o2} ov)</div>
                                                </div>
                                                <div style="margin-top:10px; font-size:13px; color:green; font-weight:bold;">{status}</div>
                                            </div>
                                            """, unsafe_allow_html=True)
                else:
                    # Fallback if structure is different
                    st.write("Raw Data (Structure might differ):")
                    st.json(data)

if __name__ == "__main__":
    main()