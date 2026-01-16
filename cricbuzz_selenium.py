import time
import os
import sys
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

# --- Configuration ---
URL = "https://www.cricbuzz.com/cricket-match/live-scores"

def setup_driver():
    """Sets up a headless Chrome browser."""
    chrome_options = Options()
    chrome_options.add_argument("--headless")  # Run in background (no GUI)
    chrome_options.add_argument("--log-level=3")  # Suppress browser logs
    chrome_options.add_argument("--disable-gpu")
    
    # Initialize the driver (installs Chrome driver automatically if needed)
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver

def get_live_scores(driver):
    try:
        driver.get(URL)
        # Wait a moment for JavaScript to populate the scores
        time.sleep(2) 
        
        matches_data = []
        
        # In Selenium, we use CSS Selectors. 
        # 'div.cb-mtch-lst' targets <div class="cb-mtch-lst">
        match_elements = driver.find_elements(By.CSS_SELECTOR, "div.cb-mtch-lst")

        if not match_elements:
            return None

        for match in match_elements:
            try:
                # We use .text to get the visible text of the element
                # Using relative XPATH or CSS selectors to find child elements
                
                # 1. Header
                try:
                    header = match.find_element(By.CSS_SELECTOR, "h3.cb-lv-scr-mtch-hdr").text
                except:
                    header = "Unknown Match"

                # 2. Score
                try:
                    score = match.find_element(By.CSS_SELECTOR, "div.cb-lv-scrs-col").text
                except:
                    score = "Score not available"

                # 3. Status/Commentary
                try:
                    status = match.find_element(By.CSS_SELECTOR, "div.cb-text-live").text
                except:
                    # Fallback to match description if no live status
                    try:
                        status = match.find_element(By.CSS_SELECTOR, "div.cb-lv-scrs-mtch-desc").text
                    except:
                        status = "Status not available"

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
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"--- LIVE CRICKET SCORES (Updated: {time.strftime('%H:%M:%S')}) ---")
    print("=" * 70)
    
    if matches is None:
        print("(!) No matches found.") 
    elif isinstance(matches, str):
        print(matches)
    elif not matches:
        print("No live matches currently in progress.")
    else:
        for match in matches:
            # Formatting to handle newlines in headers
            header_clean = match['header'].replace('\n', ' - ')
            print(f"MATCH:  {header_clean}")
            print(f"SCORE:  {match['score']}")
            print(f"STATUS: {match['status']}")
            print("-" * 70)

def main():
    print("Initializing Headless Browser... (This may take a few seconds)")
    driver = setup_driver()
    
    try:
        while True:
            data = get_live_scores(driver)
            display_dashboard(data)
            
            # Count down for refresh
            for i in range(30, 0, -1):
                sys.stdout.write(f"\rRefreshing in {i}s...")
                sys.stdout.flush()
                time.sleep(1)
                
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        driver.quit() # Clean up and close the browser process

if __name__ == "__main__":
    main()