"""
Core types for Clarity V2
Shared across all modules
"""

from typing import List, Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime


class QueryType(Enum):
    """Types of queries Clarity can handle"""
    MARKET_DATA = "market_data"           # "What is Nifty today?"
    NEWS = "news"                          # "Latest market news"
    EDUCATION = "education"                # "What is gamma squeeze?"
    COMPANY_ANALYSIS = "company_analysis"  # "Analyze Reliance"
    HISTORICAL = "historical"              # "What happened in 2008?"
    MACRO_POLICY = "macro_policy"         # "Will RBI cut rates?"
    TECHNICAL = "technical"                # "Is this a bullish pattern?"
    PORTFOLIO = "portfolio"                # "How does this affect my portfolio?"
    CASUAL = "casual"                      # "Hi", "Thanks"
    COMPLEX = "complex"                    # Multi-part, research-heavy


class QueryComplexity(Enum):
    """Complexity levels determining routing path"""
    SIMPLE = "simple"      # Template-based, no LLM needed
    MEDIUM = "medium"      # Single specialist
    COMPLEX = "complex"    # Multiple specialists + synthesis
    RESEARCH = "research"  # Deep research mode


@dataclass
class QueryRoute:
    """
    Routing information for a query
    Determines which path (simple/specialist/research) to take
    """
    query_type: QueryType
    complexity: QueryComplexity

    # Which specialists to involve
    required_specialists: List[str] = field(default_factory=list)

    # Data fetching needs
    needs_market_data: bool = True      # Almost always true
    needs_news: bool = False
    needs_historical: bool = False
    needs_rag: bool = False

    # Caching
    cache_eligible: bool = True
    cache_ttl: int = 300  # seconds

    # Confidence
    classification_confidence: float = 0.0

    # Metadata
    detected_symbols: List[str] = field(default_factory=list)  # Stock symbols mentioned
    detected_timeframe: Optional[str] = None  # "today", "last week", etc.


@dataclass
class PrefetchedData:
    """
    Data fetched in parallel before LLM processing
    Contains all potentially needed information
    """
    # Market data (always fetched)
    market_snapshot: Optional[Dict[str, Any]] = None

    # News (conditionally fetched)
    recent_news: Optional[List[Dict[str, Any]]] = None

    # Events (always fetched during market hours)
    live_events: Optional[List[Dict[str, Any]]] = None

    # Historical context (conditionally fetched)
    rag_results: Optional[List[Dict[str, Any]]] = None

    # Sector/company data (conditionally fetched)
    company_data: Optional[Dict[str, Any]] = None
    sector_data: Optional[Dict[str, Any]] = None

    # Metadata
    fetch_time: datetime = field(default_factory=datetime.utcnow)
    fetch_errors: Dict[str, str] = field(default_factory=dict)

    def has_data(self) -> bool:
        """Check if any data was successfully fetched"""
        return any([
            self.market_snapshot,
            self.recent_news,
            self.live_events,
            self.rag_results,
            self.company_data,
            self.sector_data,
        ])

    def get_summary(self) -> str:
        """Get summary of what data is available"""
        available = []
        if self.market_snapshot:
            available.append("market_snapshot")
        if self.recent_news:
            available.append(f"news({len(self.recent_news)} items)")
        if self.live_events:
            available.append(f"events({len(self.live_events)} items)")
        if self.rag_results:
            available.append(f"historical({len(self.rag_results)} docs)")
        if self.company_data:
            available.append("company_data")
        if self.sector_data:
            available.append("sector_data")

        return f"PrefetchedData[{', '.join(available)}]"


@dataclass
class CachedResponse:
    """Cached response with metadata"""
    query: str
    response: str
    sources: List[Dict[str, Any]]
    confidence: float
    cached_at: datetime
    path: str  # "simple", "specialist", "research"

    def is_fresh(self, ttl_seconds: int) -> bool:
        """Check if cache entry is still fresh"""
        age = (datetime.utcnow() - self.cached_at).total_seconds()
        return age < ttl_seconds


@dataclass
class Response:
    """
    Standard response format across all paths
    """
    text: str
    sources: List[Dict[str, Any]]
    confidence: float
    path: str  # "simple", "specialist", "research", "cached"

    # Performance metrics
    response_time_ms: Optional[int] = None

    # Quality indicators
    verified_claims_count: int = 0
    unverified_claims_count: int = 0

    # Which components were used
    specialists_used: List[str] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)

    # Metadata
    query_type: Optional[QueryType] = None
    generated_at: datetime = field(default_factory=datetime.utcnow)
