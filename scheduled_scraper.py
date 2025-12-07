# scheduled_scraper.py - Automated Data Scraper with Scheduling
# Runs the IEX scraper at specified intervals

import schedule
import time
import logging
from datetime import datetime
from scrape_iex_data import scrape_all_markets, scrape_dam, scrape_rtm

# ============================================
# LOGGING CONFIGURATION
# ============================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# ============================================
# SCRAPING JOBS
# ============================================

def job_scrape_all():
    """Job to scrape both DAM and RTM data"""
    logger.info("="*50)
    logger.info("Starting scheduled scrape for all markets...")
    try:
        results = scrape_all_markets(days=8)
        logger.info(f"Scraping completed. Results: {results}")
    except Exception as e:
        logger.error(f"Error during scraping: {e}")
    logger.info("="*50)


def job_scrape_dam():
    """Job to scrape only DAM data"""
    logger.info("Starting scheduled scrape for DAM...")
    try:
        scrape_dam(days=8)
        logger.info("DAM scraping completed")
    except Exception as e:
        logger.error(f"Error during DAM scraping: {e}")


def job_scrape_rtm():
    """Job to scrape only RTM data"""
    logger.info("Starting scheduled scrape for RTM...")
    try:
        scrape_rtm(days=8)
        logger.info("RTM scraping completed")
    except Exception as e:
        logger.error(f"Error during RTM scraping: {e}")


# ============================================
# SCHEDULING CONFIGURATIONS
# ============================================

def setup_daily_schedule():
    """
    Set up daily scraping schedule
    Scrapes at 6:00 AM and 6:00 PM every day
    """
    # Morning scrape
    schedule.every().day.at("06:00").do(job_scrape_all)
    
    # Evening scrape
    schedule.every().day.at("18:00").do(job_scrape_all)
    
    logger.info("Daily schedule set up: Scraping at 06:00 and 18:00")


def setup_hourly_schedule():
    """
    Set up hourly scraping schedule
    Scrapes every hour
    """
    schedule.every().hour.do(job_scrape_all)
    logger.info("Hourly schedule set up")


def setup_custom_schedule(interval_minutes=60):
    """
    Set up custom interval scraping
    
    Args:
        interval_minutes: Minutes between scrapes
    """
    schedule.every(interval_minutes).minutes.do(job_scrape_all)
    logger.info(f"Custom schedule set up: Scraping every {interval_minutes} minutes")


# ============================================
# MAIN SCHEDULER
# ============================================

def run_scheduler(schedule_type='daily'):
    """
    Run the scheduler
    
    Args:
        schedule_type: 'daily', 'hourly', or minutes as integer
    """
    logger.info("="*60)
    logger.info("🚀 Starting IEX Data Scraper Scheduler")
    logger.info(f"📅 Schedule type: {schedule_type}")
    logger.info("="*60)
    
    # Set up schedule based on type
    if schedule_type == 'daily':
        setup_daily_schedule()
    elif schedule_type == 'hourly':
        setup_hourly_schedule()
    elif isinstance(schedule_type, int):
        setup_custom_schedule(schedule_type)
    else:
        logger.warning(f"Unknown schedule type: {schedule_type}. Using daily.")
        setup_daily_schedule()
    
    # Run initial scrape
    logger.info("Running initial scrape...")
    job_scrape_all()
    
    # Keep running
    logger.info("Scheduler is running. Press Ctrl+C to stop.")
    
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every minute


def run_once():
    """Run scraper once and exit"""
    logger.info("Running one-time scrape...")
    job_scrape_all()
    logger.info("One-time scrape completed.")


# ============================================
# COMMAND LINE INTERFACE
# ============================================

def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Scheduled IEX data scraper',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scheduled_scraper.py                    # Run with daily schedule
  python scheduled_scraper.py --schedule hourly  # Run hourly
  python scheduled_scraper.py --schedule 30      # Run every 30 minutes
  python scheduled_scraper.py --once             # Run once and exit
        """
    )
    
    parser.add_argument(
        '--schedule', '-s',
        default='daily',
        help='Schedule type: daily, hourly, or minutes (default: daily)'
    )
    
    parser.add_argument(
        '--once', '-o',
        action='store_true',
        help='Run once and exit (no scheduling)'
    )
    
    args = parser.parse_args()
    
    if args.once:
        run_once()
    else:
        # Parse schedule type
        try:
            schedule_type = int(args.schedule)
        except ValueError:
            schedule_type = args.schedule
        
        run_scheduler(schedule_type)


if __name__ == "__main__":
    main()
