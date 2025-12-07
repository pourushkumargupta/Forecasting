# app.py - Local Deployment Version
# Modified for local deployment without cloud dependencies

from flask import Flask, jsonify, request, session, redirect, url_for, render_template
from dam_utils import (
    load_db_data,
    preprocess_dam,
    get_kpi_summary,
    get_weather_data,
    segment_mcp_stats
)
from rtm_utils import (
    load_s3_data,
    RTM_create_features,
    rtm_segment_mcp_stats,
    train_model_with_features,
    calculate_rtm_kpis,
    combined_predict_and_forecast_rtm
)
from damold_utils import (
    load_s3_data as load_dam_s3_data,
    DAM_create_features,
    DAM_create_features_kpi,
    dam_segment_mcp_stats,
    train_model_with_features_dam,
    forecast_model_with_features_dam,
    calculate_dam_kpis,
    combined_predict_and_forecast_dam
)
from config import SECRET_KEY, HOST, PORT, DEBUG
import pandas as pd
import numpy as np
import json
from functools import wraps
from datetime import datetime, timedelta


def clean_json_data(data):
    """Convert NaN values to None for valid JSON serialization"""
    if isinstance(data, dict):
        return {k: clean_json_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [clean_json_data(item) for item in data]
    elif isinstance(data, (np.ndarray, pd.Series)):
        return data.fillna(None).tolist()
    elif pd.isna(data) or (isinstance(data, float) and (np.isnan(data) or np.isinf(data))):
        return None
    else:
        return data


app = Flask(__name__)
app.secret_key = SECRET_KEY

# Dummy user storage (change in production)
users = {"admin": "password123"}

# Cache to avoid reloading unless specified
data_cache = {
    'df_raw': None,
    'df_15min': None,
    'df_raw_rtm': None,
    'df_15min_rtm': None,
    'df_raw_dam_old': None,
    'df_15min_dam_old': None,
    'kpi_summary': None,
    'weather': None
}


# ---------- Authentication & Session Management ----------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username in users and users[username] == password:
            session['username'] = username
            return redirect(url_for('dashboard'))
        return render_template('login.html', error="Invalid credentials")
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ---------- Data Loading and Caching Helpers ----------
def get_preprocessed_data():
    if data_cache['df_15min'] is None or data_cache['kpi_summary'] is None:
        if data_cache['df_raw'] is None:
            data_cache['df_raw'] = load_db_data()
        df_15min, kpi_summary = preprocess_dam(data_cache['df_raw'])
        data_cache['df_15min'] = df_15min
        data_cache['kpi_summary'] = kpi_summary
    return data_cache['df_15min'], data_cache['kpi_summary']


def get_preprocessed_data_rtm():
    if data_cache['df_raw_rtm'] is None or data_cache['df_15min_rtm'] is None:
        if data_cache['df_raw_rtm'] is None:
            data_cache['df_raw_rtm'] = load_s3_data()
        df_15min_rtm = RTM_create_features(data_cache['df_raw_rtm'])
        data_cache['df_15min_rtm'] = df_15min_rtm
    return data_cache['df_15min_rtm'], data_cache['df_raw_rtm']


def get_preprocessed_data_dam_old():
    if data_cache['df_raw_dam_old'] is None or data_cache['df_15min_dam_old'] is None:
        if data_cache['df_raw_dam_old'] is None:
            data_cache['df_raw_dam_old'] = load_dam_s3_data()
        df_15min_dam_old = DAM_create_features(data_cache['df_raw_dam_old'])
        data_cache['df_15min_dam_old'] = df_15min_dam_old
    return data_cache['df_15min_dam_old'], data_cache['df_raw_dam_old']


def get_preprocessed_data_dam_old_kpi():
    if data_cache['df_raw_dam_old'] is None:
        data_cache['df_raw_dam_old'] = load_dam_s3_data()
    df_15min_dam_old_kpi = DAM_create_features_kpi(data_cache['df_raw_dam_old'])
    return df_15min_dam_old_kpi, data_cache['df_raw_dam_old']


def get_weather_cached():
    if data_cache['weather'] is None:
        data_cache['weather'] = get_weather_data()
    return data_cache['weather']


# ---------- Template Routes ----------
@app.route('/')
@login_required
def index():
    return redirect(url_for('dam_old_page'))


# Dashboard route removed - DAM is now the default landing page
# @app.route('/dashboard')
# @login_required
# def dashboard():
#     return render_template('dashboard.html')


@app.route('/rtm')
@login_required
def rtm_page():
    return render_template('rtm.html')


@app.route('/dam-old')
@login_required
def dam_old_page():
    return render_template('dam_old.html')


@app.route('/forecast')
@login_required
def forecast_page():
    return render_template('forecast.html')


# Information route removed
# @app.route('/information')
# @login_required
# def information_page():
#     return render_template('information.html')


# ---------- API Endpoints ----------
@app.route('/api/dam/kpi', methods=['GET'])
@login_required
def dam_kpi():
    df_15min, _ = get_preprocessed_data()
    
    now_ist = pd.Timestamp.now(tz='Asia/Kolkata')
    block_start = now_ist.floor('15T').tz_localize(None)

    try:
        target_hour = block_start.hour
        target_minute = block_start.minute
        
        matching_times = df_15min.index[
            (df_15min.index.hour == target_hour) & 
            (df_15min.index.minute == target_minute)
        ]
        
        if len(matching_times) > 0:
            block_idx = matching_times[-1]
        else:
            block_idx = df_15min.index[-1]
    except Exception as e:
        block_idx = df_15min.index[-1]

    kpi_summary = get_kpi_summary(df_15min, block_idx)

    label_start = block_start
    label_end = block_start + pd.Timedelta(minutes=15)
    block_label = f"{label_start.strftime('%H:%M')} - {label_end.strftime('%H:%M')} IST"
    kpi_summary['time_block'] = block_label

    clean_kpi = clean_json_data(kpi_summary)
    return jsonify(clean_kpi)


@app.route('/api/dam/segments', methods=['GET'])
@login_required
def dam_segments():
    df_15min, _ = get_preprocessed_data()
    segment_stats = segment_mcp_stats(df_15min)
    return jsonify(clean_json_data(segment_stats))


@app.route('/api/rtm/kpi', methods=['GET'])
@login_required
def rtm_kpi():
    """Get RTM KPI data"""
    try:
        df_15min_rtm, _ = get_preprocessed_data_rtm()
        kpis = calculate_rtm_kpis(df_15min_rtm)
        
        now_ist = pd.Timestamp.now(tz='Asia/Kolkata')
        block_start = now_ist.floor('15T').tz_localize(None)
        label_end = block_start + pd.Timedelta(minutes=15)
        kpis['time_block'] = f"{block_start.strftime('%H:%M')} - {label_end.strftime('%H:%M')} IST"
        
        return jsonify(clean_json_data(kpis))
    except Exception as e:
        print(f"Error in RTM KPI endpoint: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/rtm/segments', methods=['GET'])
@login_required
def rtm_segments():
    df_15min_rtm, _ = get_preprocessed_data_rtm()
    segment_stats_rtm = rtm_segment_mcp_stats(df_15min_rtm)
    return jsonify(clean_json_data(segment_stats_rtm))


@app.route('/api/rtm/combined-forecast', methods=['GET'])
@login_required
def rtm_combined_forecast():
    """Get combined prediction and forecast data for RTM"""
    try:
        df_15min_rtm, _ = get_preprocessed_data_rtm()
        target_column = 'MCP'
        
        last_timestamp1 = df_15min_rtm['Datetime'].max()
        last_timestamp = last_timestamp1 - pd.DateOffset(minutes=15)
        test_start_date = last_timestamp - pd.DateOffset(days=1)
        forecast_start_date = last_timestamp
                
        results_df, mape, forecast_df, combined_df = combined_predict_and_forecast_rtm(
            df_15min_rtm,
            target_column=target_column,
            test_start_date=test_start_date,
            forecast_start_date=forecast_start_date
        )
        
        data = []
        for _, row in combined_df.iterrows():
            data.append({
                'Datetime': row['Datetime'].isoformat(),
                'Predicted_MCP': float(row['Predicted']) if pd.notnull(row['Predicted']) else None,
                'Actual_MCP': float(row['Actual']) if pd.notnull(row['Actual']) else None,
                'Type': str(row['Type'])
            })
        
        result_json = clean_json_data(data)
        clean_mape = clean_json_data(float(mape) if not pd.isna(mape) else None)
        
        response_data = {
            'combined_data': result_json, 
            'mape': clean_mape,
            'prediction_count': len(results_df),
            'forecast_count': len(forecast_df)
        }
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"Error in RTM combined forecast: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/dam/historical', methods=['GET'])
@login_required
def dam_historical():
    """Get historical MCP data for charts"""
    df_15min, _ = get_preprocessed_data()
    days = int(request.args.get('days', 7))
    
    end_date = df_15min.index.max()
    start_date = end_date - pd.Timedelta(days=days)
    
    filtered_df = df_15min[start_date:end_date]
    
    data = []
    for idx, row in filtered_df.iterrows():
        data.append({
            'timestamp': idx.isoformat(),
            'mcp': float(row['MCP (Rs/MWh)']) if pd.notnull(row['MCP (Rs/MWh)']) else None,
            'demand': float(row['Demand_Met(MW)']) if pd.notnull(row['Demand_Met(MW)']) else None,
            'renewable': float(row['Renewable_Gen(MW)']) if pd.notnull(row['Renewable_Gen(MW)']) else None
        })
    
    return jsonify(clean_json_data(data))


@app.route('/api/rtm/historical', methods=['GET'])
@login_required
def rtm_historical():
    """Get historical RTM data for charts"""
    _, df_15min_rtm = get_preprocessed_data_rtm()
    days = int(request.args.get('days', 7))
    
    df_15min_rtm['Datetime'] = pd.to_datetime(df_15min_rtm['Datetime'])
    end_date = df_15min_rtm['Datetime'].max()
    start_date = end_date - pd.Timedelta(days=days)
    
    filtered_df = df_15min_rtm[
        (df_15min_rtm['Datetime'] >= start_date) & 
        (df_15min_rtm['Datetime'] <= end_date)
    ]
    
    data = []
    for _, row in filtered_df.iterrows():
        data.append({
            'timestamp': row['Datetime'].isoformat(),
            'mcp': float(row['MCP (Rs/MWh) *']) if pd.notnull(row['MCP (Rs/MWh) *']) else None,
            'purchase_bid': float(row['Purchase Bid (MW)']) if pd.notnull(row['Purchase Bid (MW)']) else None,
            'sell_bid': float(row['Sell Bid (MW)']) if pd.notnull(row['Sell Bid (MW)']) else None
        })
    return jsonify(clean_json_data(data))


@app.route('/api/dam-old/kpi', methods=['GET'])
@login_required
def dam_old_kpi():
    """Get DAM old KPI data"""
    try:
        df_15min_dam_old_kpi, _ = get_preprocessed_data_dam_old_kpi()
        
        now_ist = pd.Timestamp.now(tz='Asia/Kolkata')
        block_start = now_ist.floor('15T').tz_localize(None)
        
        kpis = calculate_dam_kpis(df_15min_dam_old_kpi, block_start)
        
        label_end = block_start + pd.Timedelta(minutes=15)
        kpis['time_block'] = f"{block_start.strftime('%H:%M')} - {label_end.strftime('%H:%M')} IST"
        
        return jsonify(clean_json_data(kpis))
    except Exception as e:
        print(f"Error in DAM old KPI endpoint: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/dam-old/segments', methods=['GET'])
@login_required
def dam_old_segments():
    df_15min_dam_old, _ = get_preprocessed_data_dam_old()
    segment_stats = dam_segment_mcp_stats(df_15min_dam_old)
    return jsonify(clean_json_data(segment_stats))


@app.route('/api/dam-old/historical', methods=['GET'])
@login_required
def dam_old_historical():
    """Get historical DAM old data for charts"""
    df_15min_dam_old, _ = get_preprocessed_data_dam_old()
    days = int(request.args.get('days', 7))
    
    df_15min_dam_old['Datetime'] = pd.to_datetime(df_15min_dam_old['Datetime'])
    end_date = df_15min_dam_old['Datetime'].max()
    start_date = end_date - pd.Timedelta(days=days)
    
    filtered_df = df_15min_dam_old[
        (df_15min_dam_old['Datetime'] >= start_date) & 
        (df_15min_dam_old['Datetime'] <= end_date)
    ]
    
    data = []
    for _, row in filtered_df.iterrows():
        data.append({
            'timestamp': row['Datetime'].isoformat(),
            'mcp': float(row['MCP']) if pd.notnull(row['MCP']) else None,
            'purchase_bid': float(row['purchase_bid']) if pd.notnull(row['purchase_bid']) else None,
            'sell_bid': float(row['sell_bid']) if pd.notnull(row['sell_bid']) else None
        })
    
    return jsonify(clean_json_data(data))


@app.route('/api/dam-old/combined-forecast', methods=['GET'])
@login_required
def dam_old_combined_forecast():
    """Get combined prediction and forecast data for DAM"""
    try:
        df_15min_dam_old, _ = get_preprocessed_data_dam_old()
        target_column = 'MCP'
        
        last_timestamp1 = df_15min_dam_old['Datetime'].max()
        last_timestamp = last_timestamp1 + pd.DateOffset(minutes=15)
        test_start_date = last_timestamp - pd.DateOffset(days=2)
        forecast_start_date = last_timestamp - pd.DateOffset(days=1)
                
        results_df, mape, forecast_df, combined_df = combined_predict_and_forecast_dam(
            df_15min_dam_old,
            target_column=target_column,
            test_start_date=test_start_date,
            forecast_start_date=forecast_start_date
        )
        
        data = []
        for _, row in combined_df.iterrows():
            data.append({
                'Datetime': row['Datetime'].isoformat(),
                'Predicted_MCP': float(row['Predicted_MCP']) if pd.notnull(row['Predicted_MCP']) else None,
                'Actual_MCP': float(row['Actual_MCP']) if pd.notnull(row['Actual_MCP']) else None,
                'Type': str(row['Type'])
            })
        
        result_json = clean_json_data(data)
        clean_mape = clean_json_data(float(mape) if not pd.isna(mape) else None)
        
        response_data = {
            'combined_data': result_json, 
            'mape': clean_mape,
            'prediction_count': len(results_df),
            'forecast_count': len(forecast_df)
        }
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"Error in combined forecast: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/execute-data-processing', methods=['POST'])
@login_required
def execute_data_processing():
    """Execute data_processing.py to update local data"""
    try:
        import subprocess
        import sys
        import os
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        data_processing_path = os.path.join(current_dir, 'data_processing.py')
        
        result = subprocess.run([sys.executable, data_processing_path], 
                              capture_output=True, 
                              text=True, 
                              cwd=current_dir)
        
        if result.returncode == 0:
            global data_cache
            data_cache['df_raw_rtm'] = None
            data_cache['df_15min_rtm'] = None
            
            return jsonify({
                'success': True,
                'message': 'Data processing completed successfully. Cache cleared.',
                'output': result.stdout
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Data processing failed',
                'error': result.stderr
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error executing data processing: {str(e)}'
        }), 500


@app.route('/api/clear-cache', methods=['POST'])
@login_required
def clear_cache():
    """Clear all cached data to force reload"""
    try:
        global data_cache
        data_cache = {
            'df_raw': None,
            'df_15min': None,
            'df_raw_rtm': None,
            'df_15min_rtm': None,
            'df_raw_dam_old': None,
            'df_15min_dam_old': None,
            'kpi_summary': None,
            'weather': None
        }
        
        return jsonify({
            'success': True,
            'message': 'Cache cleared successfully'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error clearing cache: {str(e)}'
        }), 500


# Health check endpoint
@app.route('/health')
def health_check():
    return jsonify({'status': 'healthy', 'message': 'Local deployment is running'})


if __name__ == '__main__':
    print(f"""
    ╔══════════════════════════════════════════════════════════════╗
    ║           Power Trading Analytics - Local Deployment          ║
    ╠══════════════════════════════════════════════════════════════╣
    ║  Server: http://{HOST}:{PORT}                                   ║
    ║  Debug Mode: {DEBUG}                                            ║
    ║                                                              ║
    ║  Default Login:                                              ║
    ║    Username: admin                                           ║
    ║    Password: password123                                     ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(debug=DEBUG, host=HOST, port=PORT)
