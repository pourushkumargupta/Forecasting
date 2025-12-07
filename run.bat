@echo off
echo ========================================
echo Power Trading Analytics - Local Deployment
echo ========================================
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
call venv\Scripts\activate

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo ========================================
echo Choose an option:
echo   1. Run application only
echo   2. Scrape data first, then run application
echo   3. Scrape data only
echo   4. Run scheduled scraper (continuous)
echo ========================================
set /p choice="Enter your choice (1-4): "

if "%choice%"=="1" goto run_app
if "%choice%"=="2" goto scrape_and_run
if "%choice%"=="3" goto scrape_only
if "%choice%"=="4" goto scheduled

:run_app
echo.
echo Starting application...
python app.py
goto end

:scrape_and_run
echo.
echo Scraping data from IEX website...
python scrape_iex_data.py
echo.
echo Starting application...
python app.py
goto end

:scrape_only
echo.
echo Scraping data from IEX website...
python scrape_iex_data.py
echo.
echo Data scraping completed!
goto end

:scheduled
echo.
echo Starting scheduled scraper...
echo Press Ctrl+C to stop
python scheduled_scraper.py
goto end

:end
pause
