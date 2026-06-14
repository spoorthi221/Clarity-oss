"""
Simple Handler for Clarity V2
Template-based responses for simple queries
No LLM needed - instant responses from data formatting
"""

import logging
from typing import Dict, Any
from datetime import datetime

from core.types import PrefetchedData, Response, QueryRoute, QueryType

logger = logging.getLogger(__name__)


class SimpleHandler:
    """
    Handles simple queries using templates

    Handles ~30% of queries:
    - Market data lookups ("What is Nifty today?")
    - Basic news queries ("Latest market news")
    - Simple facts

    Response time: <500ms (no LLM call needed)
    Quality: 100% accurate (template-based, no hallucination)
    """

    def __init__(self):
        self.templates = self._load_templates()

    async def can_handle(self, query_route: QueryRoute) -> bool:
        """Check if this handler can handle the query"""

        # Only handle SIMPLE complexity queries
        if query_route.complexity.value != "simple":
            return False

        # Must be one of these types
        handleable_types = [
            QueryType.MARKET_DATA,
            QueryType.NEWS,
            QueryType.CASUAL,
        ]

        return query_route.query_type in handleable_types

    async def handle(
        self,
        query: str,
        query_route: QueryRoute,
        data: PrefetchedData,
    ) -> Response:
        """
        Handle a simple query using templates

        Args:
            query: User's query
            query_route: Routing information
            data: Prefetched data

        Returns:
            Response with template-filled answer
        """

        start_time = datetime.utcnow()

        # Select appropriate template
        template_func = self._select_template(query_route.query_type)

        # Fill template with data
        response_text, sources = template_func(query, data)

        # Calculate response time
        response_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)

        return Response(
            text=response_text,
            sources=sources,
            confidence=1.0,  # Template-based = 100% confidence
            path="simple",
            response_time_ms=response_time,
            query_type=query_route.query_type,
        )

    def _select_template(self, query_type: QueryType):
        """Select template function based on query type"""

        template_map = {
            QueryType.MARKET_DATA: self._market_data_template,
            QueryType.NEWS: self._news_template,
            QueryType.CASUAL: self._casual_template,
        }

        return template_map.get(query_type, self._default_template)

    def _market_data_template(
        self,
        query: str,
        data: PrefetchedData,
    ) -> tuple[str, list]:
        """Template for market data queries"""

        if not data.market_snapshot or "indices" not in data.market_snapshot:
            return self._no_data_fallback("market data")

        indices = data.market_snapshot["indices"]
        timestamp = data.market_snapshot.get("timestamp", "now")

        # Build response
        lines = ["**Indian Market Snapshot**\n"]

        for idx in indices:
            name = idx.get("name", "Index")
            value = idx.get("value", 0)
            change = idx.get("change", 0)
            change_pct = idx.get("change_percent", 0)

            # Format change indicator
            if change >= 0:
                indicator = "🟢"
                sign = "+"
            else:
                indicator = "🔴"
                sign = ""

            lines.append(
                f"{indicator} **{name}**: ₹{value:,.2f} "
                f"({sign}{change_pct:.2f}%, {sign}{change:.2f} points)"
            )

        lines.append(f"\n*Last updated: {timestamp}*")

        # Add disclaimer
        lines.append(
            "\n\n---\n*Not investment advice. AI-generated analysis.*"
        )

        response = "\n".join(lines)

        sources = [{
            "type": "market_data",
            "source": "Yahoo Finance (NSE/BSE)",
            "timestamp": timestamp,
        }]

        return response, sources

    def _news_template(
        self,
        query: str,
        data: PrefetchedData,
    ) -> tuple[str, list]:
        """Template for news queries"""

        if not data.recent_news:
            return self._no_data_fallback("news")

        news_items = data.recent_news[:5]  # Top 5

        lines = ["**Latest Market News**\n"]

        for i, item in enumerate(news_items, 1):
            title = item.get("title", "Untitled")
            url = item.get("url")
            source = item.get("source", "Unknown")
            published = item.get("published_at", "")

            if url:
                lines.append(f"{i}. [{title}]({url})")
            else:
                lines.append(f"{i}. {title}")

            lines.append(f"   *Source: {source} | {published}*\n")

        lines.append(
            "\n---\n*Not investment advice. AI-generated analysis.*"
        )

        response = "\n".join(lines)

        sources = [
            {
                "type": "news",
                "title": item.get("title"),
                "source": item.get("source"),
                "url": item.get("url"),
            }
            for item in news_items
        ]

        return response, sources

    def _casual_template(
        self,
        query: str,
        data: PrefetchedData,
    ) -> tuple[str, list]:
        """Template for casual queries (greetings, thanks)"""

        query_lower = query.lower()

        # Greetings
        if any(word in query_lower for word in ["hi", "hello", "hey", "namaste"]):
            return (
                "Hello! I'm Clarity, your India-first market intelligence assistant.\n\n"
                "I can help you understand:\n"
                "• What's happening in Indian markets today\n"
                "• Why markets moved (with historical context)\n"
                "• How financial concepts work in India\n"
                "• Historical market events and patterns\n\n"
                "What would you like to know?",
                []
            )

        # Thanks
        if any(word in query_lower for word in ["thanks", "thank you", "thx"]):
            return (
                "You're welcome! Let me know if you have any other questions about Indian markets.",
                []
            )

        # Goodbye
        if any(word in query_lower for word in ["bye", "goodbye"]):
            return (
                "Goodbye! Come back anytime you want to understand Indian markets better.",
                []
            )

        # Default casual response
        return (
            "I'm here to help you understand Indian markets. "
            "Ask me about market movements, financial concepts, or historical events!",
            []
        )

    def _default_template(
        self,
        query: str,
        data: PrefetchedData,
    ) -> tuple[str, list]:
        """Fallback template"""

        return (
            "I can help with that, but I'll need to do some research. "
            "Let me consult my specialists...",
            []
        )

    def _no_data_fallback(self, data_type: str) -> tuple[str, list]:
        """Fallback when data is unavailable"""

        return (
            f"I'm having trouble fetching {data_type} right now. "
            f"Please try again in a moment.",
            []
        )

    def _load_templates(self) -> Dict[str, Any]:
        """Load all templates (for future expansion)"""
        return {}


# Singleton
_simple_handler_instance = None

def get_simple_handler() -> SimpleHandler:
    """Get singleton instance"""
    global _simple_handler_instance
    if _simple_handler_instance is None:
        _simple_handler_instance = SimpleHandler()
    return _simple_handler_instance
