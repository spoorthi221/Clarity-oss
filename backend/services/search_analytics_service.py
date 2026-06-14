import logging
from datetime import datetime
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class SearchAnalyticsService:
    """
    Lightweight analytics logger for search quality tuning.

    Phase 2 scope:
    - Log search requests and outcome counts
    - Record source-level latency
    - Track result click events (future ranking signal)
    """

    def log_search(
        self,
        *,
        query: str,
        uid: Optional[str],
        semantic: bool,
        counts: Dict[str, int],
        latency_ms: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload = {
            "event": "search_executed",
            "timestamp": datetime.utcnow().isoformat(),
            "query": query,
            "uid_present": bool(uid),
            "semantic": semantic,
            "counts": counts,
            "latency_ms": latency_ms,
            "filters": filters or {},
        }
        logger.info("search_analytics=%s", payload)

    def log_result_click(
        self,
        *,
        query: str,
        result_id: str,
        source: str,
        uid: Optional[str],
    ) -> None:
        payload = {
            "event": "search_result_clicked",
            "timestamp": datetime.utcnow().isoformat(),
            "query": query,
            "result_id": result_id,
            "source": source,
            "uid_present": bool(uid),
        }
        logger.info("search_analytics=%s", payload)


search_analytics_service = SearchAnalyticsService()
