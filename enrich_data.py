import pandas as pd
from sqlalchemy import create_engine, text
import os
import requests
from io import StringIO
from dotenv import load_dotenv

# --- CONFIG ---
load_dotenv()
db_url = os.getenv("DATABASE_URL")
engine = create_engine(db_url)

PEOPLE_CSV_URL = "https://cricsheet.org/register/people.csv"

def ingest_metadata():
    print("⬇️  Downloading Player Metadata from Cricsheet...")
    response = requests.get(PEOPLE_CSV_URL)
    if response.status_code != 200:
        print("❌ Failed to download people.csv")
        return

    # Load into Pandas
    df_people = pd.read_csv(StringIO(response.text))
    
    # Keep relevant columns (Cricsheet ID, Name, Unique Name)
    # We will rename them to match our schema needs
    df_people = df_people[['identifier', 'name', 'unique_name']]
    
    # ---------------------------------------------------------
    # NOTE: Since Cricsheet people.csv DOES NOT have styles, 
    # we usually need to scrape them or use a secondary CSV.
    # For now, we will create the TABLE structure and populate 
    # the Names/IDs so you can manually tag or import a second CSV later.
    # ---------------------------------------------------------

    print("🛠️  Creating 'player_styles' table...")
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS player_styles (
                player_name TEXT PRIMARY KEY,
                cricsheet_id TEXT,
                batting_hand TEXT DEFAULT 'Unknown',
                bowling_style TEXT DEFAULT 'Unknown',
                role TEXT
            );
        """))
        
        # We will populate it with the "unique_name" from Cricsheet 
        # which usually matches the 'batter'/'bowler' columns in your DB
        print("   -> Populating base metadata...")
        
        # Prepare data for insertion
        # We use 'unique_name' as the primary join key for your existing data
        for _, row in df_people.iterrows():
            conn.execute(text("""
                INSERT INTO player_styles (player_name, cricsheet_id)
                VALUES (:name, :id)
                ON CONFLICT (player_name) DO NOTHING;
            """), {'name': row['unique_name'], 'id': row['identifier']})

    print("✅ Player Metadata Ingested!")
    print("   (Note: Styles are currently 'Unknown'. You can now use the Dashboard Tagger to fill them, or import a Kaggle CSV.)")

if __name__ == "__main__":
    ingest_metadata()