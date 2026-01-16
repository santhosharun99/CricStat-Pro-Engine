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

# --- FOLDER MAPPING ---
# ⚠️ MAKE SURE YOUR FOLDER NAMES IN 'raw_data' MATCH THESE KEYS EXACTLY
FOLDER_MAP = {
    # --- SPECIFIC TOURNAMENTS (Process these first for better labels) ---
    'ipl_json':            ('IPL', 'T20'),             # Indian Premier League
    't20_wc_json':         ('T20 World Cup', 'T20'),   # T20 World Cup
    'odi_wc_json':         ('ODI World Cup', 'ODI'),   # ODI World Cup

    # --- GENERIC COLLECTIONS ---
    'it20s_male_json':     ('T20 International', 'T20'),
    't20s_male_json':      ('T20 Match', 'T20'),       # Domestic/Other T20s
    'odis_male_json':      ('One-Day International', 'ODI'),
    'odms_male_json':      ('One-Day Match', 'ODI'),   # Domestic One-Day
    'tests_male_json':     ('Test Match', 'Test'),
    'mdms_male_json':      ('Multi-Day Match', 'Test') # Domestic Multi-Day
}

# --- 2. DATABASE CONNECTION ---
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
    """Drops old tables and creates new ones."""
    print("🗑️  Wiping old database to ensure a clean slate...")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS deliveries CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS matches CASCADE;"))
        
        print("✨ Creating new 'matches' table...")
        conn.execute(text("""
            CREATE TABLE matches (
                match_id TEXT PRIMARY KEY,
                season TEXT,
                city TEXT,
                date DATE,
                team_a TEXT,
                team_b TEXT,
                winner TEXT,
                venue TEXT,
                match_type TEXT, 
                format TEXT,
                gender TEXT DEFAULT 'Men'
            );
        """))
        
        print("✨ Creating new 'deliveries' table...")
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
                wicket TEXT
            );
        """))
    print("✅ Database Reset Complete.\n")

def ingest_all_folders():
    reset_database()
    
    matches_buffer = []
    deliveries_buffer = []
    BATCH_SIZE = 100
    total_matches_processed = 0
    
    # ⚡ SMART DUPLICATE CHECK
    # We store every Match ID we process. If we see it again in a different folder, we skip it.
    processed_ids = set()

    # Loop through folders
    for folder_name, (m_type, fmt) in FOLDER_MAP.items():
        full_path = os.path.join(BASE_FOLDER_PATH, folder_name)
        
        if not os.path.exists(full_path):
            # Only print warning if it's one of the generic ones, specific ones might not exist yet
            print(f"⚠️  Folder not found: {folder_name} (Skipping)")
            continue
            
        json_files = glob.glob(os.path.join(full_path, "*.json"))
        print(f"📂 Processing {folder_name} ({len(json_files)} files) as '{m_type}'...")

        for file_path in json_files:
            try:
                # 1. Get Match ID from filename first to check duplicates
                match_id = os.path.splitext(os.path.basename(file_path))[0]
                
                if match_id in processed_ids:
                    # Skip silently to save time, or print if debugging
                    continue

                with open(file_path, 'r') as f:
                    data = json.load(f)

                # 2. Parse Match Info
                info = data.get('info', {})
                
                match_row = {
                    'match_id': match_id,
                    'season': str(info.get('season', 'Unknown')),
                    'city': info.get('city', 'Unknown'),
                    'date': info.get('dates', [None])[0],
                    'team_a': info.get('teams', ['Unknown', 'Unknown'])[0],
                    'team_b': info.get('teams', ['Unknown', 'Unknown'])[1],
                    'winner': info.get('outcome', {}).get('winner', 'No Result'),
                    'venue': info.get('venue', 'Unknown'),
                    'match_type': m_type, # Takes the specific tag (e.g., 'IPL')
                    'format': fmt,
                    'gender': 'Men'
                }
                matches_buffer.append(match_row)
                processed_ids.add(match_id) # Mark as done

                # 3. Parse Deliveries
                for idx, inning in enumerate(data.get('innings', [])):
                    inning_num = idx + 1
                    for over in inning.get('overs', []):
                        over_num = over.get('over')
                        for ball_idx, delivery in enumerate(over.get('deliveries', [])):
                            runs = delivery.get('runs', {})
                            w_list = delivery.get('wickets', [])
                            w_kind = w_list[0].get('kind') if w_list else None
                            
                            deliveries_buffer.append({
                                'match_id': match_id,
                                'inning': inning_num,
                                'over': over_num,
                                'ball': ball_idx + 1,
                                'batter': delivery.get('batter'),
                                'bowler': delivery.get('bowler'),
                                'runs_off_bat': runs.get('batter', 0),
                                'extras': runs.get('extras', 0),
                                'wicket': w_kind
                            })

                # 4. Batch Upload
                if len(matches_buffer) >= BATCH_SIZE:
                    _push_to_db(matches_buffer, deliveries_buffer)
                    total_matches_processed += len(matches_buffer)
                    print(f"   -> Uploaded batch. Total: {total_matches_processed}")
                    matches_buffer = []
                    deliveries_buffer = []

            except Exception as e:
                print(f"❌ Error in {file_path}: {e}")

    # Final Upload
    if matches_buffer:
        _push_to_db(matches_buffer, deliveries_buffer)
        total_matches_processed += len(matches_buffer)
        print(f"✅ Final batch uploaded. Total Matches: {total_matches_processed}")

def _push_to_db(matches, deliveries):
    if matches:
        pd.DataFrame(matches).to_sql('matches', engine, if_exists='append', index=False, method='multi')
    if deliveries:
        pd.DataFrame(deliveries).to_sql('deliveries', engine, if_exists='append', index=False, method='multi', chunksize=2000)

if __name__ == "__main__":
    ingest_all_folders()