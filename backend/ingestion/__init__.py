"""
Clarity Data Ingestion Pipeline
Scrape, process, embed, and index Indian market data
"""

from .scrapers.nse_scraper import NSEScraper
from .scrapers.news_scraper import NewsArchiveScraper

# TODO: Add these as they're built
# from .scrapers.regulatory_scraper import RegulatoryScraper

__all__ = [
    "NSEScraper",
    "NewsArchiveScraper",
]
