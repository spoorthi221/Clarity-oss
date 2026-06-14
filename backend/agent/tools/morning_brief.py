"""
Morning Brief Tool
Provides the AI agent access to the pre-market morning brief.
On-demand only — no background polling. 30-minute module-level cache
guards against repeated rapid calls when Redis is unavailable.
"""

from langchain.tools import BaseTool
from typing import Type
import json
import logging
import time as _time

logger = logging.getLogger(__name__)

# Module-level 30-minute cache (fallback when Redis is unavailable)
_brief_cache: dict = {"data": None, "fetched_at": 0.0}


class GetMorningBriefTool(BaseTool):
    """
    🌅 GET MORNING BRIEF
    
    What it does: Generates a comprehensive pre-market morning brief with:
    - FII/DII activity (institutional money flows)
    - Global cues (US/EU/Asia, GIFT Nifty, crude, gold, dollar)
    - Sector rotation (which sectors seeing inflows/outflows)
    - Key levels (NIFTY/BANKNIFTY support/resistance/pivot)
    - Market sentiment (VIX, PCR, advance/decline)
    - Economic calendar (upcoming events)
    
    When to use:
    - "Morning brief"
    - "Pre-market prep"
    - "What should I know before market opens?"
    - "FII DII data"
    - "Global cues today"
    - "Key levels for today"
    - "Market outlook"
    - Any question about the daily overview
    """
    
    name: str = "get_morning_brief"
    description: str = (
        "Pre-market daily brief: FII/DII flows, global cues, sector rotation, "
        "key NIFTY/BankNIFTY levels, sentiment, economic calendar. No input needed. "
        "Use when user asks about morning prep, overnight moves, or daily overview."
    )
    
    def _run(self, *args, **kwargs) -> str:
        """Generate morning brief (on-demand, 30-min module-level cache)"""
        # 30-minute module-level cache — guards against repeated rapid calls
        # when the Redis / in-memory caches inside morning_brief_service are cold.
        now = _time.time()
        if (
            _brief_cache["data"]
            and _brief_cache["fetched_at"]
            and (now - _brief_cache["fetched_at"]) < 1800
        ):
            logger.info(
                "[MorningBrief] Returning cached brief (age=%.0fs)",
                now - _brief_cache["fetched_at"],
            )
            return _brief_cache["data"]

        try:
            from services.morning_brief_service import morning_brief_service

            summary = morning_brief_service.get_brief_summary_text()

            # Update module-level cache on success
            _brief_cache["data"] = summary
            _brief_cache["fetched_at"] = _time.time()

            return summary

        except Exception as e:
            logger.error(f"Morning brief tool error: {e}")
            return json.dumps({
                "error": str(e),
                "suggestion": "Try asking specific questions about FII/DII, global cues, or key levels"
            })
    
    async def _arun(self, *args, **kwargs) -> str:
        return self._run(*args, **kwargs)
