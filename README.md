# Power Trading Analytics - Local Deployment

This is a modified version of the Power Trading Analytics application configured for local deployment. The original cloud-based dependencies (AWS S3, RDS) have been replaced with local file-based data storage.

## 📁 Project Structure

```
local_deployment/
├── app.py                 # Main Flask application
├── config.py              # Configuration settings (local paths)
├── dam_utils.py           # DAM utilities (loads from local files)
├── rtm_utils.py           # RTM utilities (loads from local files)
├── damold_utils.py        # DAM old utilities (loads from local files)
├── data_processing.py     # Data processing utilities
├── scrape_iex_data.py     # Web scraper for IEX data
├── scheduled_scraper.py   # Automated scheduled scraping
├── requirements.txt       # Python dependencies
├── data/                  # Data folder (CSV files stored here)
│   ├── RTM_combined_23_25.csv
│   ├── DAM_combined_23_25.csv
│   └── ...
├── static/
│   ├── css/
│   └── js/
└── templates/
    └── *.html
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
# Create a virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# On Windows:
venv\\Scripts\\activate
# On macOS/Linux:
source venv/bin/activate

# Install required packages
pip install -r requirements.txt
```

### 2. Install Chrome Browser (Required for Web Scraping)

The web scraper uses Selenium with Chrome. Make sure you have:
- **Google Chrome** browser installed
- ChromeDriver will be managed automatically by `webdriver-manager`

### 3. Scrape Data from IEX Website

```bash
# Scrape both DAM and RTM data (last 8 days)
python scrape_iex_data.py

# Scrape only DAM data
python scrape_iex_data.py --market dam

# Scrape only RTM data
python scrape_iex_data.py --market rtm

# Scrape specific number of days
python scrape_iex_data.py --days 5
```

### 4. Run the Application

```bash
python app.py
```

The application will start at: `http://127.0.0.1:5000`

### 5. Login

Default credentials:
- **Username:** admin
- **Password:** password123

---

## 🕷️ Web Scraping Guide

### Manual Scraping

Run the scraper manually to fetch latest data:

```bash
# Full command options
python scrape_iex_data.py --help

# Examples:
python scrape_iex_data.py                    # Scrape both markets (8 days)
python scrape_iex_data.py --days 3           # Scrape 3 days of data
python scrape_iex_data.py --market dam       # Scrape only DAM
python scrape_iex_data.py --market rtm       # Scrape only RTM
python scrape_iex_data.py --market dam --days 5  # Scrape 5 days of DAM
```

### Automated Scheduled Scraping

For continuous data updates, use the scheduled scraper:

```bash
# Run with daily schedule (6 AM and 6 PM)
python scheduled_scraper.py

# Run hourly
python scheduled_scraper.py --schedule hourly

# Run every 30 minutes
python scheduled_scraper.py --schedule 30

# Run once and exit
python scheduled_scraper.py --once
```

### Using Scraper in Python Code

```python
from scrape_iex_data import scrape_dam, scrape_rtm, scrape_all_markets

# Scrape DAM data
dam_data = scrape_dam(days=8)

# Scrape RTM data
rtm_data = scrape_rtm(days=8)

# Scrape both markets
results = scrape_all_markets(days=8)
```

### Troubleshooting Web Scraping

**Chrome not found:**
```bash
# Install Chrome browser from: https://www.google.com/chrome/
```

**ChromeDriver issues:**
```bash
# The webdriver-manager package should handle this automatically
# If issues persist, install chromedriver manually:
pip install chromedriver-autoinstaller
```

**Timeout errors:**
- The IEX website might be slow or temporarily unavailable
- Try again after a few minutes
- Reduce the number of days to scrape

**No data returned:**
- Check your internet connection
- The website structure might have changed
- Check the scraper.log file for details

---

## ⚙️ Configuration Options

### Environment Variables

```bash
# Data paths
export RTM_DATA_PATH="/path/to/rtm_data.csv"
export DAM_DATA_PATH="/path/to/dam_data.csv"
export WEATHER_PATH="/path/to/weather_data.csv"

# Server settings
export HOST="0.0.0.0"
export PORT="8080"
export DEBUG="False"

# Flask secret key
export SECRET_KEY="your-secure-secret-key"
```

### Using Local PostgreSQL (Optional)

If you prefer using a PostgreSQL database:

1. Set up PostgreSQL locally
2. Create the database and import your data
3. Update `config.py`:

```python
USE_LOCAL_DB = True
DB_USER = "your_username"
DB_PW = "your_password"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_DB = "power_trading"
```

---

## 📊 Features

- **Dashboard** - Overview of power trading metrics
- **DAM (Day Ahead Market)** - Day ahead market analysis and forecasting
- **RTM (Real Time Market)** - Real time market analysis
- **Forecasting** - MCP price predictions using XGBoost
- **KPI Dashboard** - Key performance indicators
- **Web Scraping** - Automated data collection from IEX

---

## 🔄 Updating Data

### Using Web Scraper (Recommended)

```bash
# Scrape latest data
python scrape_iex_data.py

# Then clear the application cache
curl -X POST http://localhost:5000/api/clear-cache
# Or restart the application
```

### Manual CSV Update

1. Replace CSV files in the `data/` folder
2. Clear the cache via API or restart the application

---

## 📝 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/login` | GET/POST | User authentication |
| `/logout` | GET | End user session |
| `/dashboard` | GET | Main dashboard page |
| `/api/dam/kpi` | GET | DAM KPI data |
| `/api/rtm/kpi` | GET | RTM KPI data |
| `/api/dam/historical` | GET | Historical DAM data |
| `/api/rtm/historical` | GET | Historical RTM data |
| `/api/dam-old/combined-forecast` | GET | DAM forecast data |
| `/api/rtm/combined-forecast` | GET | RTM forecast data |
| `/api/clear-cache` | POST | Clear data cache |
| `/health` | GET | Health check |

---

## 🔒 Security Considerations

For production deployment:

1. Change default credentials in `app.py`
2. Set a strong `SECRET_KEY` in `config.py`
3. Set `DEBUG = False`
4. Use HTTPS (configure with a reverse proxy like nginx)
5. Consider using a proper authentication system

---

## 📄 License

This project is for internal use. Please refer to your organization's licensing terms.
