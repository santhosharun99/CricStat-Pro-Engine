import json
import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
import time

# --- 1. CONFIGURATION ---
PASSWORD = os.getenv("SUPABASE_DB_PASSWORD")
PROJECT_REF = os.getenv("SUPABASE_PROJECT_REF")
REGION = "ap-south-1" 
FOLDER_PATH = './raw_data'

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

def ingest_in_batches():
    files = [f for f in os.listdir(FOLDER_PATH) if f.endswith('.json')]
    total_files = len(files)
    print(f"🚀 Starting ingestion for {total_files} matches...")

    # We will store data in lists and upload every 50 matches (Batching)
    matches_buffer = []
    deliveries_buffer = []
    BATCH_SIZE = 50 

    for count, file_name in enumerate(files):
        try:
            file_path = os.path.join(FOLDER_PATH, file_name)
            match_id = file_name.replace('.json', '')

            with open(file_path, 'r') as f:
                data = json.load(f)

            # --- PARSE MATCH INFO ---
            info = data.get('info', {})
            match_row = {
                'match_id': match_id,
                'season': str(info.get('season', 'Unknown')),
                'city': info.get('city', 'Unknown'),
                'date': info.get('dates', [None])[0],
                'team_a': info.get('teams', ['Unknown', 'Unknown'])[0],
                'team_b': info.get('teams', ['Unknown', 'Unknown'])[1],
                'winner': info.get('outcome', {}).get('winner', 'No Result'),
                'venue': info.get('venue', 'Unknown')
            }
            matches_buffer.append(match_row)

            # --- PARSE BALL-BY-BALL ---
            innings = data.get('innings', [])
            for idx, inning_data in enumerate(innings):
                inning_num = idx + 1
                overs = inning_data.get('overs', [])
                for over_data in overs:
                    over_num = over_data.get('over', 0)
                    for ball_idx, ball_data in enumerate(over_data.get('deliveries', [])):
                        runs = ball_data.get('runs', {})
                        wicket_data = ball_data.get('wickets', [None])[0]
                        wicket_kind = wicket_data.get('kind') if wicket_data else None
                        
                        deliveries_buffer.append({
                            'match_id': match_id,
                            'inning': inning_num,
                            'over': over_num,
                            'ball': ball_idx + 1,
                            'batter': ball_data.get('batter'),
                            'bowler': ball_data.get('bowler'),
                            'runs_off_bat': runs.get('batter', 0),
                            'extras': runs.get('extras', 0),
                            'wicket': wicket_kind
                        })

            # --- UPLOAD BATCH WHEN BUFFER IS FULL ---
            if len(matches_buffer) >= BATCH_SIZE:
                _push_to_db(matches_buffer, deliveries_buffer)
                matches_buffer = [] # Clear memory
                deliveries_buffer = []
                print(f"✅ Progress: {count}/{total_files} matches done...")

        except Exception as e:
            print(f"⚠️ Error reading {file_name}: {e}")

    # Upload any remaining files after the loop finishes
    if matches_buffer:
        _push_to_db(matches_buffer, deliveries_buffer)
        print("✅ Final batch uploaded.")

def _push_to_db(matches, deliveries):
    """Helper function to send data to Supabase"""
    try:
        if matches:
            pd.DataFrame(matches).to_sql('matches', engine, if_exists='append', index=False, method='multi')
        if deliveries:
            # chunksize=1000 prevents Supabase from rejecting huge packets
            pd.DataFrame(deliveries).to_sql('deliveries', engine, if_exists='append', index=False, method='multi', chunksize=1000)
    except Exception as e:
        print(f"❌ Database Upload Error: {e}")

# --- RUN IT ---
ingest_in_batches()