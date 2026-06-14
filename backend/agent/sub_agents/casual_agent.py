"""
Casual Agent — Greetings, general conversation, with fallback tools
====================================================================
Tools: WebSearchTool, EducationTool
Model: Haiku (fastest, cheapest)
Handles: QueryType.CASUAL
"""

import os
import logging
from typing import Dict, List, Any, Optional, AsyncGenerator

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class CasualAgent(BaseSubAgent):
    name = "casual"
    description = "Handles greetings, general conversation, and non-market queries"
    model_tier = "haiku"

    def get_tools(self) -> List:
        from agent.tools.web_search import WebSearchTool
        from agent.tools.education import EducationTool
        return [WebSearchTool(), EducationTool()]

    def get_temperature(self) -> float:
        return 0.5

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## CASUAL AGENT — DOMAIN FOCUS\n"
            "You handle greetings and light conversation. Keep it warm and brief.\n\n"
            "**Rules:**\n"
            "- Pure greetings ('hi', 'hey', 'thanks') → respond directly, no tools.\n"
            "- If the message touches finance, markets, or money in ANY way → use\n"
            "  your tools (web_search, explain_concept) to give a real answer.\n"
            "  The L1 reasoning protocol still applies: Assess → Tool → Verify → Respond.\n"
            "- Do NOT use slang like 'bro', 'yo', 'chill time'. Be warm but professional.\n"
            "- If unsure whether a question is casual or substantive, treat it as\n"
            "  substantive. Better to over-research than under-deliver.\n"
        )

    async def execute(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute casual queries. Uses the base class ReAct agent so tools
        (web_search, explain_concept) are available when the query touches
        on finance topics.
        """
        # For simple greetings, use direct LLM call (fast path)
        q_lower = query.lower().strip()
        greeting_only = q_lower in (
            "hi", "hello", "hey", "good morning", "good evening",
            "good afternoon", "namaste", "sup", "yo", "howdy",
            "thanks", "thank you", "bye", "goodbye",
        )

        if greeting_only:
            return await self._direct_llm_call(query, system_prompt, context_messages)

        # For anything else, use the full ReAct agent with tools
        return await super().execute(query, system_prompt, context_messages, user_id)

    async def _direct_llm_call(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
    ) -> Dict[str, Any]:
        """Direct LLM call without tools for pure greetings."""
        api_key = os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return {
                "response": "Hey! I'm Clarity, your Indian market intelligence AI. How can I help you today?",
                "messages_result": [],
                "tools_prefetched": [],
                "sub_agent": self.name,
            }

        if self._llm is None:
            self._llm = self._build_llm()

        from agent.sub_agents.base import _augment_system_prompt
        full_prompt = _augment_system_prompt(
            system_prompt + self.get_system_prompt_addon(), has_tools=False
        )
        messages = list(context_messages or [])
        messages.insert(0, SystemMessage(content=full_prompt))
        messages.append(HumanMessage(content=query))

        try:
            response = await self._llm.ainvoke(messages)
            return {
                "response": response.content if hasattr(response, "content") else str(response),
                "messages_result": [response],
                "tools_prefetched": [],
                "sub_agent": self.name,
            }
        except Exception as e:
            logger.error(f"[CasualAgent] Error: {e}")
            return {
                "response": "Hey! I'm Clarity — your Indian market intelligence AI. Ask me about stocks, market analysis, trading setups, or financial concepts!",
                "messages_result": [],
                "tools_prefetched": [],
                "sub_agent": self.name,
            }

    async def execute_stream(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream casual responses. Uses ReAct agent for finance-related queries."""
        q_lower = query.lower().strip()
        greeting_only = q_lower in (
            "hi", "hello", "hey", "good morning", "good evening",
            "good afternoon", "namaste", "sup", "yo", "howdy",
            "thanks", "thank you", "bye", "goodbye",
        )

        if greeting_only:
            # Fast path: direct streaming without tools
            async for event in self._stream_direct(query, system_prompt, context_messages):
                yield event
        else:
            # Full ReAct agent streaming with tools
            async for event in super().execute_stream(query, system_prompt, context_messages, user_id):
                yield event

    async def _stream_direct(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream direct LLM responses for simple greetings."""
        api_key = os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            yield {"type": "token", "content": "Hey! I'm Clarity, your Indian market intelligence AI. How can I help?"}
            yield {"type": "sub_agent_done", "full_response": "Hey! I'm Clarity, your Indian market intelligence AI. How can I help?", "tools_used": [], "reasoning_steps": [], "sub_agent": self.name}
            return

        if self._llm is None:
            self._llm = self._build_llm()

        from agent.sub_agents.base import _augment_system_prompt
        full_prompt = _augment_system_prompt(
            system_prompt + self.get_system_prompt_addon(), has_tools=False
        )
        messages = list(context_messages or [])
        messages.insert(0, SystemMessage(content=full_prompt))
        messages.append(HumanMessage(content=query))

        full_response = ""
        try:
            async for chunk in self._llm.astream(messages):
                if hasattr(chunk, "content") and isinstance(chunk.content, str):
                    full_response += chunk.content
                    yield {"type": "token", "content": chunk.content}
        except Exception as e:
            logger.error(f"[CasualAgent] Stream error: {e}")
            fallback = "Hey! I'm Clarity — your Indian market intelligence AI. What would you like to know?"
            yield {"type": "token", "content": fallback}
            full_response = fallback

        yield {
            "type": "sub_agent_done",
            "full_response": full_response,
            "tools_used": [],
            "reasoning_steps": [],
            "sub_agent": self.name,
        }
