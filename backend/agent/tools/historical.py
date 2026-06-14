"""
Historical Context Tool v2.0 — Pattern Database + RAG + Market Data + Curated Reference
=================================================================================
Priority chain:
  1. Pattern Database (in-memory pandas — 10yr NIFTY/BankNifty with regime tagging)
  2. RAG Knowledge Base (Pinecone semantic search)
  3. Market service historical OHLCV (Yahoo)
  4. Curated reference data (hardcoded fallback)
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import re
import logging

logger = logging.getLogger(__name__)

# Import Pattern Database (in-memory pandas)
try:
    from services.historical_db import historical_db
    PATTERN_DB_AVAILABLE = historical_db.is_loaded
except Exception as e:
    PATTERN_DB_AVAILABLE = False
    historical_db = None
    logger.warning(f"Historical Pattern DB not available: {e}")

# Import RAG for knowledge-base lookups
try:
    from .rag import RAGTool as _rag
    RAG_AVAILABLE = True
except Exception as e:
    RAG_AVAILABLE = False
    _rag = None
    logger.warning(f"RAG not available for historical tool: {e}")

# Import market service for historical OHLCV
try:
    from services.kite_market_service import kite_market_service
except ImportError:
    kite_market_service = None


# ---------------------------------------------------------------------------
# Curated reference data — LAST fallback only.
# ---------------------------------------------------------------------------
REFERENCE_DATA = {
    "rbi_policy": {
        "title": "RBI Monetary Policy — Historical Reactions (NSE data)",
        "patterns": [
            {"date": "2023-04-06", "action": "Surprise pause at 6.50%", "nifty_move": "+1.4%", "bank_nifty_move": "+2.1%"},
            {"date": "2023-02-08", "action": "25bps hike to 6.50%", "nifty_move": "-0.3%", "bank_nifty_move": "-0.6%"},
            {"date": "2022-09-30", "action": "50bps hike to 5.90%", "nifty_move": "-0.1%", "bank_nifty_move": "+0.2%"},
            {"date": "2020-03-27", "action": "Emergency 75bps cut to 4.40%", "nifty_move": "+3.6%", "bank_nifty_move": "+5.2%"},
            {"date": "2019-06-06", "action": "25bps cut to 5.75%", "nifty_move": "+0.8%", "bank_nifty_move": "+1.1%"},
        ],
        "insight": "Surprise decisions cause 2-5x larger moves than expected ones. Commentary matters more than the rate itself.",
    },
    "correction": {
        "title": "NIFTY Corrections >10% Since 2005",
        "patterns": [
            {"period": "Mar 2020", "drawdown": "-38%", "cause": "COVID-19", "recovery_months": 8},
            {"period": "Feb-Mar 2018", "drawdown": "-11%", "cause": "LTCG tax + global vol", "recovery_months": 5},
            {"period": "Jan-Feb 2016", "drawdown": "-13%", "cause": "China devaluation, crude crash", "recovery_months": 6},
            {"period": "2015 Aug", "drawdown": "-12%", "cause": "China meltdown", "recovery_months": 4},
            {"period": "2011 H2", "drawdown": "-25%", "cause": "Euro crisis + INR crash", "recovery_months": 18},
            {"period": "2008-2009", "drawdown": "-60%", "cause": "Global financial crisis", "recovery_months": 36},
        ],
        "insight": "Every correction >10% since 2005 has been fully recovered. Median recovery: 6 months.",
    },
    "election": {
        "title": "Indian General Election Market Impact",
        "patterns": [
            {"year": 2024, "pre_election": "Range-bound with VIX spike", "result_day": "+3.3% gap-up (mandate)", "next_3m": "Consolidation"},
            {"year": 2019, "pre_election": "Cautious rally", "result_day": "+3.5% gap-up", "next_3m": "+6%"},
            {"year": 2014, "pre_election": "Strong Modi-wave rally", "result_day": "+2% gap-up (ATH)", "next_3m": "Consolidation then rally"},
            {"year": 2009, "pre_election": "Weak (GFC recovery)", "result_day": "+17% upper circuit (!)", "next_3m": "+25%"},
        ],
        "insight": "Resolution of uncertainty is bullish regardless of winner. VIX typically drops 30-40% post-results.",
    },
    "earnings": {
        "title": "Earnings Season Patterns — Large-cap Reactions",
        "insight": "Guidance + commentary drive 70% of post-result move. Beat alone is not enough if outlook weakens.",
    },
    "global_crisis": {
        "title": "Global Crises — India Impact",
        "insight": "India initially falls with global markets but recovers faster due to domestic consumption. FII outflows peak in month 1-2, DII + retail absorb selling.",
    },
    "sector_rally": {
        "title": "Sector Rotation in India",
        "insight": "Major sector rallies last 6-18 months. IT peaked 2021, Banking led 2023, PSU/Defence led 2024. Chasing momentum after 60%+ rally historically disappointing.",
    },
}


# ---------------------------------------------------------------------------
# Pattern detection — route to the right query function
# ---------------------------------------------------------------------------

# Patterns that indicate user wants a pattern DB query
_PATTERN_QUERY_PATTERNS = [
    r"(?:last|previous)\s+(?:\d+\s+)?time",         # "last time", "last 5 times"
    r"(?:how\s+many|how\s+often)\s+(?:times?|days?)", # "how many times"
    r"(?:fell|dropped?|crashed?|declined?|down).*?(\d+)",  # "fell 2%"
    r"(?:rose|rallied|gained|up).*?(\d+)",            # "rose 3%"
    r"what\s+happen(?:ed|s)\s+(?:after|when|next)",  # "what happened after"
    r"(?:history|historical)\s+of\s+(?:crash|fall|correction|rally)", # "history of crashes"
    r"(?:correction|drawdown|bear\s+market)",         # drawdown queries
    r"(?:regime|bull|bear)\s+(?:market|phase|period)", # regime queries
    r"(?:gap\s+(?:up|down))",                          # gap queries
    r"(?:big\s+(?:fall|drop|crash|rally|gain))",       # big move queries
]

_EVENT_TYPE_MAP = {
    "rbi": "rbi_policy", "repo": "rbi_policy", "rate cut": "rbi_policy",
    "rate hike": "rbi_policy", "mpc": "rbi_policy", "monetary": "rbi_policy",
    "election": "election", "budget": "budget",
    "crash": "crash", "circuit": "crash",
    "rally": "rally", "bull": "rally",
    "global": "global", "trump": "global", "tariff": "global",
    "war": "global", "oil": "global",
    "fii": "fii_dii", "dii": "fii_dii",
}


def _is_pattern_query(query: str) -> bool:
    """Detect if query should be routed to the Pattern DB."""
    q = query.lower()
    return any(re.search(p, q) for p in _PATTERN_QUERY_PATTERNS)


def _extract_pattern_condition(query: str) -> str:
    """Extract a machine-readable condition from natural language."""
    q = query.lower()

    # "fell/dropped/down X%"
    fell_match = re.search(r"(?:fell?|drop|crash|decline|down).*?(\d+\.?\d*)\s*%?", q)
    if fell_match:
        return f"fell {fell_match.group(1)}"

    # "rose/up X%"
    rose_match = re.search(r"(?:rose|rise|rally|gain|up).*?(\d+\.?\d*)\s*%?", q)
    if rose_match:
        return f"rose {rose_match.group(1)}"

    # "gap down/up"
    if "gap down" in q:
        pct = re.search(r"(\d+\.?\d*)", q)
        return f"gap down {pct.group(1) if pct else '1'}"
    if "gap up" in q:
        pct = re.search(r"(\d+\.?\d*)", q)
        return f"gap up {pct.group(1) if pct else '1'}"

    # "correction" / "drawdown"
    if "correction" in q or "drawdown" in q or "bear" in q:
        return "fell 2"

    # "big fall" / "crash"
    if "crash" in q or "big fall" in q or "big drop" in q:
        return "fell 3"

    return q


def _detect_event_type(query: str) -> Optional[str]:
    """Map query keywords to curated event types."""
    q = query.lower()
    for keyword, event_type in _EVENT_TYPE_MAP.items():
        if keyword in q:
            return event_type
    return None


class GetHistoricalContextInput(BaseModel):
    """Input for historical context"""
    event_type: str = Field(description="Type of event: 'rbi_policy', 'earnings', 'election', 'global_crisis', 'sector_rally', 'correction', or any freeform topic")
    specific_query: Optional[str] = Field(default=None, description="Specific aspect to focus on (e.g., 'IT sector 2020-2021', 'how long did COVID recovery take', 'last time NIFTY fell 2%')")


class GetHistoricalContextTool(BaseTool):
    """
    📜 HISTORICAL CONTEXT v2.0 — Pattern DB + RAG + Kite + curated reference

    NEW: Queries the 10-year pattern database for structured data:
    "Last 7 times NIFTY fell >2%, market was positive 20 days later in 68% of cases."

    Also searches Pinecone RAG, augments with Kite OHLCV, and falls back to curated reference.
    """

    name: str = "get_historical_context"
    description: str = (
        "Historical pattern analysis for Indian market events — crashes, RBI policy changes, "
        "elections, corrections. Returns what happened and forward returns. "
        "Not for live prices or current news."
    )

    args_schema: Type[BaseModel] = GetHistoricalContextInput

    def _run(self, event_type: str, specific_query: Optional[str] = None) -> str:
        """Get historical context — Pattern DB first, RAG second, Kite third, reference fallback."""
        try:
            full_query = f"{event_type} {specific_query or ''}".strip()
            result = {
                "event_type": event_type,
                "specific_query": specific_query,
                "sources_used": [],
                "pattern_analysis": None,
                "event_analysis": None,
                "rag_results": None,
                "kite_historical": None,
                "reference_data": None,
            }

            # ---- 1. Pattern Database (THE MOAT) ----
            if PATTERN_DB_AVAILABLE and historical_db:
                db_used = False

                # Route A: Pattern query ("last time fell 2%", "how many big drops")
                if _is_pattern_query(full_query):
                    condition = _extract_pattern_condition(full_query)
                    index = "banknifty" if "bank" in full_query.lower() else "nifty"
                    pattern_result = historical_db.find_similar_days(
                        condition=condition,
                        index=index,
                        limit=15,
                    )
                    if pattern_result.get("status") == "success":
                        result["pattern_analysis"] = pattern_result
                        result["sources_used"].append("pattern_database_10yr")
                        db_used = True

                # Route B: Event type query ("what happened after RBI rate cut")
                detected_event = _detect_event_type(full_query)
                if detected_event:
                    event_result = historical_db.what_happened_after(
                        event_type=detected_event,
                        forward_days=20,
                    )
                    if event_result.get("status") == "success":
                        result["event_analysis"] = event_result
                        if "pattern_database_10yr" not in result["sources_used"]:
                            result["sources_used"].append("pattern_database_10yr")
                        db_used = True

                # Route C: Correction/drawdown query
                if any(w in full_query.lower() for w in ["correction", "drawdown", "bear market", "crash history"]):
                    threshold = 10.0
                    pct_match = re.search(r"(\d+\.?\d*)\s*%", full_query)
                    if pct_match:
                        threshold = float(pct_match.group(1))
                    dd_result = historical_db.drawdown_history(threshold_pct=threshold)
                    if dd_result.get("status") == "success":
                        result["pattern_analysis"] = dd_result
                        if "pattern_database_10yr" not in result["sources_used"]:
                            result["sources_used"].append("pattern_database_10yr")
                        db_used = True

                # Route D: Regime query
                if any(w in full_query.lower() for w in ["regime", "bull market", "bear market", "volatile"]):
                    regime_result = historical_db.regime_stats()
                    if regime_result.get("status") == "success":
                        if result.get("pattern_analysis"):
                            result["regime_context"] = regime_result
                        else:
                            result["pattern_analysis"] = regime_result
                        if "pattern_database_10yr" not in result["sources_used"]:
                            result["sources_used"].append("pattern_database_10yr")
                        db_used = True

                # Always add current snapshot for context
                if db_used:
                    result["current_context"] = historical_db.get_current_snapshot()

            # ---- 2. Search RAG knowledge base ----
            if RAG_AVAILABLE and _rag:
                rag_query = f"{event_type} {specific_query or ''} Indian market historical".strip()
                logger.info(f"Historical tool: querying RAG for '{rag_query}'")
                rag_raw = _rag._run(query=rag_query, top_k=3)
                try:
                    rag_data = json.loads(rag_raw)
                    if rag_data.get("status") == "success" and rag_data.get("results"):
                        result["rag_results"] = rag_data["results"]
                        result["sources_used"].append("pinecone_knowledge_base")
                except json.JSONDecodeError:
                    pass

            # ---- 3. Try market service historical OHLCV if relevant ----
            if kite_market_service:
                tickers_to_check = ["NIFTY", "SENSEX", "BANKNIFTY"]
                query_text = full_query.upper()
                for ticker in tickers_to_check:
                    if ticker in query_text:
                        hist = kite_market_service.get_historical_data(ticker)
                        if hist:
                            result["kite_historical"] = {
                                "ticker": ticker,
                                "data_points": len(hist),
                                "sample": hist[:5],
                            }
                            result["sources_used"].append("market_historical")
                            break

            # ---- 4. Fallback: curated reference data ----
            event_lower = event_type.lower().replace(" ", "_").replace("-", "_")
            matched_ref = None
            for key in REFERENCE_DATA:
                if key in event_lower or event_lower in key:
                    matched_ref = REFERENCE_DATA[key]
                    break

            if matched_ref:
                result["reference_data"] = matched_ref
                if "curated_reference" not in result["sources_used"]:
                    result["sources_used"].append("curated_reference")

            # ---- 5. If nothing found at all ----
            if not any([result["pattern_analysis"], result["event_analysis"],
                       result["rag_results"], result["kite_historical"], result["reference_data"]]):
                result["message"] = (
                    f"No historical data found for '{event_type}'. "
                    "Try a more specific query or use search_knowledge_base directly."
                )
                result["available_reference_topics"] = list(REFERENCE_DATA.keys())

            return json.dumps(result, indent=2, default=str)

        except Exception as e:
            logger.error(f"Historical context error: {e}", exc_info=True)
            return json.dumps({
                "error": str(e),
                "event_type": event_type,
                "suggestion": "Try search_knowledge_base or web_search as alternatives."
            }, indent=2)

    async def _arun(self, event_type: str, specific_query: Optional[str] = None) -> str:
        return self._run(event_type, specific_query)
