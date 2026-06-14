"""
Clarity Supervisor — Lightweight Orchestrator
==============================================
Routes queries to domain-specific sub-agents.
Uses QueryClassifier for routing (no LLM needed for routing decisions).

For COMBO queries: runs multiple sub-agents in parallel.
All responses pass through ResponseValidator + output guardrails (handled by ClarityAgent).
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, AsyncGenerator

from .query_classifier import QueryClassifier, QueryType
from .response_validator import ResponseValidator

logger = logging.getLogger(__name__)


class Supervisor:
    """
    Lightweight supervisor that routes queries to domain sub-agents.

    Flow:
    1. Classify query → determine query type
    2. Select sub-agent based on query type
    3. Execute sub-agent (with prefetch)
    4. Return result (validation + guardrails applied by ClarityAgent)
    """

    # Combo query: run these sub-agents in parallel
    COMBO_AGENTS = ["market", "news"]

    def __init__(self):
        self.query_classifier = QueryClassifier()
        self.response_validator = ResponseValidator()
        self._sub_agents = {}
        self._unified_agent = None
        self._load_sub_agents()

    def _load_sub_agents(self):
        """Load the unified agent (all tools, no routing needed)."""
        from .sub_agents.unified_agent import UnifiedAgent
        self._unified_agent = UnifiedAgent()

        # Keep legacy registry for backward compat (classify() still works)
        from .sub_agents import SUB_AGENT_REGISTRY
        self._sub_agents = {
            name: agent for name, agent in SUB_AGENT_REGISTRY.items()
            if agent is not None
        }
        logger.info(
            f"[Supervisor] Unified agent active (all tools, no routing). "
            f"Legacy sub-agents available: {list(self._sub_agents.keys())}"
        )

    def classify(self, message: str) -> Dict[str, Any]:
        """Classify a query and return the classification dict."""
        classification = self.query_classifier.classify(message)
        classification["raw_query"] = message
        return classification

    def get_sub_agent(self, query_type_value: str):
        """Get the sub-agent for a query type."""
        agent = self._sub_agents.get(query_type_value)
        if agent is None:
            # Fallback to casual for unknown types
            agent = self._sub_agents.get("casual")
        return agent

    def is_combo_query(self, query_type: QueryType) -> bool:
        """Check if this is a combo query requiring parallel sub-agents."""
        return query_type == QueryType.COMBO

    async def route(
        self,
        query: str,
        system_prompt: str,
        classification: Dict[str, Any],
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Route all queries to the unified agent (all tools available).
        Claude picks the right tool — no classifier routing needed.
        """
        query_type = classification.get("query_type", QueryType.CASUAL)
        query_type_value = query_type.value if hasattr(query_type, "value") else str(query_type)

        agent = self._unified_agent
        full_prompt = system_prompt + agent.get_system_prompt_addon()

        logger.info(f"[Supervisor] Unified agent handling query (classified as {query_type_value})")

        result = await agent.execute(
            query=query,
            system_prompt=full_prompt,
            context_messages=context_messages,
            user_id=user_id,
        )
        result["query_type"] = query_type_value
        return result

    async def _route_combo(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Handle COMBO queries by running Market + News sub-agents in parallel,
        then combining their results.
        """
        logger.info("[Supervisor] COMBO query — running Market + News in parallel")

        market_agent = self._sub_agents.get("data_query")
        news_agent = self._sub_agents.get("news")

        if not market_agent or not news_agent:
            # Fallback: just use news agent
            fallback = news_agent or market_agent
            if fallback:
                full_prompt = system_prompt + fallback.get_system_prompt_addon()
                result = await fallback.execute(
                    query=query,
                    system_prompt=full_prompt,
                    context_messages=context_messages,
                    user_id=user_id,
                )
                result["query_type"] = "combo"
                return result

        # Run both in parallel — just prefetch data from both
        market_prompt = system_prompt + market_agent.get_system_prompt_addon()
        news_prompt = system_prompt + news_agent.get_system_prompt_addon()

        # Prefetch from both agents
        market_prefetch, news_prefetch = await asyncio.gather(
            market_agent.prefetch_data(query),
            news_agent.prefetch_data(query),
            return_exceptions=True,
        )

        # Combine prefetched data
        combined_data = {}
        combined_tools = []

        if not isinstance(market_prefetch, Exception):
            combined_data.update(market_prefetch.get("data", {}))
            combined_tools.extend(market_prefetch.get("tools_prefetched", []))
        else:
            logger.warning(f"[Supervisor] Market prefetch failed: {market_prefetch}")

        if not isinstance(news_prefetch, Exception):
            combined_data.update(news_prefetch.get("data", {}))
            combined_tools.extend(news_prefetch.get("tools_prefetched", []))
        else:
            logger.warning(f"[Supervisor] News prefetch failed: {news_prefetch}")

        # Use the news agent (Sonnet, better reasoning) with combined data
        combined_prefetch = {"data": combined_data, "tools_prefetched": combined_tools}

        # Inject combined prefetch as context and run one agent
        combo_prompt = system_prompt + (
            "\n\n## COMBO QUERY FOCUS\n"
            "This query requires BOTH market data and news analysis.\n"
            "- ALWAYS search proactively. NEVER ask 'Would you like me to search?'\n"
            "- Combine market data with news to give a complete answer.\n"
            "- Cite specific data points AND news sources.\n"
            "- Show the connection between market movement and news events.\n"
        )

        # Build context with prefetched data
        prefetch_context = news_agent.format_prefetch_context(combined_prefetch)
        extra_context = list(context_messages or [])
        if prefetch_context:
            from langchain_core.messages import SystemMessage
            extra_context.insert(0, SystemMessage(content=prefetch_context))

        news_agent.ensure_agent(combo_prompt)
        result = await news_agent.execute(
            query=query,
            system_prompt=combo_prompt,
            context_messages=extra_context,
            user_id=user_id,
        )

        result["query_type"] = "combo"
        result["tools_prefetched"] = combined_tools
        return result

    async def route_stream(
        self,
        query: str,
        system_prompt: str,
        classification: Dict[str, Any],
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stream all queries through the unified agent (all tools available).
        Claude picks the right tool — no classifier routing needed.
        """
        query_type = classification.get("query_type", QueryType.CASUAL)
        query_type_value = query_type.value if hasattr(query_type, "value") else str(query_type)

        agent = self._unified_agent
        full_prompt = system_prompt + agent.get_system_prompt_addon()
        logger.info(f"[Supervisor] Streaming via unified agent (classified as {query_type_value})")

        async for event in agent.execute_stream(
            query=query,
            system_prompt=full_prompt,
            context_messages=context_messages,
            user_id=user_id,
        ):
            yield event

    async def _stream_combo(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream combo query — prefetch from both, stream from news agent."""
        market_agent = self._sub_agents.get("data_query")
        news_agent = self._sub_agents.get("news")

        if not news_agent:
            yield {"type": "token", "content": "I'm having trouble accessing the data right now. Please try again."}
            yield {"type": "sub_agent_done", "full_response": "", "tools_used": [], "reasoning_steps": [], "sub_agent": "combo"}
            return

        # Prefetch from both agents in parallel
        tasks = [news_agent.prefetch_data(query)]
        if market_agent:
            tasks.append(market_agent.prefetch_data(query))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        combined_data = {}
        combined_tools = []
        for r in results:
            if not isinstance(r, Exception):
                combined_data.update(r.get("data", {}))
                combined_tools.extend(r.get("tools_prefetched", []))

        # Yield prefetch tool events
        for tool_name in combined_tools:
            yield {"type": "tool_start", "tool": tool_name}
            yield {"type": "tool_end", "tool": tool_name}

        # Inject combined data and stream via news agent
        combined_prefetch = {"data": combined_data, "tools_prefetched": combined_tools}
        prefetch_context = news_agent.format_prefetch_context(combined_prefetch)

        extra_context = list(context_messages or [])
        if prefetch_context:
            from langchain_core.messages import SystemMessage
            extra_context.insert(0, SystemMessage(content=prefetch_context))

        combo_prompt = system_prompt + (
            "\n\n## COMBO QUERY FOCUS\n"
            "This query requires BOTH market data and news analysis.\n"
            "ALWAYS search proactively. NEVER ask 'Would you like me to search?'\n"
            "Combine data points with news sources for a complete answer.\n"
        )

        async for event in news_agent.execute_stream(
            query=query,
            system_prompt=combo_prompt,
            context_messages=extra_context,
            user_id=user_id,
        ):
            yield event

    def validate_response(
        self,
        response_text: str,
        tool_outputs: List[Dict],
        query_classification: Dict,
    ) -> Dict[str, Any]:
        """Run response validation (shared across all sub-agents)."""
        return self.response_validator.validate_response(
            response_text=response_text,
            tool_outputs=tool_outputs,
            query_classification=query_classification,
        )
