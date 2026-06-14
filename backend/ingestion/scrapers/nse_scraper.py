"""
NSE (National Stock Exchange) Data Scraper

Scrapes:
1. Corporate announcements
2. Market circulars
3. FII/DII flows
4. Bulk deals
5. Index changes
6. IPO/OFS announcements

Data range: 2020-2024 (focus on recent + significant events)
"""

import asyncio
import aiohttp
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import json
from pathlib import Path
from bs4 import BeautifulSoup
import time

logger = logging.getLogger(__name__)


class NSEScraper:
    """
    Scraper for NSE India data

    Design principles:
    - Respect rate limits (max 1 req/sec)
    - Graceful error handling
    - Resume capability (save progress)
    - Structured output (JSON)
    """

    def __init__(
        self,
        output_dir: str = "ingestion/data/nse",
        rate_limit_delay: float = 1.0,
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.rate_limit_delay = rate_limit_delay
        self.last_request_time = 0

        # NSE API endpoints
        self.base_url = "https://www.nseindia.com"
        self.api_endpoints = {
            "corporate_announcements": "/api/corporate-announcements",
            "circulars": "/api/circulars-guidelines",
            "fii_dii": "/api/fiidiiTrading",
            "bulk_deals": "/api/snapshot-capital-market-largedeal",
            "market_status": "/api/marketStatus",
        }

        # Headers to mimic browser
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/",
        }

        # Session for cookies
        self.session: Optional[aiohttp.ClientSession] = None

        # Progress tracking
        self.progress_file = self.output_dir / "scraping_progress.json"
        self.progress = self._load_progress()

        # Statistics
        self.stats = {
            "total_documents": 0,
            "corporate_announcements": 0,
            "circulars": 0,
            "fii_dii": 0,
            "bulk_deals": 0,
            "errors": 0,
        }

    async def initialize(self):
        """Initialize session with cookies"""
        self.session = aiohttp.ClientSession(headers=self.headers)

        # Get initial cookies by visiting homepage
        try:
            async with self.session.get(self.base_url) as response:
                if response.status == 200:
                    logger.info("✅ NSE session initialized")
                else:
                    logger.warning(f"NSE homepage returned {response.status}")
        except Exception as e:
            logger.error(f"Failed to initialize NSE session: {e}")

    async def close(self):
        """Close session"""
        if self.session:
            await self.session.close()

    async def scrape_all(
        self,
        start_date: str = "2020-01-01",
        end_date: Optional[str] = None,
    ):
        """
        Scrape all NSE data sources

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD), defaults to today
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        logger.info(f"Starting NSE scraping: {start_date} to {end_date}")

        await self.initialize()

        try:
            # Scrape each data source
            await self.scrape_corporate_announcements(start_date, end_date)
            await self.scrape_circulars(start_date, end_date)
            await self.scrape_fii_dii_data(start_date, end_date)
            await self.scrape_bulk_deals(start_date, end_date)

            logger.info(f"✅ NSE scraping complete! Stats: {self.stats}")
            self._save_stats()

        finally:
            await self.close()

    async def scrape_corporate_announcements(
        self,
        start_date: str,
        end_date: str,
    ):
        """
        Scrape corporate announcements

        These are gold for understanding company events:
        - Board meetings
        - Dividend announcements
        - Results announcements
        - Corporate actions
        """
        logger.info("Scraping corporate announcements...")

        # Check if already scraped
        if self.progress.get("corporate_announcements_done"):
            logger.info("Corporate announcements already scraped, skipping")
            return

        output_file = self.output_dir / "corporate_announcements.jsonl"

        # NSE API parameters
        params = {
            "index": "equities",
            # Add date filtering if API supports it
        }

        documents = []
        page = 0

        while True:
            try:
                # Rate limiting
                await self._rate_limit()

                # Fetch page
                url = f"{self.base_url}{self.api_endpoints['corporate_announcements']}"

                async with self.session.get(url, params=params) as response:
                    if response.status != 200:
                        logger.warning(f"Corporate announcements API returned {response.status}")
                        break

                    data = await response.json()

                    # API returns a list directly (not {"data": [...]})
                    if not isinstance(data, list):
                        logger.warning(f"Unexpected response type: {type(data)}")
                        break

                    if not data:
                        break

                    # Process each announcement
                    for ann in data:
                        if not isinstance(ann, dict):
                            logger.warning(f"Skipping non-dict announcement: {type(ann)}")
                            continue

                        doc = self._process_announcement(ann)
                        if doc:
                            documents.append(doc)

                            # Write incrementally
                            with output_file.open("a") as f:
                                f.write(json.dumps(doc) + "\n")

                    logger.info(f"Scraped {len(data)} announcements")

                    # NSE API returns most recent first, we got what we needed
                    break

            except Exception as e:
                logger.error(f"Error scraping announcements page {page}: {e}")
                self.stats["errors"] += 1
                break

        self.stats["corporate_announcements"] = len(documents)
        self.stats["total_documents"] += len(documents)

        # Mark as done
        self.progress["corporate_announcements_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped {len(documents)} corporate announcements")

    async def scrape_circulars(self, start_date: str, end_date: str):
        """
        Scrape NSE circulars and guidelines

        These explain how NSE operates:
        - Trading rules
        - Settlement procedures
        - New product launches
        - Rule changes

        NOTE: Skipping HTML scraping for now, focusing on API endpoints
        """
        logger.info("Scraping NSE circulars...")
        logger.warning("⚠️  Circular scraping via HTML not implemented - skipping")
        logger.warning("   TODO: Implement circular scraping if needed")

        self.progress["circulars_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped 0 circulars")

    async def scrape_fii_dii_data(self, start_date: str, end_date: str):
        """
        Scrape FII/DII (Foreign/Domestic Institutional Investor) flow data

        This is crucial for understanding market direction:
        - Daily buy/sell by FIIs
        - Daily buy/sell by DIIs
        - Net flow trends

        NOTE: NSE FII/DII API endpoint has changed. Skipping for now.
        TODO: Find new FII/DII endpoint
        """
        logger.info("Scraping FII/DII data...")
        logger.warning("⚠️  FII/DII API endpoint not available - skipping")
        logger.warning("   TODO: Find new NSE FII/DII endpoint")

        self.progress["fii_dii_done"] = True
        self._save_progress()

        logger.info(f"Scraped FII/DII for 0 days")

    async def scrape_bulk_deals(self, start_date: str, end_date: str):
        """
        Scrape bulk and block deals

        These show insider/institutional activity:
        - Bulk deals (>0.5% of shares)
        - Block deals (large off-market trades)
        """
        logger.info("Scraping bulk/block deals...")

        if self.progress.get("bulk_deals_done"):
            logger.info("Bulk deals already scraped, skipping")
            return

        output_file = self.output_dir / "bulk_deals.jsonl"

        documents = []

        try:
            await self._rate_limit()

            url = f"{self.base_url}{self.api_endpoints['bulk_deals']}"

            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()

                    # Process both bulk deals and block deals
                    all_deals = []
                    all_deals.extend(data.get("BULK_DEALS_DATA", []))
                    all_deals.extend(data.get("BLOCK_DEALS_DATA", []))

                    for deal in all_deals:
                        doc = {
                            "symbol": deal.get("symbol", ""),
                            "company": deal.get("name", ""),
                            "client_name": deal.get("clientName", ""),
                            "buy_sell": deal.get("buySell", ""),
                            "quantity": deal.get("qty", ""),
                            "price": deal.get("watp", ""),
                            "date": deal.get("date", ""),
                            "source": "NSE_BULK_BLOCK_DEALS",
                            "scraped_at": datetime.now().isoformat(),
                        }

                        documents.append(doc)

                        with output_file.open("a") as f:
                            f.write(json.dumps(doc) + "\n")

                    logger.info(f"Processed {len(all_deals)} bulk/block deals")

        except Exception as e:
            logger.error(f"Error scraping bulk deals: {e}")
            self.stats["errors"] += 1

        self.stats["bulk_deals"] = len(documents)
        self.stats["total_documents"] += len(documents)

        self.progress["bulk_deals_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped {len(documents)} bulk deals")

    # Helper methods

    async def _rate_limit(self):
        """Enforce rate limiting"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - elapsed)
        self.last_request_time = time.time()

    def _process_announcement(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Process raw announcement into structured format"""
        try:
            return {
                "symbol": raw.get("symbol", ""),
                "company": raw.get("sm_name", ""),
                "subject": raw.get("desc", ""),
                "attachment": raw.get("attchmntFile", ""),
                "attachment_text": raw.get("attchmntText", ""),
                "date": raw.get("an_dt", ""),
                "date_sort": raw.get("sort_date", ""),
                "isin": raw.get("sm_isin", ""),
                "category": raw.get("desc", ""),  # Use desc as category
                "source": "NSE_CORPORATE_ANNOUNCEMENT",
                "scraped_at": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error(f"Error processing announcement: {e}")
            return None

    def _load_progress(self) -> Dict[str, Any]:
        """Load scraping progress"""
        if self.progress_file.exists():
            with self.progress_file.open() as f:
                return json.load(f)
        return {}

    def _save_progress(self):
        """Save scraping progress"""
        with self.progress_file.open("w") as f:
            json.dump(self.progress, f, indent=2)

    def _save_stats(self):
        """Save statistics"""
        stats_file = self.output_dir / "scraping_stats.json"
        with stats_file.open("w") as f:
            json.dump(self.stats, f, indent=2)


# Convenience function
async def scrape_nse(
    start_date: str = "2020-01-01",
    end_date: Optional[str] = None,
    output_dir: str = "ingestion/data/nse",
):
    """
    Convenience function to scrape NSE data

    Usage:
        await scrape_nse("2020-01-01", "2024-12-31")
    """
    scraper = NSEScraper(output_dir=output_dir)
    await scraper.scrape_all(start_date, end_date)
    return scraper.stats


if __name__ == "__main__":
    # Test scraping
    import sys
    logging.basicConfig(level=logging.INFO)

    asyncio.run(scrape_nse("2024-01-01", "2024-02-01"))
