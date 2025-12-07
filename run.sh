#!/bin/bash

echo "========================================"
echo "Power Trading Analytics - Local Deployment"
echo "========================================"
echo

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

echo
echo "========================================"
echo "Choose an option:"
echo "  1. Run application only"
echo "  2. Scrape data first, then run application"
echo "  3. Scrape data only"
echo "  4. Run scheduled scraper (continuous)"
echo "========================================"
read -p "Enter your choice (1-4): " choice

case $choice in
    1)
        echo
        echo "Starting application..."
        python app.py
        ;;
    2)
        echo
        echo "Scraping data from IEX website..."
        python scrape_iex_data.py
        echo
        echo "Starting application..."
        python app.py
        ;;
    3)
        echo
        echo "Scraping data from IEX website..."
        python scrape_iex_data.py
        echo
        echo "Data scraping completed!"
        ;;
    4)
        echo
        echo "Starting scheduled scraper..."
        echo "Press Ctrl+C to stop"
        python scheduled_scraper.py
        ;;
    *)
        echo "Invalid choice. Running application..."
        python app.py
        ;;
esac
