import pandas as pd
from sqlalchemy import create_engine, text
import os
from dotenv import load_dotenv

# 1. SETUP
load_dotenv()
db_url = os.getenv("DATABASE_URL")
if not db_url: raise ValueError("❌ Database URL missing")

engine = create_engine(db_url)

print("🚀 Scanning entire database... this might take 10 seconds.")

# 2. FETCH ALL MATCH METADATA (FIXED COLUMN NAMES)
# Changed: team1 -> team_a, team2 -> team_b
sql = "SELECT match_id, season, team_a, team_b, date FROM matches"
df = pd.read_sql(text(sql), engine)

# 3. THE SMART CLASSIFIER LOGIC
def classify_match(row):
    # Combine all text to search for keywords
    full_text = f"{row['season']} {row['team_a']} {row['team_b']}".lower()
    
    # --- GENDER DETECTION ---
    if 'women' in full_text or 'wpl' in full_text or 'wbbl' in full_text:
        gender = "Women"
    else:
        gender = "Men" # Default to Men for standard cricket

    # --- LEAGUE DETECTION (Heuristic) ---
    season_str = str(row['season']).lower()
    
    if 'ipl' in season_str or 'indian premier' in full_text: league = "IPL"
    elif 'wpl' in season_str: league = "WPL"
    elif 'bbl' in season_str or 'big bash' in full_text: league = "BBL"
    elif 'psl' in season_str or 'pakistan super' in full_text: league = "PSL"
    elif 'cpl' in season_str or 'caribbean' in full_text: league = "CPL"
    elif 'natwest' in season_str or 'blast' in full_text: league = "T20 Blast"
    elif 'hundred' in season_str: league = "The Hundred"
    elif 'world cup' in season_str: league = "World Cup"
    else:
        # Fallback: If it's international teams, call it "International"
        intl_teams = ['india', 'australia', 'england', 'pakistan', 'south africa', 'new zealand', 'west indies', 'sri lanka']
        if any(t in row['team_a'].lower() for t in intl_teams) and any(t in row['team_b'].lower() for t in intl_teams):
            league = "International"
        else:
            league = "Domestic/Other"

    return pd.Series([gender, league])

# Apply the logic
print("⚡ Classifying matches...")
df[['Gender', 'League']] = df.apply(classify_match, axis=1)

# 4. SHOW THE REPORT
print("\n" + "="*40)
print("📊 DATABASE INVENTORY REPORT")
print("="*40)

print(f"\n✅ Total Matches Found: {len(df)}")

print("\n🚺 WOMEN'S CRICKET:")
women_df = df[df['Gender'] == 'Women']
print(women_df['League'].value_counts())

print("\n🚹 MEN'S CRICKET:")
men_df = df[df['Gender'] == 'Men']
print(men_df['League'].value_counts())

print("\n" + "="*40)