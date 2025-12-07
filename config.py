# config.py - Local Deployment Configuration
import os

# ============================================
# LOCAL DEPLOYMENT CONFIGURATION
# ============================================
# This configuration file is modified for local deployment.
# Data is loaded from local CSV files instead of cloud services.
# ============================================

# Base directory for data files (relative to project root)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# Local data file paths
# Place your CSV files in the 'data' folder with these names
RTM_DATA_PATH = os.getenv("RTM_DATA_PATH", os.path.join(DATA_DIR, "RTM_combined_23_25.csv"))
DAM_DATA_PATH = os.getenv("DAM_DATA_PATH", os.path.join(DATA_DIR, "DAM_combined_23_25.csv"))
WEATHER_PATH = os.getenv("WEATHER_PATH", os.path.join(DATA_DIR, "weather_data.csv"))

# Database configuration (for PostgreSQL - optional)
# Set USE_LOCAL_DB=True to use local PostgreSQL, otherwise CSV files are used
USE_LOCAL_DB = os.getenv("USE_LOCAL_DB", "False").lower() == "true"

# Local PostgreSQL settings (if USE_LOCAL_DB is True)
DB_USER = os.getenv("DB_USER", "postgres")
DB_PW = os.getenv("DB_PW", "password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_DB = os.getenv("DB_DB", "power_trading")

# Alternative: SQLite database (simpler local option)
USE_SQLITE = os.getenv("USE_SQLITE", "False").lower() == "true"
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", os.path.join(DATA_DIR, "power_trading.db"))

# Flask secret key
SECRET_KEY = os.getenv("SECRET_KEY", "your-local-secret-key-change-in-production")

# Server configuration
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "5000"))
DEBUG = os.getenv("DEBUG", "True").lower() == "true"

# ============================================
# LEGACY CLOUD CONFIG (DISABLED - For reference only)
# ============================================
# These settings were used for cloud deployment and are now disabled
# Uncomment and configure if you need to switch back to cloud

# AWS S3 Settings (DISABLED)
# ACCESS_KEY = os.getenv("ACCESS_KEY", '')
# SECRET_ACCESS_KEY = os.getenv("SECRET_ACCESS_KEY", '')
# BUCKET_NAME = os.getenv("BUCKET_NAME", '')
# FILE_KEY_RTM = os.getenv("FILE_KEY_RTM", "")
# FILE_KEY_DAM = os.getenv("FILE_KEY_DAM", "")

# Cloud Database Settings (DISABLED)
# DB_HOST = os.getenv("DB_HOST", "your-rds-endpoint.amazonaws.com")
