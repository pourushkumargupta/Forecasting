# rtm_utils.py - Local Deployment Version
# Modified to load data from local CSV files instead of AWS S3

import os
import pandas as pd
import numpy as np
from xgboost import XGBRegressor
from config import RTM_DATA_PATH, DATA_DIR


def load_s3_data():
    """
    Load RTM data from local CSV file instead of S3.
    The function name is kept for compatibility with existing code.
    """
    df = None
    
    # Try primary path from config
    if os.path.exists(RTM_DATA_PATH):
        df = pd.read_csv(RTM_DATA_PATH)
        print(f"RTM data loaded from: {RTM_DATA_PATH}")
    else:
        # Try alternate paths
        alternate_paths = [
            os.path.join(DATA_DIR, "RTM_combined_23_25.csv"),
            os.path.join(DATA_DIR, "rtm_data.csv"),
            os.path.join(DATA_DIR, "RTM_data.csv"),
        ]
        
        for path in alternate_paths:
            if os.path.exists(path):
                df = pd.read_csv(path)
                print(f"RTM data loaded from: {path}")
                break
    
    if df is None:
        raise FileNotFoundError(
            f"RTM data file not found. Please place your RTM data CSV at:\n"
            f"  - {RTM_DATA_PATH}\n"
            f"Or in the data folder with one of these names:\n"
            f"  - RTM_combined_23_25.csv\n"
            f"  - rtm_data.csv"
        )
    
    # Convert numeric columns from strings (with commas) to floats
    numeric_columns = [
        'Purchase Bid (MW)', 
        'Sell Bid (MW)', 
        'MCV (MW)', 
        'Final Scheduled Volume (MW)', 
        'MCP (Rs/MWh) *'
    ]
    
    for col in numeric_columns:
        if col in df.columns:
            df[col] = df[col].astype(str).str.replace(',', '').str.strip()
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    return df


def mean_absolute_percentage_error(y_true, y_pred):
    y_true, y_pred = np.array(y_true), np.array(y_pred)
    
    # Handle division by zero and very small values
    threshold = 1.0
    
    mask = np.abs(y_true) >= threshold
    if np.sum(mask) == 0:
        return np.mean(np.abs(y_true - y_pred) / (np.abs(y_true) + np.abs(y_pred) + 1e-8)) * 100
    
    y_true_filtered = y_true[mask]
    y_pred_filtered = y_pred[mask]
    
    return np.mean(np.abs((y_true_filtered - y_pred_filtered) / y_true_filtered)) * 100


def RTM_create_features(df):
    df.sort_values(by='Datetime', inplace=True)
    df['Datetime'] = pd.to_datetime(df['Datetime'])
    df = df.sort_values(by='Datetime')
    df = df.rename(columns={'MCP (Rs/MWh) *': 'MCP','Purchase Bid (MW)':'purchase_bid','Sell Bid (MW)':'sell_bid'})
    df = df.sort_values('Datetime').set_index('Datetime')
    df = df[['MCP','purchase_bid','sell_bid']]
    print(df.tail(2))
    
    # Fill missing values
    expected_range = pd.date_range(start=df.index.min(), end=df.index.max(), freq='15min')
    df = df.reindex(expected_range).ffill()
    df.index.name = 'Datetime'
    df['MCP'] = df['MCP'].replace(0, np.nan).ffill()
    df['sell_bid'] = df['sell_bid'].replace(0, np.nan).ffill()
    df['purchase_bid'] = df['purchase_bid'].replace(0, np.nan).ffill()
    D = df.copy()
    df1 = D.reset_index()

    # Step 1: Create full 15-min datetime range
    start_date = df1['Datetime'].min()
    end_date = df1['Datetime'].max() + pd.DateOffset(minutes=30)
    full_range = pd.date_range(start=start_date, end=end_date, freq='15min')
    df2 = pd.DataFrame({'Datetime': full_range})
    df = pd.merge(df2, df1, on='Datetime', how='outer').set_index('Datetime')

    # Step 2: Time-based features
    df['hour'] = df.index.hour
    df['day_of_week'] = df.index.dayofweek
    df['month'] = df.index.month
    df['quarter'] = df.index.quarter
    df['is_weekend'] = (df.index.dayofweek >= 5).astype(int)
    df['is_month_end'] = df.index.is_month_end.astype(int)

    # Step 3: Demand patterns & solar proxy
    df['solar_proxy'] = np.maximum(0, np.sin(2 * np.pi * (df.index.hour - 6) / 12))
    df['business_hours'] = ((df.index.hour >= 9) & (df.index.hour <= 17)).astype(int)
    df['peak_hours'] = ((df.index.hour >= 18) & (df.index.hour <= 22)).astype(int)
    df['night_hours'] = ((df.index.hour >= 23) | (df.index.hour <= 5)).astype(int)

    # Step 6: Weekly and daily lag features
    freq_per_day = 96
    for i in range(1, 5):
        df[f'MCPlag_{i}w'] = df['MCP'].shift(i * freq_per_day * 7)
    for i in range(1, 5):
        df[f'sell_bid_lag_{i}w'] = df['sell_bid'].shift(i * freq_per_day * 7)
    for i in range(1, 5):
        df[f'purchase_bid_lag_{i}w'] = df['purchase_bid'].shift(i * freq_per_day * 7)
    
    df['MCPlag_1d'] = df['MCP'].shift(freq_per_day)
    df['MCPlag_1h'] = df['MCP'].shift(2)
    df['sell_bid_lag_1d'] = df['sell_bid'].shift(freq_per_day)
    df['sell_bid_lag_1h'] = df['sell_bid'].shift(2)
    df['purchase_bid_lag_1d'] = df['purchase_bid'].shift(freq_per_day)
    df['purchase_bid_lag_1h'] = df['purchase_bid'].shift(2)
    
    # Step 7: Prepare yearly lag lookup keys
    df_reset = df.reset_index()
    df_reset['lookup_key'] = df_reset['Datetime'].dt.strftime('%m-%d %H:%M:%S')
    df_reset['year'] = df_reset['Datetime'].dt.year

    df_base = df_reset[['Datetime', 'lookup_key', 'year', 'MCP'] +
                        [f'MCPlag_{i}w' for i in range(1, 5)] + ['MCPlag_1d']]
    
    all_features = df.reset_index()

    # Step 9: Holidays
    flat_holidays = {
        "Sankranti": {
            2023: ("2023-01-14", "Saturday"),
            2024: ("2024-01-14", "Sunday"),
            2025: ("2025-01-14", "Tuesday"),
        },
        "Republic Day": {
            2023: ("2023-01-26", "Thursday"),
            2024: ("2024-01-26", "Friday"),
            2025: ("2025-01-26", "Sunday"),
        },
        "Maha Shivaratri": {
            2023: ("2023-02-18", "Saturday"),
            2024: ("2024-03-08", "Friday"),
            2025: ("2025-02-26", "Wednesday"),
        },
        "Holi": {
            2023: ("2023-03-08", "Wednesday"),
            2024: ("2024-03-25", "Monday"),
            2025: ("2025-03-14", "Friday"),
        },
        "Id-ul-Fitr": {
            2023: ("2023-04-22", "Saturday"),
            2024: ("2024-04-11", "Thursday"),
            2025: ("2025-03-30", "Sunday"),
        },
        "Ram Navami": {
            2023: ("2023-03-30", "Thursday"),
            2024: ("2024-04-17", "Wednesday"),
            2025: ("2025-04-06", "Sunday"),
        },
        "Mahavir Jayanti": {
            2023: ("2023-04-04", "Tuesday"),
            2024: ("2024-04-21", "Sunday"),
            2025: ("2025-04-10", "Thursday"),
        },
        "Dr. Baba Saheb Ambedkar Jayanti": {
            2023: ("2023-04-14", "Friday"),
            2024: ("2024-04-14", "Sunday"),
            2025: ("2025-04-14", "Monday"),
        },
        "Good Friday": {
            2023: ("2023-04-07", "Friday"),
            2024: ("2024-03-29", "Friday"),
            2025: ("2025-04-18", "Friday"),
        },
        "Maharashtra Day": {
            2023: ("2023-05-01", "Monday"),
            2024: ("2024-05-01", "Wednesday"),
            2025: ("2025-05-01", "Thursday"),
        },
        "Eid-ul-Adha": {
            2023: ("2023-06-29", "Thursday"),
            2024: ("2024-06-17", "Monday"),
            2025: ("2025-06-07", "Saturday"),
        },
        "Muharram": {
            2023: ("2023-07-29", "Saturday"),
            2024: ("2024-07-17", "Wednesday"),
            2025: ("2025-07-06", "Sunday"),
        },
        "Independence Day": {
            2023: ("2023-08-15", "Tuesday"),
            2024: ("2024-08-15", "Thursday"),
            2025: ("2025-08-15", "Friday"),
        },
        "Eid e Milad": {
            2023: ("2023-09-27", "Wednesday"),
            2024: ("2024-09-15", "Sunday"),
            2025: ("2025-09-05", "Friday"),
        },
        "Ganesh Chaturthi": {
            2023: ("2023-09-19", "Tuesday"),
            2024: ("2024-09-07", "Saturday"),
            2025: ("2025-08-27", "Wednesday"),
        },
        "Dusshera": {
            2023: ("2023-10-24", "Tuesday"),
            2024: ("2024-10-12", "Saturday"),
            2025: ("2025-10-02", "Thursday"),
        },
        "Diwali": {
            2023: ("2023-11-13", "Monday"),
            2024: ("2024-11-01", "Friday"),
            2025: ("2025-10-20", "Monday"),
        },
        "Guru Nanak Jayanti": {
            2023: ("2023-11-27", "Monday"),
            2024: ("2024-11-15", "Friday"),
            2025: ("2025-11-05", "Wednesday"),
        },
        "Christmas Day": {
            2023: ("2023-12-25", "Monday"),
            2024: ("2024-12-25", "Wednesday"),
            2025: ("2025-12-25", "Thursday"),
        },
    }

    holiday_dates = []
    for holiday, years in flat_holidays.items():
        for year, (date_str, day) in years.items():
            holiday_dates.append(pd.to_datetime(date_str).date())

    all_features['is_holiday'] = all_features['Datetime'].dt.date.isin(holiday_dates).astype(int)
    all_features['is_sunday'] = (all_features['Datetime'].dt.dayofweek == 6).astype(int)
    
    return all_features


def rtm_segment_mcp_stats(df):
    """Calculate MCP statistics for different time segments in RTM"""
    df = df.copy()
    df['hour'] = df['Datetime'].dt.hour if 'Datetime' in df.columns else df.index.hour
    
    segments = {
        'Night': (22, 6),
        'Morning': (6, 12),
        'Afternoon': (12, 17),
        'Evening': (17, 22)
    }
    
    stats = {}
    for seg, (start, end) in segments.items():
        if seg == 'Night':
            segment_df = df[(df['hour'] >= 22) | (df['hour'] < 6)]
        else:
            segment_df = df[(df['hour'] >= start) & (df['hour'] < end)]
        
        if len(segment_df) > 0:
            stats[seg] = {
                'Avg MCP': round(segment_df['MCP'].mean(), 2),
                'Max MCP': round(segment_df['MCP'].max(), 2),
                'Min MCP': round(segment_df['MCP'].min(), 2),
            }
        else:
            stats[seg] = {'Avg MCP': None, 'Max MCP': None, 'Min MCP': None}
    
    return stats


def train_model_with_features(df, target_column='MCP'):
    """Train XGBoost model for RTM prediction"""
    features = [
        'hour', 'day_of_week', 'month', 'quarter', 'is_weekend', 'is_month_end',
        'solar_proxy', 'business_hours', 'peak_hours', 'night_hours',
        'MCPlag_1w', 'MCPlag_2w', 'MCPlag_3w', 'MCPlag_4w',
        'sell_bid_lag_1w', 'sell_bid_lag_2w', 'sell_bid_lag_3w', 'sell_bid_lag_4w',
        'purchase_bid_lag_1w', 'purchase_bid_lag_2w', 'purchase_bid_lag_3w', 'purchase_bid_lag_4w',
        'MCPlag_1d', 'MCPlag_1h',
        'sell_bid_lag_1d', 'sell_bid_lag_1h',
        'purchase_bid_lag_1d', 'purchase_bid_lag_1h',
        'is_holiday', 'is_sunday',
    ]
    
    available_features = [f for f in features if f in df.columns]
    
    X = df[available_features].fillna(0)
    y = df[target_column].fillna(df[target_column].mean())
    
    model = XGBRegressor(n_estimators=200, learning_rate=0.1, max_depth=5, random_state=42)
    model.fit(X, y)
    
    return model, available_features


def calculate_rtm_kpis(df):
    """Calculate RTM KPIs from the dataframe"""
    try:
        if df is None or df.empty:
            print("No data available for RTM KPI calculation")
            return {}
        
        kpis = {}
        
        # Get the latest data point
        if 'Datetime' in df.columns:
            df = df.sort_values('Datetime')
            latest_idx = len(df) - 1
        else:
            latest_idx = len(df) - 1
        
        latest_data = df.iloc[latest_idx]
        
        # Get previous data point for comparison (24 hours ago)
        prev_idx = max(0, latest_idx - 96)
        previous_data = df.iloc[prev_idx]
        
        # Get last 24 hours of data for calculations
        last_24h_start = max(0, latest_idx - 95)
        last_24h = df.iloc[last_24h_start:latest_idx + 1]
        
        # Current MCP
        current_mcp = float(latest_data['MCP'])
        previous_mcp = float(previous_data['MCP'])
        mcp_change = ((current_mcp - previous_mcp) / previous_mcp * 100) if previous_mcp != 0 else 0
        kpis['current_mcp'] = {
            'value': current_mcp,
            'change': mcp_change,
            'label': 'Current MCP',
            'unit': 'Rs/MWh',
            'description': 'Current Market Clearing Price for RTM'
        }
        
        # Average MCP (24h)
        avg_mcp = float(last_24h['MCP'].mean())
        kpis['avg_mcp'] = {
            'value': avg_mcp,
            'change': 0,
            'label': 'Avg MCP (24h)',
            'unit': 'Rs/MWh',
            'description': 'Average MCP over last 24 hours'
        }
        
        # Purchase Bid Volume
        current_purchase = float(latest_data['purchase_bid'])
        previous_purchase = float(previous_data['purchase_bid'])
        purchase_change = ((current_purchase - previous_purchase) / previous_purchase * 100) if previous_purchase != 0 else 0
        kpis['purchase_bid'] = {
            'value': current_purchase,
            'change': purchase_change,
            'label': 'Purchase Bid',
            'unit': 'MW',
            'description': 'Current purchase bid volume'
        }
        
        # Sell Bid Volume
        current_sell = float(latest_data['sell_bid'])
        previous_sell = float(previous_data['sell_bid'])
        sell_change = ((current_sell - previous_sell) / previous_sell * 100) if previous_sell != 0 else 0
        kpis['sell_bid'] = {
            'value': current_sell,
            'change': sell_change,
            'label': 'Sell Bid',
            'unit': 'MW',
            'description': 'Current sell bid volume'
        }
        
        # Net Bid Volume
        net_bid = current_purchase - current_sell
        previous_net = previous_purchase - previous_sell
        net_change = ((net_bid - previous_net) / previous_net * 100) if previous_net != 0 else 0
        kpis['net_bid'] = {
            'value': net_bid,
            'change': net_change,
            'label': 'Net Bid Volume',
            'unit': 'MW',
            'description': 'Net bid volume (Purchase - Sell)'
        }
        
        # Price Volatility (24h standard deviation)
        volatility = float(last_24h['MCP'].std())
        kpis['volatility'] = {
            'value': volatility,
            'change': 0,
            'label': 'Price Volatility',
            'unit': 'Rs/MWh',
            'description': 'Price volatility (24h std dev)'
        }
        
        print("RTM KPIs calculated successfully")
        return kpis
        
    except Exception as e:
        print(f"Error calculating RTM KPIs: {str(e)}")
        import traceback
        traceback.print_exc()
        return {}


def combined_predict_and_forecast_rtm(
    df,
    target_column,
    test_start_date=None,
    forecast_start_date=None,
    n_forecast_steps=2,
    n_pred_steps=96,
    model_params=None,
):
    """
    RTM-specific combined prediction and forecast function.
    Forecasts next 2 records (30 minutes) instead of full day like DAM.
    """
    try:
        df = df.copy()
        df["Datetime"] = pd.to_datetime(df["Datetime"])
        df = df.sort_values("Datetime").reset_index(drop=True)

        features = [
            "hour", "day_of_week", "month", "quarter", "is_weekend", "is_month_end",
            "solar_proxy", "business_hours", "peak_hours", "night_hours",
            "MCPlag_1w", "MCPlag_2w", "MCPlag_3w", "MCPlag_4w",
            "sell_bid_lag_1w", "sell_bid_lag_2w", "sell_bid_lag_3w", "sell_bid_lag_4w",
            "purchase_bid_lag_1w", "purchase_bid_lag_2w", "purchase_bid_lag_3w", "purchase_bid_lag_4w",
            "MCPlag_1d", "MCPlag_1h",
            "sell_bid_lag_1d", "sell_bid_lag_1h",
            "purchase_bid_lag_1d", "purchase_bid_lag_1h",
            "is_holiday", "is_sunday",
        ]

        available_features = [f for f in features if f in df.columns]
        if len(available_features) == 0:
            raise ValueError("No feature columns found in DataFrame")

        # Validation / "prediction"
        if isinstance(test_start_date, str):
            test_start_date = pd.to_datetime(test_start_date)
        if test_start_date is None:
            test_start_date = df["Datetime"].max() - pd.DateOffset(days=1)

        train_end_idx = df[df["Datetime"] < test_start_date].index.max()
        pred_slice = df.iloc[train_end_idx + 1 : train_end_idx + 1 + n_pred_steps]

        if len(pred_slice) < 2:
            raise ValueError("Not enough rows for validation slice.")

        X_train = df.loc[:train_end_idx, available_features]
        y_train = df.loc[:train_end_idx, target_column]
        X_val = pred_slice[available_features]
        y_val = pred_slice[target_column]

        X_train = X_train.fillna(0)
        X_val = X_val.fillna(0)
        y_train = y_train.fillna(y_train.mean())
        y_val = y_val.fillna(y_val.mean())

        xgb_defaults = dict(n_estimators=200, learning_rate=0.1, max_depth=5, random_state=42)
        xgb_defaults.update(model_params or {})
        model = XGBRegressor(**xgb_defaults)
        model.fit(X_train, y_train)

        y_val_pred = model.predict(X_val)
        mape = mean_absolute_percentage_error(y_val, y_val_pred)

        results_df = pd.DataFrame({
            "Datetime": pred_slice["Datetime"].values,
            "Actual": y_val.values,
            "Predicted": y_val_pred,
        })

        # Forecast (next 2 records)
        if isinstance(forecast_start_date, str):
            forecast_start_date = pd.to_datetime(forecast_start_date)
        if forecast_start_date is None:
            forecast_start_date = df["Datetime"].max() + pd.DateOffset(minutes=15)

        fc_train_end_idx = df[df["Datetime"] < forecast_start_date].index.max()
        fc_slice = df.iloc[fc_train_end_idx + 1 : fc_train_end_idx + 1 + n_forecast_steps]

        if len(fc_slice) < 2:
            raise ValueError("Not enough rows for forecast slice.")

        X_train_fc = df.loc[:fc_train_end_idx, available_features]
        y_train_fc = df.loc[:fc_train_end_idx, target_column]
        X_fc = fc_slice[available_features]

        X_train_fc = X_train_fc.fillna(0)
        X_fc = X_fc.fillna(0)
        y_train_fc = y_train_fc.fillna(y_train_fc.mean())

        model_fc = XGBRegressor(**xgb_defaults)
        model_fc.fit(X_train_fc, y_train_fc)

        y_fc_pred = model_fc.predict(X_fc)

        forecast_df = pd.DataFrame({
            "Datetime": fc_slice["Datetime"].values,
            "Predicted": y_fc_pred,
        })

        results_df["Type"] = "Prediction"
        forecast_df["Type"] = "Forecast"
        forecast_df["Actual"] = None

        combined_df = (
            pd.concat([results_df, forecast_df], ignore_index=True)
              .sort_values("Datetime")
              .reset_index(drop=True)
        )

        return results_df, mape, forecast_df, combined_df
        
    except Exception as e:
        print(f"Error in combined_predict_and_forecast_rtm: {str(e)}")
        raise e
