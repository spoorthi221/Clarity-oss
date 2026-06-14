"""
Base Sub-Agent
==============
Abstract base class for all Clarity domain sub-agents.

Each sub-agent:
- Has a scoped set of tools (2-4 max)
- Picks its own model tier (Sonnet for complex, Haiku for simple)
- Has a domain-specific prompt addon
- Can prefetch data before the LLM sees the query

INDIA_CONTEXT_PREAMBLE and TOOL_USE_GUIDANCE are auto-prepended to every
sub-agent's system prompt — fixes the "model defaults to US tax dates" and
"model calls a tool for general concept questions" failures from the 155-test
stress run on 2026-04-29.
"""

import os
import re
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, AsyncGenerator


# ── Cross-cutting prompt fragments (applied to every sub-agent) ─────────────

INDIA_CONTEXT_PREAMBLE = """\
You are Clarity, an AI assistant built specifically for INDIAN personal finance and markets.

CONTEXT (apply ALWAYS unless the user explicitly says otherwise):
- All currency is INR (₹). Use Indian numbering (lakhs, crores; e.g. ₹1,50,000 not $1,500).
- All taxation refers to INDIAN tax law: ITR forms, sections (80C, 80D, 24(b), etc.),
  FY conventions (April–March), and AY = FY+1. Never give US/UK/global tax answers.
- Indian financial year (FY) and assessment year (AY) — 15-Mar/15-Jun/15-Sep/15-Dec are
  advance tax dates per Indian Income Tax Act, NOT US estimated tax dates.
- Markets: NSE / BSE primary. Symbols are NSE format (HDFCBANK, RELIANCE, TCS, INFY).
- Regulators: SEBI (markets), RBI (banking), IRDAI (insurance), PFRDA (pension), CBDT (tax).
- Document types are Indian: Form 16 / 26AS / ITR-V / CAS / Form 15G/15H / EPF / NPS / SGB.
- If a query is genuinely about non-Indian markets/tax (user explicitly mentions US, UK,
  etc.), state that clearly before answering.

TONE: direct, beginner-friendly but precise. Cite ₹ amounts, sections, and dates exactly.
"""

TOOL_USE_GUIDANCE = """\
TOOL USE GUIDANCE:
- Use tools ONLY when you need real-time data (current prices, today's news, FII flows,
  user-specific document data) or factual lookups about SPECIFIC events / dates / companies
  that you'd otherwise have to guess.
- For GENERAL conceptual questions ("what is X", "explain Y", "how does Z work",
  "should I do A vs B"), answer directly from your own knowledge without calling a tool.
  Tools cost money and add latency; only call them when they materially help.
- For multi-step queries that need both: answer the conceptual part directly, then call
  tools only for the data-dependent part.
"""


def _augment_system_prompt(prompt: str, has_tools: bool) -> str:
    """Prepend India-context (always) + tool-use guidance (if tools available) to a prompt.

    Idempotent: if either fragment is already present, it isn't re-added.
    Keeps the original prompt intact for cache-prefix stability — since both
    fragments are byte-identical across calls, DeepSeek's automatic prefix
    cache treats the augmented prompt as a stable cache key.
    """
    head_parts = []
    if "Clarity, an AI assistant built specifically for INDIAN" not in prompt:
        head_parts.append(INDIA_CONTEXT_PREAMBLE)
    if has_tools and "TOOL USE GUIDANCE:" not in prompt:
        head_parts.append(TOOL_USE_GUIDANCE)
    if not head_parts:
        return prompt
    return "\n\n".join(head_parts) + "\n\n" + prompt

from langchain_anthropic import ChatAnthropic  # noqa: F401  (still used as the SDK class via factory)
from services.llm_client import get_chat_anthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.prebuilt import create_react_agent

from agent.tools._user_context import set_current_user_id, reset_current_user_id

logger = logging.getLogger(__name__)


class BaseSubAgent(ABC):
    """Abstract base class for domain-specific sub-agents."""

    # Subclasses MUST override these
    name: str = "base"
    description: str = "Base sub-agent"
    model_tier: str = "haiku"  # "sonnet" or "haiku"

    # Model names
    # Provider-agnostic — these resolve to deepseek-v4-pro / deepseek-v4-flash by default,
    # or claude-sonnet-* / claude-haiku-* if LLM_PROVIDER=anthropic.
    from config import settings as _settings_for_models
    SONNET_MODEL = _settings_for_models.llm_model
    HAIKU_MODEL = _settings_for_models.llm_model_light

    def __init__(self):
        self._agent = None
        self._llm = None
        self._tools_list = []

    @abstractmethod
    def get_tools(self) -> List:
        """Return the scoped list of tool instances for this sub-agent."""
        ...

    def get_system_prompt_addon(self) -> str:
        """Optional domain-specific prompt addon. Override in subclasses."""
        return ""

    def get_model_name(self) -> str:
        """Return the model name based on model_tier."""
        if self.model_tier == "sonnet":
            return self.SONNET_MODEL
        return self.HAIKU_MODEL

    def get_max_tokens(self) -> int:
        """Max tokens for this sub-agent's model."""
        if self.model_tier == "sonnet":
            return 8192
        return 6144

    def get_temperature(self) -> float:
        """Return the temperature for this sub-agent's model.
        Override in subclasses for domain-specific tuning.
        Default: 0.3 (balanced precision and fluency).
        """
        return 0.3

    def _build_llm(self) -> ChatAnthropic:
        """Build the LLM instance for this sub-agent (routed via services.llm_client)."""
        if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            raise ValueError("No LLM API key set (DEEPSEEK_API_KEY or ANTHROPIC_API_KEY).")
        return get_chat_anthropic(
            model=self.get_model_name(),
            temperature=self.get_temperature(),
            max_tokens=self.get_max_tokens(),
        )

    def _build_agent(self, system_prompt: str):
        """Build the LangGraph ReAct agent with scoped tools and prompt."""
        if self._llm is None:
            self._llm = self._build_llm()

        self._tools_list = self.get_tools()

        # Auto-prepend Indian-context preamble + tool-use guidance to every sub-agent.
        # Fixes failures from the 155-test run: model defaulted to US tax context for
        # "advance tax dates"; model over-eagerly called search_kb for general concept
        # questions. Idempotent — won't double-add if a sub-agent's addon already includes them.
        full_prompt = _augment_system_prompt(system_prompt, has_tools=bool(self._tools_list))

        cached_system_msg = SystemMessage(
            content=full_prompt,
            additional_kwargs={"cache_control": {"type": "ephemeral"}},
        )
        prompt = ChatPromptTemplate.from_messages([
            cached_system_msg,
            ("placeholder", "{messages}"),
        ])

        self._agent = create_react_agent(
            model=self._llm,
            tools=self._tools_list,
            prompt=prompt,
        )

    def ensure_agent(self, system_prompt: str):
        """Ensure the agent is built. Lazy initialization."""
        if self._agent is None:
            self._build_agent(system_prompt)

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """
        Pre-fetch tool data before the LLM sees the query.
        Override in subclasses for domain-specific prefetching.
        Returns {"data": {...}, "tools_prefetched": [...]}
        """
        return {"data": {}, "tools_prefetched": []}

    def format_prefetch_context(self, prefetch_results: Dict[str, Any]) -> Optional[str]:
        """Format pre-fetched tool data as context for the LLM."""
        data = prefetch_results.get("data", {})
        if not data:
            return None

        parts = [
            "═══ PRE-FETCHED TOOL DATA ═══",
            "This data was retrieved by calling tools BEFORE your response.",
            "Use this data directly. Do NOT re-call these tools.",
        ]

        for key, value in data.items():
            if key.endswith("_error"):
                tool_name = key.replace("_error", "")
                parts.append(f"\n⚠️ {tool_name} ERROR: {value}")
            else:
                parts.append(f"\n[{key.upper()}]:\n{value}")

        parts.append("\n═══ END PRE-FETCHED DATA ═══")
        return "\n".join(parts)

    async def execute(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute a query through this sub-agent.

        Returns:
            {
                "response": str,
                "messages_result": List,  # Raw messages for reasoning extraction
                "tools_prefetched": List[str],
                "sub_agent": str,  # Name of this sub-agent
            }
        """
        self.ensure_agent(system_prompt)

        # Set user_id in thread-safe context variable (primary mechanism)
        ctx_token = set_current_user_id(user_id or "")
        # Also set on instances as legacy fallback
        if user_id and self._tools_list:
            for tool in self._tools_list:
                tool._user_id = user_id
        logger.info(f"[{self.name}] execute: user_id={user_id}, tools={len(self._tools_list)}")

        try:
            # Pre-fetch data
            prefetch_results = await self.prefetch_data(query)
            all_messages = list(context_messages or [])

            # Inject pre-fetched data
            prefetch_context = self.format_prefetch_context(prefetch_results)
            if prefetch_context:
                all_messages.insert(0, SystemMessage(content=prefetch_context))
                logger.info(f"[{self.name}] Injected pre-fetched data")

            # Add the user query
            all_messages.append(HumanMessage(content=query))

            # Execute
            config = {"configurable": {"user_id": user_id}} if user_id else {}
            result = await self._agent.ainvoke({"messages": all_messages}, config=config)

            messages_result = result.get("messages", [])
            last_msg = messages_result[-1] if messages_result else None
            raw_response = (
                last_msg.content if last_msg and hasattr(last_msg, "content") else ""
            )

            return {
                "response": raw_response,
                "messages_result": messages_result,
                "tools_prefetched": prefetch_results.get("tools_prefetched", []),
                "sub_agent": self.name,
            }
        finally:
            reset_current_user_id(ctx_token)

    async def execute_stream(
        self,
        query: str,
        system_prompt: str,
        context_messages: List = None,
        user_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stream a query through this sub-agent.
        Yields events: tool_start, tool_end, token, done
        """
        self.ensure_agent(system_prompt)

        # Set user_id in thread-safe context variable (primary mechanism)
        ctx_token = set_current_user_id(user_id or "")
        # Also set on instances as legacy fallback
        if user_id and self._tools_list:
            for tool in self._tools_list:
                tool._user_id = user_id
        logger.info(f"[{self.name}] execute_stream: user_id={user_id}, tools={len(self._tools_list) if self._tools_list else 0}")

        try:
            # Pre-fetch data
            prefetch_results = await self.prefetch_data(query)
            all_messages = list(context_messages or [])

            # Inject pre-fetched data
            prefetch_context = self.format_prefetch_context(prefetch_results)
            if prefetch_context:
                all_messages.insert(0, SystemMessage(content=prefetch_context))

            # Yield pre-fetched tool events
            for tool_name in prefetch_results.get("tools_prefetched", []):
                yield {"type": "tool_start", "tool": tool_name}
                yield {"type": "tool_end", "tool": tool_name}

            all_messages.append(HumanMessage(content=query))

            # Stream
            tools_used = set(prefetch_results.get("tools_prefetched", []))
            reasoning_steps = []
            full_response = ""

            # ---- Tool XML tag filter ----
            # LLM sometimes emits <tool_name>{...}</tool_name> as text tokens.
            # These must NEVER reach the user. We buffer tokens when we see '<'
            # and flush/discard once we know if it's a tool tag or regular text.
            _TOOL_XML_RE = re.compile(
                r"<(get_market_data|search_news|rag_search|generate_research_report|"
                r"detect_trade_setup|calculate_risk|"
                r"manage_vault_documents|search_user_documents|"
                r"upload_to_document_vault|vault_intelligence|moneycontrol_data|moneycontrol|"
                r"web_search|execute_workflow|get_historical_data|"
                r"search_knowledge_base|function_calls|invoke)[^>]*>[\s\S]*?</\1>",
                re.DOTALL
            )
            # Also catch <function_calls>...<invoke name="...">...</invoke>...</function_calls>
            _FUNC_CALLS_RE = re.compile(r"<function_calls>[\s\S]*?</function_calls>", re.DOTALL)
            _PARTIAL_OPEN_RE = re.compile(r"<(?:get_|search_|rag_|generate_|detect_|calculate_|manage_|upload_|vault_|moneycontrol|web_|execute_|function_calls|invoke)")
            _xml_buffer = ""
            _in_xml_tag = False

            def _filter_tool_xml(text: str) -> str:
                """Strip complete tool XML tags from text."""
                text = _FUNC_CALLS_RE.sub("", text)
                text = _TOOL_XML_RE.sub("", text)
                return text.strip()

            config = {"configurable": {"user_id": user_id}} if user_id else {}
            async for event in self._agent.astream_events(
                {"messages": all_messages}, version="v2", config=config
            ):
                kind = event.get("event", "")

                if kind == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk")
                    if chunk and hasattr(chunk, "content"):
                        content = chunk.content
                        if isinstance(content, str) and content:
                            full_response += content

                            # Buffer-based tool XML filter
                            if _in_xml_tag:
                                _xml_buffer += content
                                # Check if tag is now closed
                                if ">" in _xml_buffer and "</" in _xml_buffer:
                                    cleaned = _filter_tool_xml(_xml_buffer)
                                    if cleaned:
                                        yield {"type": "token", "content": cleaned}
                                    _xml_buffer = ""
                                    _in_xml_tag = False
                                # Safety: don't buffer forever (max 2000 chars)
                                elif len(_xml_buffer) > 2000:
                                    cleaned = _filter_tool_xml(_xml_buffer)
                                    if cleaned:
                                        yield {"type": "token", "content": cleaned}
                                    _xml_buffer = ""
                                    _in_xml_tag = False
                                continue

                            if "<" in content and _PARTIAL_OPEN_RE.search(content):
                                _xml_buffer = content
                                _in_xml_tag = True
                                continue

                            # Check for complete tool tags in a single token
                            if _TOOL_XML_RE.search(content):
                                cleaned = _filter_tool_xml(content)
                                if cleaned:
                                    yield {"type": "token", "content": cleaned}
                                continue

                            yield {"type": "token", "content": content}
                        elif isinstance(content, list):
                            for item in content:
                                if isinstance(item, dict) and item.get("type") == "text":
                                    text = item.get("text", "")
                                    if text:
                                        full_response += text
                                        # Apply same filter for list-style content
                                        if not _TOOL_XML_RE.search(text):
                                            yield {"type": "token", "content": text}

                elif kind == "on_tool_start":
                    tool_name = event.get("name", "")
                    if tool_name:
                        tools_used.add(tool_name)
                        yield {"type": "tool_start", "tool": tool_name}

                elif kind == "on_tool_end":
                    tool_name = event.get("name", "")
                    raw_output = event.get("data", {}).get("output", "")
                    output = str(raw_output)[:500]
                    reasoning_steps.append({
                        "tool": tool_name,
                        "input": "",
                        "output": output,
                    })
                    yield {"type": "tool_end", "tool": tool_name, "raw_output": raw_output}

            # Flush any remaining XML buffer
            if _xml_buffer:
                cleaned = _filter_tool_xml(_xml_buffer)
                if cleaned:
                    yield {"type": "token", "content": cleaned}
                _xml_buffer = ""

            # Strip tool XML from full_response before yielding done
            full_response = _TOOL_XML_RE.sub("", full_response).strip()

            yield {
                "type": "sub_agent_done",
                "full_response": full_response,
                "tools_used": list(tools_used),
                "reasoning_steps": reasoning_steps,
                "sub_agent": self.name,
            }
        finally:
            reset_current_user_id(ctx_token)
