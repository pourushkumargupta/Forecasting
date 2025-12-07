# damold_utils.py - Local Deployment Version
# Modified to load data from local CSV files instead of AWS S3

import os
import pandas as pd
import numpy as np
from xgboost import XGBRegressor
from config import DAM_DATA_PATH, DATA_DIR


def load_s3_data():
    """
    Load DAM data from local CSV file instead of S3.
    The function name is kept for compatibility with existing code.
    """
    df = None
    
    # Try primary path from config
    if os.path.exists(DAM_DATA_PATH):
        df = pd.read_csv(DAM_DATA_PATH)
        print(f"DAM data loaded from: {DAM_DATA_PATH}")
    else:
        # Try alternate paths
        alternate_paths = [
            os.path.join(DATA_DIR, "DAM_combined_23_25.csv"),
            os.path.join(DATA_DIR, "dam_data.csv"),
            os.path.join(DATA_DIR, "DAM_data.csv"),
        ]
        
        for path in alternate_paths:
            if os.path.exists(path):
                df = pd.read_csv(path)
                print(f"DAM data loaded from: {path}")
                break
    
    if df is None:
        raise FileNotFoundError(
            f"DAM data file not found. Please place your DAM data CSV at:\n"
            f"  - {DAM_DATA_PATH}\n"
            f"Or in the data folder with one of these names:\n"
            f"  - DAM_combined_23_25.csv\n"
            f"  - dam_data.csv"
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
    threshold = 1.0
    mask = np.abs(y_true) >= threshold
    if np.sum(mask) == 0:
        return np.mean(np.abs(y_true - y_pred) / (np.abs(y_true) + np.abs(y_pred) + 1e-8)) * 100
    y_true_filtered = y_true[mask]
    y_pred_filtered = y_pred[mask]
    return np.mean(np.abs((y_true_filtered - y_pred_filtered) / y_true_filtered)) * 100


def DAM_create_features(df):
    df.sort_values(by='Datetime', inplace=True)
    df['Datetime'] = pd.to_datetime(df['Datetime'])
    df = df.sort_values(by='Datetime')
    df = df.rename(columns={'MCP (Rs/MWh) *': 'MCP','Purchase Bid (MW)':'purchase_bid','Sell Bid (MW)':'sell_bid'})
    df = df.sort_values('Datetime').set_index('Datetime')
    df = df[['MCP','purchase_bid','sell_bid']]
    
    # Fill missing values
    expected_range = pd.date_range(start=df.index.min(), end=df.index.max(), freq='15min')
    df = df.reindex(expected_range).ffill()
    df.index.name = 'Datetime'
    df['MCP'] = df['MCP'].replace([0, np.inf, -np.inf], np.nan).ffill()
    df['sell_bid'] = df['sell_bid'].replace([0, np.inf, -np.inf], np.nan).ffill()
    df['purchase_bid'] = df['purchase_bid'].replace([0, np.inf, -np.inf], np.nan).ffill()
    
    df['MCP'] = pd.to_numeric(df['MCP'], errors='coerce')
    df['sell_bid'] = pd.to_numeric(df['sell_bid'], errors='coerce')
    df['purchase_bid'] = pd.to_numeric(df['purchase_bid'], errors='coerce')
    df = df.fillna(method='ffill').fillna(method='bfill')
    
    D = df.copy()
    df1 = D.reset_index()

    start_date = df1['Datetime'].min()
    end_date = df1['Datetime'].max() + pd.DateOffset(days=1)
    full_range = pd.date_range(start=start_date, end=end_date, freq='15min')
    df2 = pd.DataFrame({'Datetime': full_range})
    df = pd.merge(df2, df1, on='Datetime', how='outer').set_index('Datetime')

    df['hour'] = df.index.hour
    df['day_of_week'] = df.index.dayofweek
    df['month'] = df.index.month
    df['quarter'] = df.index.quarter
    df['is_weekend'] = (df.index.dayofweek >= 5).astype(int)
    df['is_month_end'] = df.index.is_month_end.astype(int)

    df['solar_proxy'] = np.maximum(0, np.sin(2 * np.pi * (df.index.hour - 6) / 12))
    df['business_hours'] = ((df.index.hour >= 9) & (df.index.hour <= 17)).astype(int)
    df['peak_hours'] = ((df.index.hour >= 18) & (df.index.hour <= 22)).astype(int)
    df['night_hours'] = ((df.index.hour >= 23) | (df.index.hour <= 5)).astype(int)

    freq_per_day = 96
    for i in range(1, 5):
        df[f'MCPlag_{i}w'] = df['MCP'].shift(i * freq_per_day * 7)
    for i in range(1, 5):
        df[f'sell_bid_lag_{i}w'] = df['sell_bid'].shift(i * freq_per_day * 7)
    for i in range(1, 5):
        df[f'purchase_bid_lag_{i}w'] = df['purchase_bid'].shift(i * freq_per_day * 7)
    
    df['MCPlag_1d'] = df['MCP'].shift(freq_per_day)
    df['sell_bid_lag_1d'] = df['sell_bid'].shift(freq_per_day)
    df['purchase_bid_lag_1d'] = df['purchase_bid'].shift(freq_per_day)
    
    df_reset = df.reset_index()
    df_reset['lookup_key'] = df_reset['Datetime'].dt.strftime('%m-%d %H:%M:%S')
    df_reset['year'] = df_reset['Datetime'].dt.year

    all_features = df.reset_index()

    # Holidays
    flat_holidays = {
        "Sankranti": {2023: ("2023-01-14", "Saturday"), 2024: ("2024-01-14", "Sunday"), 2025: ("2025-01-14", "Tuesday")},
        "Republic Day": {2023: ("2023-01-26", "Thursday"), 2024: ("2024-01-26", "Friday"), 2025: ("2025-01-26", "Sunday")},
        "Holi": {2023: ("2023-03-08", "Wednesday"), 2024: ("2024-03-25", "Monday"), 2025: ("2025-03-14", "Friday")},
        "Independence Day": {2023: ("2023-08-15", "Tuesday"), 2024: ("2024-08-15", "Thursday"), 2025: ("2025-08-15", "Friday")},
        "Diwali": {2023: ("2023-11-12", "Sunday"), 2024: ("2024-11-01", "Friday"), 2025: ("2025-10-21", "Tuesday")},
        "Christmas Day": {2023: ("2023-12-25", "Monday"), 2024: ("2024-12-25", "Wednesday"), 2025: ("2025-12-25", "Thursday")},
    }
    
    df_final = all_features.copy()
    df_final['date_only'] = df_final['Datetime'].dt.date
    df_final['is_holiday'] = df_final['date_only'].apply(lambda d: 1 if d in flat_holidays else 0)
    df_final['is_sunday'] = df_final['Datetime'].dt.dayofweek.apply(lambda x: 1 if x == 6 else 0)
    df_final.drop(columns=['date_only'], inplace=True)
    
    first_valid_index = df_final['MCPlag_4w'].first_valid_index()
    df_final = df_final.loc[first_valid_index:].reset_index(drop=True)
    
    return df_final


def DAM_create_features_kpi(df):
    df_full = DAM_create_features(df)
    core_df = df_full[['Datetime', 'MCP', 'purchase_bid', 'sell_bid']].copy()
    return core_df


def dam_segment_mcp_stats(df):
    df = df.copy()
    from datetime import datetime, timedelta
    
    yesterday = (datetime.now()).date()
    df_yesterday = df[df['Datetime'].dt.date == yesterday]

    segments = {
        'Morning': (0, 6),
        'Midday': (6, 12),
        'Evening': (12, 18),
        'Night': (18, 24)
    }

    stats = {}
    for seg, (start, end) in segments.items():
        segment_df = df_yesterday[(df_yesterday['hour'] >= start) & (df['hour'] < end)]
        avg_mcp = segment_df['MCP'].mean()
        max_mcp = segment_df['MCP'].max()
        min_mcp = segment_df['MCP'].min()

        stats[seg] = {
            'Avg MCP': round(avg_mcp, 2) if pd.notnull(avg_mcp) else None,
            'Max MCP': round(max_mcp, 2) if pd.notnull(max_mcp) else None,
            'Min MCP': round(min_mcp, 2) if pd.notnull(min_mcp) else None,
        }
    return stats


def train_model_with_features_dam(df, target_column, test_start_date):
    df['Datetime'] = pd.to_datetime(df['Datetime'])
    df = df.sort_values('Datetime').reset_index(drop=True)

    if isinstance(test_start_date, str):
        test_start_date = pd.to_datetime(test_start_date)
    if test_start_date is None:
        test_start_date = df['Datetime'].max() - pd.DateOffset(days=2)

    train_df = df[df['Datetime'] < test_start_date]
    test_start_idx = train_df.index[-1] + 1
    test_df = df.iloc[test_start_idx:test_start_idx + 96]

    if test_df.empty or len(test_df) < 2:
        raise ValueError("Not enough test data after the given test_start_date.")

    feature_list = ['hour', 'day_of_week', 'month', 'quarter', 'is_weekend', 'is_month_end',
                    'solar_proxy', 'business_hours', 'peak_hours', 'night_hours', 'MCPlag_1w',
                    'MCPlag_2w', 'MCPlag_3w', 'MCPlag_4w', 'sell_bid_lag_1w', 'sell_bid_lag_2w',
                    'sell_bid_lag_3w', 'sell_bid_lag_4w', 'purchase_bid_lag_1w', 'purchase_bid_lag_2w',
                    'purchase_bid_lag_3w', 'purchase_bid_lag_4w', 'MCPlag_1d', 
                    'sell_bid_lag_1d', 'purchase_bid_lag_1d', 'is_holiday', 'is_sunday']

    X_train = train_df[feature_list]
    y_train = train_df[target_column]
    X_test = test_df[feature_list]
    y_test = test_df[target_column]

    model = XGBRegressor(n_estimators=200, learning_rate=0.1, max_depth=5, random_state=42)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    mape = mean_absolute_percentage_error(y_test, y_pred)

    results_df = pd.DataFrame({
        'Datetime': test_df['Datetime'].values,
        'Predicted_MCP': y_pred,
        'Actual_MCP': y_test.values,
    })
    return results_df, mape


def forecast_model_with_features_dam(df, target_column, forecast_start_date):
    df['Datetime'] = pd.to_datetime(df['Datetime'])
    df = df.sort_values('Datetime').reset_index(drop=True)

    if isinstance(forecast_start_date, str):
        forecast_start_date = pd.to_datetime(forecast_start_date)
    if forecast_start_date is None:
        forecast_start_date = df['Datetime'].max() + pd.DateOffset(minutes=15)

    train_df = df[df['Datetime'] < forecast_start_date]
    test_start_idx = train_df.index[-1] + 1
    test_df = df.iloc[test_start_idx:test_start_idx + 96]

    if test_df.empty or len(test_df) < 2:
        raise ValueError("Not enough test data after the given forecast_start_date.")

    feature_list = ['hour', 'day_of_week', 'month', 'quarter', 'is_weekend', 'is_month_end',
                    'solar_proxy', 'business_hours', 'peak_hours', 'night_hours', 'MCPlag_1w',
                    'MCPlag_2w', 'MCPlag_3w', 'MCPlag_4w', 'sell_bid_lag_1w', 'sell_bid_lag_2w',
                    'sell_bid_lag_3w', 'sell_bid_lag_4w', 'purchase_bid_lag_1w', 'purchase_bid_lag_2w',
                    'purchase_bid_lag_3w', 'purchase_bid_lag_4w', 'MCPlag_1d', 
                    'sell_bid_lag_1d', 'purchase_bid_lag_1d', 'is_holiday', 'is_sunday']

    X_train = train_df[feature_list]
    y_train = train_df[target_column]
    X_test = test_df[feature_list]

    model = XGBRegressor(n_estimators=200, learning_rate=0.1, max_depth=5, random_state=42)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    forecast_df = pd.DataFrame({
        'Datetime': test_df['Datetime'].values,
        'Predicted_MCP': y_pred,
    })
    return forecast_df


def calculate_dam_kpis(df, current_block=None):
    try:
        if df.empty:
            return {}
        
        df = df.copy()
        if 'Datetime' in df.columns:
            df['Datetime'] = pd.to_datetime(df['Datetime'])
            df = df.sort_values('Datetime')
        
        df = df.dropna()
        if df.empty:
            return {}
        
        if current_block is not None:
            if not isinstance(current_block, pd.Timestamp):
                current_block = pd.to_datetime(current_block)
            matching_rows = df[df['Datetime'] == current_block]
            if not matching_rows.empty:
                latest_data = matching_rows.iloc[0]
            else:
                latest_data = df.iloc[-1]
        else:
            latest_data = df.iloc[-1]
        
        current_idx = latest_data.name
        prev_data = df.iloc[current_idx - 1] if current_idx > 0 else latest_data
        
        start_24h = max(0, current_idx - 95)
        start_7d = max(0, current_idx - 671)
        
        last_24h = df.iloc[start_24h:current_idx + 1]
        last_7d = df.iloc[start_7d:current_idx + 1]
        
        kpi_data = {}
        
        # Current MCP
        current_mcp = float(latest_data['MCP'])
        prev_mcp = float(prev_data['MCP'])
        mcp_change = ((current_mcp - prev_mcp) / prev_mcp * 100) if prev_mcp != 0 else 0
        
        kpi_data['current_mcp'] = {
            'value': round(current_mcp, 2),
            'change': round(mcp_change, 2),
            'unit': 'Rs/MWh',
            'description': 'Current Market Clearing Price',
            'time_block': f"{latest_data['Datetime'].strftime('%H:%M')} - {(latest_data['Datetime'] + pd.Timedelta(minutes=15)).strftime('%H:%M')} IST"
        }
        
        # Bid Gap
        current_bid_gap = float(latest_data['purchase_bid']) - float(latest_data['sell_bid'])
        prev_bid_gap = float(prev_data['purchase_bid']) - float(prev_data['sell_bid'])
        bid_gap_change = ((current_bid_gap - prev_bid_gap) / abs(prev_bid_gap) * 100) if prev_bid_gap != 0 else 0
        
        kpi_data['bid_gap'] = {
            'value': round(current_bid_gap, 2),
            'change': round(bid_gap_change, 2),
            'unit': 'MW',
            'description': 'Bid Gap (Purchase - Sell)',
            'time_block': f"{latest_data['Datetime'].strftime('%H:%M')} - {(latest_data['Datetime'] + pd.Timedelta(minutes=15)).strftime('%H:%M')} IST"
        }
        
        # 7-Day Average MCP
        avg_7d_mcp = float(last_7d['MCP'].mean())
        kpi_data['avg_7d_mcp'] = {
            'value': round(avg_7d_mcp, 2),
            'change': 0,
            'unit': 'Rs/MWh',
            'description': '7-Day Average MCP',
            'time_block': ''
        }
        
        # Purchase Bid Volume
        purchase_volume = float(latest_data['purchase_bid'])
        prev_purchase_volume = float(prev_data['purchase_bid'])
        purchase_change = ((purchase_volume - prev_purchase_volume) / prev_purchase_volume * 100) if prev_purchase_volume != 0 else 0
        
        kpi_data['purchase_bid_volume'] = {
            'value': round(purchase_volume, 2),
            'change': round(purchase_change, 2),
            'unit': 'MW',
            'description': 'Purchase Bid Volume',
            'time_block': f"{latest_data['Datetime'].strftime('%H:%M')} - {(latest_data['Datetime'] + pd.Timedelta(minutes=15)).strftime('%H:%M')} IST"
        }
        
        # Sell Bid Volume
        sell_volume = float(latest_data['sell_bid'])
        prev_sell_volume = float(prev_data['sell_bid'])
        sell_change = ((sell_volume - prev_sell_volume) / prev_sell_volume * 100) if prev_sell_volume != 0 else 0
        
        kpi_data['sell_bid_volume'] = {
            'value': round(sell_volume, 2),
            'change': round(sell_change, 2),
            'unit': 'MW',
            'description': 'Sell Bid Volume',
            'time_block': f"{latest_data['Datetime'].strftime('%H:%M')} - {(latest_data['Datetime'] + pd.Timedelta(minutes=15)).strftime('%H:%M')} IST"
        }
        
        # Price Volatility
        price_volatility = float(last_24h['MCP'].std())
        kpi_data['price_volatility'] = {
            'value': round(price_volatility, 2),
            'change': 0,
            'unit': 'Rs/MWh',
            'description': 'Price Volatility (24h Std Dev)',
            'time_block': ''
        }
        
        return kpi_data
        
    except Exception as e:
        print(f"ERROR in calculate_dam_kpis: {e}")
        import traceback
        traceback.print_exc()
        return {}


def combined_predict_and_forecast_dam(df, target_column, test_start_date=None, forecast_start_date=None):
    try:
        df['Datetime'] = pd.to_datetime(df['Datetime'])
        df = df.sort_values('Datetime').reset_index(drop=True)
        
        available_columns = df.columns.tolist()
        all_features = ['hour', 'day_of_week', 'month', 'quarter', 'is_weekend', 'is_month_end',
                        'solar_proxy', 'business_hours', 'peak_hours', 'night_hours', 'MCPlag_1w',
                        'MCPlag_2w', 'MCPlag_3w', 'MCPlag_4w', 'sell_bid_lag_1w', 'sell_bid_lag_2w',
                        'sell_bid_lag_3w', 'sell_bid_lag_4w', 'purchase_bid_lag_1w', 'purchase_bid_lag_2w',
                        'purchase_bid_lag_3w', 'purchase_bid_lag_4w', 'MCPlag_1d', 
                        'sell_bid_lag_1d', 'purchase_bid_lag_1d', 'is_holiday', 'is_sunday']
        
        feature_list = [col for col in all_features if col in available_columns]
        
        if len(feature_list) == 0:
            raise ValueError("No feature columns found in DataFrame")
        
        # PREDICTION
        if isinstance(test_start_date, str):
            test_start_date = pd.to_datetime(test_start_date)
        if test_start_date is None:
            test_start_date = df['Datetime'].max() - pd.DateOffset(days=2)
        
        train_df_pred = df[df['Datetime'] < test_start_date]
        if len(train_df_pred) == 0:
            raise ValueError("No training data available for prediction")
            
        test_start_idx = train_df_pred.index[-1] + 1
        test_df_pred = df.iloc[test_start_idx:test_start_idx + 96]
        
        if test_df_pred.empty or len(test_df_pred) < 2:
            raise ValueError("Not enough test data after the given test_start_date.")
        
        X_train_pred = train_df_pred[feature_list].fillna(0)
        y_train_pred = train_df_pred[target_column].fillna(train_df_pred[target_column].mean())
        X_test_pred = test_df_pred[feature_list].fillna(0)
        y_test_pred = test_df_pred[target_column].fillna(test_df_pred[target_column].mean())
        
        model_pred = XGBRegressor(n_estimators=200, learning_rate=0.1, max_depth=5, random_state=42)
        model_pred.fit(X_train_pred, y_train_pred)
        
        y_pred_pred = model_pred.predict(X_test_pred)
        mape = mean_absolute_percentage_error(y_test_pred, y_pred_pred)
        
        results_df = pd.DataFrame({
            'Datetime': test_df_pred['Datetime'].values,
            'Predicted_MCP': y_pred_pred,
            'Actual_MCP': y_test_pred.values,
        })
        
        # FORECASTING
        if isinstance(forecast_start_date, str):
            forecast_start_date = pd.to_datetime(forecast_start_date)
        if forecast_start_date is None:
            forecast_start_date = df['Datetime'].max() + pd.DateOffset(minutes=15)
        
        train_df_forecast = df[df['Datetime'] < forecast_start_date]
        if len(train_df_forecast) == 0:
            raise ValueError("No training data available for forecasting")
            
        forecast_start_idx = train_df_forecast.index[-1] + 1
        test_df_forecast = df.iloc[forecast_start_idx:forecast_start_idx + 96]
        
        if test_df_forecast.empty or len(test_df_forecast) < 2:
            raise ValueError("Not enough test data after the given forecast_start_date.")
        
        X_train_forecast = train_df_forecast[feature_list].fillna(0)
        y_train_forecast = train_df_forecast[target_column].fillna(train_df_forecast[target_column].mean())
        X_test_forecast = test_df_forecast[feature_list].fillna(0)
        
        model_forecast = XGBRegressor(n_estimators=200, learning_rate=0.1, max_depth=5, random_state=42)
        model_forecast.fit(X_train_forecast, y_train_forecast)
        
        y_pred_forecast = model_forecast.predict(X_test_forecast)
        
        forecast_df = pd.DataFrame({
            'Datetime': test_df_forecast['Datetime'].values,
            'Predicted_MCP': y_pred_forecast,
        })
        
        # COMBINE
        results_df_with_type = results_df.copy()
        results_df_with_type['Type'] = 'Prediction'
        
        forecast_df_with_type = forecast_df.copy()
        forecast_df_with_type['Type'] = 'Forecast'
        forecast_df_with_type['Actual_MCP'] = None
        
        combined_df = pd.concat([results_df_with_type, forecast_df_with_type], ignore_index=True)
        combined_df = combined_df.sort_values('Datetime').reset_index(drop=True)
        
        return results_df, mape, forecast_df, combined_df
        
    except Exception as e:
        print(f"Error in combined_predict_and_forecast_dam: {str(e)}")
        raise e
