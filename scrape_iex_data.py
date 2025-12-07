# scrape_iex_data.py - Web Scraper for IEX Market Data
# Scrapes RTM and DAM data from IEX India website and stores locally

import time
import pandas as pd
import os
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

# ============================================
# CONFIGURATION
# ============================================

# Get the directory where this script is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Master file paths
MASTER_FILES = {
    "Day Ahead Market (DAM)": os.path.join(DATA_DIR, "DAM_combined_23_25.csv"),
    "Real Time Market (RTM)": os.path.join(DATA_DIR, "RTM_combined_23_25.csv")
}

# IEX URLs
URLS = {
    "Day Ahead Market (DAM)": "https://www.iexindia.com/market-data/day-ahead-market/market-snapshot?interval=ONE_FOURTH_HOUR&dp=LAST_8_DAYS&showGraph=false&toDate=1&fromDate=1",
    "Real Time Market (RTM)": "https://www.iexindia.com/market-data/real-time-market/market-snapshot?interval=ONE_FOURTH_HOUR&dp=LAST_8_DAYS&showGraph=false&toDate=1&fromDate=1"
}


# ============================================
# TIMER DECORATOR
# ============================================

def time_decorator(func):
    """Timer decorator for performance monitoring"""
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        end = time.time()
        print(f"🕒 {func.__name__} took {(end-start)/60:.2f} minutes ({end-start:.2f} seconds)")
        return result
    return wrapper


# ============================================
# BROWSER SETUP
# ============================================

def get_chrome_driver():
    """
    Set up Chrome WebDriver with appropriate options for web scraping
    """
    options = Options()
    
    # Headless mode (no browser window)
    options.add_argument("--headless")
    
    # Required for running in various environments
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    
    # Avoid detection
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    # User agent
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    try:
        driver = webdriver.Chrome(options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        return driver
    except Exception as e:
        print(f"❌ Error creating Chrome driver: {e}")
        print("\n📋 Troubleshooting:")
        print("   1. Make sure Chrome browser is installed")
        print("   2. Install ChromeDriver: pip install chromedriver-autoinstaller")
        print("   3. Or download ChromeDriver manually from: https://chromedriver.chromium.org/")
        raise


# ============================================
# WEB SCRAPING FUNCTIONS
# ============================================

@time_decorator
def scrape_market_data(url, market_name, days_to_scrape=8):
    """
    Scrape market data from IEX website
    
    Args:
        url: IEX market data URL
        market_name: "Day Ahead Market (DAM)" or "Real Time Market (RTM)"
        days_to_scrape: Number of days to scrape (default 8)
    
    Returns:
        DataFrame with scraped data
    """
    print(f"\n🌐 Starting scrape for {market_name}...")
    print(f"   URL: {url}")
    
    driver = None
    try:
        driver = get_chrome_driver()
        driver.get(url)
        wait = WebDriverWait(driver, 30)
        
        # Wait for table to load
        print("   ⏳ Waiting for page to load...")
        wait.until(EC.presence_of_element_located((By.XPATH, "/html/body/div[1]/div[4]/section/div[1]/div[3]/div[1]/table")))
        
        final_df = pd.DataFrame()
        
        for day in range(days_to_scrape):
            print(f"   📅 Scraping Day {day + 1}/{days_to_scrape}...")
            
            # Wait for table rows
            wait.until(EC.presence_of_element_located((By.XPATH, "/html/body/div[1]/div[4]/section/div[1]/div[3]/div[1]/table/tbody/tr")))
            
            # Get table HTML
            table_html = driver.find_element(By.XPATH, "/html/body/div[1]/div[4]/section/div[1]/div[3]/div[1]/table").get_attribute("outerHTML")
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(table_html, "html.parser")
            table = soup.find("table")
            data = []
            
            if table:
                rows = table.find_all("tr")
                for row in rows:
                    cols = [col.text.strip() for col in row.find_all("td")]
                    if cols:
                        data.append(cols)
                
                if data:
                    # Normalize row lengths
                    max_len = max(len(row) for row in data)
                    for i in range(len(data)):
                        while len(data[i]) < max_len:
                            data[i].insert(0, None)
                    
                    # Create DataFrame with appropriate columns based on market type
                    if max_len == 8:
                        df_day = pd.DataFrame(data, columns=[
                            "Date", "Hour", "Time Block", "Purchase Bid (MW)", 
                            "Sell Bid (MW)", "MCV (MW)", "Final Scheduled Volume (MW)", 
                            "MCP (Rs/MWh) *"
                        ])
                    elif max_len == 9:
                        df_day = pd.DataFrame(data, columns=[
                            "Date", "Hour", "Session ID", "Time Block", 
                            "Purchase Bid (MW)", "Sell Bid (MW)", "MCV (MW)", 
                            "Final Scheduled Volume (MW)", "MCP (Rs/MWh) *"
                        ])
                    else:
                        df_day = pd.DataFrame(data, columns=[f"Col_{i}" for i in range(max_len)])
                    
                    # Forward fill Date, Hour, and Session ID
                    if 'Session ID' in df_day.columns:
                        df_day[["Date", "Hour", "Session ID"]] = df_day[["Date", "Hour", "Session ID"]].ffill()
                    else:
                        df_day[["Date", "Hour"]] = df_day[["Date", "Hour"]].ffill()
                    
                    final_df = pd.concat([final_df, df_day], ignore_index=True)
                    print(f"      ✓ Scraped {len(df_day)} rows")
            
            # Click next button if not on last day
            if day < days_to_scrape - 1:
                try:
                    next_btn = wait.until(EC.element_to_be_clickable((
                        By.XPATH, 
                        "/html/body/div[1]/div[4]/section/div[1]/div[3]/div[2]/div/div[2]/button[3]"
                    )))
                    driver.execute_script("arguments[0].click();", next_btn)
                    time.sleep(3)  # Wait for page transition
                except Exception as e:
                    print(f"      ⚠️ Could not click next button: {e}")
                    break
        
        print(f"   ✅ Total rows scraped: {len(final_df)}")
        return final_df
        
    except Exception as e:
        print(f"   ❌ Error scraping {market_name}: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()
        
    finally:
        if driver:
            driver.quit()


@time_decorator
def process_scraped_data(new_data, market):
    """
    Process the scraped data according to market type
    
    Args:
        new_data: DataFrame with raw scraped data
        market: Market name string
    
    Returns:
        Processed DataFrame with Datetime column
    """
    try:
        if new_data is None or new_data.empty:
            print(f"   ⚠️ No data to process for {market}")
            return None
        
        print(f"   🔄 Processing {market} data...")
        processed_data = new_data.copy()
        
        # Remove extra headers in the middle
        if 'Date' in processed_data.columns:
            date_rows = processed_data[processed_data['Date'] == 'Date'].index
            if not date_rows.empty:
                cutoff_index = date_rows[0]
                processed_data = processed_data.iloc[:cutoff_index]
        
        # Filter valid date rows (DD-MM-YYYY format)
        processed_data = processed_data[
            processed_data['Date'].astype(str).str.match(r'\d{2}-\d{2}-\d{4}', na=False)
        ]
        
        if processed_data.empty:
            print(f"   ⚠️ No valid date rows found for {market}")
            return None
        
        # Process time blocks based on market type
        if market == "Day Ahead Market (DAM)":
            # DAM uses ' - ' pattern (e.g., "00:00 - 00:15")
            time_block_mask = processed_data['Time Block'].astype(str).str.contains(' - ', na=False)
            processed_data = processed_data[time_block_mask]
            
            if not processed_data.empty:
                time_start = processed_data['Time Block'].str.split(' - ').str[0]
            else:
                print(f"   ⚠️ DAM: No rows found with ' - ' pattern in Time Block")
                return None
        else:
            # RTM uses '-' pattern without spaces (e.g., "00:00-00:15")
            time_block_mask = (
                processed_data['Time Block'].astype(str).str.contains('-', na=False) & 
                ~processed_data['Time Block'].astype(str).str.contains(' - ', na=False)
            )
            processed_data = processed_data[time_block_mask]
            
            if not processed_data.empty:
                time_start = processed_data['Time Block'].str.split('-').str[0]
            else:
                print(f"   ⚠️ RTM: No rows found with '-' pattern in Time Block")
                return None
        
        if processed_data.empty:
            print(f"   ⚠️ No valid time block rows found for {market}")
            return None
        
        # Clean and parse datetime
        time_start = time_start.str.strip().str.lstrip('-')
        
        try:
            processed_data['Datetime'] = pd.to_datetime(
                processed_data['Date'].astype(str) + ' ' + time_start,
                format='%d-%m-%Y %H:%M',
                errors='coerce'
            )
            
            # Remove rows with invalid datetime
            before_filter = len(processed_data)
            processed_data = processed_data.dropna(subset=['Datetime'])
            after_filter = len(processed_data)
            
            if before_filter > after_filter:
                print(f"      Removed {before_filter - after_filter} rows with invalid datetime")
                
        except Exception as e:
            print(f"   ❌ Error parsing datetime: {e}")
            return None
        
        # Drop unwanted columns
        processed_data = processed_data.drop(columns=['Date', 'Time Block'], errors='ignore')
        if 'Hour' in processed_data.columns:
            processed_data = processed_data.drop(columns=['Hour'])
        
        # Convert numeric columns from strings (with commas) to floats
        numeric_columns = [
            'Purchase Bid (MW)', 
            'Sell Bid (MW)', 
            'MCV (MW)', 
            'Final Scheduled Volume (MW)', 
            'MCP (Rs/MWh) *'
        ]
        
        for col in numeric_columns:
            if col in processed_data.columns:
                # Remove commas and convert to numeric
                processed_data[col] = processed_data[col].astype(str).str.replace(',', '').str.strip()
                processed_data[col] = pd.to_numeric(processed_data[col], errors='coerce')
        
        print(f"   ✅ Successfully processed {len(processed_data)} rows")
        return processed_data
        
    except Exception as e:
        print(f"   ❌ Error processing {market} data: {e}")
        import traceback
        traceback.print_exc()
        return None


# ============================================
# LOCAL FILE OPERATIONS
# ============================================

@time_decorator
def load_master_data(file_path):
    """
    Load master data from local CSV file
    """
    try:
        if os.path.exists(file_path):
            master_data = pd.read_csv(file_path)
            print(f"   📂 Loaded {len(master_data)} rows from {os.path.basename(file_path)}")
            
            if 'Datetime' in master_data.columns:
                master_data['Datetime'] = pd.to_datetime(master_data['Datetime'])
            
            return master_data
        else:
            print(f"   📂 No existing file found. Creating new dataset.")
            return pd.DataFrame()
            
    except Exception as e:
        print(f"   ❌ Error loading data: {e}")
        return pd.DataFrame()


@time_decorator
def save_master_data(data, file_path):
    """
    Save data to local CSV file
    """
    try:
        if data is not None and not data.empty:
            # Ensure directory exists
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            data.to_csv(file_path, index=False)
            print(f"   💾 Saved {len(data)} rows to {os.path.basename(file_path)}")
        else:
            print("   ⚠️ No data to save")
            
    except Exception as e:
        print(f"   ❌ Error saving data: {e}")


@time_decorator
def merge_with_master(new_data, master_data, market_name):
    """
    Merge new data with master data, avoiding duplicates
    """
    try:
        if new_data is None or new_data.empty:
            print("   ⚠️ No new data to merge")
            return master_data
        
        if master_data.empty:
            print("   📝 Master data is empty, using new data as base")
            return new_data
        
        # Convert datetime columns
        if 'Datetime' in new_data.columns:
            new_data['Datetime'] = pd.to_datetime(new_data['Datetime'])
        if 'Datetime' in master_data.columns:
            master_data['Datetime'] = pd.to_datetime(master_data['Datetime'])
        
        # Remove duplicates based on market type
        if market_name == "Day Ahead Market (DAM)":
            if 'Datetime' in new_data.columns and 'Datetime' in master_data.columns:
                existing_datetimes = set(master_data['Datetime'])
                mask = ~new_data['Datetime'].isin(existing_datetimes)
                new_data_filtered = new_data[mask]
                duplicates = len(new_data) - len(new_data_filtered)
                if duplicates > 0:
                    print(f"   🔄 Found {duplicates} duplicate records (based on Datetime)")
            else:
                new_data_filtered = new_data
        else:
            # RTM uses Datetime + Session ID for uniqueness
            if ('Datetime' in new_data.columns and 'Session ID' in new_data.columns and
                'Datetime' in master_data.columns and 'Session ID' in master_data.columns):
                existing_combinations = set(zip(master_data['Datetime'], master_data['Session ID']))
                mask = ~pd.Series([
                    combo in existing_combinations 
                    for combo in zip(new_data['Datetime'], new_data['Session ID'])
                ])
                new_data_filtered = new_data[mask]
                duplicates = len(new_data) - len(new_data_filtered)
                if duplicates > 0:
                    print(f"   🔄 Found {duplicates} duplicate records (based on Datetime + Session ID)")
            else:
                new_data_filtered = new_data
        
        # Combine datasets
        combined_data = pd.concat([master_data, new_data_filtered], ignore_index=True)
        combined_data = combined_data.drop_duplicates(subset='Datetime')
        combined_data = combined_data.sort_values('Datetime').reset_index(drop=True)
        
        new_records = len(combined_data) - len(master_data)
        print(f"   ✅ Added {new_records} new records. Total: {len(combined_data)} rows")
        
        return combined_data
        
    except Exception as e:
        print(f"   ❌ Error merging data: {e}")
        return master_data


# ============================================
# MAIN FUNCTIONS
# ============================================

def scrape_single_market(market_name, days=8):
    """
    Scrape data for a single market
    
    Args:
        market_name: "Day Ahead Market (DAM)" or "Real Time Market (RTM)"
        days: Number of days to scrape
    """
    print(f"\n{'='*60}")
    print(f"📊 Scraping {market_name}")
    print(f"{'='*60}")
    
    if market_name not in URLS:
        print(f"❌ Unknown market: {market_name}")
        return None
    
    # Scrape data
    scraped_data = scrape_market_data(URLS[market_name], market_name, days)
    
    if scraped_data.empty:
        print(f"❌ No data scraped for {market_name}")
        return None
    
    # Process data
    processed_data = process_scraped_data(scraped_data, market_name)
    
    if processed_data is None:
        print(f"❌ Failed to process data for {market_name}")
        return None
    
    # Load existing master data
    master_file = MASTER_FILES[market_name]
    master_data = load_master_data(master_file)
    
    # Merge with master
    combined_data = merge_with_master(processed_data, master_data, market_name)
    
    # Save updated data
    save_master_data(combined_data, master_file)
    
    return combined_data


def scrape_all_markets(days=8):
    """
    Scrape data for all markets (DAM and RTM)
    
    Args:
        days: Number of days to scrape
    """
    print("\n" + "="*60)
    print("🚀 IEX Market Data Scraper - Local Version")
    print(f"📅 Scraping last {days} days of data")
    print(f"📁 Data directory: {DATA_DIR}")
    print("="*60)
    
    results = {}
    
    for market_name in MASTER_FILES.keys():
        try:
            data = scrape_single_market(market_name, days)
            if data is not None:
                results[market_name] = {
                    'status': 'success',
                    'rows': len(data),
                    'file': MASTER_FILES[market_name]
                }
            else:
                results[market_name] = {
                    'status': 'failed',
                    'rows': 0,
                    'file': MASTER_FILES[market_name]
                }
        except Exception as e:
            print(f"❌ Error scraping {market_name}: {e}")
            results[market_name] = {
                'status': 'error',
                'rows': 0,
                'error': str(e)
            }
    
    # Print summary
    print("\n" + "="*60)
    print("📋 SCRAPING SUMMARY")
    print("="*60)
    
    for market, info in results.items():
        status_icon = "✅" if info['status'] == 'success' else "❌"
        print(f"{status_icon} {market}:")
        print(f"   Status: {info['status']}")
        print(f"   Rows: {info['rows']}")
        if 'file' in info:
            print(f"   File: {info['file']}")
        if 'error' in info:
            print(f"   Error: {info['error']}")
    
    print("\n✅ Scraping completed!")
    return results


def scrape_dam(days=8):
    """Convenience function to scrape only DAM data"""
    return scrape_single_market("Day Ahead Market (DAM)", days)


def scrape_rtm(days=8):
    """Convenience function to scrape only RTM data"""
    return scrape_single_market("Real Time Market (RTM)", days)


# ============================================
# COMMAND LINE INTERFACE
# ============================================

def main():
    """
    Main entry point for command line usage
    """
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Scrape IEX market data and save locally',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scrape_iex_data.py                    # Scrape both markets (8 days)
  python scrape_iex_data.py --days 3           # Scrape 3 days of data
  python scrape_iex_data.py --market dam       # Scrape only DAM
  python scrape_iex_data.py --market rtm       # Scrape only RTM
  python scrape_iex_data.py --market dam --days 5  # Scrape 5 days of DAM
        """
    )
    
    parser.add_argument(
        '--days', '-d',
        type=int,
        default=8,
        help='Number of days to scrape (default: 8)'
    )
    
    parser.add_argument(
        '--market', '-m',
        choices=['dam', 'rtm', 'both'],
        default='both',
        help='Which market to scrape (default: both)'
    )
    
    args = parser.parse_args()
    
    if args.market == 'dam':
        scrape_dam(args.days)
    elif args.market == 'rtm':
        scrape_rtm(args.days)
    else:
        scrape_all_markets(args.days)


if __name__ == "__main__":
    main()
