"""
Unified Search Service
======================
Aggregates search results from multiple sources:
- News (market news)
- Vault (personal documents)
- Market data (stocks, instruments)
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import time

logger = logging.getLogger(__name__)


class SearchService:
    """Unified search across news, vault, and market data."""
    
    def __init__(self):
        self.max_results_per_source = 5
        self.max_total_results = 20
    
    async def search(
        self, 
        query: str, 
        uid: Optional[str] = None,
        sources: Optional[List[str]] = None,
        semantic: bool = False,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 10,
    ) -> Dict[str, Any]:
        """
        Perform unified search across multiple sources.
        
        Args:
            query: Search query string
            uid: User ID (required for vault search)
            sources: List of sources to search ('news', 'vault', 'market'). 
                    If None, searches all available sources.
        
        Returns:
            {
                "query": str,
                "timestamp": str,
                "results": {
                    "news": [...],
                    "vault": [...],
                    "market": [...]
                },
                "summary": {
                    "total": int,
                    "news_count": int,
                    "vault_count": int,
                    "market_count": int
                }
            }
        """
        start_time = time.perf_counter()
        if not query or not query.strip():
            return {
                "query": query,
                "timestamp": datetime.utcnow().isoformat(),
                "results": {"news": [], "vault": [], "market": []},
                "summary": {
                    "total": 0,
                    "news_count": 0,
                    "vault_count": 0,
                    "market_count": 0,
                    "semantic_enabled": semantic,
                    "filters_applied": filters or {},
                }
            }
        
        # Determine which sources to search
        search_sources = sources or ["news", "vault", "market"]
        
        results = {
            "news": [],
            "vault": [],
            "market": []
        }
        
        counts = {
            "news_count": 0,
            "vault_count": 0,
            "market_count": 0
        }
        
        # Search news
        if "news" in search_sources:
            try:
                from services.news_market_service import news_market_service
                news_results = news_market_service.search_news(query)
                results["news"] = news_results[:self.max_results_per_source]
                counts["news_count"] = len(results["news"])
            except Exception as e:
                logger.warning(f"News search failed: {e}")
        
        # Search vault documents
        if "vault" in search_sources and uid:
            try:
                vault_results = await self._search_vault_documents(
                    uid=uid,
                    query=query,
                    semantic=semantic,
                    filters=filters,
                    top_k=top_k,
                )
                results["vault"] = vault_results[:self.max_results_per_source]
                counts["vault_count"] = len(results["vault"])
            except Exception as e:
                logger.warning(f"Vault search failed: {e}")
        
        # Search market instruments
        if "market" in search_sources:
            try:
                market_results = self._search_market_instruments(query)
                results["market"] = market_results[:self.max_results_per_source]
                counts["market_count"] = len(results["market"])
            except Exception as e:
                logger.warning(f"Market search failed: {e}")
        
        total_count = counts["news_count"] + counts["vault_count"] + counts["market_count"]
        latency_ms = int((time.perf_counter() - start_time) * 1000)

        try:
            from services.search_analytics_service import search_analytics_service

            search_analytics_service.log_search(
                query=query,
                uid=uid,
                semantic=semantic,
                counts=counts,
                latency_ms=latency_ms,
                filters=filters or {},
            )
        except Exception as exc:
            logger.debug("Search analytics logging failed: %s", exc)
        
        return {
            "query": query,
            "timestamp": datetime.utcnow().isoformat(),
            "results": results,
            "summary": {
                "total": total_count,
                **counts,
                "semantic_enabled": semantic,
                "filters_applied": filters or {},
                "latency_ms": latency_ms,
            }
        }
    
    def _search_market_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Search market instruments (stocks, indices, commodities)."""
        try:
            from services.free_market_service import free_market_service
            results = free_market_service.search_instruments(query)
            return results
        except Exception as e:
            logger.debug(f"Market instrument search failed: {e}")
            return []

    async def _search_vault_documents(
        self,
        uid: str,
        query: str,
        semantic: bool,
        filters: Optional[Dict[str, Any]],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        if semantic:
            from services.hybrid_search_service import hybrid_search_service

            return await hybrid_search_service.hybrid_search_vault(
                query=query,
                uid=uid,
                top_k=max(1, min(top_k, 50)),
                filters=filters or {},
            )

        from services.document_vault_service import document_vault_service

        docs = document_vault_service.search_documents(uid, query)
        return docs[:max(1, min(top_k, 50))]


# Singleton instance
search_service = SearchService()
