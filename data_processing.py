# data_processing.py - Local Deployment Version
# Modified to work with local CSV files instead of AWS S3 and web scraping

import time
import pandas as pd
import os
from config import RTM_DATA_PATH, DAM_DATA_PATH, DATA_DIR

# ============================================
# LOCAL DATA FILE PATHS
# ============================================
MASTER_FILES = {
    "Day Ahead Market (DAM)": DAM_DATA_PATH,
    "Real Time Market (RTM)": RTM_DATA_PATH
}


def time_decorator(func):
    """Timer decorator for performance monitoring"""
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        end = time.time()
        print(f"🕒 {func.__name__} took {(end-start)/60:.2f} minutes ({end-start:.2f} seconds)")
        return result
    return wrapper


@time_decorator
def load_local_data(file_path):
    """
    Load data from local CSV file
    """
    try:
        if os.path.exists(file_path):
            df = pd.read_csv(file_path)
            print(f"Loaded data with {len(df)} rows from {file_path}")
            
            if 'Datetime' in df.columns:
                df['Datetime'] = pd.to_datetime(df['Datetime'])
            
            return df
        else:
            print(f"File not found: {file_path}")
            return pd.DataFrame()
    except Exception as e:
        print(f"Error loading data from {file_path}: {e}")
        return pd.DataFrame()


@time_decorator
def save_local_data(data, file_path):
    """
    Save data to local CSV file
    """
    try:
        if data is not None and not data.empty:
            # Ensure directory exists
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            data.to_csv(file_path, index=False)
            print(f"Data saved to {file_path}")
        else:
            print("No data to save")
    except Exception as e:
        print(f"Error saving data to {file_path}: {e}")


@time_decorator
def process_new_data(new_data, market):
    """
    Process new data according to market type
    """
    try:
        if new_data is None or new_data.empty:
            print(f"No data to process for {market}")
            return None
            
        print(f"Processing {market} data...")
        processed_data = new_data.copy()
        
        # Remove extra headers in the middle
        if 'Date' in processed_data.columns:
            date_rows = processed_data[processed_data['Date'] == 'Date'].index
            if not date_rows.empty:
                cutoff_index = date_rows[0]
                processed_data = processed_data.iloc[:cutoff_index]

            # Filter valid date rows
            processed_data = processed_data[processed_data['Date'].astype(str).str.match(r'\d{2}-\d{2}-\d{4}', na=False)]

        if processed_data.empty:
            print(f"No valid date rows found for {market}")
            return None

        # Process time blocks based on market type
        if 'Time Block' in processed_data.columns:
            if market == "Day Ahead Market (DAM)":
                time_block_mask = processed_data['Time Block'].astype(str).str.contains(' - ', na=False)
                processed_data = processed_data[time_block_mask]
                
                if not processed_data.empty:
                    time_start = processed_data['Time Block'].str.split(' - ').str[0]
                else:
                    print("DAM: No rows found with ' - ' pattern in Time Block")
                    return None
            else:  # RTM
                time_block_mask = (processed_data['Time Block'].astype(str).str.contains('-', na=False) & 
                                 ~processed_data['Time Block'].astype(str).str.contains(' - ', na=False))
                processed_data = processed_data[time_block_mask]
                
                if not processed_data.empty:
                    time_start = processed_data['Time Block'].str.split('-').str[0]
                else:
                    print("RTM: No rows found with '-' pattern (excluding ' - ') in Time Block")
                    return None

            if processed_data.empty:
                print(f"No valid time block rows found for {market}")
                return None

            time_start = time_start.str.strip().str.lstrip('-')
            
            try:
                processed_data['Datetime'] = pd.to_datetime(
                    processed_data['Date'].astype(str) + ' ' + time_start,
                    format='%d-%m-%Y %H:%M',
                    errors='coerce'
                )
                processed_data = processed_data.dropna(subset=['Datetime'])
                    
            except Exception as e:
                print(f"Error parsing datetime for {market}: {e}")
                return None

            processed_data = processed_data.drop(columns=['Date', 'Time Block'], errors='ignore')
            if 'Hour' in processed_data.columns:
                processed_data = processed_data.drop(columns=['Hour'])

        print(f"Successfully processed {len(processed_data)} rows for {market}")
        return processed_data
        
    except Exception as e:
        print(f"Error processing {market} data: {e}")
        return None


@time_decorator
def merge_with_master(new_data, master_data, market_name):
    """
    Merge new data with master data, avoiding duplicates
    """
    try:
        if new_data is None or new_data.empty:
            print("No new data to merge")
            return master_data
            
        if master_data.empty:
            print("Master data is empty, using new data as base")
            return new_data
            
        # Convert datetime columns for both datasets
        if 'Datetime' in new_data.columns:
            new_data['Datetime'] = pd.to_datetime(new_data['Datetime'])
        if 'Datetime' in master_data.columns:
            master_data['Datetime'] = pd.to_datetime(master_data['Datetime'])
            
        # Different duplicate detection based on market type
        if market_name == "Day Ahead Market (DAM)":
            if 'Datetime' in new_data.columns:
                if not master_data.empty and 'Datetime' in master_data.columns:
                    existing_datetimes = set(master_data['Datetime'])
                    mask = ~new_data['Datetime'].isin(existing_datetimes)
                    new_data_filtered = new_data[mask]
                    print(f"Found {len(new_data) - len(new_data_filtered)} duplicate records (based on Datetime)")
                else:
                    new_data_filtered = new_data
        else:
            if 'Datetime' in new_data.columns and 'Session ID' in new_data.columns:
                if not master_data.empty and 'Datetime' in master_data.columns and 'Session ID' in master_data.columns:
                    existing_combinations = set(zip(master_data['Datetime'], master_data['Session ID']))
                    mask = ~pd.Series([combo in existing_combinations for combo in zip(new_data['Datetime'], new_data['Session ID'])])
                    new_data_filtered = new_data[mask]
                    print(f"Found {len(new_data) - len(new_data_filtered)} duplicate records (based on Datetime + Session ID)")
                else:
                    new_data_filtered = new_data
            else:
                print("RTM: Cannot merge - missing required columns (Datetime or Session ID)")
                return master_data
                
        # Combine datasets
        combined_data = pd.concat([master_data, new_data_filtered], ignore_index=True)
        combined_data = combined_data.drop_duplicates(subset='Datetime')
        combined_data = combined_data.sort_values('Datetime').reset_index(drop=True)
        
        print(f"Combined dataset now has {len(combined_data)} rows")
        return combined_data
            
    except Exception as e:
        print(f"Error merging data: {e}")
        return master_data


def add_new_data_from_csv(csv_path, market_name):
    """
    Add new data from a CSV file to the master data
    This can be used to manually add new data when web scraping is not available
    """
    try:
        # Load new data
        new_data = pd.read_csv(csv_path)
        print(f"Loaded {len(new_data)} rows from {csv_path}")
        
        # Process the new data
        processed_data = process_new_data(new_data, market_name)
        
        if processed_data is not None:
            # Load master data
            master_file_path = MASTER_FILES.get(market_name)
            if master_file_path:
                master_data = load_local_data(master_file_path)
                
                # Merge with master
                combined_data = merge_with_master(processed_data, master_data, market_name)
                
                # Save updated master
                save_local_data(combined_data, master_file_path)
                
                return combined_data
        
        return None
        
    except Exception as e:
        print(f"Error adding new data: {e}")
        return None


@time_decorator
def main():
    """
    Main function for local data processing
    This version works with local CSV files instead of web scraping
    """
    print("\n📊 Starting Local Data Processing\n")
    
    results = {}
    
    for market_name, file_path in MASTER_FILES.items():
        print(f"\n--- 📁 Processing {market_name} ---")
        
        # Load existing data
        master_data = load_local_data(file_path)
        
        if not master_data.empty:
            print(f"Loaded {len(master_data)} existing records for {market_name}")
            print(f"Date range: {master_data['Datetime'].min()} to {master_data['Datetime'].max()}")
            results[market_name] = {'data': master_data, 'rows': len(master_data)}
        else:
            print(f"No existing data found for {market_name}")
            print(f"Please add data files to: {file_path}")
            results[market_name] = {'data': pd.DataFrame(), 'rows': 0}
    
    print("\n✅ Local data processing completed!")
    print("\n📝 Summary:")
    for market, info in results.items():
        print(f"  - {market}: {info['rows']} records")
    
    return results


if __name__ == "__main__":
    main()
