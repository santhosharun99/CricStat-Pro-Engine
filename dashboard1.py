import streamlit as st
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text, exc
import plotly.express as px
import plotly.graph_objects as go
import os
import requests
from dotenv import load_dotenv

# ==========================================
# 1. CONFIGURATION & CUSTOM CSS
# ==========================================
st.set_page_config(page_title="CricStat Pro | Titan Edition", layout="wide", page_icon="🏏")
load_dotenv()

# Define glowing neon theme colors
THEME = {
    'bg': '#0a0a0f',
    'card_bg': 'rgba(20, 20, 30, 0.8)',
    'text': '#e0e0e0',
    'primary': '#00a8ff',   # Neon Blue
    'secondary': '#00ff84', # Neon Green
    'purple': '#9b51e0',    # Neon Purple
    'red': '#ff4757'        # Neon Red
}

# Inject Custom CSS for a futuristic, glowing UI
st.markdown(f"""
<style>
    .stApp {{
        background-color: {THEME['bg']};
        color: {THEME['text']};
    }}
    .st-emotion-cache-1y4p8pa {{
        padding-top: 2rem;
    }}
    /* Glowing Cards */
    .glow-card {{
        background: {THEME['card_bg']};
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0 0 15px rgba(0, 168, 255, 0.2), inset 0 0 5px rgba(0, 168, 255, 0.1);
        border: 1px solid rgba(0, 168, 255, 0.3);
        backdrop-filter: blur(10px);
        margin-bottom: 1.5rem;
    }}
    .glow-blue {{ box-shadow: 0 0 15px rgba(0, 168, 255, 0.3), inset 0 0 5px rgba(0, 168, 255, 0.2); border-color: {THEME['primary']}; }}
    .glow-green {{ box-shadow: 0 0 15px rgba(0, 255, 132, 0.3), inset 0 0 5px rgba(0, 255, 132, 0.2); border-color: {THEME['secondary']}; }}
    .glow-purple {{ box-shadow: 0 0 15px rgba(155, 81, 224, 0.3), inset 0 0 5px rgba(155, 81, 224, 0.2); border-color: {THEME['purple']}; }}
    .glow-red {{ box-shadow: 0 0 15px rgba(255, 71, 87, 0.3), inset 0 0 5px rgba(255, 71, 87, 0.2); border-color: {THEME['red']}; }}
    
    /* KPI Values */
    .kpi-value {{
        font-size: 36px;
        font-weight: 800;
        text-shadow: 0 0 10px rgba(255,255,255,0.5);
    }}
    .kpi-label {{
        font-size: 14px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1px;
        opacity: 0.8;
    }}
    
    /* Custom Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 10px;
        background-color: transparent;
        padding: 0.5rem;
        border-radius: 30px;
    }}
    .stTabs [data-baseweb="tab"] {{
        height: 50px;
        white-space: pre-wrap;
        background-color: rgba(255, 255, 255, 0.05);
        border-radius: 30px;
        color: {THEME['text']};
        font-weight: 600;
        border: 1px solid rgba(255, 255, 255, 0.1);
        transition: all 0.3s ease-in-out;
    }}
    .stTabs [aria-selected="true"] {{
        background: linear-gradient(90deg, {THEME['primary']}, {THEME['purple']});
        color: white;
        border: none;
        box-shadow: 0 0 15px rgba(0, 168, 255, 0.5);
    }}

    /* Dataframe Styling */
    [data-testid="stDataFrame"] {{
        background: transparent !important;
    }}
    [data-testid="stDataFrame"] div[role="grid"] {{
        border-radius: 12px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        box-shadow: 0 0 20px rgba(0, 168, 255, 0.1);
    }}
    [data-testid="stDataFrame"] [role="columnheader"] {{
        background-color: rgba(0, 168, 255, 0.2) !important;
        color: white !important;
        font-weight: bold;
        border-bottom: 1px solid rgba(255, 255, 255, 0.1) !important;
    }}
    [data-testid="stDataFrame"] [role="row"] {{
        background-color: rgba(255, 255, 255, 0.02) !important;
        color: {THEME['text']} !important;
        border-bottom: 1px solid rgba(255, 255, 255, 0.05) !important;
    }}
    [data-testid="stDataFrame"] [role="row"]:hover {{
        background-color: rgba(255, 255, 255, 0.08) !important;
    }}
    
    /* Sidebar */
    [data-testid="stSidebar"] {{
        background-color: #0c0c14;
        border-right: 1px solid rgba(255, 255, 255, 0.1);
    }}
    
    /* Buttons */
    .stButton > button {{
        background: linear-gradient(90deg, {THEME['secondary']}, {THEME['primary']});
        color: black;
        font-weight: bold;
        border: none;
        border-radius: 30px;
        padding: 0.5rem 1.5rem;
        transition: all 0.3s;
    }}
    .stButton > button:hover {{
        box-shadow: 0 0 15px rgba(0, 255, 132, 0.6);
    }}
</style>
""", unsafe_allow_html=True)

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
# 3. LIVE SCORE MANAGER
# ==========================================
class LiveScoreManager:
    def __init__(self):
        self.api_key = os.getenv("RAPIDAPI_KEY", "")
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
# 5. UI COMPONENTS (REDESIGNED)
# ==========================================
def render_kpi(label, value, color_theme='blue', icon=None):
    """Renders a glowing KPI card like the reference image."""
    icon_html = f'<span style="font-size: 24px; margin-right: 10px;">{icon}</span>' if icon else ''
    st.markdown(f"""
    <div class="glow-card glow-{color_theme}" style="text-align: center; padding: 25px 10px;">
        <div class="kpi-label" style="color: {THEME.get(color_theme, THEME['text'])};">{label}</div>
        <div class="kpi-value" style="color: {THEME.get(color_theme, THEME['text'])};">{icon_html}{value}</div>
    </div>
    """, unsafe_allow_html=True)

# ==========================================
# 6. MAIN APP
# ==========================================
def main():
    # --- Header ---
    st.markdown(f"""
    <div style="text-align: center; margin-bottom: 30px;">
        <h1 style="font-weight: 900; font-size: 3rem; background: linear-gradient(to right, {THEME['primary']}, {THEME['secondary']}); -webkit-background-clip: text; -webkit-text-fill-color: transparent; text-shadow: 0 0 30px rgba(0, 168, 255, 0.5);">
            CRICSTAT PRO
        </h1>
        <p style="font-size: 1.2rem; opacity: 0.7; letter-spacing: 2px;">TITAN EDITION ANALYTICS</p>
    </div>
    """, unsafe_allow_html=True)
    
    # --- GLOBAL PLAYER LIST ---
    if 'p_list' not in st.session_state:
        try:
            # UPDATED: Removed LIMIT 1000 to fetch ALL players
            st.session_state.p_list = db.fetch("SELECT batter FROM deliveries GROUP BY 1 ORDER BY SUM(runs_off_bat) DESC")['batter'].tolist()
        except:
            st.session_state.p_list = ["V Kohli", "RG Sharma", "MS Dhoni"] # Fallback

    # Navigation with icons
    with st.sidebar:
        st.markdown(f"<h2 style='color: {THEME['primary']}; text-align: center;'>NEXUS CONTROL</h2>", unsafe_allow_html=True)
        nav = st.radio("", ["👤 Player Deep Dive", "⚔️ Head-to-Head", "📜 Match Scorecards", "🔴 Live Scores"], label_visibility="collapsed")

    # --- PAGE 1: DEEP DIVE ---
    if nav == "👤 Player Deep Dive":
        
        col1, col2 = st.columns([3, 1])
        with col1:
            default_idx = st.session_state.p_list.index("V Kohli") if "V Kohli" in st.session_state.p_list else 0
            sel_p = st.selectbox("Select Player Profile", st.session_state.p_list, index=default_idx, label_visibility="collapsed")
            st.markdown(f"<h1 style='font-size: 4rem; line-height: 1; margin-top: -20px; text-transform: uppercase; font-weight: 900;'>{sel_p}</h1>", unsafe_allow_html=True)
        
        eng = AnalyticsEngine()
        bat = eng.get_batting_stats(sel_p, "")
        
        if not bat.empty:
            # Top KPIs (Like the image)
            st.markdown("---")
            c1, c2, c3, c4 = st.columns(4)
            with c1: render_kpi("TOTAL RUNS", f"{bat['Runs'].sum():,}", 'blue', '🏏')
            with c3: render_kpi("CAREER AVG", f"{bat['Runs'].sum()/(bat['Inn'].sum()-bat['NO'].sum()):.2f}", 'green')
            with c4: render_kpi("CAREER SR", f"{bat['Runs'].sum()/bat['BF'].sum()*100:.1f}", 'purple')
            with c2: 
                hundreds = db.fetch(f"SELECT COUNT(*) FROM (SELECT match_id, SUM(runs_off_bat) FROM deliveries WHERE batter='{sel_p}' GROUP BY 1 HAVING SUM(runs_off_bat) >= 100) as sub").iloc[0,0]
                render_kpi("CENTURIES", hundreds, 'red')
            
            # Main Tabs
            t1, t2, t3, t4 = st.tabs(["📊 BATTING OVERVIEW", "⚡ PHASE ANALYSIS", "🏟️ VENUE REPORT", "🎯 MATCHUP WEAKNESS"])
            
            with t1:
                st.markdown("<br>", unsafe_allow_html=True)
                # Styled Dataframe
                st.dataframe(bat[['Format', 'Mat', 'Inn', 'NO', 'Runs', 'HS', 'Ave', 'SR']].set_index("Format"), use_container_width=True)
                
                # Recent Form Chart (Placeholder for now)
                st.markdown("### RECENT PERFORMANCE TREND")
                chart_data = pd.DataFrame(np.random.randint(0,100,size=(10, 1)), columns=['Runs'])
                fig = px.line(chart_data, y='Runs', template="plotly_dark")
                fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color=THEME['text'])
                fig.update_traces(line_color=THEME['primary'], line_width=4)
                st.plotly_chart(fig, use_container_width=True)

            with t2:
                col_sel, col_chart = st.columns([1,3])
                with col_sel: pf = st.selectbox("Select Format", ["T20", "ODI", "Test"])
                ph = eng.get_phase_stats(sel_p, pf)
                if not ph.empty:
                    ph['SR'] = (ph['runs']/ph['bf']*100).round(1)
                    fig = px.bar(ph, x='phase', y='SR', text_auto=True, template="plotly_dark", title=f"{pf} Strike Rate by Phase")
                    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color=THEME['text'])
                    fig.update_traces(marker_color=THEME['secondary'])
                    st.plotly_chart(fig, use_container_width=True)
                else: st.info("No data for this format.")
            
            with t3:
                vf = st.selectbox("Venue Format", ["T20", "ODI", "Test"])
                f_sql = ""
                if vf == 'T20': f_sql = "AND (m.format LIKE '%t20%' OR m.format LIKE '%ipl%')"
                elif vf == 'ODI': f_sql = "AND m.format LIKE '%odi%'"
                elif vf == 'Test': f_sql = "AND (m.format LIKE '%test%' OR m.format LIKE '%mdms%')"
                
                v = db.fetch(f"SELECT m.venue, SUM(runs_off_bat) as runs FROM deliveries d JOIN matches m ON d.match_id=m.match_id WHERE batter=:p {f_sql} GROUP BY 1 ORDER BY 2 DESC LIMIT 10", {'p': sel_p})
                if not v.empty:
                    fig = px.bar(v, x='runs', y='venue', orientation='h', template="plotly_dark", title=f"Top {vf} Hunting Grounds")
                    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color=THEME['text'], yaxis={'categoryorder':'total ascending'})
                    fig.update_traces(marker_color=THEME['purple'])
                    st.plotly_chart(fig, use_container_width=True)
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
                        fig = px.scatter(w, x='runs', y='Avg', size='runs', color='bowling_style', template="plotly_dark", title=f"{wf}: Performance vs Bowling Types")
                        fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color=THEME['text'])
                        st.plotly_chart(fig, use_container_width=True)
                    else: st.info("No matchup data found.")
                else:
                    st.warning("⚠️ Metadata (Bowling Styles) not found.")

    # --- PAGE 2: HEAD TO HEAD ---
    elif nav == "⚔️ Head-to-Head":
        st.markdown("<h1 style='text-align: center;'>DUEL SIMULATOR</h1>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"<div class='glow-card glow-blue'><h3 style='text-align:center; color:{THEME['primary']}'>BATTER</h3></div>", unsafe_allow_html=True)
            p1 = st.selectbox("Select Batter", st.session_state.p_list, index=0, label_visibility="collapsed")
        with c2:
            st.markdown(f"<div class='glow-card glow-red'><h3 style='text-align:center; color:{THEME['red']}'>BOWLER</h3></div>", unsafe_allow_html=True)
            p2 = st.selectbox("Select Bowler", st.session_state.p_list, index=1, label_visibility="collapsed")
        
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("INITIATE SIMULATION", use_container_width=True):
            eng = AnalyticsEngine()
            stats, outs = eng.get_h2h_stats(p1, p2)
            
            if not stats.empty:
                stats['Format'] = stats['format'].apply(clean_format)
                stats['SR'] = (stats['runs']/stats['balls']*100).round(1)
                
                st.markdown("### STATISTICAL BREAKDOWN")
                st.dataframe(stats[['Format', 'runs', 'balls', 'outs', 'SR']], use_container_width=True)
                
                col_runs, col_outs = st.columns(2)
                with col_runs:
                    fig = go.Figure(data=[go.Pie(labels=stats['Format'], values=stats['runs'], hole=.5)])
                    fig.update_layout(title="Runs by Format", template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', font_color=THEME['text'])
                    fig.update_traces(marker=dict(colors=[THEME['primary'], THEME['secondary'], THEME['purple']]))
                    st.plotly_chart(fig, use_container_width=True)
                
                with col_outs:
                    if not outs.empty:
                        fig2 = go.Figure(data=[go.Pie(labels=outs['type'], values=outs['count'], hole=.5)])
                        fig2.update_layout(title="Dismissal Analysis", template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', font_color=THEME['text'])
                        fig2.update_traces(marker=dict(colors=[THEME['red'], '#ff6b81', '#ffa502']))
                        st.plotly_chart(fig2, use_container_width=True)
                    else:
                        st.info("Batter has never been dismissed by this bowler.")
            else:
                st.info("These two players have never faced each other.")

    # --- PAGE 3: SCORECARDS ---
    elif nav == "📜 Match Scorecards":
        st.title("MATCH ARCHIVES")
        c1, c2, c3 = st.columns(3)
        try:
            teams = sorted(db.fetch("SELECT DISTINCT team_a FROM matches")['team_a'].tolist())
            years = sorted(db.fetch("SELECT DISTINCT SPLIT_PART(season, '/', 1) as y FROM matches")['y'].tolist(), reverse=True)
        except:
            teams = ["India", "Australia"]; years = ["2023"]

        with c1: t1 = st.selectbox("Team A", teams, index=teams.index("India") if "India" in teams else 0)
        with c2: t2 = st.selectbox("Team B", teams, index=teams.index("Australia") if "Australia" in teams else 1)
        with c3: yr = st.selectbox("Season", ["All Time"] + years)
        
        y_sql = f"AND season LIKE '{yr}%'" if yr != "All Time" else ""
        matches = db.fetch(f"SELECT match_id, date, venue, winner, format FROM matches WHERE ((team_a=:t1 AND team_b=:t2) OR (team_a=:t2 AND team_b=:t1)) {y_sql} ORDER BY date DESC LIMIT 20", {'t1':t1, 't2':t2})
        
        if not matches.empty:
            for _, m in matches.iterrows():
                fmt_nice = clean_format(m['format'])
                with st.expander(f"📅 {m['date']} | {fmt_nice} | 🏆 Winner: {m['winner']}"):
                    st.caption(f"📍 Venue: {m['venue']}")
                    inns = db.fetch("SELECT DISTINCT inning FROM deliveries WHERE match_id=:m ORDER BY 1", {'m': m['match_id']})['inning'].tolist()
                    tabs = st.tabs([f"INNINGS {i}" for i in inns])
                    for i, tab in zip(inns, tabs):
                        with tab:
                            bat = db.fetch("SELECT batter, SUM(runs_off_bat) as r, COUNT(*) as b, SUM(CASE WHEN runs_off_bat=4 THEN 1 ELSE 0 END) as \"4s\", SUM(CASE WHEN runs_off_bat=6 THEN 1 ELSE 0 END) as \"6s\" FROM deliveries WHERE match_id=:m AND inning=:i GROUP BY 1 ORDER BY MIN(over*6+ball) ASC", {'m': m['match_id'], 'i': i})
                            bowl = db.fetch("SELECT bowler, COUNT(*) as balls, SUM(runs_off_bat+extras) as runs, COUNT(CASE WHEN wicket IS NOT NULL THEN 1 END) as wkts FROM deliveries WHERE match_id=:m AND inning=:i GROUP BY 1 ORDER BY MIN(over*6+ball) ASC", {'m': m['match_id'], 'i': i})
                            if not bat.empty:
                                bat['SR'] = (bat['r']/bat['b']*100).round(1)
                                st.dataframe(bat, use_container_width=True)
                            st.markdown("---")
                            if not bowl.empty:
                                bowl['Overs'] = bowl['balls'].apply(lambda x: f"{int(x//6)}.{x%6}")
                                bowl['Econ'] = (bowl['runs']/(bowl['balls']/6)).round(1)
                                st.dataframe(bowl[['bowler', 'Overs', 'runs', 'wkts', 'Econ']], use_container_width=True)

    # --- PAGE 4: LIVE SCORES ---
    elif nav == "🔴 Live Scores":
        st.title("🔴 LIVE ACTION CENTER")
        st.caption("Source: Cricbuzz (via RapidAPI) | Data refreshes manually.")
        
        if st.button("🔄 ESTABLISH LIVE CONNECTION", use_container_width=True):
            with st.spinner("Scanning Satellites..."):
                ls = LiveScoreManager()
                data = ls.fetch_live_matches()
                if data and 'typeMatches' in data:
                    for group in data['typeMatches']:
                        st.markdown(f"<h3 style='color:{THEME['primary']}'>{group.get('matchType', 'Matches')}</h3>", unsafe_allow_html=True)
                        if 'seriesMatches' in group:
                            for series in group['seriesMatches']:
                                if 'seriesAdWrapper' in series:
                                    series_name = series['seriesAdWrapper'].get('seriesName', 'Unknown Series')
                                    for match in series['seriesAdWrapper'].get('matches', []):
                                        match_info = match.get('matchInfo', {})
                                        match_score = match.get('matchScore', {})
                                        t1 = match_info.get('team1', {}).get('teamName', 'T1')
                                        t2 = match_info.get('team2', {}).get('teamName', 'T2')
                                        status = match_info.get('status', 'Upcoming')
                                        s1 = match_score.get('team1Score', {}).get('inngs1', {}).get('runs', '')
                                        w1 = match_score.get('team1Score', {}).get('inngs1', {}).get('wickets', '')
                                        o1 = match_score.get('team1Score', {}).get('inngs1', {}).get('overs', '')
                                        s2 = match_score.get('team2Score', {}).get('inngs1', {}).get('runs', '')
                                        w2 = match_score.get('team2Score', {}).get('inngs1', {}).get('wickets', '')
                                        o2 = match_score.get('team2Score', {}).get('inngs1', {}).get('overs', '')
                                        
                                        # Glowing Live Score Card
                                        st.markdown(f"""
                                        <div class="glow-card glow-green" style="padding: 20px;">
                                            <div style="font-weight:bold; color:{THEME['text']}; opacity: 0.7; letter-spacing: 1px;">{series_name.upper()}</div>
                                            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:15px;">
                                                <div style="font-size:22px; font-weight:900; color:{THEME['primary']}; text-shadow: 0 0 10px {THEME['primary']};">{t1}</div>
                                                <div style="font-size:14px; font-weight:bold; opacity: 0.5;">VS</div>
                                                <div style="font-size:22px; font-weight:900; color:{THEME['secondary']}; text-shadow: 0 0 10px {THEME['secondary']};">{t2}</div>
                                            </div>
                                            <div style="display:flex; justify-content:space-between; margin-top:10px; font-size: 18px; font-weight: bold;">
                                                <div>{s1}/{w1} <span style="font-size:14px; opacity:0.7;">({o1} ov)</span></div>
                                                <div>{s2}/{w2} <span style="font-size:14px; opacity:0.7;">({o2} ov)</span></div>
                                            </div>
                                            <div style="margin-top:15px; font-size:14px; color:{THEME['secondary']}; font-weight:bold; text-transform: uppercase; letter-spacing: 1px;">{status}</div>
                                        </div>
                                        """, unsafe_allow_html=True)
                else:
                    st.write("Raw Data (Structure might differ):")
                    st.json(data)

if __name__ == "__main__":
    main()