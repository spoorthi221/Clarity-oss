"""
Clarity Data Ingestion Runner
Orchestrates scraping → processing → embedding → upload

Usage:
    python run_ingestion.py --source nse --start-date 2024-01-01
"""

import asyncio
import argparse
import logging
from datetime import datetime
from typing import List, Optional
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def run_nse_ingestion(start_date: str, end_date: str = None):
    """Run NSE data ingestion pipeline"""
    from ingestion.scrapers.nse_scraper import scrape_nse
    from ingestion.embed_and_upload import ingest_data_pipeline

    logger.info("="*60)
    logger.info("NSE DATA INGESTION PIPELINE")
    logger.info("="*60)

    # Step 1: Scrape
    logger.info("\n📥 STEP 1: Scraping NSE data...")
    try:
        scraper_stats = await scrape_nse(start_date, end_date)
        logger.info(f"✅ Scraping complete: {scraper_stats}")
    except Exception as e:
        logger.error(f"❌ Scraping failed: {e}")
        return

    # Step 2: Process and upload
    logger.info("\n📊 STEP 2: Processing and uploading to Pinecone...")
    try:
        upload_stats = await ingest_data_pipeline(
            scraper_output_dir="ingestion/data/nse",
            namespace="nse_data"
        )
        logger.info(f"✅ Upload complete: {upload_stats}")
    except Exception as e:
        logger.error(f"❌ Upload failed: {e}")
        return

    logger.info("\n" + "="*60)
    logger.info("✅ NSE INGESTION COMPLETE!")
    logger.info("="*60)
    logger.info(f"Scraped: {scraper_stats.get('total_documents', 0)} documents")
    if upload_stats:
        logger.info(f"Uploaded: {upload_stats.get('vectors_uploaded', 0)} vectors")
    else:
        logger.info(f"Uploaded: 0 vectors (embedding not configured)")


async def run_news_ingestion(start_date: str, end_date: str = None, sources: List[str] = None):
    """Run news data ingestion pipeline"""
    from ingestion.scrapers.news_scraper import scrape_news
    from ingestion.embed_and_upload import ingest_data_pipeline

    logger.info("="*60)
    logger.info("NEWS DATA INGESTION PIPELINE")
    logger.info("="*60)

    # Step 1: Scrape
    logger.info("\n📰 STEP 1: Scraping news articles...")
    try:
        scraper_stats = await scrape_news(start_date, end_date, sources)
        logger.info(f"✅ Scraping complete: {scraper_stats}")
    except Exception as e:
        logger.error(f"❌ Scraping failed: {e}")
        return

    # Step 2: Process and upload
    logger.info("\n📊 STEP 2: Processing and uploading to Pinecone...")
    try:
        upload_stats = await ingest_data_pipeline(
            scraper_output_dir="ingestion/data/news",
            namespace="news_data"
        )
        logger.info(f"✅ Upload complete: {upload_stats}")
    except Exception as e:
        logger.error(f"❌ Upload failed: {e}")
        return

    logger.info("\n" + "="*60)
    logger.info("✅ NEWS INGESTION COMPLETE!")
    logger.info("="*60)
    logger.info(f"Scraped: {scraper_stats.get('total_articles', 0)} articles")
    logger.info(f"Scraped: {scraper_stats.get('total_articles', 0)} documents")
    if upload_stats:
        logger.info(f"Uploaded: {upload_stats.get('vectors_uploaded', 0)} vectors")
    else:
        logger.info(f"Uploaded: 0 vectors (embedding not configured)")


async def run_regulatory_ingestion():
    """Run regulatory data ingestion pipeline"""
    logger.info("Regulatory ingestion not yet implemented")
    logger.info("Coming in Week 2, Day 3")


async def main():
    parser = argparse.ArgumentParser(description="Clarity Data Ingestion")

    parser.add_argument(
        "--source",
        choices=["nse", "news", "regulatory", "all"],
        default="nse",
        help="Data source to scrape"
    )

    parser.add_argument(
        "--start-date",
        default="2024-01-01",
        help="Start date (YYYY-MM-DD)"
    )

    parser.add_argument(
        "--end-date",
        default=None,
        help="End date (YYYY-MM-DD), defaults to today"
    )

    parser.add_argument(
        "--test",
        action="store_true",
        help="Test mode: scrape only 1 day"
    )

    args = parser.parse_args()

    # Test mode: scrape only 1 day
    if args.test:
        logger.info("🧪 TEST MODE: Scraping 1 day only")
        args.start_date = datetime.now().strftime("%Y-%m-%d")
        args.end_date = args.start_date

    # Run appropriate pipeline
    if args.source == "nse":
        await run_nse_ingestion(args.start_date, args.end_date)
    elif args.source == "news":
        await run_news_ingestion(args.start_date, args.end_date)
    elif args.source == "regulatory":
        await run_regulatory_ingestion()
    elif args.source == "all":
        await run_nse_ingestion(args.start_date, args.end_date)
        await run_news_ingestion(args.start_date, args.end_date)
        await run_regulatory_ingestion()


if __name__ == "__main__":
    asyncio.run(main())
