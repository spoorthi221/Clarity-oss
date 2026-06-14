"""
Query Classifier v2.0 — Smart Tool Routing
============================================
Replaces keyword-count scoring with:
  - Phrase matching (multi-word patterns score higher)
  - Negative keywords (prevent misclassification)
  - Priority ordering (COMBO > SETUP > specific > CASUAL)
  - Combo detection (NEWS + DATA = COMBO)
  - 3 new types: MORNING_BRIEF, PORTFOLIO, COMBO
"""

import re
import logging
from enum import Enum
from typing import Dict, List, Any, Tuple, Optional

logger = logging.getLogger(__name__)


class QueryType(Enum):
    """Types of queries with different tool requirements"""
    DATA_QUERY = "data_query"          # Live market data
    NEWS_QUERY = "news"                # Latest news, "why did X happen"
    EDUCATION_QUERY = "education"      # "What is X?", concept explanations
    HISTORICAL_QUERY = "historical"    # "Last time...", pattern lookups
    SETUP_QUERY = "setup"              # "Should I buy...", trade setups
    CALCULATION_QUERY = "calculation"  # Probability/risk calculations
    MORNING_BRIEF = "morning_brief"    # Morning brief, overnight summary
    PORTFOLIO_QUERY = "portfolio"      # "My portfolio", "impact on my stocks"
    VAULT_QUERY = "vault"              # "Add to vault", document uploads, vault queries
    CLARITY_AI_QUERY = "clarity_ai"    # Personal finance CFO: manage docs, proactive advice, financial review
    COMBO = "combo"                    # Multi-tool: e.g. news + market_data
    CASUAL = "casual"                  # No tools needed (greetings, thanks)


# ============================================================================
# CLASSIFICATION RULES
# ============================================================================
# Each rule has:
#   phrases:   Multi-word patterns (score 3 each — highest priority)
#   keywords:  Single keywords (score 1 each)
#   negative:  Keywords that REDUCE score by 2 (prevents stealing queries)
#   tools:     Mandatory tools for this query type
#   priority:  Higher = checked first in tie-breaking

CLASSIFICATION_RULES = {
    QueryType.MORNING_BRIEF: {
        "phrases": [
            "morning brief", "market brief", "overnight summary",
            "pre market", "pre-market", "what happened overnight",
            "today's brief", "daily brief", "market summary today",
            "opening cues", "global cues", "overnight developments",
        ],
        "keywords": ["brief", "overnight", "pre-market", "premarket"],
        "negative": [],
        "tools": ["get_morning_brief"],
        "priority": 95,
        "confidence": 0.95,
        "reasoning": "Morning brief / pre-market summary query",
    },

    QueryType.CLARITY_AI_QUERY: {
        "phrases": [
            # Direct invocation
            "clarity ai", "hey clarity ai", "ask clarity ai",
            # Document management
            "delete document", "delete my document", "remove document",
            "remove from vault", "delete from vault",
            "update document", "edit document", "change document",
            "organize my documents", "organize vault", "manage my documents",
            "tag document", "tag this as",
            # Reminders
            "remind me", "set reminder", "create reminder", "don't let me forget",
            "set a reminder", "reminder for", "remind me to",
            # Financial review
            "review my finances", "financial review", "financial health",
            "how am i doing financially", "my financial situation",
            "financial summary", "money summary", "vault summary",
            "proactive advice", "financial advice",
            # Tax & ITR
            "itr readiness", "am i ready to file", "ready to file itr",
            "itr pre-fill", "itr prefill", "pre-fill itr",
            "check my taxes", "tax check", "tax summary",
            "80c status", "80c utilization", "deduction status",
            # Document requests
            "what documents do i have", "show my documents", "list my documents",
            "what's missing", "missing documents", "what should i upload",
            "what to upload next",
            # Anomaly detection
            "any issues", "any problems", "any discrepancies",
            "find mismatches", "check for errors", "anomaly",
            "salary mismatch", "epf mismatch", "tds mismatch",
            "any issues with my documents", "find mismatches in my documents",
            "check my documents for errors",
            # Financial calendar
            "financial calendar", "upcoming deadlines", "important dates",
            "when is my", "expiry dates", "maturity dates",
            "insurance expiry", "fd maturity", "emi due",
            # Goals
            "goal tracking", "am i on track", "financial goals",
            "goal progress", "how close am i",
            # Year comparison
            "compare years", "year over year", "year comparison",
            "vs last year", "compared to last year",
            "compare 20", "2023-24 vs", "2024-25 vs", "fy comparison",
            # Expenses
            "where is my money going", "spending breakdown",
            "expense categories", "categorize expenses",
            "how much am i spending",
            # Family
            "family finances", "family finance", "spouse insurance",
            "parent insurance", "family view",
            # Insurance
            "insurance check", "insurance review", "insurance coverage",
            "am i adequately insured", "insurance gap",
        ],
        "keywords": [
            "clarity ai", "delete", "remove", "organize",
            "financial health", "review", "manage",
            "anomaly", "calendar", "goals", "expenses",
            "reminder", "remind",
        ],
        "negative": ["market", "nifty", "sensex", "stock price", "news"],
        "tools": [
            "manage_vault_documents", "search_user_documents",
            "vault_intelligence", "upload_to_document_vault",
            "create_reminder",
        ],
        "priority": 93,
        "confidence": 0.95,
        "reasoning": "Clarity AI — personal finance CFO query (document management, financial review, proactive advice)",
    },

    QueryType.VAULT_QUERY: {
        "phrases": [
            "add to vault", "add to my vault", "add it to my vault",
            "upload to vault", "upload to my vault", "save to vault",
            "save to my vault", "store in vault", "put in vault",
            "add this to vault", "vault upload", "add document",
            "upload document", "save document", "my documents",
            "remind me to upload", "i'll upload later", "upload tomorrow",
            "remind me about document",
            "my vault", "document vault", "uploaded documents",
            "what documents", "search my documents", "find in my documents",
            "tds reconciliation", "reconcile tds", "tax readiness",
            "net worth", "insurance coverage", "total income",
        ],
        "keywords": ["vault", "upload", "document"],
        "negative": [],
        "tools": ["upload_to_document_vault", "search_user_documents", "vault_intelligence"],
        "priority": 92,
        "confidence": 0.95,
        "reasoning": "Vault / document upload or retrieval query",
    },

    QueryType.PORTFOLIO_QUERY: {
        "phrases": [
            "my portfolio", "my stocks", "my holdings", "impact on my",
            "affect my portfolio", "affect my stocks", "my positions",
            "portfolio impact", "how does this affect me",
        ],
        "keywords": ["portfolio", "holdings", "my stocks"],
        "negative": [],
        "tools": ["get_portfolio_impact"],
        "priority": 90,
        "confidence": 0.9,
        "reasoning": "Portfolio impact / personal holdings query",
    },

    QueryType.SETUP_QUERY: {
        "phrases": [
            "should i buy", "should i sell", "is this a good entry",
            "can i buy", "can i sell", "trade setup", "entry point",
            "good time to buy", "good time to sell", "buy or sell",
            "swing trade", "swing trading", "analyze for swing",
            "analyze for trade", "analyze for intraday",
            "positional trade", "scalp trade",
        ],
        "keywords": [
            "setup", "signal", "entry", "exit",
            "ce", "pe", "call option", "put option",
            "position", "long", "short",
            "swing", "intraday", "scalp", "positional",
            "analyze", "analysis",
        ],
        "negative": ["what is", "explain", "how does", "news"],
        "tools": ["detect_setup", "calculate_risk"],
        "priority": 85,
        "confidence": 0.85,
        "reasoning": "Setup query — requires full analysis chain",
    },

    QueryType.EDUCATION_QUERY: {
        "phrases": [
            # Standard question forms
            "what is", "what's", "what are", "what does", "what do",
            "how does", "how do", "how is", "how are", "how can",
            "explain", "teach me", "tell me about", "meaning of",
            "difference between", "basics of", "how to", "guide to",
            "introduction to", "help me understand", "can you explain",
            "i want to understand", "i want to learn", "i want to know",
            "should i", "is it good to", "is it better to",
            "pros and cons", "advantages of", "disadvantages of",
            "give me a", "full report", "research report",
            "compare", "vs", "versus",
            # Indian finance specific phrases
            "how to invest", "where to invest", "best way to invest",
            "how to save tax", "tax saving", "section 80c",
            "how to file itr", "how to start sip",
            "tax on selling", "tax on property", "tax on",
        ],
        "keywords": [
            # General education
            "concept", "meaning", "understand", "beginner",
            "tutorial", "learn", "basics", "definition", "guide",
            "strategy", "advice", "recommend", "suggestion", "tip",
            # Indian finance instruments
            "sip", "mutual fund", "mutual funds", "mf", "etf", "etfs",
            "ipo", "ipos", "nfo", "elss", "ppf", "epf", "nps",
            "fixed deposit", "fd", "rd", "recurring deposit",
            "gold bond", "sgb", "sovereign gold",
            "bond", "bonds", "debenture", "ncd",
            "insurance", "term insurance", "health insurance", "lic",
            "ulip", "endowment",
            # Tax concepts
            "80c", "80d", "section 80", "hra", "lta",
            "stcg", "ltcg", "capital gains", "capital gain",
            "tds", "advance tax", "surcharge",
            "old regime", "new regime", "tax regime",
            # Market concepts
            "pe ratio", "p/e", "pb ratio", "p/b", "roe", "roce",
            "eps", "dividend", "dividend yield", "market cap",
            "blue chip", "large cap", "mid cap", "small cap",
            "multibagger", "penny stock",
            "bull market", "bear market", "correction", "rally",
            "inflation", "deflation", "gdp", "repo rate", "fiscal deficit",
            # Trading concepts
            "intraday", "swing trading", "positional", "scalping",
            "futures", "options", "derivative", "derivatives",
            "call option", "put option", "strike price",
            "open interest", "oi", "pcr", "iv", "implied volatility",
            "support", "resistance", "breakout", "breakdown",
            "candlestick", "chart pattern", "moving average",
            "rsi", "macd", "vwap", "bollinger",
            "stop loss", "trailing stop", "target",
            # Portfolio concepts
            "diversification", "asset allocation", "rebalancing",
            "risk tolerance", "compounding", "cagr", "xirr",
            "sharpe ratio", "alpha", "beta",
            # Regulatory
            "sebi", "rbi", "nse", "bse", "depository", "demat",
            "circuit breaker", "circuit limit", "t+1", "settlement",
            "fii", "dii", "institutional",
            # Property / Real Estate
            "property", "real estate", "home loan", "stamp duty", "registration",
            # Research / Analysis
            "report", "research", "analysis", "fundamental", "valuation",
        ],
        "negative": [
            # Only prevent if CLEARLY a data-only query (not education)
            "trading at", "cmp",
        ],
        "tools": ["web_search"],
        "priority": 80,
        "confidence": 0.9,
        "reasoning": "Educational / concept explanation query",
    },

    QueryType.HISTORICAL_QUERY: {
        "phrases": [
            "last time", "historically", "has this happened before",
            "in the past", "similar to", "pattern of", "how has",
            "what happened after", "what happened when", "how many times",
        ],
        "keywords": [
            "historical", "history", "pattern", "instances",
            "earlier", "previously", "similar", "precedent",
        ],
        "negative": [],
        "tools": ["get_historical_context"],
        "priority": 78,
        "confidence": 0.9,
        "reasoning": "Historical pattern query",
    },

    QueryType.CALCULATION_QUERY: {
        "phrases": [
            "win rate", "success rate", "hit rate", "risk reward",
            "risk to reward", "position size", "how much to risk",
            "stop loss", "target price", "r:r", "risk:reward",
        ],
        "keywords": [
            "probability", "odds", "chances", "likelihood",
            "accuracy", "risk", "sizing",
        ],
        "negative": ["what is", "explain"],
        "tools": ["calculate_probability"],
        "priority": 75,
        "confidence": 0.9,
        "reasoning": "Probability / risk calculation query",
    },

    QueryType.NEWS_QUERY: {
        "phrases": [
            "why did", "why is", "why has", "why was", "why were",
            "why are", "what happened", "how was",
            "how did the market", "how did nifty", "how did sensex",
            "latest news", "any news", "market news",
            "market yesterday", "market last week", "market on",
            "rbi meeting", "rbi policy", "fed meeting",
            "fii dii", "fii data", "dii data", "fii selling",
            "earnings result", "quarterly result",
        ],
        "keywords": [
            "news", "latest", "update", "announcement",
            "rbi", "sebi", "fed", "earnings", "result",
            "fell", "rallied", "crashed", "surged", "dropped",
            "moved", "tanked", "jumped", "soared",
            "reason", "cause", "because",
            "fluctuating", "volatile", "volatility", "fluctuation",
        ],
        "negative": [],
        "tools": ["search_market_news", "web_search"],
        "priority": 70,
        "confidence": 0.92,
        "reasoning": "News / event / 'why did X happen' query",
    },

    QueryType.DATA_QUERY: {
        "phrases": [
            "what's nifty", "whats nifty", "nifty at",
            "banknifty at", "current price", "current level",
            "market status", "market overview", "market snapshot",
            "market today", "stock price", "cmp of", "trading at",
        ],
        "keywords": [
            "nifty", "sensex", "banknifty", "price",
            "level", "cmp", "spot", "market",
        ],
        "negative": [
            # Prevent stealing news queries
            "why", "news", "fell", "rallied", "crashed",
            "reason", "cause",
            # Prevent stealing historical queries
            "last time", "historically", "pattern",
            # Prevent stealing education queries
            "what is", "explain", "how does",
        ],
        "tools": ["get_market_data"],
        "priority": 65,
        "confidence": 0.92,
        "reasoning": "Live market data query",
    },
}


# ============================================================================
# COMBO DETECTION RULES
# ============================================================================
# If multiple types score high, combine them into a COMBO query

COMBO_RULES = [
    {
        "description": "Why + stock/index → news + market data",
        "condition_phrases": ["why did", "why is", "why has", "why was", "why were", "why are"],
        "condition_keywords": [
            "nifty", "sensex", "banknifty", "market",
            "fell", "rallied", "crashed", "dropped", "surged",
            "fluctuating", "volatile",
        ],
        "tools": ["web_search", "get_market_data"],
        "min_matches": 2,  # At least one phrase + one keyword
    },
    {
        "description": "Event impact + data → news + market data",
        "condition_phrases": ["impact of", "effect of", "how will", "what if"],
        "condition_keywords": [
            "rbi", "fed", "budget", "election", "tariff",
            "nifty", "market", "stocks",
        ],
        "tools": ["web_search", "get_market_data"],
        "min_matches": 2,
    },
]


class QueryClassifier:
    """
    v2.0 — Smart classifier with phrase matching, negative keywords,
    combo detection, and priority-based disambiguation.
    """

    def classify(self, message: str) -> Dict[str, Any]:
        """
        Classify a user query and determine mandatory tools.

        Returns:
            {
                "query_type": QueryType,
                "mandatory_tools": List[str],
                "confidence": float,
                "reasoning": str,
                "matched_keywords": List[str]
            }
        """
        if not message or not message.strip():
            return self._result(QueryType.CASUAL, [], 1.0, "Empty query")

        msg = message.lower().strip()

        # ---- STEP 0: Normalize contractions for better matching ----
        msg = self._normalize(msg)

        # ---- STEP 1: Check for COMBO queries first (highest value) ----
        combo = self._check_combo(msg)
        if combo:
            return combo

        # ---- STEP 2: Score all query types ----
        scores: List[Tuple[float, int, QueryType, List[str]]] = []

        for qtype, rules in CLASSIFICATION_RULES.items():
            score, matched = self._score(msg, rules)
            if score > 0:
                scores.append((score, rules["priority"], qtype, matched))

        if not scores:
            return self._result(QueryType.CASUAL, [], 0.7, "No specific query type detected")

        # Sort by score DESC, then priority DESC
        scores.sort(key=lambda x: (x[0], x[1]), reverse=True)

        best_score, best_priority, best_type, best_matched = scores[0]

        # Minimum threshold — lowered from 1.0 to 0.5 to catch single-keyword finance queries
        if best_score < 0.5:
            return self._result(QueryType.CASUAL, [], 0.7, "Confidence too low")

        rules = CLASSIFICATION_RULES[best_type]

        result = self._result(
            best_type,
            rules["tools"],
            rules["confidence"],
            rules["reasoning"],
            best_matched,
        )

        logger.info(
            f"Query classified: {best_type.value} "
            f"(score={best_score:.1f}, confidence={rules['confidence']}, "
            f"matched={best_matched})"
        )

        return result

    def _score(self, msg: str, rules: Dict) -> Tuple[float, List[str]]:
        """Score a message against a rule set using phrase + keyword matching."""
        score = 0.0
        matched = []

        # Phrase matching (3 points each — high signal)
        for phrase in rules.get("phrases", []):
            if phrase in msg:
                score += 3.0
                matched.append(phrase)

        # Keyword matching (1 point each) — use word boundary for short keywords
        for kw in rules.get("keywords", []):
            if len(kw) <= 3:
                # Short keywords must match as whole words to avoid substring false positives
                # e.g. "ce" should not match "price", "pe" should not match "type"
                if re.search(r'\b' + re.escape(kw) + r'\b', msg):
                    score += 1.0
                    matched.append(kw)
            else:
                if kw in msg:
                    score += 1.0
                    matched.append(kw)

        # Negative keywords (subtract 1 point each — gentle penalty, not a hard block)
        for neg in rules.get("negative", []):
            if neg in msg:
                score -= 1.0

        return max(score, 0.0), matched

    @staticmethod
    def _normalize(msg: str) -> str:
        """Normalize contractions and common variations for better matching."""
        replacements = {
            "what's": "what is",
            "what're": "what are",
            "how's": "how is",
            "how're": "how are",
            "who's": "who is",
            "where's": "where is",
            "when's": "when is",
            "why's": "why is",
            "that's": "that is",
            "there's": "there is",
            "it's": "it is",
            "isn't": "is not",
            "aren't": "are not",
            "don't": "do not",
            "doesn't": "does not",
            "didn't": "did not",
            "can't": "cannot",
            "couldn't": "could not",
            "shouldn't": "should not",
            "wouldn't": "would not",
            "won't": "will not",
            "i'm": "i am",
            "i've": "i have",
            "i'll": "i will",
            "i'd": "i would",
            "we're": "we are",
            "they're": "they are",
            "you're": "you are",
            "we've": "we have",
            "they've": "they have",
            "you've": "you have",
            # Informal contractions (no apostrophe)
            "hows": "how is",
            "whats": "what is",
            "whens": "when is",
            "wheres": "where is",
            "whos": "who is",
            "whys": "why is",
            "thats": "that is",
            # Finance-specific
            "mfs": "mutual funds",
            "fds": "fixed deposits",
        }
        for contraction, expansion in replacements.items():
            msg = msg.replace(contraction, expansion)
        return msg

    def _check_combo(self, msg: str) -> Optional[Dict[str, Any]]:
        """Check if query matches a combo rule (multi-tool)."""
        for rule in COMBO_RULES:
            matches = 0
            matched_items = []

            for phrase in rule["condition_phrases"]:
                if phrase in msg:
                    matches += 1
                    matched_items.append(phrase)

            for kw in rule["condition_keywords"]:
                if kw in msg:
                    matches += 1
                    matched_items.append(kw)

            if matches >= rule["min_matches"] and any(
                p in msg for p in rule["condition_phrases"]
            ):
                return self._result(
                    QueryType.COMBO,
                    rule["tools"],
                    0.9,
                    f"Combo: {rule['description']}",
                    matched_items,
                )

        return None

    def _result(
        self,
        query_type: QueryType,
        mandatory_tools: List[str],
        confidence: float,
        reasoning: str,
        matched_keywords: List[str] = None,
    ) -> Dict[str, Any]:
        """Create a standardized classification result."""
        return {
            "query_type": query_type,
            "mandatory_tools": mandatory_tools,
            "confidence": confidence,
            "reasoning": reasoning,
            "matched_keywords": matched_keywords or [],
        }

    def requires_tools(self, classification: Dict[str, Any]) -> bool:
        """Check if a classification requires mandatory tools."""
        return len(classification.get("mandatory_tools", [])) > 0

    def is_high_confidence(self, classification: Dict[str, Any], threshold: float = 0.7) -> bool:
        """Check if classification confidence exceeds threshold."""
        return classification.get("confidence", 0.0) >= threshold
