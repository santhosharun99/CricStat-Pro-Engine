import duckdb
import json
import os
import pandas as pd
import glob
from concurrent.futures import ThreadPoolExecutor

# Full Member and major Associate nations for strict International check
COUNTRIES = {
    "Afghanistan", "Australia", "Bangladesh", "England", "India", "Ireland", 
    "New Zealand", "Pakistan", "South Africa", "Sri Lanka", "West Indies", "Zimbabwe",
    "United States of America", "USA", "Nepal", "Netherlands", "Scotland", "UAE", 
    "United Arab Emirates", "Canada", "Papua New Guinea", "Oman", "Namibia", "Uganda"
}

RAW_DATA_PATH = "./raw_data"
DB_FILE = "cricstat.duckdb"

def parse_match(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        info = data.get('info', {})
        # --- CLASSIFICATION LOGIC ---
        msg_path = os.path.dirname(file_path)
        folder_name = os.path.basename(msg_path)
        
        # FIX: Ensure Match ID is unique across folders
        base_id = os.path.basename(file_path).replace('.json', '')
        match_id = f"{folder_name}_{base_id}"
        
        team_a = info.get('teams', ['Unknown', 'Unknown'])[0]
        team_b = info.get('teams', ['Unknown', 'Unknown'])[1]
        
        format_map = {
            'ipl_json': ('IPL', 'IPL'), # Changed from League to IPL for App Filter matching
            'it20s_male_json': ('T20I', 'International'),
            'mdms_male_json': ('First Class', 'Domestic'),
            'odi_wc_json': ('ODI', 'International'),
            'odis_male_json': ('ODI', 'International'),
            't20_wc_json': ('T20I', 'International'),
            't20s_male_json': ('T20', 'Domestic'),
            'tests_male_json': ('Test', 'International')
        }
        
        fmt_code, category = format_map.get(folder_name, ('Other', 'Other'))
        
        # STRICT OVERRIDE: Country vs Country = International
        # But ensure we don't accidentally mark IPL games as Int if country names ambiguity exists (rare)
        if category != 'League': # Keep IPL separate as per user wish
            if team_a in COUNTRIES and team_b in COUNTRIES:
                category = 'International'
                # If format was vague (Other/Domestic), infer it
                if fmt_code in ['Other', 'T20']:
                    # Assuming T20I if T20 format validation needed, but usually safe
                    if 't20' in fmt_code.lower() or '20 over' in str(info.get('match_type','')).lower():
                        fmt_code = 'T20I'
        
        # Match Info
        match = {
            'match_id': match_id,
            'season': str(info.get('season', 'Unknown')),
            'city': info.get('city', 'Unknown'),
            'date': info.get('dates', [None])[0],
            'team_a': team_a,
            'team_b': team_b,
            'winner': info.get('outcome', {}).get('winner', 'No Result'),
            'venue': info.get('venue', 'Unknown'),
            'format': fmt_code, 
            'category': category
        }

        # Deliveries
        deliveries = []
        innings = data.get('innings', [])
        for idx, inning_data in enumerate(innings):
            inning_num = idx + 1
            overs = inning_data.get('overs', [])
            for over_data in overs:
                over_num = over_data.get('over', 0)
                for ball_idx, ball_data in enumerate(over_data.get('deliveries', [])):
                    runs = ball_data.get('runs', {})
                    extras_data = ball_data.get('extras', {})
                    wicket_list = ball_data.get('wickets', [])
                    
                    # Granular Extras for Bowler Stats
                    wides = extras_data.get('wides', 0)
                    noballs = extras_data.get('noballs', 0)
                    byes = extras_data.get('byes', 0)
                    legbyes = extras_data.get('legbyes', 0)
                    penalty = extras_data.get('penalty', 0)
                    
                    w_type = None
                    p_out = None
                    if wicket_list:
                        w = wicket_list[0]
                        w_type = w.get('kind')
                        p_out = w.get('player_out')
                    
                    deliveries.append({
                        'match_id': match_id,
                        'inning': inning_num,
                        'over': over_num,
                        'ball': ball_idx + 1,
                        'batter': ball_data.get('batter'),
                        'bowler': ball_data.get('bowler'),
                        'runs_off_bat': runs.get('batter', 0),
                        'extras': runs.get('extras', 0),
                        'wides': wides,
                        'noballs': noballs,
                        'byes': byes,
                        'legbyes': legbyes,
                        'wicket_type': w_type,
                        'player_out': p_out
                    })
        
        return match, deliveries
    except Exception as e:
        # print(f"Error parsing {file_path}: {e}")
        return None, None

def main():
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)
    
    con = duckdb.connect(DB_FILE)
    con.execute("CREATE TABLE matches (match_id VARCHAR, season VARCHAR, city VARCHAR, date VARCHAR, team_a VARCHAR, team_b VARCHAR, winner VARCHAR, venue VARCHAR, format VARCHAR, category VARCHAR)")
    con.execute("CREATE TABLE deliveries (match_id VARCHAR, inning INTEGER, over INTEGER, ball INTEGER, batter VARCHAR, bowler VARCHAR, runs_off_bat INTEGER, extras INTEGER, wides INTEGER, noballs INTEGER, byes INTEGER, legbyes INTEGER, wicket_type VARCHAR, player_out VARCHAR)")
    
    # Find all JSONs
    print("🔍 Scanning for JSON files...")
    json_files = glob.glob(f"{RAW_DATA_PATH}/**/*.json", recursive=True)
    print(f"Found {len(json_files)} files.")
    
    batch_size = 1000
    total_matches = []
    total_deliveries = []
    
    print("🚀 Starting ingestion...")
    count = 0
    
    # Process sequentially
    for f in json_files:
        m, d = parse_match(f)
        if m:
            total_matches.append(m)
            total_deliveries.extend(d)
            count += 1
            
        if count % batch_size == 0 and count > 0:
            print(f"Persisting batch {count}...")
            df_m = pd.DataFrame(total_matches)
            df_d = pd.DataFrame(total_deliveries)
            con.execute("INSERT INTO matches SELECT * FROM df_m")
            con.execute("INSERT INTO deliveries SELECT * FROM df_d")
            total_matches = []
            total_deliveries = []


    # Final flush
    if total_matches:
        df_m = pd.DataFrame(total_matches)
        df_d = pd.DataFrame(total_deliveries)
        con.execute("INSERT INTO matches SELECT * FROM df_m")
        con.execute("INSERT INTO deliveries SELECT * FROM df_d")

    print(f"✅ Ingestion complete! Processed {count} matches.")
    
    # Validation count
    res = con.execute("SELECT COUNT(*) FROM deliveries").fetchone()
    print(f"Total Deliveries: {res[0]}")
    con.close()

if __name__ == "__main__":
    main()
