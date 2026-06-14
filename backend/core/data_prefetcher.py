"""
Data Prefetcher for Clarity V2
Fetches all potentially needed data in parallel
Reduces latency by running all API calls concurrently
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime

from .types import QueryRoute, PrefetchedData

logger = logging.getLogger(__name__)


class DataPrefetcher:
    """
    Fetches data in parallel based on QueryRoute

    Design philosophy:
    - Fetch everything we might need upfront
    - Run all fetches in parallel (asyncio.gather)
    - Graceful degradation on failures
    - Fast timeouts (better partial data than slow response)
    """

    def __init__(self):
        # Import services lazily to avoid circular dependencies
        self.market_service = None
        self.news_service = None
        self.events_service = None
        self.rag_service = None

        # Timeouts (in seconds)
        self.timeouts = {
            "market": 2.0,
            "news": 3.0,
            "events": 2.0,
            "rag": 4.0,
        }

    def _init_services(self):
        """Lazy initialization of services"""
        if self.market_service is None:
            try:
                from services.free_market_service import free_market_service
                self.market_service = free_market_service
            except Exception as e:
                logger.warning(f"Market service not available: {e}")

        if self.news_service is None:
            try:
                from services.news_market_service import news_market_service
                self.news_service = news_market_service
            except Exception as e:
                logger.warning(f"News service not available: {e}")

        if self.events_service is None:
            try:
                from services.live_event_monitor import live_event_monitor
                self.events_service = live_event_monitor
            except Exception as e:
                logger.warning(f"Events service not available: {e}")

    async def fetch_all(
        self,
        query: str,
        query_route: QueryRoute,
    ) -> PrefetchedData:
        """
        Fetch all data needed for this query in parallel

        Args:
            query: User's query
            query_route: Routing information from classifier

        Returns:
            PrefetchedData with all fetched information
        """

        self._init_services()

        # Build list of fetch tasks
        tasks = {}

        # Always fetch market snapshot (unless casual query)
        if query_route.needs_market_data:
            tasks["market"] = self._fetch_market_snapshot()

        # Conditionally fetch news
        if query_route.needs_news:
            tasks["news"] = self._fetch_news(query, query_route)

        # Conditionally fetch events (during market hours)
        if self._is_market_hours():
            tasks["events"] = self._fetch_events()

        # Conditionally fetch RAG results
        if query_route.needs_rag or query_route.needs_historical:
            tasks["rag"] = self._fetch_rag(query)

        # Fetch company data if symbols detected
        if query_route.detected_symbols:
            tasks["company"] = self._fetch_company_data(query_route.detected_symbols)

        logger.info(f"Prefetching {len(tasks)} data sources in parallel: {list(tasks.keys())}")

        # Run all fetches in parallel with timeout protection
        results = await asyncio.gather(
            *tasks.values(),
            return_exceptions=True,
        )

        # Build PrefetchedData from results
        prefetched = PrefetchedData()
        fetch_errors = {}

        for task_name, result in zip(tasks.keys(), results):
            if isinstance(result, Exception):
                logger.warning(f"Prefetch failed for {task_name}: {result}")
                fetch_errors[task_name] = str(result)
            else:
                # Store result in appropriate field
                if task_name == "market":
                    prefetched.market_snapshot = result
                elif task_name == "news":
                    prefetched.recent_news = result
                elif task_name == "events":
                    prefetched.live_events = result
                elif task_name == "rag":
                    prefetched.rag_results = result
                elif task_name == "company":
                    prefetched.company_data = result

        prefetched.fetch_errors = fetch_errors

        logger.info(f"Prefetch complete: {prefetched.get_summary()}")

        return prefetched

    # Individual fetch methods

    async def _fetch_market_snapshot(self) -> Optional[Dict[str, Any]]:
        """Fetch market snapshot (Nifty, Sensex, Bank Nifty)"""
        if not self.market_service:
            return None

        try:
            # Wrap in timeout
            async with asyncio.timeout(self.timeouts["market"]):
                data = self.market_service.get_index_data()
                return data
        except asyncio.TimeoutError:
            logger.warning("Market snapshot fetch timed out")
            return None
        except Exception as e:
            logger.error(f"Market snapshot fetch error: {e}")
            return None

    async def _fetch_news(
        self,
        query: str,
        query_route: QueryRoute,
    ) -> Optional[List[Dict[str, Any]]]:
        """Fetch recent market news"""
        if not self.news_service:
            return None

        try:
            async with asyncio.timeout(self.timeouts["news"]):
                # Get cached news first (fast)
                news = self.news_service.get_latest_news(limit=10)

                # If query mentions specific symbols, filter
                if query_route.detected_symbols:
                    # Try to get symbol-specific news
                    symbol_news = []
                    for symbol in query_route.detected_symbols[:3]:  # Max 3 symbols
                        symbol_specific = self.news_service.search_news(symbol)
                        if symbol_specific:
                            symbol_news.extend(symbol_specific[:5])

                    if symbol_news:
                        news = symbol_news

                return news if news else None
        except asyncio.TimeoutError:
            logger.warning("News fetch timed out")
            return None
        except Exception as e:
            logger.error(f"News fetch error: {e}")
            return None

    async def _fetch_events(self) -> Optional[List[Dict[str, Any]]]:
        """Fetch live market events"""
        if not self.events_service:
            return None

        try:
            async with asyncio.timeout(self.timeouts["events"]):
                # Get latest events from event monitor
                from services.live_event_monitor import EventSeverity

                events = self.events_service.get_latest_events(
                    min_severity=EventSeverity.MODERATE,
                    limit=5,
                )

                return events if events else None
        except asyncio.TimeoutError:
            logger.warning("Events fetch timed out")
            return None
        except Exception as e:
            logger.error(f"Events fetch error: {e}")
            return None

    async def _fetch_rag(self, query: str) -> Optional[List[Dict[str, Any]]]:
        """Fetch relevant documents from RAG"""
        # TODO: Implement RAG retrieval when Pinecone is set up
        # For now, return None
        logger.debug("RAG fetch not yet implemented")
        return None

    async def _fetch_company_data(
        self,
        symbols: List[str],
    ) -> Optional[Dict[str, Any]]:
        """Fetch company-specific data for detected symbols"""
        # TODO: Implement company data fetching
        # Would fetch: fundamentals, shareholding, insider trading, etc.
        logger.debug(f"Company data fetch not yet implemented for: {symbols}")
        return None

    def _is_market_hours(self) -> bool:
        """Check if currently in market hours (9:15 AM - 3:30 PM IST)"""
        from datetime import timezone, timedelta

        ist = timezone(timedelta(hours=5, minutes=30))
        now = datetime.now(ist)

        # Weekend check
        if now.weekday() >= 5:
            return False

        # Time check
        market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
        market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)

        return market_open <= now <= market_close


# Singleton instance
_prefetcher_instance: Optional[DataPrefetcher] = None

def get_prefetcher() -> DataPrefetcher:
    """Get singleton prefetcher instance"""
    global _prefetcher_instance

    if _prefetcher_instance is None:
        _prefetcher_instance = DataPrefetcher()

    return _prefetcher_instance
