import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import os
from dotenv import load_dotenv
import glob

# --- CONFIG ---
load_dotenv()
db_url = os.getenv("DATABASE_URL")
engine = create_engine(db_url)
CSV_PATH = './raw_data/players.csv'

def setup_metadata_table():
    print("🛠️  Re-creating Metadata Table Schema...")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS player_meta CASCADE;"))
        conn.execute(text("""
            CREATE TABLE player_meta (
                player_name TEXT PRIMARY KEY,
                full_name TEXT,
                image_path TEXT,
                dob DATE,
                gender TEXT,
                batting_style TEXT,
                bowling_style TEXT,
                position TEXT,
                country TEXT
            );
        """))

def ingest_safe():
    # 1. Load CSV
    if not os.path.exists(CSV_PATH):
        files = glob.glob('./raw_data/*.csv')
        if not files: print("❌ No CSV found."); return
        actual_path = files[0]
    else:
        actual_path = CSV_PATH

    print(f"📖 Reading {actual_path}...")
    df_new = pd.read_csv(actual_path)
    
    # Normalize columns first
    df_new.columns = [c.strip().lower() for c in df_new.columns]
    
    # --- DATE FIX START ---
    print("📅 Standardizing Date Formats (DD-MM-YYYY -> YYYY-MM-DD)...")
    if 'dateofbirth' in df_new.columns:
        # Convert to datetime objects (dayfirst=True handles 17-01-1994 correctly)
        # errors='coerce' turns bad dates into NaT (Not a Time) so it doesn't crash
        df_new['dateofbirth'] = pd.to_datetime(df_new['dateofbirth'], dayfirst=True, errors='coerce')
        
        # Convert back to string in YYYY-MM-DD format which Postgres loves
        df_new['dateofbirth'] = df_new['dateofbirth'].dt.strftime('%Y-%m-%d')
    # --- DATE FIX END ---

    # 2. Build Lookup Index
    print("⚡ Building Lookup Index...")
    df_new['clean_name'] = df_new['fullname'].astype(str).str.lower().str.strip()
    
    # Drop duplicates
    df_new = df_new.drop_duplicates(subset=['clean_name'], keep='first')
    
    lookup_full = df_new.set_index('clean_name').to_dict('index')
    
    # 3. Get DB Players
    with engine.connect() as conn:
        existing_players = pd.read_sql(text("""
            SELECT DISTINCT batter as name FROM deliveries 
            UNION SELECT DISTINCT bowler as name FROM deliveries
        """), conn)['name'].tolist()

    print(f"🚀 Matching {len(existing_players)} players...")
    
    buffer = []
    
    for db_name in existing_players:
        db_name_clean = db_name.lower().strip()
        match_data = None
        
        # Exact Match
        if db_name_clean in lookup_full:
            match_data = lookup_full[db_name_clean]
        
        if match_data:
            buffer.append({
                'player_name': db_name,
                'full_name': match_data.get('fullname'),
                'image_path': match_data.get('image_path'),
                'dob': match_data.get('dateofbirth'), # Now this is YYYY-MM-DD or NaT
                'gender': match_data.get('gender'),
                'batting_style': match_data.get('battingstyle'),
                'bowling_style': match_data.get('bowlingstyle'),
                'position': match_data.get('position'),
                'country': match_data.get('country_name')
            })

    # 4. Upload in Safe Chunks
    if buffer:
        print(f"💾 Saving {len(buffer)} matches to DB...")
        
        # Create DataFrame and replace NaT/NaN with None for SQL
        df_upload = pd.DataFrame(buffer).replace({np.nan: None})
        
        # Chunksize to avoid memory issues
        chunk_size = 100
        total_rows = len(df_upload)
        
        try:
            df_upload.to_sql(
                'player_meta', 
                engine, 
                if_exists='append', 
                index=False, 
                method='multi', 
                chunksize=chunk_size 
            )
            print(f"✅ Success! Enriched {total_rows} players.")
            
        except Exception as e:
            print(f"❌ Upload Error: {e}")
            # Debugging info if it fails again
            print("First row data sample:", df_upload.iloc[0].to_dict())

    else:
        print("⚠️ No matches found.")

if __name__ == "__main__":
    setup_metadata_table()
    ingest_safe()