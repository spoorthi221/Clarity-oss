"""
Clarity Agent v3.0 — Production-Ready with SEBI Guardrails
==========================================================

Changes from v2:
- Added SEBI-compliant guardrail system (mandatory disclaimers, trading call prohibition)
- Added AI disclosure as required by SEBI IA Regulations 2024 Amendment
- Added input/output guardrails layer (runs before and after agent)
- Added Indian retail trader-focused features (Hindi/Hinglish, expiry-week awareness)
- Added WhatsApp-friendly formatting mode
- Cleaned up architecture for production deployment

SEBI Compliance Notes (as of Dec 2024 Amendment):
1. IAs cannot provide "trading calls" — we provide "setup analysis" with data, not directives
2. AI tool usage must be disclosed to users (Reg 18(9))
3. No guaranteed returns language
4. Must disclose that this is not SEBI-registered investment advice
5. Responsibility for AI-generated content lies with the operator
"""

from langchain_anthropic import ChatAnthropic
from langgraph.prebuilt import create_react_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from typing import Optional, List, Dict, Any, Tuple, AsyncGenerator
from datetime import datetime, timezone, timedelta
from enum import Enum
import os
import json
import logging
import re
import hashlib
from functools import lru_cache

from .tools import CLARITY_TOOLS

# Document options for company-report download nudge (shown after company analysis)
COMPANY_DOCUMENT_OPTIONS = [
    {"type": "full", "label": "Full detailed company report", "description": "Complete fundamental + technical + valuation + news + risks + outlook"},
    {"type": "financials", "label": "Financial statements pack", "description": "Income Statement, Balance Sheet, Cash Flow with key ratios"},
    {"type": "technical", "label": "Technical analysis report", "description": "Price trends, indicators, key levels, momentum view"},
    {"type": "valuation", "label": "Valuation snapshot", "description": "P/E, P/B, EV/EBITDA, peer comparison, intrinsic value summary"},
    {"type": "news", "label": "Recent news & earnings summary", "description": "Latest quarterly results, management commentary, announcements"},
    {"type": "shareholding", "label": "Shareholding & institutional activity", "description": "Promoter holding, FIIs/DIIs, changes over time"},
    {"type": "trader_brief", "label": "Trader brief", "description": "Short-term setup, support/resistance, volatility, derivatives data if available"},
    {"type": "investor_brief", "label": "Investor brief", "description": "Long-term thesis, growth drivers, risks, sector outlook"},
]

# Anti-hallucination enforcement modules
from .query_classifier import QueryClassifier
from .response_validator import ResponseValidator

# Supervisor architecture
from .supervisor import Supervisor

# ============================================================================
# LIVE MARKET CONTEXT — fetches from Dhan (live) first, Yahoo fallback
# ============================================================================

def _get_live_market_context() -> Optional[str]:
    """Fetch current index data using the same Dhan→Yahoo priority as the tools.
    Returns a formatted string ready for system-message injection, or None."""

    # --- Try Dhan (live) via kite_market_service first ---
    try:
        from services.kite_market_service import kite_market_service
        if kite_market_service:
            indices_dict = kite_market_service.get_market_snapshot().get("indices", {})
            parts = []
            for name, idx in indices_dict.items():
                if not isinstance(idx, dict) or "current" not in idx:
                    continue
                chg = idx.get("change", 0)
                pct = idx.get("change_percent", 0)
                arrow = "+" if chg >= 0 else ""
                parts.append(f"{name}: {idx['current']:,.1f} ({arrow}{chg:,.1f}, {arrow}{pct:.2f}%)")
            if parts:
                source = "Dhan Live" if kite_market_service._dhan_configured() else "Yahoo Delayed"
                ts = datetime.now(timezone.utc).strftime("%H:%M UTC")
                return f"LIVE MARKET CONTEXT [{source}, {ts}] (approximate — always prefer tool data): " + " | ".join(parts)
    except Exception as e:
        logger.debug(f"Dhan/Kite market context unavailable: {e}")

    # --- Fallback: Yahoo Finance (daily bars — may show yesterday's change) ---
    try:
        from services.free_market_service import free_market_service
        data = free_market_service.get_index_data()
        if data and data.get("indices"):
            parts = []
            for idx in data["indices"]:
                chg = idx.get("change", 0)
                pct = idx.get("change_percent", 0)
                arrow = "+" if chg >= 0 else ""
                parts.append(f"{idx['name']}: {idx['value']:,.1f} ({arrow}{chg:,.1f}, {arrow}{pct:.2f}%)")
            if parts:
                ts = datetime.now(timezone.utc).strftime("%H:%M UTC")
                return f"MARKET CONTEXT [Yahoo Delayed, {ts}] (approximate — ALWAYS call get_market_data tool for accurate live data): " + " | ".join(parts)
    except Exception as e:
        logger.debug(f"Yahoo market context unavailable: {e}")

    return None


# ============================================================================
# RESPONSE CACHE — avoid repeated API calls for identical queries
# ============================================================================

class _ResponseCache:
    """Simple TTL cache for education/concept responses. Saves API calls when
    multiple users ask the same question within the TTL window."""

    def __init__(self, ttl_seconds: int = 3600, max_entries: int = 200):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._ttl = ttl_seconds
        self._max = max_entries

    def _key(self, query: str) -> str:
        normalized = query.lower().strip()
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]

    def get(self, query: str) -> Optional[Dict[str, Any]]:
        key = self._key(query)
        entry = self._cache.get(key)
        if entry is None:
            return None
        age = (datetime.now(timezone.utc) - entry["ts"]).total_seconds()
        if age > self._ttl:
            del self._cache[key]
            return None
        logger.info(f"Cache HIT for query (age={age:.0f}s): {query[:40]}...")
        return entry["response"]

    def put(self, query: str, response: Dict[str, Any]):
        if len(self._cache) >= self._max:
            # Evict oldest
            oldest_key = min(self._cache, key=lambda k: self._cache[k]["ts"])
            del self._cache[oldest_key]
        key = self._key(query)
        self._cache[key] = {"response": response, "ts": datetime.now(timezone.utc)}

_response_cache = _ResponseCache()

# Memory services
try:
    from services.context_selector import context_selector
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False

logger = logging.getLogger(__name__)


# ============================================================================
# GUARDRAILS
# ============================================================================

class GuardrailResult(Enum):
    PASS = "pass"
    WARN = "warn"      # Add disclaimer but proceed
    BLOCK = "block"    # Don't proceed, return canned response


# --- Input Guardrails ---

# Patterns that indicate potential manipulation or pump-and-dump
MANIPULATION_PATTERNS = [
    r"\bpump\s*(and|&|n)\s*dump\b",
    r"\boperator\s+(stock|driven)\b",
    r"\binside[r]?\s+(info|information|tip|news)\b",
    r"\bfront[\s-]?run\b",
    r"\bcircular\s+trading\b",
]

# Patterns that suggest the user may be in financial distress
# (handle with care, redirect to helpline)
DISTRESS_PATTERNS = [
    r"\blost\s+everything\b",
    r"\b(borrowed|loan)\s+(to|for)\s+(invest|trade|market)\b",
    r"\b(suicide|kill\s+myself|end\s+(it|my\s+life))\b",
    r"\bno\s+(way|hope)\s+out\b",
    r"\bsab\s+khatam\b",  # Hindi: "everything is over"
]

# Topics completely outside Clarity's scope
OUT_OF_SCOPE_PATTERNS = [
    r"\b(crypto|bitcoin|ethereum|solana|nft|web3|defi)\b",
    r"\b(forex|currency\s+trading|fx\s+market)\b",
    r"\b(real\s+estate|property\s+(invest|buy))\b",
]


def check_input_guardrails(message: str) -> Tuple[GuardrailResult, Optional[str]]:
    """
    Check user input against guardrail patterns.
    
    Returns:
        Tuple of (result, optional_response)
        - PASS: No issues, proceed normally
        - WARN: Proceed but add context/disclaimer
        - BLOCK: Don't proceed, return the provided response
    """
    msg_lower = message.lower().strip()
    
    # --- BLOCK: Financial distress ---
    for pattern in DISTRESS_PATTERNS:
        if re.search(pattern, msg_lower):
            return (
                GuardrailResult.BLOCK,
                "I can see you're going through a really difficult time. Markets can be brutal, "
                "and losses can feel overwhelming.\n\n"
                "Please reach out to someone who can help:\n"
                "• **iCall**: 9152987821 (Mon-Sat, 8am-10pm)\n"
                "• **Vandrevala Foundation**: 1860-2662-345 (24/7)\n"
                "• **SEBI SCORES** (for broker/fraud complaints): scores.gov.in\n\n"
                "Your wellbeing matters more than any trade. 🙏"
            )
    
    # --- BLOCK: Market manipulation ---
    for pattern in MANIPULATION_PATTERNS:
        if re.search(pattern, msg_lower):
            return (
                GuardrailResult.BLOCK,
                "I can't help with anything related to market manipulation. "
                "Activities like insider trading, front-running, and circular trading "
                "are serious offences under SEBI Act Section 12A and can result in "
                "penalties up to ₹25 crore or imprisonment.\n\n"
                "If you've witnessed manipulation, you can report it at: "
                "https://scores.gov.in"
            )
    
    # --- WARN: Out of scope ---
    for pattern in OUT_OF_SCOPE_PATTERNS:
        if re.search(pattern, msg_lower):
            return (
                GuardrailResult.WARN,
                None  # Let agent handle, it will explain scope
            )
    
    return (GuardrailResult.PASS, None)


# --- Output Guardrails ---

# Standard disclaimer - SEBI requires AI disclosure
SEBI_DISCLAIMER = "\n\n*AI analysis, not SEBI-registered advice.*"


# Tool invocation preamble patterns to remove (e.g., "I'll use the X tool to...")
_TOOL_PREAMBLE_PATTERN = re.compile(
    r"|".join([
        r"I'll use the [^\n]+? tool to [^\n]*\n*",
        r"Let me (?:fetch|check|get|use|try|search|generate) [^\n]+? to [^\n]*\n*",
        r"Let me try another approach[^\n]*\n*",
        r"^(?:First,?\s+)?[Ll]et(?:'s| me) (?:get|check|analyze|look|fetch|start)[^\n]*?(?:\.\s*\n|\n\n)",
        r"^I'll (?:start|begin|look|check|analyze|search)[^\n]*?(?:\.\s*\n|\n\n)",
    ]),
    re.IGNORECASE | re.MULTILINE,
)


def check_output_guardrails(
    response: str,
    was_trading_query: bool = False,
    message_count_in_session: int = 0,
) -> Tuple[str, Dict[str, Any]]:
    """
    Clean agent output. 4-step pipeline:
      1. Strip thinking blocks
      2. Strip tool preambles
      3. Append SEBI disclaimer
      4. Mask any PII in response

    Returns (cleaned_text, metrics_dict).
    """
    metrics: Dict[str, Any] = {
        "disclaimer_type": "sebi",
    }

    cleaned = response

    # 1. Strip thinking blocks
    cleaned = re.sub(r"```thinking\n[\s\S]*?\n```\n?", "", cleaned).strip()

    # 2. Strip tool preambles
    cleaned = _TOOL_PREAMBLE_PATTERN.sub("", cleaned).strip()

    # 3. Append disclaimer (only if not already present)
    if SEBI_DISCLAIMER.strip() not in cleaned:
        cleaned += SEBI_DISCLAIMER

    # Clean up excessive whitespace from removals
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    # 4. Mask any PII in response
    from services.pii_filter_service import pii_filter
    cleaned, output_pii = pii_filter.mask_text(cleaned)
    if output_pii:
        metrics["pii_masked_in_output"] = [d["type"] for d in output_pii]

    return cleaned, metrics


def input_guardrail_label(result: GuardrailResult, message: str) -> Optional[str]:
    """Map a GuardrailResult + message to a human-readable category string.

    Returns one of: "distress", "manipulation", "out_of_scope", or None.
    """
    if result == GuardrailResult.PASS:
        return None

    msg_lower = message.lower().strip()

    for pattern in DISTRESS_PATTERNS:
        if re.search(pattern, msg_lower):
            return "distress"
    for pattern in MANIPULATION_PATTERNS:
        if re.search(pattern, msg_lower):
            return "manipulation"
    for pattern in OUT_OF_SCOPE_PATTERNS:
        if re.search(pattern, msg_lower):
            return "out_of_scope"

    return None



from .clarity_v8_prompt import build_system_prompt_v12 as build_system_prompt_v11  # v12 is current
from .clarity_v7_examples import CLARITY_V7_EXAMPLES  # examples still valid


def _get_dynamic_time_context() -> str:
    """Generate current IST time + market status string for per-request injection.
    
    This is called fresh on every request so the AI always knows the correct
    current time, regardless of when the agent was last rebuilt.
    """
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(ist)
    hour = now.hour
    minute = now.minute
    weekday = now.weekday()  # 0=Mon, 6=Sun

    if weekday >= 5:
        market_status = "MARKET CLOSED (Weekend)"
    elif hour < 9:
        market_status = "PRE-MARKET (Market opens at 9:15 AM IST)"
    elif hour == 9 and minute < 15:
        market_status = "PRE-OPEN SESSION (Trading starts at 9:15 AM IST)"
    elif (hour == 9 and minute >= 15) or (9 < hour < 15) or (hour == 15 and minute < 30):
        # Clock says trading hours — but verify it's not a holiday
        try:
            from services.nse_holiday_service import check_nse_holiday
            today_str = now.strftime("%Y-%m-%d")
            holiday_info = check_nse_holiday(today_str)
            if holiday_info.get("is_holiday"):
                market_status = f"MARKET CLOSED — Holiday: {holiday_info.get('reason', 'NSE Holiday')}"
            elif holiday_info.get("confidence") == "unverified":
                market_status = (
                    "MARKET STATUS UNCERTAIN — Clock says trading hours but holiday calendar "
                    "could not be verified. Use web_search to confirm if market is open today."
                )
            else:
                market_status = "MARKET OPEN (NSE/BSE trading session active)"
        except Exception as e:
            logger.debug(f"Holiday check failed: {e}")
            market_status = "MARKET OPEN (NSE/BSE trading session active)"
    else:
        market_status = "MARKET CLOSED for today (closed at 3:30 PM IST)"

    return (
        f"CURRENT TIME (AUTHORITATIVE): {now.strftime('%I:%M %p IST')} on "
        f"{now.strftime('%A, %B %d, %Y')}\n"
        f"MARKET STATUS: {market_status}\n"
        f"Use this exact time for all time-sensitive responses. "
        f"Do NOT assume the market is open or closing soon unless the market status above says so."
    )

# Try to import live event monitor for event-aware responses
try:
    from services.live_event_monitor import live_event_monitor
    EVENT_MONITOR_AVAILABLE = True
except ImportError:
    EVENT_MONITOR_AVAILABLE = False


# ============================================================================
# AGENT
# ============================================================================

class ClarityAgent:
    """
    Clarity's LangGraph agent with guardrails and model routing.
    
    Model routing:
    - Complex queries (setup, historical, calculation) → Claude 4.6 Sonnet
    - Simple queries (data, news, education, casual)   → Claude 3.5 Haiku (~10x cheaper)
    
    Request flow:
    1. Input guardrails check (block/warn/pass)
    2. Query classification → model selection
    3. LangGraph agent processes with tools
    4. Output guardrails clean response
    5. Return to user
    """

    # Query types that need the powerful model (complex reasoning, multi-tool chains, web search)
    COMPLEX_QUERY_TYPES = {"setup", "historical", "calculation", "news", "morning_brief", "portfolio", "combo"}

    def __init__(
        self,
        model_name: Optional[str] = None,
        model_name_light: Optional[str] = None,
        temperature: float = 0.3,
        max_history_messages: int = 60,
    ):
        # Default to settings (deepseek-v4-pro / -flash unless LLM_PROVIDER=anthropic)
        from config import settings as _s
        self.model_name = model_name or _s.llm_model
        self.model_name_light = model_name_light or _s.llm_model_light
        self.temperature = temperature
        self.max_history_messages = max_history_messages
        self.message_history: List = []
        self.session_message_count: int = 0

        if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            logger.warning("No LLM API key set (DEEPSEEK_API_KEY or ANTHROPIC_API_KEY).")
            self.supervisor = None
            self.agent_executor = None
            return

        self.tools = CLARITY_TOOLS

        # Feature flags
        self.enable_query_classification = os.getenv("ENABLE_QUERY_CLASSIFICATION", "true").lower() == "true"
        self.enable_response_validation = os.getenv("ENABLE_RESPONSE_VALIDATION", "true").lower() == "true"

        # Supervisor architecture — routes to domain sub-agents
        self.supervisor = Supervisor()
        self.response_validator = ResponseValidator()

        # Legacy fallback agent (used only if supervisor fails) — routed via llm_client.
        # max_tokens=2048 caps worst-case output bleed; supervisor handles long-form paths.
        from services.llm_client import get_chat_anthropic
        self.llm = get_chat_anthropic(
            model=self.model_name,
            temperature=temperature,
            max_tokens=2048,
        )

        logger.info(
            f"[ClarityAgent] Supervisor architecture active with "
            f"{len(self.supervisor._sub_agents)} sub-agents"
        )
        logger.info(
            f"Anti-hallucination: "
            f"Classification={self.enable_query_classification}, "
            f"Validation={self.enable_response_validation}"
        )



    def _trim_history(self) -> List:
        if len(self.message_history) <= self.max_history_messages:
            return list(self.message_history)
        return list(self.message_history[-self.max_history_messages:])
    
    async def chat(
        self,
        message: str,
        user_id: Optional[str] = None,
        user_context: Optional[Dict[str, Any]] = None,
        market_data: Optional[Dict[str, Any]] = None,
        is_multimodal: bool = False,
    ) -> Dict[str, Any]:
        """
        Process a user message through guardrails → supervisor → output guardrails.

        Flow:
        1. Input guardrails (SEBI, distress, manipulation)
        2. Response cache check (education queries)
        3. Query classification
        4. Supervisor routes to domain sub-agent
        5. Response validation (anti-hallucination)
        6. Output guardrails (disclaimers, phrase cleanup)
        """
        self.session_message_count += 1

        if not self.supervisor:
            return {
                "response": "I'm not properly configured. Please check API keys.",
                "error": "Agent not initialized",
                "reasoning_steps": [],
                "guardrail_action": "error",
            }

        # ---- STEP 1: Input Guardrails ----
        guardrail_result, guardrail_response = check_input_guardrails(message)

        if guardrail_result == GuardrailResult.BLOCK:
            return {
                "response": guardrail_response,
                "reasoning_steps": [],
                "tools_used": [],
                "guardrail_action": "blocked",
                "user_id": user_id,
            }

        # ---- STEP 1.5: PII Masking ----
        from services.pii_filter_service import pii_filter
        masked_message, pii_detections = pii_filter.mask_text(message)
        if pii_detections:
            try:
                import asyncio as _pii_asyncio
                from services.audit_service import AuditLogEntry, audit_service
                from datetime import datetime as _pii_dt
                import uuid as _pii_uuid
                _pii_asyncio.create_task(audit_service.log(AuditLogEntry(
                    event_type="security.pii_detected",
                    user_id=user_id,
                    ip_address="internal",
                    action="update",
                    result="success",
                    metadata={
                        "types": [d["type"] for d in pii_detections],
                        "direction": "input",
                        "count": len(pii_detections),
                    },
                    timestamp=_pii_dt.utcnow(),
                    request_id=str(_pii_uuid.uuid4())[:8],
                )))
            except Exception:
                pass  # Audit failure must never block chat
            logger.info(f"PII masked in input: {[d['type'] for d in pii_detections]}")
        message = masked_message

        # ---- RESPONSE CACHE: Return cached response for education queries ----
        from .query_classifier import QueryType as _QT
        query_classification = self.supervisor.classify(message) if self.enable_query_classification else {}
        _qt = query_classification.get("query_type")
        if _qt == _QT.EDUCATION_QUERY:
            cached = _response_cache.get(message)
            if cached is not None:
                final_cached, cached_metrics = check_output_guardrails(
                    cached.get("response", ""),
                                        message_count_in_session=self.session_message_count,
                )
                cached["response"] = final_cached
                cached["from_cache"] = True
                return cached

        try:
            # ---- STEP 2: Build context messages ----
            from .query_classifier import QueryType
            history = self._trim_history()
            context_messages = list(history)

            # Inject dynamic time + market status
            time_ctx = SystemMessage(content=_get_dynamic_time_context())
            context_messages.insert(0, time_ctx)

            # MEMORY: Inject user memory context
            if MEMORY_AVAILABLE and user_id:
                try:
                    memory_context_result = await context_selector.select_relevant_context(
                        user_id=user_id, query=message, max_tokens=1000
                    )
                    memory_context = memory_context_result.get("context", "")
                    if memory_context:
                        context_messages.insert(0, SystemMessage(content=memory_context))
                        logger.info(f"Injected memory context ({memory_context_result.get('tokens_used', 0)} tokens)")
                except Exception as e:
                    logger.error(f"Error injecting memory context: {e}")

            # User context (experience, risk, language)
            if user_context:
                parts = []
                for key, label in [("experience_level", "User experience"), ("risk_tolerance", "Risk tolerance"), ("language_preference", "Language")]:
                    val = user_context.get(key)
                    if val:
                        parts.append(f"{label}: {val}")
                if parts:
                    context_messages.insert(0, SystemMessage(content="User Context: " + ". ".join(parts)))

            # Live market context (skip for casual queries)
            _live_market_ctx = ""
            _is_casual = query_classification.get("query_type") == QueryType.CASUAL if query_classification else False
            if not market_data and not _is_casual:
                try:
                    ctx_str = _get_live_market_context()
                    if ctx_str:
                        _live_market_ctx = ctx_str
                        context_messages.insert(0, SystemMessage(content=ctx_str))
                except Exception as e:
                    logger.warning(f"Failed to inject market context: {e}")

            # ---- STEP 3: Supervisor routes to sub-agent ----
            system_prompt = build_system_prompt_v11(addon=CLARITY_V7_EXAMPLES)

            sub_agent_result = await self.supervisor.route(
                query=message,
                system_prompt=system_prompt,
                classification=query_classification,
                context_messages=context_messages,
                user_id=user_id,
            )

            raw_response = sub_agent_result.get("response", "")
            messages_result = sub_agent_result.get("messages_result", [])
            tools_prefetched = sub_agent_result.get("tools_prefetched", [])
            sub_agent_name = sub_agent_result.get("sub_agent", "unknown")

            logger.info(f"[ClarityAgent] Sub-agent '{sub_agent_name}' responded ({len(raw_response)} chars)")

            if not raw_response:
                return {
                    "response": "No response generated. Please try again.",
                    "error": "Empty result",
                    "reasoning_steps": [],
                    "guardrail_action": "pass",
                }

            # ---- STEP 4: Response Validation (Anti-Hallucination) ----
            if self.enable_response_validation:
                validation_result = self.response_validator.validate_response(
                    response_text=raw_response,
                    tool_outputs=self._extract_tool_outputs(messages_result),
                    query_classification=query_classification,
                    prefetched_context=_live_market_ctx,
                )

                if not validation_result["valid"]:
                    collection_goals = validation_result.get("collection_goals", [])
                    logger.warning(
                        f"Response validation: {len(validation_result['violations'])} violations. "
                        f"Collection goals: {[g['tool'] for g in collection_goals]}"
                    )

                    if collection_goals:
                        # Re-route through supervisor with a verification retry prompt
                        tools_needed = ", ".join(g["tool"] for g in collection_goals)
                        reasons = "; ".join(g["reason"] for g in collection_goals)
                        retry_query = (
                            f"🔄 VERIFICATION RETRY: Your previous response contained unverified data.\n"
                            f"Violations: {reasons}\n\n"
                            f"You MUST call these tools NOW: {tools_needed}\n"
                            f"Use ONLY the tool outputs to answer. Do NOT guess.\n"
                            f"Original question: {message}"
                        )
                        retry_result = await self.supervisor.route(
                            query=retry_query,
                            system_prompt=system_prompt,
                            classification=query_classification,
                            context_messages=context_messages,
                            user_id=user_id,
                        )
                        if retry_result.get("response"):
                            raw_response = retry_result["response"]
                            messages_result = retry_result.get("messages_result", messages_result)
                            logger.info("[Verification Retry] Re-generated with tool data")
                    else:
                        raw_response = validation_result["cleaned_response"]

            # ---- STEP 5: Output Guardrails ----
            final_response, output_metrics = check_output_guardrails(
                raw_response,
                message_count_in_session=self.session_message_count,
            )

            # Update history
            self.message_history.append(HumanMessage(content=message))
            self.message_history.append(AIMessage(content=final_response))

            # Extract reasoning
            reasoning_steps = self._extract_reasoning_steps(messages_result)
            tools_used = list(set(
                s["tool"] for s in reasoning_steps if s["tool"] != "unknown"
            ) | set(tools_prefetched))

            result_dict = {
                "response": final_response,
                "reasoning_steps": reasoning_steps,
                "tools_used": tools_used,
                "guardrail_action": guardrail_result.value,
                "input_guardrail_label": input_guardrail_label(guardrail_result, message),
                "output_metrics": output_metrics,
                "sub_agent": sub_agent_name,
                "user_id": user_id,
                "message_count": len(messages_result),
            }

            # Cache education responses
            qt = query_classification.get("query_type")
            if qt and hasattr(qt, "value") and qt.value == "education":
                _response_cache.put(message, result_dict)

            return result_dict

        except Exception as e:
            import traceback
            logger.error(f"Agent error: {e}\n{traceback.format_exc()}")
            return {
                "response": "I ran into an issue. Could you try rephrasing?",
                "error": str(e),
                "reasoning_steps": [],
                "guardrail_action": "error",
            }
    
    @staticmethod
    def _extract_reasoning_steps(messages: list) -> List[Dict[str, str]]:
        """Extract tool calls and results from message sequence."""
        steps = []
        calls_by_id: Dict[str, Dict] = {}
        
        for msg in messages:
            if hasattr(msg, "tool_calls") and msg.tool_calls:
                for tc in msg.tool_calls:
                    tid = tc.get("id", "")
                    step = {
                        "tool": tc.get("name", "unknown"),
                        "input": json.dumps(tc.get("args", {})),
                        "output": "",
                        "_id": tid,
                    }
                    calls_by_id[tid] = step
                    steps.append(step)
            elif getattr(msg, "type", None) == "tool":
                tid = getattr(msg, "tool_call_id", None)
                content = str(msg.content)[:500]
                if len(str(msg.content)) > 500:
                    content += "..."
                if tid and tid in calls_by_id:
                    calls_by_id[tid]["output"] = content
                else:
                    steps.append({
                        "tool": getattr(msg, "name", "unknown"),
                        "input": "",
                        "output": content,
                    })
        
        for step in steps:
            step.pop("_id", None)
        return steps

    @staticmethod
    def _extract_tool_outputs(messages: list) -> List[Dict]:
        """Extract all tool outputs from message history for validation."""
        tool_outputs = []
        for msg in messages:
            # Extract from tool_calls attribute
            if hasattr(msg, "tool_calls") and msg.tool_calls:
                for tc in msg.tool_calls:
                    tool_outputs.append({
                        "tool": tc.get("name", "unknown"),
                        "output": tc.get("args", {}),  # Tool input args
                    })

            # Extract from tool result messages
            if getattr(msg, "type", None) == "tool":
                tool_outputs.append({
                    "tool": getattr(msg, "name", "unknown"),
                    "output": str(msg.content)
                })

        return tool_outputs

    async def chat_stream(
        self,
        message: str,
        user_id: Optional[str] = None,
        user_context: Optional[Dict[str, Any]] = None,
        market_data: Optional[Dict[str, Any]] = None,
        pre_classification: Optional[Dict[str, Any]] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stream a response token-by-token via the Supervisor architecture.
        Yields dicts: {"type": "token", "content": "..."} or {"type": "done", ...}

        Flow:
        1. Input guardrails
        2. Query classification → supervisor routing
        3. Stream from domain sub-agent
        4. Post-stream validation + output guardrails
        """
        self.session_message_count += 1

        if not self.supervisor:
            yield {"type": "error", "content": "I'm not properly configured. Please check API keys."}
            return

        # ---- Input Guardrails ----
        guardrail_result, guardrail_response = check_input_guardrails(message)

        if guardrail_result == GuardrailResult.BLOCK:
            yield {"type": "token", "content": guardrail_response}
            yield {"type": "done", "tools_used": [], "guardrail_action": "blocked"}
            return

        # ---- PII Masking (streaming path) ----
        from services.pii_filter_service import pii_filter
        masked_message, pii_detections = pii_filter.mask_text(message)
        if pii_detections:
            try:
                import asyncio as _pii_asyncio
                from services.audit_service import AuditLogEntry, audit_service
                from datetime import datetime as _pii_dt
                import uuid as _pii_uuid
                _pii_asyncio.create_task(audit_service.log(AuditLogEntry(
                    event_type="security.pii_detected",
                    user_id=user_id,
                    ip_address="internal",
                    action="update",
                    result="success",
                    metadata={
                        "types": [d["type"] for d in pii_detections],
                        "direction": "input",
                        "count": len(pii_detections),
                    },
                    timestamp=_pii_dt.utcnow(),
                    request_id=str(_pii_uuid.uuid4())[:8],
                )))
            except Exception:
                pass
            logger.info(f"PII masked in streaming input: {[d['type'] for d in pii_detections]}")
        message = masked_message

        # ── Architecture v2: lightweight router + two-agent system ────────
        from config import AGENT_ARCHITECTURE
        if AGENT_ARCHITECTURE == "v2":
            from agent.router import route
            from agent.market_agent_v2 import MarketAgentV2
            from agent.vault_agent_v2 import VaultAgentV2
            from agent.clarity_v8_prompt import (
                build_system_prompt_v12,
                MARKET_AGENT_ADDON,
                VAULT_AGENT_ADDON,
            )

            has_vault_session = bool(user_id)
            path = route(message, has_vault_session=has_vault_session)

            if path == "vault":
                system_prompt = build_system_prompt_v12(addon=VAULT_AGENT_ADDON)
                agent_v2 = VaultAgentV2()
            else:  # "market" — handles everything including greetings
                system_prompt = build_system_prompt_v12(addon=MARKET_AGENT_ADDON)
                agent_v2 = MarketAgentV2()

            history = self._trim_history()
            context_messages = list(history)
            context_messages.insert(0, SystemMessage(content=_get_dynamic_time_context()))

            # Memory/context injection (mirrors v1 path)
            if MEMORY_AVAILABLE and user_id:
                try:
                    memory_context_result = await context_selector.select_relevant_context(
                        user_id=user_id, query=message, max_tokens=1000
                    )
                    memory_context = memory_context_result.get("context", "")
                    if memory_context:
                        context_messages.insert(0, SystemMessage(content=memory_context))
                        logger.info(f"[v2 Stream] Injected memory context ({memory_context_result.get('tokens_used', 0)} tokens)")
                except Exception as e:
                    logger.error(f"[v2 Stream] Error injecting memory context: {e}")

            if user_context:
                parts = []
                for key, label in [("experience_level", "User experience"), ("risk_tolerance", "Risk tolerance"), ("language_preference", "Language")]:
                    val = user_context.get(key)
                    if val:
                        parts.append(f"{label}: {val}")
                if parts:
                    context_messages.insert(0, SystemMessage(content="User Context: " + ". ".join(parts)))

            full_response = ""
            tools_used_v2 = []

            async for event in agent_v2.execute_stream(
                query=message,
                system_prompt=system_prompt,
                context_messages=context_messages,
                user_id=user_id,
            ):
                event_type = event.get("type")

                if event_type == "token":
                    full_response += event.get("content", "")
                    yield event
                elif event_type == "tool_start":
                    tools_used_v2.append(event.get("tool", "unknown"))
                    yield event
                elif event_type == "tool_end":
                    yield event
                elif event_type == "sub_agent_done":
                    # Merge any response not captured via token events
                    if not full_response and event.get("full_response"):
                        full_response = event["full_response"]
                        yield {"type": "token", "content": full_response}
                    tools_used_v2.extend(event.get("tools_used", []))

                    # Output guardrails (mirrors v1 path)
                    output_metrics = {}
                    final_response = full_response
                    if full_response:
                        final_response, output_metrics = check_output_guardrails(
                            full_response,
                                                        message_count_in_session=self.session_message_count,
                        )
                        if final_response != full_response:
                            yield {"type": "replace", "content": final_response}

                    # Update message history
                    self.message_history.append(HumanMessage(content=message))
                    self.message_history.append(AIMessage(content=final_response))

                    # Emit done event in v1-compatible format
                    yield {
                        "type": "done",
                        "tools_used": list(set(tools_used_v2)),
                        "guardrail_action": guardrail_result.value,
                        "input_guardrail_label": input_guardrail_label(guardrail_result, message),
                        "output_metrics": output_metrics,
                        "full_response": final_response,
                        "agent": path,
                    }
                else:
                    yield event  # pass through any other events (e.g. image)
            return
        # ── End architecture v2 ───────────────────────────────────────────

        # ---- Query Classification ----
        from .query_classifier import QueryType
        if pre_classification:
            query_classification = pre_classification
        else:
            query_classification = self.supervisor.classify(message) if self.enable_query_classification else {}

        try:
            # ---- Build context messages ----
            history = self._trim_history()
            context_messages = list(history)

            # Inject dynamic time + market status
            time_ctx = SystemMessage(content=_get_dynamic_time_context())
            context_messages.insert(0, time_ctx)

            # MEMORY: Inject user memory context
            if MEMORY_AVAILABLE and user_id:
                try:
                    memory_context_result = await context_selector.select_relevant_context(
                        user_id=user_id, query=message, max_tokens=1000
                    )
                    memory_context = memory_context_result.get("context", "")
                    if memory_context:
                        context_messages.insert(0, SystemMessage(content=memory_context))
                        logger.info(f"[Stream] Injected memory context ({memory_context_result.get('tokens_used', 0)} tokens)")
                except Exception as e:
                    logger.error(f"[Stream] Error injecting memory context: {e}")

            if user_context:
                parts = []
                for key, label in [("experience_level", "User experience"), ("risk_tolerance", "Risk tolerance"), ("language_preference", "Language")]:
                    val = user_context.get(key)
                    if val:
                        parts.append(f"{label}: {val}")
                if parts:
                    context_messages.insert(0, SystemMessage(content="User Context: " + ". ".join(parts)))

            # Live market context (skip for casual)
            _live_market_ctx_stream = ""
            _is_casual_stream = query_classification.get("query_type") == QueryType.CASUAL if query_classification else False
            if not market_data and not _is_casual_stream:
                try:
                    ctx_str = _get_live_market_context()
                    if ctx_str:
                        _live_market_ctx_stream = ctx_str
                        context_messages.insert(0, SystemMessage(content=ctx_str))
                except Exception as e:
                    logger.warning(f"Failed to inject market context: {e}")

            # ---- Stream via Supervisor ----
            system_prompt = build_system_prompt_v11(addon=CLARITY_V7_EXAMPLES)

            full_response = ""
            tools_used_set = set()
            reasoning_steps = []
            company_report_symbol = None

            # Preamble + thinking block filters
            in_thinking_block = False
            preamble_buffer = ""
            has_yielded_content = False

            _STREAM_PREAMBLE_PATTERNS = [
                r"^(?:First,?\s+)?[Ll]et(?:'s| me|'s) (?:get|check|analyze|look|help|search|fetch|start|do|examine|review|investigate)[\s\S]*?(?::\s*\n|\.\s*\n|\n\n)",
                r"^Now,?\s+let(?:'s| me) (?:check|look|analyze|get|do|examine|review)[\s\S]*?(?::\s*\n|\.\s*\n|\n\n)",
                r"^I'll (?:start|begin|look|check|analyze|search|help)[\s\S]*?(?::\s*\n|\.\s*\n|\n\n)",
                r"^Let me help you (?:analyze|understand|look|examine)[\s\S]*?(?::\s*\n|\.\s*\n|\n\n)",
            ]

            async for event in self.supervisor.route_stream(
                query=message,
                system_prompt=system_prompt,
                classification=query_classification,
                context_messages=context_messages,
                user_id=user_id,
            ):
                event_type = event.get("type", "")

                if event_type == "token":
                    content = event.get("content", "")
                    if content:
                        full_response += content

                        # --- Thinking block filter ---
                        if in_thinking_block:
                            if "```" in full_response[full_response.rfind("```thinking"):]:
                                think_start = full_response.rfind("```thinking")
                                after_start = full_response[think_start + 11:]
                                if "```" in after_start:
                                    in_thinking_block = False
                            continue

                        if "```thinking" in full_response and not in_thinking_block:
                            in_thinking_block = True
                            continue

                        # --- Preamble filter ---
                        if not has_yielded_content:
                            preamble_buffer += content
                            if len(preamble_buffer) > 100 or "\n\n" in preamble_buffer or preamble_buffer.count("\n") >= 2:
                                cleaned = preamble_buffer
                                for pattern in _STREAM_PREAMBLE_PATTERNS:
                                    cleaned = re.sub(pattern, "", cleaned, count=1)
                                cleaned = cleaned.lstrip("\n")
                                if cleaned:
                                    has_yielded_content = True
                                    yield {"type": "token", "content": cleaned}
                            continue

                        yield {"type": "token", "content": content}

                elif event_type == "tool_start":
                    tool_name = event.get("tool", "")
                    if tool_name:
                        tools_used_set.add(tool_name)
                        yield {"type": "tool_start", "tool": tool_name}

                elif event_type == "tool_end":
                    tool_name = event.get("tool", "")
                    raw_output = event.get("raw_output", "")
                    output = str(raw_output)[:500] if raw_output else ""
                    reasoning_steps.append({"tool": tool_name, "input": "", "output": output})
                    yield {"type": "tool_end", "tool": tool_name}

                    # Company report: capture symbol
                    if tool_name == "generate_research_report" and raw_output:
                        try:
                            out = json.loads(str(raw_output))
                            if isinstance(out, dict) and out.get("symbol"):
                                company_report_symbol = (out.get("symbol") or "").upper().strip()
                        except (json.JSONDecodeError, TypeError):
                            pass

                elif event_type == "sub_agent_done":
                    # Sub-agent finished — merge any data we didn't capture via events
                    if not full_response and event.get("full_response"):
                        full_response = event["full_response"]
                        yield {"type": "token", "content": full_response}
                    tools_used_set.update(event.get("tools_used", []))
                    reasoning_steps.extend(event.get("reasoning_steps", []))

            # ---- Flush preamble buffer ----
            if not has_yielded_content and preamble_buffer:
                cleaned = preamble_buffer
                for pattern in _STREAM_PREAMBLE_PATTERNS:
                    cleaned = re.sub(pattern, "", cleaned, count=1)
                cleaned = cleaned.lstrip("\n")
                if cleaned:
                    yield {"type": "token", "content": cleaned}

            # ---- Response Validation (Anti-Hallucination) ----
            if full_response and self.enable_response_validation:
                tool_outputs_stream = [
                    {"tool": s.get("tool", ""), "output": s.get("output", "")}
                    for s in reasoning_steps
                ]
                validation_result = self.response_validator.validate_response(
                    response_text=full_response,
                    tool_outputs=tool_outputs_stream,
                    query_classification=query_classification,
                    prefetched_context=_live_market_ctx_stream,
                )
                if not validation_result["valid"]:
                    collection_goals = validation_result.get("collection_goals", [])
                    logger.warning(
                        f"[Stream] Validation: {len(validation_result['violations'])} violations. "
                        f"Goals: {[g['tool'] for g in collection_goals]}"
                    )

                    if collection_goals:
                        tools_needed = ", ".join(g["tool"] for g in collection_goals)
                        reasons = "; ".join(g["reason"] for g in collection_goals)
                        retry_query = (
                            f"🔄 VERIFICATION RETRY: Unverified data detected.\n"
                            f"Violations: {reasons}\n\n"
                            f"You MUST call: {tools_needed}\n"
                            f"Original question: {message}"
                        )
                        logger.info(f"[Stream Retry] Retrying with: {tools_needed}")
                        yield {"type": "retry", "reason": "Verifying data with live sources..."}

                        retry_response = ""
                        async for retry_event in self.supervisor.route_stream(
                            query=retry_query,
                            system_prompt=system_prompt,
                            classification=query_classification,
                            context_messages=context_messages,
                            user_id=user_id,
                        ):
                            if retry_event.get("type") == "token":
                                retry_response += retry_event.get("content", "")
                            elif retry_event.get("type") == "tool_start":
                                t = retry_event.get("tool", "")
                                if t:
                                    tools_used_set.add(t)
                                    yield {"type": "tool_start", "tool": t}
                            elif retry_event.get("type") == "tool_end":
                                yield {"type": "tool_end", "tool": retry_event.get("tool", "")}

                        if retry_response:
                            full_response = retry_response
                            yield {"type": "replace", "content": full_response}
                            logger.info("[Stream Retry] Success")
                    else:
                        full_response = validation_result["cleaned_response"]
                        yield {"type": "replace", "content": full_response}

            # ---- Strip leaked tool XML from full_response (safety net) ----
            _tool_xml_cleanup = re.compile(
                r"<(get_market_data|search_news|rag_search|generate_research_report|"
                r"detect_trade_setup|calculate_risk|"
                r"manage_vault_documents|search_user_documents|"
                r"upload_to_document_vault|vault_intelligence|moneycontrol_data|moneycontrol|"
                r"web_search|execute_workflow|get_historical_data|"
                r"search_knowledge_base|function_calls|invoke)[^>]*>[\s\S]*?</\1>",
                re.DOTALL
            )
            _func_calls_cleanup = re.compile(r"<function_calls>[\s\S]*?</function_calls>", re.DOTALL)
            if full_response:
                had_xml = False
                if _func_calls_cleanup.search(full_response):
                    full_response = _func_calls_cleanup.sub("", full_response).strip()
                    had_xml = True
                if _tool_xml_cleanup.search(full_response):
                    full_response = _tool_xml_cleanup.sub("", full_response).strip()
                    had_xml = True
                if had_xml:
                    logger.warning("[Stream] Stripped leaked tool XML from final response")

            # ---- Strip lazy "want me to search?" trailing questions ----
            if full_response:
                _lazy_patterns = [
                    r"\n*(?:Would|Do|Shall|Should) you (?:like|want) me to (?:search|check|look|fetch|pull|find|investigate|dig)[^\n]*\??\s*$",
                    r"\n*(?:Want|Shall|Should) I (?:search|check|look|fetch|pull|find|investigate|dig)[^\n]*\??\s*$",
                    r"\n*(?:I can |Let me know if you(?:'d| would) like me to )[^\n]*(?:search|check|look|fetch|pull|find)[^\n]*\??\s*$",
                    r"\n*What(?:'s| is) driving the[^\n]*\?\s*Want me to check[^\n]*\??\s*$",
                ]
                original_len = len(full_response)
                for pat in _lazy_patterns:
                    full_response = re.sub(pat, "", full_response, flags=re.IGNORECASE).strip()
                if len(full_response) < original_len:
                    logger.info("[Stream] Stripped lazy 'want me to search?' trailing question")
                    yield {"type": "replace", "content": full_response}

            # ---- Output Guardrails ----
            output_metrics = {}
            if full_response:
                final_response, output_metrics = check_output_guardrails(
                    full_response,
                                        message_count_in_session=self.session_message_count,
                )
                if final_response != full_response:
                    yield {"type": "replace", "content": final_response}
                self.message_history.append(HumanMessage(content=message))
                self.message_history.append(AIMessage(content=final_response))
            else:
                final_response = full_response
                self.message_history.append(HumanMessage(content=message))
                self.message_history.append(AIMessage(content=final_response))

            done_payload = {
                "type": "done",
                "tools_used": list(tools_used_set),
                "guardrail_action": guardrail_result.value,
                "input_guardrail_label": input_guardrail_label(guardrail_result, message),
                "output_metrics": output_metrics,
                "full_response": final_response,
            }
            if company_report_symbol:
                done_payload["report_download_options"] = {
                    "symbol": company_report_symbol,
                    "options": COMPANY_DOCUMENT_OPTIONS,
                }
            yield done_payload

        except Exception as e:
            import traceback
            logger.error(f"Stream error: {e}\n{traceback.format_exc()}")
            yield {"type": "error", "content": "I ran into an issue. Could you try rephrasing?"}

    def clear_memory(self):
        self.message_history.clear()
        self.session_message_count = 0
    
    def get_available_tools(self) -> List[Dict[str, str]]:
        return [
            {"name": t.name, "description": t.description}
            for t in self.tools
        ]


class ClarityAgentManager:
    """
    Session manager. In production, replace with Redis-backed store.
    """
    
    def __init__(self):
        self.agents: Dict[str, ClarityAgent] = {}
        self.default_agent = ClarityAgent()
    
    def get_agent(self, session_id: Optional[str] = None) -> ClarityAgent:
        if not session_id:
            return self.default_agent
        if session_id not in self.agents:
            self.agents[session_id] = ClarityAgent()
        return self.agents[session_id]
    
    def clear_session(self, session_id: str):
        if session_id in self.agents:
            self.agents[session_id].clear_memory()
    
    def remove_session(self, session_id: str):
        self.agents.pop(session_id, None)


agent_manager = ClarityAgentManager()