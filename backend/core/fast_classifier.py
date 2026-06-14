"""
Fast Query Classifier
Classifies queries in <50ms using rule-based patterns
Routes to appropriate handler (simple/specialist/research)
"""

import re
from typing import List, Tuple, Optional
from .types import QueryRoute, QueryType, QueryComplexity


class FastClassifier:
    """
    Lightning-fast query classification using regex patterns
    No LLM needed - pure rule-based matching

    Design philosophy:
    - Speed over perfection (95% accuracy is fine)
    - Fail-safe defaults (unknown → research path)
    - Easy to debug and extend
    """

    def __init__(self):
        # Compile all patterns on init for speed
        self._patterns = self._compile_patterns()

        # Indian market symbols for detection
        self._indian_symbols = {
            "nifty", "sensex", "banknifty", "bank nifty", "finnifty", "midcap",
            "reliance", "tcs", "hdfc", "infosys", "icici", "bharti", "wipro",
            "sbi", "itc", "bajaj", "titan", "asian paints", "hul", "maruti"
        }

    def classify(self, query: str) -> QueryRoute:
        """
        Main classification method

        Returns QueryRoute with:
        - query_type: What kind of question
        - complexity: How to handle it
        - required_specialists: Which experts to consult
        - data needs: What to prefetch
        """
        query_lower = query.lower().strip()

        # 1. Detect query type
        query_type = self._detect_type(query_lower)

        # 2. Detect complexity
        complexity = self._detect_complexity(query_lower, query_type)

        # 3. Determine specialists needed
        specialists = self._select_specialists(query_lower, query_type)

        # 4. Determine data needs
        data_needs = self._determine_data_needs(query_lower, query_type)

        # 5. Extract metadata
        symbols = self._extract_symbols(query_lower)
        timeframe = self._extract_timeframe(query_lower)

        # 6. Determine cache settings
        cache_ttl = self._get_cache_ttl(query_type, timeframe)
        cache_eligible = query_type not in [QueryType.MARKET_DATA, QueryType.NEWS]

        return QueryRoute(
            query_type=query_type,
            complexity=complexity,
            required_specialists=specialists,
            needs_market_data=data_needs["market"],
            needs_news=data_needs["news"],
            needs_historical=data_needs["historical"],
            needs_rag=data_needs["rag"],
            cache_eligible=cache_eligible,
            cache_ttl=cache_ttl,
            detected_symbols=symbols,
            detected_timeframe=timeframe,
            classification_confidence=0.9,  # Rule-based = high confidence
        )

    def _detect_type(self, query: str) -> QueryType:
        """Detect query type using pattern matching"""

        # Check each pattern category
        for query_type, patterns in self._patterns.items():
            for pattern in patterns:
                if re.search(pattern, query):
                    return query_type

        # Default: complex (requires research)
        return QueryType.COMPLEX

    def _detect_complexity(self, query: str, query_type: QueryType) -> QueryComplexity:
        """Determine how complex the query is"""

        # Simple queries (template-based)
        simple_patterns = [
            r"^(what is|what's|whats) (nifty|sensex|bank nifty)",
            r"^(nifty|sensex|market) (today|now|current|price)",
            r"^(show|get|give) (me )?(market|nifty|sensex)",
            r"^(latest|recent) (news|market news)",
        ]

        for pattern in simple_patterns:
            if re.search(pattern, query):
                return QueryComplexity.SIMPLE

        # Complex queries (multi-part, research-heavy)
        complex_indicators = [
            " and ",
            " also ",
            "compare",
            "analyze in detail",
            "comprehensive",
            "multiple",
            "relationship between",
            "impact of .* on",
        ]

        for indicator in complex_indicators:
            if indicator in query:
                return QueryComplexity.COMPLEX

        # Research queries (historical, deep analysis)
        if query_type in [QueryType.HISTORICAL, QueryType.MACRO_POLICY]:
            return QueryComplexity.RESEARCH

        # Default: medium (single specialist)
        return QueryComplexity.MEDIUM

    def _select_specialists(self, query: str, query_type: QueryType) -> List[str]:
        """Determine which specialist(s) should handle this query"""

        specialists = []

        # Map query types to specialists
        type_to_specialist = {
            QueryType.MARKET_DATA: [],  # No specialist needed (template-based)
            QueryType.NEWS: [],
            QueryType.EDUCATION: [],  # Simple RAG + formatting
            QueryType.COMPANY_ANALYSIS: ["fundamental"],
            QueryType.HISTORICAL: ["historical"],
            QueryType.MACRO_POLICY: ["macro"],
            QueryType.TECHNICAL: ["technical"],
        }

        base_specialists = type_to_specialist.get(query_type, [])
        specialists.extend(base_specialists)

        # Add indian_market specialist for mechanism questions
        mechanism_keywords = [
            "how does", "how do", "what is the process", "mechanism",
            "works in india", "nse rules", "sebi", "regulation"
        ]
        if any(kw in query for kw in mechanism_keywords):
            if "indian_market" not in specialists:
                specialists.append("indian_market")

        # Add fundamental specialist for company mentions
        if self._mentions_company(query):
            if "fundamental" not in specialists:
                specialists.append("fundamental")

        # Add historical for "past", "last time", "history"
        if any(kw in query for kw in ["past", "last time", "history", "previous", "2008", "2020"]):
            if "historical" not in specialists:
                specialists.append("historical")

        return specialists[:3]  # Max 3 specialists

    def _determine_data_needs(self, query: str, query_type: QueryType) -> dict:
        """Determine what data to prefetch"""

        # Defaults
        needs = {
            "market": True,   # Almost always need market snapshot
            "news": False,
            "historical": False,
            "rag": False,
        }

        # News needed for these queries
        if query_type in [QueryType.NEWS, QueryType.COMPANY_ANALYSIS]:
            needs["news"] = True

        if "news" in query or "latest" in query or "recent" in query:
            needs["news"] = True

        # Historical needed
        if query_type == QueryType.HISTORICAL:
            needs["historical"] = True
            needs["rag"] = True

        if any(kw in query for kw in ["history", "past", "last time", "2008", "crash", "crisis"]):
            needs["historical"] = True
            needs["rag"] = True

        # RAG needed for education
        if query_type == QueryType.EDUCATION:
            needs["rag"] = True

        return needs

    def _extract_symbols(self, query: str) -> List[str]:
        """Extract stock symbols mentioned in query"""
        symbols = []

        for symbol in self._indian_symbols:
            if symbol in query:
                symbols.append(symbol.upper())

        return list(set(symbols))

    def _extract_timeframe(self, query: str) -> Optional[str]:
        """Extract time reference from query"""

        timeframes = {
            "today": r"\b(today|right now|currently|now)\b",
            "yesterday": r"\byesterday\b",
            "this_week": r"\bthis week\b",
            "last_week": r"\blast week\b",
            "this_month": r"\bthis month\b",
            "this_year": r"\bthis year\b",
        }

        for timeframe, pattern in timeframes.items():
            if re.search(pattern, query):
                return timeframe

        return None

    def _get_cache_ttl(self, query_type: QueryType, timeframe: Optional[str]) -> int:
        """Determine cache TTL based on query characteristics"""

        # Real-time queries: short TTL
        if timeframe == "today" or query_type == QueryType.MARKET_DATA:
            return 120  # 2 minutes

        # News: medium TTL
        if query_type == QueryType.NEWS:
            return 300  # 5 minutes

        # Education: long TTL (concepts don't change)
        if query_type == QueryType.EDUCATION:
            return 3600  # 1 hour

        # Historical: very long TTL
        if query_type == QueryType.HISTORICAL:
            return 7200  # 2 hours

        # Default
        return 600  # 10 minutes

    def _mentions_company(self, query: str) -> bool:
        """Check if query mentions a specific company"""
        company_indicators = self._indian_symbols
        return any(company in query for company in company_indicators)

    def _compile_patterns(self) -> dict:
        """Compile all regex patterns for each query type"""

        return {
            # MARKET_DATA: Direct market queries
            QueryType.MARKET_DATA: [
                r"\b(nifty|sensex|bank nifty|banknifty)\b.*\b(today|now|current|price|level|value)\b",
                r"^(what is|what's|whats) (nifty|sensex)",
                r"\bmarket (today|now|currently)\b",
                r"\b(current|latest) market\b",
                r"\bmarket (price|level|status)\b",
                r"^(show|get|tell) (me )?(nifty|sensex|market)",
                # Corporate actions and announcements
                r"\b(corporate |nse |bse )?(announcements?|filings?)\b",
                r"\b(bulk|block) deals?\b",
                r"\b(fii|dii|institutional) (flow|activity|data)\b",
                r"\b(shareholding|insider|promoter) (pattern|data)\b",
                r"\b(latest|recent) (corporate|nse|bse|market)\b",
            ],

            # NEWS: News queries
            QueryType.NEWS: [
                r"\b(latest|recent|today's|todays) (news|headlines|market news)\b",
                r"\bnews (today|latest|recent)\b",
                r"\b(what|any) (news|updates) (on|about|regarding)\b",
                r"\bmarket news\b",
            ],

            # EDUCATION: "What is X?" concept queries
            QueryType.EDUCATION: [
                r"^(what is|what are|whats|define|explain) (a |an |the )?(?!nifty|sensex|market)",
                r"\bmean(s|ing)? by\b",
                r"\b(explain|tell me about) (the )?(concept|term|meaning)\b",
                r"^how (does|do) .*(work|function)\??$",
                r"\bdifference between\b",
            ],

            # COMPANY_ANALYSIS: Stock/company specific
            QueryType.COMPANY_ANALYSIS: [
                # Company mentions with analysis keywords
                r"\b(analyze|analysis|review) (of |the )?(reliance|tcs|hdfc|infosys|icici)\b",
                r"\b(should i|can i) (buy|sell|hold) (reliance|tcs|hdfc)\b",
                r"\b(reliance|tcs|hdfc|infosys|icici) (stock|share|analysis|fundamentals)\b",
                r"\bpe ratio of\b",
                r"\bearnings (of|for)\b",
                # Business quality analysis (competitive advantage, moat, etc.)
                r"\b(competitive advantages?|moat|business model|business quality)\b",
                r"\b(analyze|analysis) .*(advantages?|moat|business|company|fundamentals)\b",
                r"\b(strengths?|weaknesses?|swot) (of|for) .*(company|business|stock)\b",
                # More flexible company matching (handles "hdfc bank", "icici bank" etc.)
                r"\b(reliance|tcs|hdfc|infosys|icici|sbi|itc|wipro|bajaj|titan)( bank| financial)?\b.*(competitive|advantages?|moat|fundamentals|analysis|business)\b",
            ],

            # HISTORICAL: Historical events
            QueryType.HISTORICAL: [
                r"\b(what happened|history of|in the past)\b",
                r"\b(2008|2020|covid|pandemic|crash|crisis)\b",
                r"\blast time .*(happened|occurred|fell|rose)\b",
                r"\b(similar|previous) (events|crashes|rallies)\b",
                r"\bwhen (did|was) (the )?(last)\b",
            ],

            # MACRO_POLICY: RBI, inflation, policy
            QueryType.MACRO_POLICY: [
                r"\b(rbi|reserve bank|monetary policy)\b",
                r"\b(interest rate|repo rate|inflation)\b",
                r"\b(rate cut|rate hike)\b",
                r"\b(gdp|growth|economy)\b",
                r"\bbudget (2024|2025|announcement)\b",
            ],

            # CASUAL: Greetings, thanks, etc.
            QueryType.CASUAL: [
                r"^(hi|hello|hey|namaste|good (morning|afternoon|evening))",
                r"^(thanks|thank you|thx)",
                r"^(bye|goodbye|see you)",
                r"^(ok|okay|got it|understood)",
            ],
        }


# Singleton instance
_classifier_instance = None

def get_classifier() -> FastClassifier:
    """Get singleton classifier instance"""
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = FastClassifier()
    return _classifier_instance
