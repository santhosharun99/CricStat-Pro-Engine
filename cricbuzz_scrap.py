import requests
from bs4 import BeautifulSoup
import time
import os
import sys

# 1. Verify script is running immediately
print("Script initialized. Loading libraries...")

# --- Configuration ---
URL = "https://www.cricbuzz.com/cricket-match/live-scores"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
}

def get_live_scores():
    """Fetches and parses live scores from Cricbuzz."""
    try:
        response = requests.get(URL, headers=HEADERS, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # These classes define the match blocks on the live scores page
        # 'cb-mtch-lst' is the container for a single match
        # Try looking for the main live view container
        match_elements = soup.find_all("div", class_="cb-lv-main")
        
        matches_data = []

        if not match_elements:
            return None # Signal that structure might have changed

        for match in match_elements:
            try:
                # 1. Header (Teams/Series)
                header_el = match.find("h3", class_="cb-lv-scr-mtch-hdr")
                header = header_el.get_text(strip=True) if header_el else "Unknown Match"
                
                # 2. Score
                score_el = match.find("div", class_="cb-lv-scrs-col")
                score = score_el.get_text(strip=True) if score_el else "Score not yet available"
                
                # 3. Commentary/Status
                status_el = match.find("div", class_="cb-text-live")
                status = status_el.get_text(strip=True) if status_el else match.find("div", class_="cb-lv-scrs-mtch-desc").get_text(strip=True)

                matches_data.append({
                    "header": header,
                    "score": score,
                    "status": status
                })
            except Exception:
                continue 

        return matches_data

    except Exception as e:
        return f"Error: {str(e)}"

def display_dashboard(matches):
    """Prints the formatted dashboard to the terminal."""
    # Cross-platform clear screen
    os.system('cls' if os.name == 'nt' else 'clear')
    
    print(f"--- LIVE CRICKET SCORES (Updated: {time.strftime('%H:%M:%S')}) ---")
    print("=" * 70)
    
    if matches is None:
        print("(!) WARNING: No matches found. Cricbuzz may have changed their HTML classes.")
        print("    Try inspecting the website to find the new class names for 'cb-mtch-lst'.")
    elif isinstance(matches, str):
        # This handles the error string returned by the exception handler
        print(matches)
    elif not matches:
        print("No live matches currently in progress.")
    else:
        for match in matches:
            print(f"MATCH:  {match['header']}")
            print(f"SCORE:  {match['score']}")
            print(f"STATUS: {match['status']}")
            print("-" * 70)

def main():
    print("Starting Scraper Loop... (Press Ctrl+C to stop)")
    time.sleep(1) # Pause so user sees the message
    
    try:
        while True:
            data = get_live_scores()
            display_dashboard(data)
            
            # Refresh every 30 seconds
            for i in range(30, 0, -1):
                sys.stdout.write(f"\rRefreshing in {i} seconds...")
                sys.stdout.flush()
                time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n\nScraper stopped by user.")

# --- THIS IS THE CRITICAL PART YOU LIKELY MISSED ---
if __name__ == "__main__":
    main()