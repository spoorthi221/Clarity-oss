"""
News Archive Scraper for Indian Market News

Scrapes:
1. Moneycontrol - Market news, company news
2. Economic Times - Business news, market coverage
3. Business Standard - Financial news
4. Mint (LiveMint) - Market analysis

Focus: Major market events, company news, policy changes (2020-2024)
"""

import asyncio
import aiohttp
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from pathlib import Path
import json
import time
from bs4 import BeautifulSoup
import re

logger = logging.getLogger(__name__)


class NewsArchiveScraper:
    """
    Scraper for Indian financial news archives

    Design principles:
    - Respect rate limits (1-2 req/sec per source)
    - Graceful error handling
    - Resume capability
    - Structured output (JSON)
    """

    def __init__(
        self,
        output_dir: str = "ingestion/data/news",
        rate_limit_delay: float = 2.0,
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.rate_limit_delay = rate_limit_delay
        self.last_request_time = 0

        # Headers to mimic browser (full Chrome headers required by some sites)
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Sec-Ch-Ua": '"Chromium";v="131", "Google Chrome";v="131", "Not:A-Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"macOS"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        }

        self.session: Optional[aiohttp.ClientSession] = None

        # Progress tracking
        self.progress_file = self.output_dir / "scraping_progress.json"
        self.progress = self._load_progress()

        # Statistics
        self.stats = {
            "total_articles": 0,
            "moneycontrol": 0,
            "economic_times": 0,
            "business_standard": 0,
            "mint": 0,
            "errors": 0,
        }

    async def initialize(self):
        """Initialize session"""
        self.session = aiohttp.ClientSession(headers=self.headers)
        logger.info("✅ News scraper session initialized")

    async def close(self):
        """Close session"""
        if self.session:
            await self.session.close()

    async def scrape_all(
        self,
        start_date: str = "2024-01-01",
        end_date: Optional[str] = None,
        sources: Optional[List[str]] = None,
    ):
        """
        Scrape news from all sources

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD), defaults to today
            sources: List of sources to scrape (default: all)
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        if not sources:
            sources = ["moneycontrol", "economic_times", "business_standard", "mint"]

        logger.info(f"Starting news scraping: {start_date} to {end_date}")
        logger.info(f"Sources: {sources}")

        await self.initialize()

        try:
            for source in sources:
                if source == "moneycontrol":
                    await self.scrape_moneycontrol(start_date, end_date)
                elif source == "economic_times":
                    await self.scrape_economic_times(start_date, end_date)
                elif source == "business_standard":
                    await self.scrape_business_standard(start_date, end_date)
                elif source == "mint":
                    await self.scrape_mint(start_date, end_date)

            logger.info(f"✅ News scraping complete! Stats: {self.stats}")
            self._save_stats()

        finally:
            await self.close()

    async def scrape_moneycontrol(self, start_date: str, end_date: str):
        """
        Scrape Moneycontrol news

        Strategy: Use RSS feeds + search API
        """
        logger.info("Scraping Moneycontrol...")

        if self.progress.get("moneycontrol_done"):
            logger.info("Moneycontrol already scraped, skipping")
            return

        output_file = self.output_dir / "moneycontrol_articles.jsonl"

        # Moneycontrol has RSS feeds for different sections
        rss_feeds = [
            "https://www.moneycontrol.com/rss/latestnews.xml",
            "https://www.moneycontrol.com/rss/marketreports.xml",
            "https://www.moneycontrol.com/rss/technicalanalysis.xml",
            "https://www.moneycontrol.com/rss/results.xml",
        ]

        articles = []

        for feed_url in rss_feeds:
            try:
                await self._rate_limit()

                async with self.session.get(feed_url) as response:
                    if response.status != 200:
                        logger.warning(f"RSS feed {feed_url} returned {response.status}")
                        continue

                    xml_content = await response.text()
                    soup = BeautifulSoup(xml_content, 'xml')

                    # Parse RSS items
                    items = soup.find_all('item')

                    for item in items:
                        try:
                            title = item.find('title').text.strip() if item.find('title') else ""
                            link = item.find('link').text.strip() if item.find('link') else ""
                            pub_date = item.find('pubDate').text.strip() if item.find('pubDate') else ""
                            description = item.find('description').text.strip() if item.find('description') else ""

                            # Parse date
                            try:
                                article_date = datetime.strptime(pub_date, "%a, %d %b %Y %H:%M:%S %z")
                                article_date_str = article_date.strftime("%Y-%m-%d")
                            except Exception as e:
                                logger.debug(f"Failed to parse article date '{pub_date}': {e}")
                                article_date_str = ""

                            # Filter by date range
                            if article_date_str and start_date <= article_date_str <= end_date:
                                article = {
                                    "title": title,
                                    "url": link,
                                    "description": description,
                                    "published_at": pub_date,
                                    "date": article_date_str,
                                    "source": "MONEYCONTROL",
                                    "feed_url": feed_url,
                                    "scraped_at": datetime.now().isoformat(),
                                }

                                articles.append(article)

                                with output_file.open("a") as f:
                                    f.write(json.dumps(article) + "\n")

                        except Exception as e:
                            logger.error(f"Error parsing RSS item: {e}")
                            continue

                    logger.info(f"Scraped {len(items)} items from {feed_url.split('/')[-1]}")

            except Exception as e:
                logger.error(f"Error scraping RSS feed {feed_url}: {e}")
                self.stats["errors"] += 1

        self.stats["moneycontrol"] = len(articles)
        self.stats["total_articles"] += len(articles)

        self.progress["moneycontrol_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped {len(articles)} Moneycontrol articles")

    async def scrape_economic_times(self, start_date: str, end_date: str):
        """
        Scrape Economic Times news

        Strategy: Use RSS feeds
        """
        logger.info("Scraping Economic Times...")

        if self.progress.get("economic_times_done"):
            logger.info("Economic Times already scraped, skipping")
            return

        output_file = self.output_dir / "economic_times_articles.jsonl"

        # ET RSS feeds
        rss_feeds = [
            "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",  # Markets
            "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",  # Stocks
            "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms",  # Economy
        ]

        articles = []

        for feed_url in rss_feeds:
            try:
                await self._rate_limit()

                async with self.session.get(feed_url) as response:
                    if response.status != 200:
                        logger.warning(f"RSS feed {feed_url} returned {response.status}")
                        continue

                    xml_content = await response.text()
                    soup = BeautifulSoup(xml_content, 'xml')

                    items = soup.find_all('item')

                    for item in items:
                        try:
                            title = item.find('title').text.strip() if item.find('title') else ""
                            link = item.find('link').text.strip() if item.find('link') else ""
                            pub_date = item.find('pubDate').text.strip() if item.find('pubDate') else ""
                            description = item.find('description').text.strip() if item.find('description') else ""

                            # Parse date
                            try:
                                article_date = datetime.strptime(pub_date, "%a, %d %b %Y %H:%M:%S %z")
                                article_date_str = article_date.strftime("%Y-%m-%d")
                            except Exception as e:
                                logger.debug(f"Failed to parse article date '{pub_date}': {e}")
                                article_date_str = ""

                            # Filter by date range
                            if article_date_str and start_date <= article_date_str <= end_date:
                                article = {
                                    "title": title,
                                    "url": link,
                                    "description": description,
                                    "published_at": pub_date,
                                    "date": article_date_str,
                                    "source": "ECONOMIC_TIMES",
                                    "feed_url": feed_url,
                                    "scraped_at": datetime.now().isoformat(),
                                }

                                articles.append(article)

                                with output_file.open("a") as f:
                                    f.write(json.dumps(article) + "\n")

                        except Exception as e:
                            logger.error(f"Error parsing ET RSS item: {e}")
                            continue

                    logger.info(f"Scraped {len(items)} items from ET feed")

            except Exception as e:
                logger.error(f"Error scraping ET RSS feed {feed_url}: {e}")
                self.stats["errors"] += 1

        self.stats["economic_times"] = len(articles)
        self.stats["total_articles"] += len(articles)

        self.progress["economic_times_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped {len(articles)} Economic Times articles")

    async def scrape_business_standard(self, start_date: str, end_date: str):
        """
        Scrape Business Standard news

        Strategy: Use RSS feeds for markets, economy, companies, and top stories
        """
        logger.info("Scraping Business Standard...")

        if self.progress.get("business_standard_done"):
            logger.info("Business Standard already scraped, skipping")
            return

        output_file = self.output_dir / "business_standard_articles.jsonl"

        rss_feeds = [
            "https://www.business-standard.com/rss/home_page_top_stories.rss",
            "https://www.business-standard.com/rss/markets-106.rss",
            "https://www.business-standard.com/rss/economy-102.rss",
            "https://www.business-standard.com/rss/companies-101.rss",
        ]

        articles = []

        for feed_url in rss_feeds:
            try:
                await self._rate_limit()

                async with self.session.get(feed_url) as response:
                    if response.status != 200:
                        logger.warning(f"BS RSS feed {feed_url} returned {response.status}")
                        continue

                    xml_content = await response.text()
                    soup = BeautifulSoup(xml_content, 'xml')

                    items = soup.find_all('item')

                    for item in items:
                        try:
                            title = item.find('title').text.strip() if item.find('title') else ""
                            link = item.find('link').text.strip() if item.find('link') else ""
                            pub_date = item.find('pubDate').text.strip() if item.find('pubDate') else ""
                            description = item.find('description').text.strip() if item.find('description') else ""

                            # Parse date — try multiple formats
                            article_date_str = ""
                            for fmt in ["%a, %d %b %Y %H:%M:%S %z", "%Y-%m-%dT%H:%M:%S%z", "%a, %d %b %Y %H:%M:%S GMT"]:
                                try:
                                    article_date = datetime.strptime(pub_date, fmt)
                                    article_date_str = article_date.strftime("%Y-%m-%d")
                                    break
                                except ValueError:
                                    continue

                            if not article_date_str:
                                logger.debug(f"Failed to parse BS article date '{pub_date}'")

                            # Filter by date range
                            if article_date_str and start_date <= article_date_str <= end_date:
                                article = {
                                    "title": title,
                                    "url": link,
                                    "description": description,
                                    "published_at": pub_date,
                                    "date": article_date_str,
                                    "source": "BUSINESS_STANDARD",
                                    "feed_url": feed_url,
                                    "scraped_at": datetime.now().isoformat(),
                                }

                                articles.append(article)

                                with output_file.open("a") as f:
                                    f.write(json.dumps(article) + "\n")

                        except Exception as e:
                            logger.error(f"Error parsing BS RSS item: {e}")
                            continue

                    logger.info(f"Scraped {len(items)} items from {feed_url.split('/')[-1]}")

            except Exception as e:
                logger.error(f"Error scraping BS RSS feed {feed_url}: {e}")
                self.stats["errors"] += 1

        self.stats["business_standard"] = len(articles)
        self.stats["total_articles"] += len(articles)

        self.progress["business_standard_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped {len(articles)} Business Standard articles")

    async def scrape_mint(self, start_date: str, end_date: str):
        """
        Scrape Mint/LiveMint news

        Strategy: Use RSS feeds for markets, companies, economy, and money
        """
        logger.info("Scraping Mint/LiveMint...")

        if self.progress.get("mint_done"):
            logger.info("Mint already scraped, skipping")
            return

        output_file = self.output_dir / "mint_articles.jsonl"

        rss_feeds = [
            "https://www.livemint.com/rss/markets",
            "https://www.livemint.com/rss/companies",
            "https://www.livemint.com/rss/economy",
            "https://www.livemint.com/rss/money",
        ]

        articles = []

        for feed_url in rss_feeds:
            try:
                await self._rate_limit()

                async with self.session.get(feed_url) as response:
                    if response.status != 200:
                        logger.warning(f"Mint RSS feed {feed_url} returned {response.status}")
                        continue

                    xml_content = await response.text()
                    soup = BeautifulSoup(xml_content, 'xml')

                    items = soup.find_all('item')

                    for item in items:
                        try:
                            title = item.find('title').text.strip() if item.find('title') else ""
                            link = item.find('link').text.strip() if item.find('link') else ""
                            pub_date = item.find('pubDate').text.strip() if item.find('pubDate') else ""
                            description = item.find('description').text.strip() if item.find('description') else ""

                            # Parse date — try multiple formats
                            article_date_str = ""
                            for fmt in ["%a, %d %b %Y %H:%M:%S %z", "%Y-%m-%dT%H:%M:%S%z", "%a, %d %b %Y %H:%M:%S GMT"]:
                                try:
                                    article_date = datetime.strptime(pub_date, fmt)
                                    article_date_str = article_date.strftime("%Y-%m-%d")
                                    break
                                except ValueError:
                                    continue

                            if not article_date_str:
                                logger.debug(f"Failed to parse Mint article date '{pub_date}'")

                            # Filter by date range
                            if article_date_str and start_date <= article_date_str <= end_date:
                                article = {
                                    "title": title,
                                    "url": link,
                                    "description": description,
                                    "published_at": pub_date,
                                    "date": article_date_str,
                                    "source": "MINT",
                                    "feed_url": feed_url,
                                    "scraped_at": datetime.now().isoformat(),
                                }

                                articles.append(article)

                                with output_file.open("a") as f:
                                    f.write(json.dumps(article) + "\n")

                        except Exception as e:
                            logger.error(f"Error parsing Mint RSS item: {e}")
                            continue

                    logger.info(f"Scraped {len(items)} items from {feed_url.split('/')[-1]}")

            except Exception as e:
                logger.error(f"Error scraping Mint RSS feed {feed_url}: {e}")
                self.stats["errors"] += 1

        self.stats["mint"] = len(articles)
        self.stats["total_articles"] += len(articles)

        self.progress["mint_done"] = True
        self._save_progress()

        logger.info(f"✅ Scraped {len(articles)} Mint articles")

    # Helper methods

    async def _rate_limit(self):
        """Enforce rate limiting"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - elapsed)
        self.last_request_time = time.time()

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
async def scrape_news(
    start_date: str = "2024-01-01",
    end_date: Optional[str] = None,
    sources: Optional[List[str]] = None,
    output_dir: str = "ingestion/data/news",
):
    """
    Convenience function to scrape news

    Usage:
        await scrape_news("2024-01-01", "2024-12-31", ["moneycontrol", "economic_times"])
    """
    scraper = NewsArchiveScraper(output_dir=output_dir)
    await scraper.scrape_all(start_date, end_date, sources)
    return scraper.stats


if __name__ == "__main__":
    # Test scraping
    import sys
    logging.basicConfig(level=logging.INFO)

    asyncio.run(scrape_news("2024-02-01", "2024-02-22"))
