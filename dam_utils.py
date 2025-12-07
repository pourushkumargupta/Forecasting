# dam_utils.py - Local Deployment Version
# Modified to load data from local CSV files instead of cloud database

import os
import pandas as pd
import numpy as np
from xgboost import XGBRegressor
from config import (
    USE_LOCAL_DB, USE_SQLITE, SQLITE_DB_PATH,
    DB_USER, DB_PW, DB_HOST, DB_PORT, DB_DB,
    WEATHER_PATH, DATA_DIR
)

def load_db_data():
    """
    Load DAM data from local source.
    Priority: 1. Local PostgreSQL, 2. SQLite, 3. CSV file
    """
    # Option 1: Local PostgreSQL
    if USE_LOCAL_DB:
        try:
            from sqlalchemy import create_engine
            from urllib.parse import quote
            pw = quote(DB_PW)
            engine = create_engine(f'postgresql+psycopg2://{DB_USER}:{pw}@{DB_HOST}:{DB_PORT}/{DB_DB}')
            df = pd.read_sql('SELECT * FROM "Hourly_Demand_Gen_DAMSnapshot"', con=engine)
            print("Data loaded from local PostgreSQL database")
            return df
        except Exception as e:
            print(f"PostgreSQL connection failed: {e}")
            print("Falling back to CSV file...")
    
    # Option 2: SQLite
    if USE_SQLITE:
        try:
            import sqlite3
            conn = sqlite3.connect(SQLITE_DB_PATH)
            df = pd.read_sql('SELECT * FROM Hourly_Demand_Gen_DAMSnapshot', conn)
            conn.close()
            print("Data loaded from SQLite database")
            return df
        except Exception as e:
            print(f"SQLite connection failed: {e}")
            print("Falling back to CSV file...")
    
    # Option 3: Local CSV file (default)
    csv_path = os.path.join(DATA_DIR, "Hourly_Demand_Gen_DAMSnapshot.csv")
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        print(f"Data loaded from local CSV: {csv_path}")
        return df
    else:
        # Try alternate filename
        alt_csv_path = os.path.join(DATA_DIR, "dam_snapshot.csv")
        if os.path.exists(alt_csv_path):
            df = pd.read_csv(alt_csv_path)
            print(f"Data loaded from local CSV: {alt_csv_path}")
            return df
        else:
            raise FileNotFoundError(
                f"Data file not found. Please place your DAM snapshot data at:\n"
                f"  - {csv_path}\n"
                f"  - {alt_csv_path}\n"
                f"Or configure database connection in config.py"
            )


def segment_mcp_stats(df):
    """
    Calculate stats per conventional day segment.
    Segments:
        - Morning: 00:00 - 06:00
        - Midday: 06:00 - 12:00
        - Evening: 12:00 - 18:00
        - Night: 18:00 - 24:00
    Stats for each: Avg/Max/Min MCP, Renewable %, Peak Demand
    """
    df = df.copy()
    df['Hour'] = df.index.hour

    # IEX-aligned segments
    segments = {
        'Night': (22, 24),   # handled with wrap below
        'Morning': (6, 12),
        'Afternoon': (12, 17),
        'Evening': (17, 22)
    }

    stats = {}
    for seg, (start, end) in segments.items():
        if seg == 'Night':
            # Night 22:00 - 06:00 (wrap)
            segment_df = df[(df['Hour'] >= 22) | (df['Hour'] < 6)]
        else:
            segment_df = df[(df['Hour'] >= start) & (df['Hour'] < end)]
        avg_mcp = segment_df['MCP (Rs/MWh)'].mean()
        max_mcp = segment_df['MCP (Rs/MWh)'].max()
        min_mcp = segment_df['MCP (Rs/MWh)'].min()
        renewable_pct = (segment_df['Renewable_Gen(MW)'].sum() / segment_df['Demand_Met(MW)'].sum() * 100
                         if segment_df['Demand_Met(MW)'].sum() > 0 else 0)
        peak_demand = segment_df['Demand_Met(MW)'].max()

        stats[seg] = {
            'Avg MCP': round(avg_mcp, 2) if pd.notnull(avg_mcp) else None,
            'Max MCP': round(max_mcp, 2) if pd.notnull(max_mcp) else None,
            'Min MCP': round(min_mcp, 2) if pd.notnull(min_mcp) else None,
            'Renewable %': round(renewable_pct, 2),
            'Peak Demand': round(peak_demand, 2) if pd.notnull(peak_demand) else None
        }
    return stats


def preprocess_dam(df):
    # Parse 'Date' and add 'Hour' column in proper datetime-indexed format
    df['Datetime'] = pd.to_datetime(df['Date'], dayfirst=True) + pd.to_timedelta(df['Hour'] - 1, unit='h')
    # Set the new Datetime as index (useful for time series resampling)
    df.set_index('Datetime', inplace=True)
    # Duplicate the last row and shift index by 1 hour for accurate upsampling
    last_row = df.iloc[[-1]].copy()
    last_row.index = [last_row.index[0] + pd.Timedelta(hours=1)]
    df_extended = pd.concat([df, last_row])
    
    # Resample/upsample to 15-minute intervals and interpolate missing values linearly
    df_15min = df_extended.resample('15T').interpolate(method='linear')
    df_15min.index.name = 'Datetime'
    df_15min = df_15min.reset_index()
    # Ensure 'Datetime' is datetime type and set as index again for convenience
    df_15min['Datetime'] = pd.to_datetime(df_15min['Datetime'])
    df_15min.set_index('Datetime', inplace=True)
    
    # Feature Engineering
    df_15min["Bid_Gap"] = df_15min["Buy_Bid (MW)"] - df_15min["Sell_Bid (MW)"]
    df_15min["Hour"] = df_15min.index.hour
    
    # Rolling statistics for Market Clearing Price (MCP)
    df_15min["MCP_rolling_std_7d"] = df_15min["MCP (Rs/MWh)"].rolling(window=96*7).std()
    df_15min["MCP_rolling_mean_7d"] = df_15min["MCP (Rs/MWh)"].rolling(window=96*7).mean()
    df_15min["MCP_rolling_mean_1d"] = df_15min["MCP (Rs/MWh)"].rolling(window=96).mean()
    df_15min["MCP_rolling_std_1d"] = df_15min["MCP (Rs/MWh)"].rolling(window=96).std()
    
    # Supply-demand related features
    df_15min["Net_Demand"] = df_15min["Demand_Met(MW)"] - df_15min["Renewable_Gen(MW)"]
    df_15min["Thermal_Load_Share"] = df_15min["Thermal_Gen(MW)"] / df_15min["Demand_Met(MW)"]
    df_15min["Renewable_Share"] = df_15min["Renewable_Gen(MW)"] / df_15min["Demand_Met(MW)"]
    
    # MCP change features (volatility)
    df_15min["MCP_Change_1hr"] = df_15min["MCP (Rs/MWh)"].diff(4)
    df_15min["MCP_Change_4hr"] = df_15min["MCP (Rs/MWh)"].diff(16)
    df_15min["DayOfWeek"] = pd.to_numeric(df_15min.index.dayofweek, errors='coerce')
    
    # Time-of-day & seasonal indicators
    df_15min["Is_Solar_Hour"] = df_15min["Hour"].apply(lambda x: 1 if 8 <= x <= 17 else 0)
    df_15min["Peak_Hour_Flag"] = df_15min["Hour"].apply(lambda x: 1 if 18 <= x <= 22 else 0)
    df_15min["Weekend_Flag"] = df_15min["DayOfWeek"].apply(lambda x: 1 if x >= 5 else 0)
    
    # Effective supply
    df_15min["Effective_Supply"] = (
        df_15min["Thermal_Gen(MW)"]
        + df_15min["Hydro_Gen (MW)"]
        + df_15min["Gas_Gen(MW)"]
        + df_15min["Renewable_Gen(MW)"]
    )
    
    # Return the cleaned dataframe and also let user call KPI summary on it
    print(df_15min.columns)
    return df_15min, get_kpi_summary(df_15min)

    
def get_kpi_summary(df_15min, current_block=None):
    """
    Calculate short-, mid-, and long-term DAM KPIs, each as a dict with value and change_pct where applicable.
    """

    def compute_change(curr, prev):
        if prev is not None and prev != 0:
            pct = ((curr - prev) / abs(prev)) * 100
            return round(pct, 2)
        else:
            return None

    # Determine current 15-min block (IST) and map to data index if provided
    if current_block is not None:
        # Use provided block timestamp (assumed naive matching df index)
        latest_idx = current_block
    else:
        latest_idx = df_15min.index[-1]
    
    # Get the actual data row for the current block
    current_row = df_15min[df_15min.index == latest_idx]
    if current_row.empty:
        # If exact match not found, use the last available data
        current_row = df_15min.iloc[-1:]
        latest_idx = df_15min.index[-1]
    
    prev_idx = latest_idx - pd.Timedelta(days=1)
    prev_row = df_15min[df_15min.index == prev_idx]
    has_prev = not prev_row.empty

    # Columns
    generation_cols = ['Thermal_Gen(MW)', 'Gas_Gen(MW)', 'Nuclear_Gen(MW)', 'Hydro_Gen (MW)', 'Renewable_Gen(MW)']

    # --- Core, scalar KPIs ---
    total_demand = current_row['Demand_Met(MW)'].iloc[0]
    prev_total_demand = prev_row['Demand_Met(MW)'].iloc[0] if has_prev else None

    generation_latest = current_row[generation_cols].iloc[0]
    generation_total = generation_latest.sum()
    generation_mix_pct = (generation_latest / generation_total * 100).round(2) if generation_total != 0 else None
    if has_prev:
        generation_prev = prev_row[generation_cols].iloc[0]
        generation_total_prev = generation_prev.sum()
        generation_mix_pct_prev = (generation_prev / generation_total_prev * 100).round(2) if generation_total_prev else None
    else:
        generation_total_prev = None
        generation_mix_pct_prev = None

    # MCP
    latest_mcp = current_row['MCP (Rs/MWh)'].iloc[0]
    prev_mcp = prev_row['MCP (Rs/MWh)'].iloc[0] if has_prev else None

    # Peak and Off-Peak demand
    df_15min['hour'] = df_15min.index.hour
    peak_demand = df_15min[df_15min['hour'].between(8, 19)]['Demand_Met(MW)'].max()
    offpeak_demand = df_15min[(df_15min['hour'] < 8) | (df_15min['hour'] >= 20)]['Demand_Met(MW)'].max()

    # Volatility (24h std)
    mcp_volatility_24h = df_15min['MCP (Rs/MWh)'].last('24H').std()
    prev_vol_24h = df_15min['MCP (Rs/MWh)'].iloc[:-96].last('24H').std() if len(df_15min) > 96 else None

    # Price Spread (7d rolling avg)
    avg_peak_mcp7 = df_15min[(df_15min['hour'] >= 8) & (df_15min['hour'] < 20)].last('7D')['MCP (Rs/MWh)'].mean()
    avg_offpeak_mcp7 = df_15min[(df_15min['hour'] < 8) | (df_15min['hour'] >= 20)].last('7D')['MCP (Rs/MWh)'].mean()
    price_spread7 = (avg_peak_mcp7 - avg_offpeak_mcp7).round(2) if pd.notnull(avg_peak_mcp7) and pd.notnull(avg_offpeak_mcp7) else None
    avg_peak_mcp7_prev = df_15min[(df_15min['hour'] >= 8) & (df_15min['hour'] < 20)].iloc[:-672].last('7D')['MCP (Rs/MWh)'].mean() if len(df_15min) > 672 else None
    avg_offpeak_mcp7_prev = df_15min[(df_15min['hour'] < 8) | (df_15min['hour'] >= 20)].iloc[:-672].last('7D')['MCP (Rs/MWh)'].mean() if len(df_15min) > 672 else None
    price_spread7_prev = (avg_peak_mcp7_prev - avg_offpeak_mcp7_prev).round(2) if avg_peak_mcp7_prev and avg_offpeak_mcp7_prev else None

    latest_buy_bid = current_row['Buy_Bid (MW)'].iloc[0]
    latest_sell_bid = current_row['Sell_Bid (MW)'].iloc[0]
    net_bid_volume = latest_buy_bid - latest_sell_bid
    prev_buy_bid = prev_row['Buy_Bid (MW)'].iloc[0] if has_prev else None
    prev_sell_bid = prev_row['Sell_Bid (MW)'].iloc[0] if has_prev else None
    prev_net_bid_volume = prev_buy_bid - prev_sell_bid if has_prev else None

    hourly_gen = df_15min[generation_cols].resample('1H').mean()
    ramp_rates = hourly_gen.diff().last('24H').abs().mean().round(2).to_dict()
    # Optionally: compare to prior day's ramp rates
    if len(hourly_gen) > 24:
        ramp_rates_prev = hourly_gen.diff().iloc[:-24].last('24H').abs().mean().round(2).to_dict()
    else:
        ramp_rates_prev = {col: None for col in ramp_rates.keys()}
    ramp_rates_metric = {k: {'value': ramp_rates[k], 'change_pct': compute_change(ramp_rates[k], ramp_rates_prev[k])}
                         for k in ramp_rates.keys()}

    renewable_pct_latest = (generation_latest['Renewable_Gen(MW)'] / generation_total * 100).round(2) if generation_total != 0 else None
    if has_prev and generation_total_prev:
        renewable_prev = (generation_prev['Renewable_Gen(MW)'] / generation_total_prev * 100).round(2)
    else:
        renewable_prev = None

    margin_capacity = current_row['MCV (MW)'].iloc[0]
    prev_margin_capacity = prev_row['MCV (MW)'].iloc[0] if has_prev else None

    # Year, month ago values for growth
    idx_year_ago = latest_idx - pd.Timedelta(days=365)
    idx_month_ago = latest_idx - pd.Timedelta(days=30)
    row_year_ago = df_15min[df_15min.index == idx_year_ago]
    row_month_ago = df_15min[df_15min.index == idx_month_ago]
    has_year_ago = not row_year_ago.empty
    has_month_ago = not row_month_ago.empty
    total_demand_year_ago = row_year_ago['Demand_Met(MW)'].iloc[0] if has_year_ago else None
    total_demand_month_ago = row_month_ago['Demand_Met(MW)'].iloc[0] if has_month_ago else None
    mcp_year_ago = row_year_ago['MCP (Rs/MWh)'].iloc[0] if has_year_ago else None
    mcp_month_ago = row_month_ago['MCP (Rs/MWh)'].iloc[0] if has_month_ago else None
    demand_yoy = compute_change(total_demand, total_demand_year_ago)
    demand_mom = compute_change(total_demand, total_demand_month_ago)
    mcp_yoy = compute_change(latest_mcp, mcp_year_ago)
    mcp_mom = compute_change(latest_mcp, mcp_month_ago)

    if has_year_ago:
        generation_year_ago = row_year_ago[generation_cols].iloc[0]
        total_gen_year_ago = generation_year_ago.sum()
        renewable_pct_year_ago = (generation_year_ago['Renewable_Gen(MW)'] / total_gen_year_ago * 100).round(2) if total_gen_year_ago else None
    else:
        renewable_pct_year_ago = None
    renewable_yoy = compute_change(renewable_pct_latest, renewable_pct_year_ago)

    # Rolling/volatility - get previous period as well for trend
    def rolling_metric(col, window_days):
        nowval = df_15min[col].last(f'{window_days}D').mean().round(2)
        # previous window
        n_points = int(window_days * 96)
        if len(df_15min) > n_points:
            prevval = df_15min[col].iloc[:-n_points].last(f'{window_days}D').mean().round(2)
        else:
            prevval = None
        return {'value': nowval, 'change_pct': compute_change(nowval, prevval)}

    def rolling_vol(col, window_days):
        nowval = df_15min[col].last(f'{window_days}D').std().round(2)
        n_points = int(window_days * 96)
        if len(df_15min) > n_points:
            prevval = df_15min[col].iloc[:-n_points].last(f'{window_days}D').std().round(2)
        else:
            prevval = None
        return {'value': nowval, 'change_pct': compute_change(nowval, prevval)}

    # Reserve margin trend (supply adequacy)
    if 'Installed_Capacity(MW)' in df_15min.columns:
        reserve_margin_30d = ((df_15min['Installed_Capacity(MW)'].last('30D') - df_15min['Demand_Met(MW)'].last('30D')) / df_15min['Demand_Met(MW)'].last('30D')).min()
        reserve_margin_30d = round(100*reserve_margin_30d, 2) if reserve_margin_30d is not None else None
        if len(df_15min) > 2880:
            prev_rm = ((df_15min['Installed_Capacity(MW)'].iloc[:-2880].last('30D') - df_15min['Demand_Met(MW)'].iloc[:-2880].last('30D')) / df_15min['Demand_Met(MW)'].iloc[:-2880].last('30D')).min()
            reserve_margin_30d_prev = round(100*prev_rm, 2) if prev_rm is not None else None
        else:
            reserve_margin_30d_prev = None
        reserve_margin_30d_metric = {'value': reserve_margin_30d, 'change_pct': compute_change(reserve_margin_30d, reserve_margin_30d_prev)}
    else:
        reserve_margin_30d_metric = {'value': None, 'change_pct': None}

    # Market participants
    if 'Participant_ID' in df_15min.columns:
        active_participants_today = df_15min[df_15min.index.date == latest_idx.date()]['Participant_ID'].nunique()
        if len(df_15min) > 672:
            avg_participants_7d_now = df_15min.last('7D').groupby(df_15min.last('7D').index.date)['Participant_ID'].nunique().mean()
            avg_participants_7d_prev = df_15min.iloc[:-672].last('7D').groupby(df_15min.iloc[:-672].last('7D').index.date)['Participant_ID'].nunique().mean()
        else:
            avg_participants_7d_now = None
            avg_participants_7d_prev = None
        avg_participants_7d_metric = {'value': avg_participants_7d_now, 'change_pct': compute_change(avg_participants_7d_now, avg_participants_7d_prev)}
    else:
        active_participants_today = None
        avg_participants_7d_metric = {'value': None, 'change_pct': None}

    def metricdict(val, prev):
        return {'value': val, 'change_pct': compute_change(val, prev)}

    generation_mix_with_trend = None
    if generation_mix_pct is not None and generation_mix_pct_prev is not None:
        generation_mix_with_trend = {
            key: metricdict(generation_mix_pct[key], generation_mix_pct_prev[key]) for key in generation_mix_pct.index
        }

    kpi_summary = {
        # --- Real-time/short-term KPIs ---
        'Total Demand Met (MW)': metricdict(total_demand, prev_total_demand),
        'Generation Mix (%)': generation_mix_with_trend,
        'Peak Demand (MW)': peak_demand,
        'Off-Peak Demand (MW)': offpeak_demand,
        'Latest Market Clearing Price (Rs/MWh)': metricdict(latest_mcp, prev_mcp),
        'MCP Volatility (Std Dev last 24h)': {'value': mcp_volatility_24h, 'change_pct': compute_change(mcp_volatility_24h, prev_vol_24h)},
        'Price Spread (Peak vs Off-Peak, 7d avg)': metricdict(price_spread7, price_spread7_prev),
        'Latest Buy Bid (MW)': metricdict(latest_buy_bid, prev_buy_bid),
        'Latest Sell Bid (MW)': metricdict(latest_sell_bid, prev_sell_bid),
        'Net Bid Volume (MW)': metricdict(net_bid_volume, prev_net_bid_volume),
        'Average Ramp Rates (MW/hr, last 24h)': ramp_rates_metric,
        'Renewable Generation (%)': metricdict(renewable_pct_latest, renewable_prev),
        'Margin Capacity (MCV MW)': metricdict(margin_capacity, prev_margin_capacity),

        # --- MID & LONG-TERM KPIs, all with indicators! ---
        'MCP Volatility (Std Dev 30d)': rolling_vol('MCP (Rs/MWh)', 30),
        'MCP Volatility (Std Dev 90d)': rolling_vol('MCP (Rs/MWh)', 90),
        '7D Rolling Avg Demand': rolling_metric('Demand_Met(MW)', 7),
        '30D Rolling Avg Demand': rolling_metric('Demand_Met(MW)', 30),
        '7D Rolling Avg MCP': rolling_metric('MCP (Rs/MWh)', 7),
        '30D Rolling Avg MCP': rolling_metric('MCP (Rs/MWh)', 30),
        'Demand YoY Growth %': {'value': demand_yoy, 'change_pct': None},
        'Demand MoM Growth %': {'value': demand_mom, 'change_pct': None},
        'MCP YoY Growth %': {'value': mcp_yoy, 'change_pct': None},
        'MCP MoM Growth %': {'value': mcp_mom, 'change_pct': None},
        'Renewable YoY Growth %': {'value': renewable_yoy, 'change_pct': None},
    }
    return kpi_summary


def get_weather_data():
    """Load weather data from local CSV file"""
    if os.path.exists(WEATHER_PATH):
        weather_data2 = pd.read_csv(WEATHER_PATH)
        weather_data2['date'] = pd.to_datetime(weather_data2['date'])
        if weather_data2['date'].dt.tz is not None:
            weather_data2['date'] = weather_data2['date'].dt.tz_convert(None)
        weather_data2.set_index('date', inplace=True)
        df_w_15min = weather_data2.resample('15T').interpolate(method='linear')
        return df_w_15min.reset_index()
    else:
        print(f"Warning: Weather data file not found at {WEATHER_PATH}")
        # Return empty dataframe with expected columns
        return pd.DataFrame(columns=['date', 'temperature', 'humidity', 'wind_speed'])
