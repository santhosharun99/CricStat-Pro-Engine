import json
import os
import glob
import pandas as pd
from sqlalchemy import create_engine, text

# --- 1. CONFIGURATION ---
DB_URL = "postgresql://santhosharun@localhost:5432/cricstat"
BASE_PATH = './raw_data' 
engine = create_engine(DB_URL)

def setup_db():
    print("🧹 Wiping and recreating local tables...")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS deliveries CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS matches CASCADE;"))
        conn.execute(text("""
            CREATE TABLE matches (
                match_id TEXT PRIMARY KEY, season TEXT, date DATE, venue TEXT, 
                team_a TEXT, team_b TEXT, winner TEXT, format TEXT
            );
        """))
        conn.execute(text("""
            CREATE TABLE deliveries (
                match_id TEXT, inning INT, over INT, ball INT, 
                batter TEXT, bowler TEXT, runs_off_bat INT, extras INT, wicket TEXT
            );
        """))

def fast_ingest():
    all_folders = [f for f in os.listdir(BASE_PATH) if os.path.isdir(os.path.join(BASE_PATH, f))]
    setup_db()
    
    # --- DUPLICATE SHIELD ---
    processed_match_ids = set()
    total_matches = 0

    for folder in all_folders:
        path = os.path.join(BASE_PATH, folder)
        files = glob.glob(os.path.join(path, "*.json"))
        
        if not files:
            continue
            
        print(f"📦 Processing {folder}...")
        
        m_list, d_list = [], []
        for f_path in files:
            mid = os.path.basename(f_path).replace('.json', '')
            
            # Skip if we already processed this match in another folder
            if mid in processed_match_ids:
                continue

            try:
                with open(f_path, 'r') as f:
                    data = json.load(f)
                    info = data.get('info', {})
                    
                    m_list.append({
                        'match_id': mid, 'season': str(info.get('season')),
                        'date': info.get('dates', [None])[0], 'venue': info.get('venue'),
                        'team_a': info.get('teams', ['',''])[0], 'team_b': info.get('teams', ['',''])[1],
                        'winner': info.get('outcome', {}).get('winner'), 'format': folder
                    })

                    for i_idx, inn in enumerate(data.get('innings', [])):
                        for over in inn.get('overs', []):
                            o_num = over.get('over')
                            for b_idx, d in enumerate(over.get('deliveries', [])):
                                d_list.append({
                                    'match_id': mid, 'inning': i_idx+1, 'over': o_num, 'ball': b_idx+1,
                                    'batter': d.get('batter'), 'bowler': d.get('bowler'),
                                    'runs_off_bat': d.get('runs', {}).get('batter', 0),
                                    'extras': d.get('runs', {}).get('extras', 0),
                                    'wicket': d.get('wickets', [{}])[0].get('kind') if d.get('wickets') else None
                                })
                
                processed_match_ids.add(mid)
                total_matches += 1

            except Exception:
                continue

        # Batch upload
        if m_list:
            pd.DataFrame(m_list).to_sql('matches', engine, if_exists='append', index=False)
        if d_list:
            pd.DataFrame(d_list).to_sql('deliveries', engine, if_exists='append', index=False, chunksize=50000)
        
    print(f"\n✅ SUCCESS! Ingested {total_matches} unique matches.")

if __name__ == "__main__":
    fast_ingest()