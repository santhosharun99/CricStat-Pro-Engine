import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import os
import requests
import duckdb

# ==========================================
# 1. CONFIGURATION & CUSTOM CSS
# ==========================================
st.set_page_config(page_title="CricStat Pro | Titan Edition", layout="wide", page_icon="🏏")

import webbrowser

# Theme Constants (Matched to Portfolio)
THEME = {
    'bg': '#050505',
    'card_bg': '#121212',
    'text': '#ffffff',
    'text_muted': '#a0a0a0',
    'accent': '#00ff88',   # Neon Green
    'secondary': '#00d2ff', # Neon Blue
    'danger': '#ff0055',    # Neon Red
    'font_head': '"Space Grotesk", sans-serif',
    'font_body': '"Outfit", sans-serif'
}

# Inject Custom CSS
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=Space+Grotesk:wght@300;400;500;600;700&display=swap');

    /* Main Background */
    .stApp {{
        background-color: {THEME['bg']};
        color: {THEME['text']};
        font-family: {THEME['font_body']};
    }}
    
    /* CUSTOM NAVBAR Styling */
    .custom-nav {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 1rem 2rem;
        background: rgba(5, 5, 5, 0.8);
        backdrop-filter: blur(10px);
        border-bottom: 1px solid #2a2a2a;
        margin-bottom: 2rem;
    }}
    
    .logo {{
        font-family: {THEME['font_head']};
        font-weight: 700;
        font-size: 1.5rem;
        letter-spacing: -1px;
        color: white;
        text-decoration: none;
    }}
    
    .accent {{
        color: {THEME['accent']};
    }}
    
    /* Hide Default Header & Hamburger */
    header[data-testid="stHeader"] {{
        visibility: hidden;
    }}
    
    /* Sidebar Styling */
    [data-testid="stSidebar"] {{
        background-color: #0a0a0a;
        border-right: 1px solid #2a2a2a;
    }}
    [data-testid="stSidebar"] h1 {{
        font-family: {THEME['font_head']};
        color: {THEME['accent']};
    }}

    /* Card Component (Glassmorphism) */
    .glow-card {{
        background: #121212;
        border-radius: 16px;
        padding: 25px;
        border: 1px solid #2a2a2a;
        transition: transform 0.3s, border-color 0.3s;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3);
    }}
    .glow-card:hover {{
        border-color: {THEME['accent']};
        transform: translateY(-5px);
        box-shadow: 0 10px 30px rgba(0, 255, 136, 0.15);
    }}
    
    /* KPI Styles */
    .kpi-val {{
        font-size: 3rem;
        font-weight: 700;
        font-family: {THEME['font_head']};
        line-height: 1;
    }}
    .kpi-lbl {{
        font-size: 0.85rem;
        text-transform: uppercase;
        color: {THEME['text_muted']};
        letter-spacing: 2px;
        margin-top: 5px;
    }}

    /* Custom Buttons */
    .stButton > button {{
        background: {THEME['accent']};
        color: #000;
        border: none;
        font-weight: 700;
        padding: 0.6rem 2rem;
        border-radius: 8px;
        font-family: {THEME['font_body']};
        transition: all 0.3s ease;
    }}
    .stButton > button:hover {{
        box-shadow: 0 0 20px rgba(0, 255, 136, 0.4);
        color: #000;
        transform: scale(1.02);
    }}
    
    /* Headers */
    h1, h2, h3 {{
        color: {THEME['text']} !important;
        font-family: {THEME['font_head']} !important;
    }}
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. DATA MANAGER (DuckDB)
# ==========================================
class DataManager:
    def __init__(self):
        self.db_path = "cricstat.duckdb"
        self.use_mock = not os.path.exists(self.db_path)
            
    def fetch(self, query, params=None):
        if self.use_mock:
            return self._get_mock_data(query, params)
        try:
            with duckdb.connect(self.db_path, read_only=True) as con:
                # Basic parameter substitution to prevent injection issues in this demo
                if params:
                    for k, v in params.items():
                        if isinstance(v, str):
                            v = v.replace("'", "''")
                            query = query.replace(f":{k}", f"'{v}'")
                        else:
                            query = query.replace(f":{k}", str(v))
                
                return con.sql(query).df()
        except Exception as e:
            st.error(f"Data Error: {e}")
            return pd.DataFrame()

    def _get_mock_data(self, query, params):
        # Mock Fallback
        return pd.DataFrame()

db = DataManager()

# ==========================================
# 3. LIVE SCORE MANAGER (RapidAPI)
# ==========================================
class LiveScoreManager:
    def __init__(self):
        self.api_key = os.getenv("RAPIDAPI_KEY", "")
        self.host = "cricbuzz-cricket.p.rapidapi.com"
        
    def get_live_matches(self):
        url = f"https://{self.host}/matches/v1/live"
        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.host
        }
        try:
            response = requests.get(url, headers=headers, timeout=5)
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            st.error(f"Connection Failed: {e}")
            return None

    def get_match_card(self, match_id):
        url = f"https://{self.host}/mcenter/v1/{match_id}/hscard"
        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.host
        }
        try:
            response = requests.get(url, headers=headers, timeout=5)
            if response.status_code == 200:
                return response.json()
            return None
        except:
            return None

# ==========================================
# 4. ANALYTICS ENGINE (CORRECTED)
# ==========================================
class AnalyticsEngine:
    def get_batting_stats(self, p, category=None):
        # Base Query
        q = """
        WITH innings_summary AS (
            SELECT 
                m.category,
                m.format,
                d.match_id, 
                d.inning, 
                SUM(d.runs_off_bat) as r, 
                COUNT(*) as b,
                MAX(CASE WHEN d.player_out = :p THEN 1 ELSE 0 END) as is_out
            FROM deliveries d
            JOIN matches m ON d.match_id = m.match_id
            WHERE d.batter = :p
            AND (:cat IS NULL OR m.category = :cat)
            GROUP BY 1, 2, 3, 4
        )
        SELECT 
            category,
            format, 
            COUNT(DISTINCT match_id) as matches, 
            COUNT(*) as innings,
            SUM(r) as runs, 
            MAX(r) as hs_score,
            arg_max(is_out, r) as hs_is_out, 
            SUM(case when is_out=0 then 1 else 0 end) as not_outs,
            SUM(b) as balls_faced
        FROM innings_summary
        GROUP BY 1, 2
        ORDER BY category DESC, runs DESC
        """
        if category and category != "All":
            q = q.replace("AND (:cat IS NULL OR m.category = :cat)", f"AND m.category = '{category}'")
        else:
             q = q.replace("AND (:cat IS NULL OR m.category = :cat)", "")
             
        df = db.fetch(q, {'p': p})
        
        if not df.empty:
            df['avg'] = df.apply(lambda x: x['runs'] / (x['innings'] - x['not_outs']) if (x['innings'] - x['not_outs']) > 0 else x['runs'], axis=1).round(2)
            df['sr'] = df.apply(lambda x: (x['runs'] / x['balls_faced'] * 100) if x['balls_faced'] > 0 else 0, axis=1).round(2)
            df['hs'] = df['hs_score'].astype(str)
            
        return df

    def get_h2h(self, p1, p2):
        # Correct Bowling Calculation: Runs = Bat + Wide + NoBall. (Byes/LegByes excluded)
        q = """
        SELECT m.format, 
               SUM(d.runs_off_bat + d.wides + d.noballs) as runs, 
               COUNT(*) as balls,
               SUM(CASE WHEN d.player_out = :p1 THEN 1 ELSE 0 END) as outs
        FROM deliveries d
        JOIN matches m ON d.match_id = m.match_id
        WHERE d.batter = :p1 AND d.bowler = :p2
        GROUP BY 1
        """
        return db.fetch(q, {'p1': p1, 'p2': p2})

# ==========================================
# 5. MAIN APP
# ==========================================
def main():
    # --- CUSTOM NAVBAR ---
    st.markdown(f"""
    <nav class="custom-nav">
        <div class="logo">SA<span class="accent">99</span></div>
        <div style="color: {THEME['text_muted']}; font-size: 0.9rem;">
            CRICSTAT <span style="color:{THEME['accent']}">PRO</span>
        </div>
    </nav>
    """, unsafe_allow_html=True)

    with st.sidebar:
        # Mini Header in Sidebar
        st.markdown(f"<h2 style='color: {THEME['accent']}'>WORKBENCH</h2>", unsafe_allow_html=True)
        
        if db.use_mock:
            st.warning("⚠️ MOCK DATA MOUNTED")
        else:
            st.success("🟢 8.5M+ ROWS LIVE")
            
        nav = st.radio("Navigation", ["Player Analytics", "Head to Head", "Live Match Center"])
        st.markdown("---")
        
        # Return to Portfolio using Python (Bypassing Browser Security)
        # Return to Portfolio (Cloud Compatible)
        portfolio_url = os.getenv("PORTFOLIO_URL", "https://santhosharun99.github.io/sports_portfolio/")
        st.link_button("⬅️ Return to Portfolio", portfolio_url, help="Go back to the main portfolio")

    # Main Content
    if nav == "Player Analytics":
        col1, col2 = st.columns([1, 3])
        with col1:
             st.markdown("### Select Athlete")
             if 'p_list' not in st.session_state:
                 # FETCH ALL PLAYERS (No Limit)
                 df_p = db.fetch("SELECT batter, SUM(runs_off_bat) as r FROM deliveries GROUP BY 1 ORDER BY 2 DESC")
                 if not df_p.empty:
                     st.session_state.p_list = df_p['batter'].tolist()
                 else:
                     st.session_state.p_list = []
                     
             sel_p = st.selectbox("Player", st.session_state.p_list, label_visibility="collapsed")
             
             st.markdown("### Filter Stats")
             cat_filter = st.radio("Category", ["International", "IPL", "Domestic", "All"], horizontal=True)
        
        with col2:
            st.markdown(f"<h1 style='font-size:3rem; margin-bottom:0;'>{sel_p}</h1>", unsafe_allow_html=True)
            st.markdown(f"<p style='color:{THEME['text_muted']}; margin-top:-10px; margin-bottom:20px;'>{cat_filter} Career Statistics</p>", unsafe_allow_html=True)
            
            eng = AnalyticsEngine()
            stats = eng.get_batting_stats(sel_p, category=cat_filter)
            
            if not stats.empty:
                t_runs = stats['runs'].sum()
                # Career Avg Calculation
                total_inn = stats['innings'].sum()
                total_no = stats['not_outs'].sum()
                c_avg = round(t_runs / (total_inn - total_no), 2) if (total_inn - total_no) > 0 else t_runs
                
                k1, k2, k3 = st.columns(3)
                with k1: st.markdown(f'<div class="kpi-val" style="color:{THEME["accent"]}">{t_runs:,.0f}</div><div class="kpi-lbl">Runs</div>', unsafe_allow_html=True)
                with k2: st.markdown(f'<div class="kpi-val" style="color:{THEME["secondary"]}">{c_avg}</div><div class="kpi-lbl">Career Avg</div>', unsafe_allow_html=True)
                with k3: st.markdown(f'<div class="kpi-val" style="color:white">{stats["matches"].sum()}</div><div class="kpi-lbl">Matches</div>', unsafe_allow_html=True)
                
                st.markdown("### Career Breakdown")
                st.dataframe(stats[['format', 'matches', 'innings', 'not_outs', 'runs', 'hs', 'avg', 'sr', 'balls_faced']], use_container_width=True)
                
                # Visuals
                fig = px.bar(stats, x='format', y='runs', color='format', title="Runs by Format", template="plotly_dark", color_discrete_sequence=[THEME['accent'], THEME['secondary'], "#ffffff"])
                fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_family="Outfit")
                st.plotly_chart(fig, use_container_width=True)

    elif nav == "Head to Head":
        c1, c2 = st.columns(2)
        with c1: p1 = st.selectbox("Batter", st.session_state.get('p_list', ["V Kohli"]), index=0)
        with c2: p2 = st.selectbox("Bowler", st.session_state.get('p_list', ["JJ Bumrah"]), index=0)
        
        if st.button("Simulate Matchup"):
            eng = AnalyticsEngine()
            df = eng.get_h2h(p1, p2)
            if not df.empty:
                st.success(f"Matchup Found: {p1} vs {p2}")
                # SR Calculation for H2H
                df['sr'] = (df['runs'] / df['balls'] * 100).round(1)
                st.dataframe(df, use_container_width=True)
            else:
                st.warning("No historical data found for this contest.")

    elif nav == "Live Match Center":
        st.header("🔴 Live Global Feed")
        ls = LiveScoreManager()
        
        if st.button("🔄 Refresh Feed"):
            with st.spinner("Contacting Satellites..."):
                data = ls.get_live_matches()
                if data and 'typeMatches' in data:
                    for group in data['typeMatches']:
                        st.subheader(group.get('matchType', 'Series'))
                        for series in group.get('seriesMatches', []):
                            if 'seriesAdWrapper' in series:
                                for match in series['seriesAdWrapper'].get('matches', []):
                                    info = match.get('matchInfo', {})
                                    score = match.get('matchScore', {})
                                    
                                    t1 = info.get('team1', {}).get('teamName', 'T1')
                                    t2 = info.get('team2', {}).get('teamName', 'T2')
                                    status = info.get('status', 'Upcoming')
                                    m_id = info.get('matchId')
                                    
                                    # Score string construction
                                    s1 = score.get('team1Score', {}).get('inngs1', {}).get('runs', '')
                                    s2 = score.get('team2Score', {}).get('inngs1', {}).get('runs', '')
                                    
                                    with st.container():
                                        st.markdown(f"""
                                        <div class="glow-card" style="margin-bottom:10px;">
                                            <div style="display:flex; justify-content:space-between;">
                                                <h3 style="margin:0; color:{THEME['primary']}">{t1} vs {t2}</h3>
                                                <span style="color:{THEME['accent']}">{status}</span>
                                            </div>
                                            <div style="font-size:1.2rem; margin-top:5px;">{s1} vs {s2}</div>
                                        </div>
                                        """, unsafe_allow_html=True)
                                        
                                        if st.button(f"View Card {m_id}", key=m_id):
                                            details = ls.get_match_card(m_id)
                                            if details:
                                                st.json(details)
                                            else:
                                                st.error("No scorecard data available.")

if __name__ == "__main__":
    main()
