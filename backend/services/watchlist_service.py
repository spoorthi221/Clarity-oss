"""
Watchlist Service
In-memory watchlist management (max 20 stocks per user).
Uses localStorage-sync on frontend and in-memory on backend.
"""

import logging
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class WatchlistService:
    """
    Simple in-memory watchlist (keyed by user_id).
    Max 20 stocks per user.
    """

    MAX_STOCKS = 20

    def __init__(self):
        # { user_id: [{ symbol, added_at }] }
        self._store: Dict[str, List[Dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def _uid(self, user_id: Optional[str]) -> str:
        return user_id or "default"

    def get_watchlist(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        uid = self._uid(user_id)
        with self._lock:
            items = self._store.get(uid, [])
        return {
            "user_id": uid,
            "stocks": items,
            "count": len(items),
            "max": self.MAX_STOCKS,
        }

    def add_stock(self, symbol: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        uid = self._uid(user_id)
        symbol = symbol.upper().strip()

        with self._lock:
            if uid not in self._store:
                self._store[uid] = []

            # Check limit
            if len(self._store[uid]) >= self.MAX_STOCKS:
                return {"error": f"Watchlist full ({self.MAX_STOCKS} max)", "success": False}

            # Check duplicate
            if any(s["symbol"] == symbol for s in self._store[uid]):
                return {"error": f"{symbol} already in watchlist", "success": False}

            self._store[uid].append({
                "symbol": symbol,
                "added_at": datetime.now().isoformat(),
            })

        return {"success": True, "symbol": symbol, "count": len(self._store[uid])}

    def remove_stock(self, symbol: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        uid = self._uid(user_id)
        symbol = symbol.upper().strip()

        with self._lock:
            if uid not in self._store:
                return {"error": "Watchlist not found", "success": False}

            before = len(self._store[uid])
            self._store[uid] = [s for s in self._store[uid] if s["symbol"] != symbol]
            removed = before - len(self._store[uid])

        return {"success": removed > 0, "removed": symbol, "count": len(self._store.get(uid, []))}


# Global singleton
watchlist_service = WatchlistService()
