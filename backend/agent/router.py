"""
Clarity Agent Router v2
=======================
Lightweight regex router — no LLM needed for routing decisions.

Routes:
  "vault"  → Vault Sonnet agent (10 tools, personal finance CFO)
  "market" → Market Sonnet agent (12 tools, India market intelligence)
"""
import re
import logging
from typing import Literal

logger = logging.getLogger(__name__)

VAULT_SIGNALS = frozenset({
    "my document", "my vault", "upload", "form 16", "form 26as",
    "form 16a", "itr", "tax readiness", "80c", "80d", "24b",
    "net worth", "insurance policy", "insurance expiry", "insurance expired",
    "anomaly", "anomalies", "financial calendar", "remind me",
    "my salary", "reconcile", "deduction", "my finances",
    "vault", "my epf", "my pf", "my pan card", "my pan number", "my aadhaar",
    "compare fy", "compare year", "goal tracking", "itr prefill",
    "family finance", "expense categor", "my expenses",
    "what should i upload",
    "delete document", "delete my", "tag this", "my bank statement",
})

# When both vault and market signals are present, prefer market.
# Use word boundaries to avoid "nse" matching inside "expense", etc.
MARKET_OVERRIDE_SIGNALS = frozenset({
    "nifty", "sensex", "banknifty", "nse", "bse",
    "stock", "share price", "market", "index",
    "ipo", "fii", "dii", "circuit",
})


def _has_signal(q: str, signals: frozenset) -> bool:
    """Check if any signal from the frozenset appears in q with word-boundary protection."""
    for signal in signals:
        if re.search(r'\b' + re.escape(signal) + r'\b', q):
            return True
    return False


def route(query: str, has_vault_session: bool) -> Literal["vault", "market"]:
    """
    Route a query to the correct agent path.

    Args:
        query: The user's message.
        has_vault_session: True if the user is authenticated and has vault access.

    Returns:
        "vault" | "market"
    """
    q = query.lower().strip()

    if has_vault_session and _has_signal(q, VAULT_SIGNALS):
        # Market override: if the query also mentions market-specific entities,
        # route to market (it can answer both market and basic doc questions).
        if _has_signal(q, MARKET_OVERRIDE_SIGNALS):
            logger.debug("[router] market ← cross-domain override: %r", q)
            return "market"
        logger.debug("[router] vault ← vault signal matched: %r", q)
        return "vault"

    logger.debug("[router] market ← default: %r", q)
    return "market"
