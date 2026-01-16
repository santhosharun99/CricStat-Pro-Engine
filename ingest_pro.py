import json
import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
import glob

# --- 1. CONFIGURATION ---
PASSWORD = os.getenv("SUPABASE_DB_PASSWORD")
PROJECT_REF = os.getenv("SUPABASE_PROJECT_REF")
REGION = "ap-south-1" 
BASE_FOLDER_PATH = './raw_data'

# Folder Mapping
FOLDER_MAP = {
    'ipl_json':            ('IPL', 'T20'),
    't20_wc_json':         ('T20 World Cup', 'T20'),
    'odi_wc_json':         ('ODI World Cup', 'ODI'),
    'it20s_male_json':     ('T20 International', 'T20'),
    't20s_male_json':      ('T20 Match', 'T20'),
    'odis_male_json':      ('One-Day International', 'ODI'),
    'odms_male_json':      ('One-Day Match', 'ODI'),
    'tests_male_json':     ('Test Match', 'Test'),
    'mdms_male_json':      ('Multi-Day Match', 'Test')
}

# DB Connection
connection_url = URL.create(
    drivername="postgresql",
    username=f"postgres.{PROJECT_REF}",
    password=PASSWORD,
    host=f"aws-1-{REGION}.pooler.supabase.com",
    port=5432,
    database="postgres"
)
engine = create_engine(connection_url, connect_args={"sslmode": "require"})

def reset_database():
    print("🗑️  Upgrading Database Schema to ICC Standards...")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS deliveries CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS matches CASCADE;"))
        
        # 1. Matches Table
        conn.execute(text("""
            CREATE TABLE matches (
                match_id TEXT PRIMARY KEY,
                season TEXT,
                date DATE,
                venue TEXT,
                team_a TEXT,
                team_b TEXT,
                winner TEXT,
                match_type TEXT,
                format TEXT
            );
        """))
        
        # 2. Deliveries Table (Expanded for Extras)
        conn.execute(text("""
            CREATE TABLE deliveries (
                match_id TEXT REFERENCES matches(match_id),
                inning INT,
                over INT,
                ball INT,
                batter TEXT,
                bowler TEXT,
                runs_off_bat INT,
                extras INT,
                wide INT DEFAULT 0,      -- ICC: Counts against Bowler, Not Ball Faced
                noball INT DEFAULT 0,    -- ICC: Counts against Bowler, Is Ball Faced
                bye INT DEFAULT 0,       -- ICC: Team Extra, Not Bowler
                legbye INT DEFAULT 0,    -- ICC: Team Extra, Not Bowler
                wicket TEXT
            );
        """))
    print("✅ Schema Upgraded.")

def ingest_data():
    reset_database()
    matches_buffer = []
    deliveries_buffer = []
    BATCH_SIZE = 200
    processed_ids = set()
    total_matches = 0

    for folder_name, (m_type, fmt) in FOLDER_MAP.items():
        full_path = os.path.join(BASE_FOLDER_PATH, folder_name)
        if not os.path.exists(full_path): continue
        
        files = glob.glob(os.path.join(full_path, "*.json"))
        print(f"📂 Processing {folder_name}...")

        for file_path in files:
            try:
                match_id = os.path.splitext(os.path.basename(file_path))[0]
                if match_id in processed_ids: continue

                with open(file_path, 'r') as f: data = json.load(f)
                info = data.get('info', {})

                # --- MATCH DATA ---
                matches_buffer.append({
                    'match_id': match_id,
                    'season': str(info.get('season', 'Unknown')),
                    'date': info.get('dates', [None])[0],
                    'venue': info.get('venue', 'Unknown'),
                    'team_a': info.get('teams', ['Unknown','Unknown'])[0],
                    'team_b': info.get('teams', ['Unknown','Unknown'])[1],
                    'winner': info.get('outcome', {}).get('winner', 'No Result'),
                    'match_type': m_type,
                    'format': fmt
                })
                processed_ids.add(match_id)

                # --- DELIVERY DATA (ICC EXTRAS PARSING) ---
                for idx, inn in enumerate(data.get('innings', [])):
                    # EXCLUDE SUPER OVERS (Usually innings 3+ in T20s)
                    if idx >= 2 and fmt == 'T20': continue 
                    
                    for over in inn.get('overs', []):
                        for b_idx, d in enumerate(over.get('deliveries', [])):
                            runs = d.get('runs', {})
                            extras_data = d.get('extras', {})
                            
                            # Parse Specific Extras
                            w = extras_data.get('wides', 0)
                            nb = extras_data.get('noballs', 0)
                            b = extras_data.get('byes', 0)
                            lb = extras_data.get('legbyes', 0)
                            
                            w_kind = d.get('wickets', [{}])[0].get('kind') if d.get('wickets') else None

                            deliveries_buffer.append({
                                'match_id': match_id,
                                'inning': idx + 1,
                                'over': over['over'],
                                'ball': b_idx + 1,
                                'batter': d['batter'],
                                'bowler': d['bowler'],
                                'runs_off_bat': runs.get('batter', 0),
                                'extras': runs.get('extras', 0),
                                'wide': w,
                                'noball': nb,
                                'bye': b,
                                'legbye': lb,
                                'wicket': w_kind
                            })

                if len(matches_buffer) >= BATCH_SIZE:
                    pd.DataFrame(matches_buffer).to_sql('matches', engine, if_exists='append', index=False, method='multi')
                    pd.DataFrame(deliveries_buffer).to_sql('deliveries', engine, if_exists='append', index=False, method='multi', chunksize=2000)
                    total_matches += len(matches_buffer)
                    print(f"   -> Saved {total_matches} matches...")
                    matches_buffer = []
                    deliveries_buffer = []

            except Exception as e:
                print(f"❌ Error {file_path}: {e}")

    # Final Batch
    if matches_buffer:
        pd.DataFrame(matches_buffer).to_sql('matches', engine, if_exists='append', index=False, method='multi')
        pd.DataFrame(deliveries_buffer).to_sql('deliveries', engine, if_exists='append', index=False, method='multi', chunksize=2000)

    print("✅ Ingestion Complete.")

if __name__ == "__main__":
    ingest_data()