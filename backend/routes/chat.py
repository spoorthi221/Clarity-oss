"""
Chat API Routes
Handles AI chat interactions with the ReAct agent
"""

from fastapi import APIRouter, HTTPException, Query, UploadFile, File, Form, Header
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import logging
import base64
import os
import json
import tempfile

from agent.react_agent import agent_manager, COMPANY_DOCUMENT_OPTIONS
from services.firestore_service import firestore_service
from services.youtube_service import youtube_service
from services.chat_identity import resolve_effective_user_id
from routes.auth import get_current_user
from services.contextual_prompts_service import generate_contextual_prompts

# Memory services
try:
    from services.memory_service import memory_service
    from services.entity_extractor import entity_extractor
    from services.memory_extractor import memory_extractor
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False


def _should_log_guardrail(guardrail_action: str, input_label, output_metrics: dict) -> bool:
    """Return True if at least one guardrail actually fired (avoid noisy no-op docs)."""
    if guardrail_action in ("blocked", "warn"):
        return True
    if not output_metrics:
        return False
    return (
        output_metrics.get("greeting_stripped", False)
        or output_metrics.get("emojis_removed_count", 0) > 0
        or output_metrics.get("guarantee_phrases_removed")
        or output_metrics.get("style_phrases_removed")
        or output_metrics.get("llm_disclaimer_stripped", False)
    )

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["AI Chat"])

# Vision API provider - can be "claude" or "gemini"
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "claude")

# ============================================================================
# Tool name → user-facing status label
# ============================================================================
# Mapped at the source of truth so every consumer (mobile chat, web app, any
# future surface) shows the same copy. The agent's tool names are internal
# jargon (e.g. "lakshmi_intelligence", "moneycontrol") that must never reach
# the user; this dict is the single translation layer.
#
# When adding a new tool to agent/tools/, add an entry here in the same PR.
# Unmapped tools fall through to TOOL_STATUS_FALLBACK so we never expose
# raw internal names — but that fallback should be treated as a missing
# label, not a feature.
_TOOL_STATUS_LABELS: Dict[str, str] = {
    "cross_document_intelligence": "Cross-referencing your documents",
    "search_user_documents": "Searching your vault",
    "manage_vault_documents": "Updating your vault",
    "vault_intelligence": "Reviewing your vault",
    "query_vault_insights": "Reviewing your vault",
    "upload_to_document_vault": "Saving to your vault",
    "search_market_news": "Pulling latest news",
    "web_search": "Searching the web",
    "search_knowledge_base": "Reviewing past data",
    "get_market_data": "Fetching market data",
    "get_fundamentals": "Fetching market data",
    "get_financial_statements": "Fetching financial data",
    "get_historical_context": "Pulling historical data",
    "moneycontrol": "Researching the market",
    "lakshmi_intelligence": "Researching the market",
    "generate_research_report": "Drafting your report",
    "capture_chart_screenshot": "Capturing the chart",
    "detect_setup": "Analysing the setup",
    "calculate_probability": "Calculating probabilities",
    "calculate_risk": "Calculating risk",
    "create_reminder": "Setting your reminder",
    "explain_concept": "Looking that up",
    "get_morning_brief": "Pulling your morning brief",
    "search_youtube": "Finding videos",
}
TOOL_STATUS_FALLBACK = "Working on it…"


# ============================================================================
# Pydantic Models
# ============================================================================

class ChatMessage(BaseModel):
    """A single chat message"""
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = None

    class Config:
        json_schema_extra = {
            "example": {
                "role": "user",
                "content": "Why did NIFTY rally today?",
                "timestamp": "2024-01-19T10:30:00Z"
            }
        }


class ChatRequest(BaseModel):
    """Request to send a chat message"""
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    user_context: Optional[Dict[str, Any]] = None
    document_id: Optional[str] = Field(None, description="Document ID if chat started from a document")
    document_type: Optional[str] = Field(None, description="Document type if chat started from a document")
    document_name: Optional[str] = Field(None, description="Document name if chat started from a document")

    class Config:
        json_schema_extra = {
            "example": {
                "message": "Why did IT sector rally today?",
                "session_id": "session_123",
                "user_id": "user_456",
                "user_context": {
                    "experience_level": "intermediate",
                    "interests": ["IT", "Banking"]
                }
            }
        }


class ContextualPromptsRequest(BaseModel):
    """Request for context-aware AI prompt suggestions"""
    page_type: str = Field(..., description="Current page: home, markets, vault, document, workbench, tax, research")
    document_type: Optional[str] = Field(None, description="Document type when page_type is 'document'")
    document_name: Optional[str] = Field(None, description="Document display name")
    extracted_data: Optional[Dict[str, Any]] = Field(None, description="Structured data extracted from document")


class ReasoningStep(BaseModel):
    """A single reasoning step from the agent"""
    tool: str
    input: str
    output: str


class ChatResponse(BaseModel):
    """Response from the chat endpoint"""
    response: str
    reasoning_steps: List[ReasoningStep] = []
    tools_used: List[str] = []
    media: Optional[Dict[str, Any]] = None
    portfolio_nudge: Optional[Dict[str, Any]] = None
    learn_suggestion: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None
    timestamp: datetime

    class Config:
        json_schema_extra = {
            "example": {
                "response": "IT sector rallied today primarily due to strong Q3 earnings from TCS and Infosys...",
                "reasoning_steps": [
                    {
                        "tool": "get_sector_performance",
                        "input": '{"sector": "IT"}',
                        "output": "IT sector up 1.5%..."
                    }
                ],
                "tools_used": ["get_sector_performance", "search_news"],
                "session_id": "session_123",
                "timestamp": "2024-01-19T10:30:05Z"
            }
        }


class ToolInfo(BaseModel):
    """Information about an available tool"""
    name: str
    description: str


# ============================================================================
# Helpers
# ============================================================================

INDIAN_MARKET_KEYWORDS = [
    "nifty",
    "sensex",
    "bank nifty",
    "nse",
    "bse",
    "indian market",
    "india market",
    "indian stock",
    "stock market india",
    "fii",
    "dii",
    "rbi",
    "sebi",
    "market today",
]

EDUCATIONAL_KEYWORDS = [
    "what is", "what are", "how does", "how do", "explain",
    "understand", "basics", "concept", "meaning of", "difference between",
    "why does", "tell me about", "teach me", "learn about",
    "how to", "guide", "tutorial", "beginner", "introduction",
    "p/e", "pe ratio", "vwap", "rsi", "macd", "moving average",
    "support", "resistance", "candlestick", "chart pattern",
    "mutual fund", "sip", "ipo", "dividend", "inflation",
    "stop loss", "risk", "portfolio", "sector rotation",
    "open interest", "option", "futures", "derivative",
    "circuit breaker", "delivery", "fii", "dii",
    "balance sheet", "eps", "market cap", "blue chip",
    "tax", "capital gains", "stcg", "ltcg",
]

# Known NSE tickers for stock query detection
KNOWN_TICKERS = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "HINDUNILVR",
    "SBIN", "BHARTIARTL", "ITC", "KOTAKBANK", "BAJFINANCE", "WIPRO",
    "MARUTI", "TMPV", "SUNPHARMA", "LT", "AXISBANK", "ASIANPAINT",
    "TECHM", "HCLTECH", "TATASTEEL", "ONGC", "NTPC", "POWERGRID",
    "ULTRACEMCO", "ADANIENT", "ADANIPORTS", "BAJAJFINSV", "COALINDIA",
    "DRREDDY", "EICHERMOT", "GRASIM", "HDFCLIFE", "HEROMOTOCO", "HINDALCO",
    "INDUSINDBK", "JSWSTEEL", "M&M", "NESTLEIND", "SBILIFE", "TATACONSUM",
    "TITAN", "CIPLA", "APOLLOHOSP", "DIVISLAB", "BPCL", "BRITANNIA",
    "ETERNAL", "PAYTM", "IRCTC", "HAL", "BEL", "TRENT", "JIOFIN",
    "VEDL", "IDEA", "BANKBARODA", "PNB", "IOC", "SAIL",
]

TICKER_COMPANY_MAP = {
    "RELIANCE": "Reliance", "TCS": "TCS", "HDFCBANK": "HDFC Bank",
    "INFY": "Infosys", "ICICIBANK": "ICICI Bank", "HINDUNILVR": "Hindustan Unilever",
    "SBIN": "SBI", "BHARTIARTL": "Airtel", "ITC": "ITC", "KOTAKBANK": "Kotak",
    "BAJFINANCE": "Bajaj Finance", "WIPRO": "Wipro", "MARUTI": "Maruti",
    "TMPV": "Tata Motors PV", "SUNPHARMA": "Sun Pharma", "LT": "L&T",
    "AXISBANK": "Axis Bank", "ASIANPAINT": "Asian Paints", "TECHM": "Tech Mahindra",
    "HCLTECH": "HCL Tech", "TATASTEEL": "Tata Steel", "TITAN": "Titan",
    "ETERNAL": "Eternal (Zomato)", "PAYTM": "Paytm", "IRCTC": "IRCTC", "HAL": "HAL",
}


def _is_indian_market_query(message: str) -> bool:
    """Detect whether a query is related to Indian market context."""
    text = (message or "").lower()
    if not text.strip():
        return False
    return any(keyword in text for keyword in INDIAN_MARKET_KEYWORDS)


def _is_educational_query(message: str) -> bool:
    """Detect whether a query is educational in nature."""
    text = (message or "").lower()
    if not text.strip():
        return False
    return any(keyword in text for keyword in EDUCATIONAL_KEYWORDS)


def _detect_stock_ticker(message: str) -> Optional[str]:
    """Detect if the message mentions a known stock ticker. Returns the ticker or None."""
    text = (message or "").upper()
    if not text.strip():
        return None
    # Check tickers directly
    for ticker in KNOWN_TICKERS:
        if ticker in text:
            return ticker
    # Check common company names (case-insensitive)
    text_lower = (message or "").lower()
    for ticker, name in TICKER_COMPANY_MAP.items():
        if name.lower() in text_lower:
            return ticker
    return None


def _is_report_query(message: str) -> bool:
    """Detect if the user is asking for a comprehensive report or analysis."""
    text = (message or "").lower()
    if not text.strip():
        return False
    # Only return true if they are explicitly asking for a report/analysis
    report_keywords = ["report", "analysis", "deep dive", "everything about"]
    return any(keyword in text for keyword in report_keywords)


def _detect_commodity(message: str) -> bool:
    """Detect if the query is about a commodity rather than an equity."""
    text = (message or "").lower()
    if not text.strip():
        return False
    commodity_keywords = ["gold", "silver", "crude", "oil", "natural gas", "copper", "commodity", "mcx"]
    return any(keyword in text.split() for keyword in commodity_keywords)


def _build_video_suggestions(message: str, max_results: int = 3) -> Optional[Dict[str, Any]]:
    """
    Build YouTube video recommendations with thumbnail + explanation.
    ONLY triggers for pure educational/concept queries ("what is X", "explain Y").
    Does NOT trigger for live market, trading, news, or price queries.
    """
    if not _is_educational_query(message):
        return None

    text_lower = (message or "").lower()

    # Skip if it looks like a live market / analysis / trading query
    skip_signals = [
        "should i", "buy", "sell", "entry", "exit", "before", "tomorrow",
        "today", "looking", "support", "resistance", "nifty", "sensex",
        "banknifty", "setup", "level", "momentum", "open", "close",
        "weekly", "daily", "breakout", "breakdown", "target", "stop loss",
        "news", "result", "quarter", "earnings",
    ]
    if any(sig in text_lower for sig in skip_signals):
        return None

    # Build a concept-focused query for YouTube
    edu_query = f"{message} India stock market concept explained"
    videos = youtube_service.search_videos(topic=edu_query, max_results=max_results + 2, region_code="IN")
    if not videos:
        return None

    suggestions: List[Dict[str, Any]] = []
    for video in videos[:max_results]:
        video_id = video.get("id")
        if not video_id:
            continue
        title = video.get("title", "Market explainer")
        channel = video.get("channelTitle", "YouTube")
        duration = video.get("duration", "N/A")
        suggestions.append(
            {
                "title": title,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "thumbnail": video.get("thumbnail"),
                "channel": channel,
                "duration": duration,
                "explanation": f"Useful for understanding this concept with India-market context from {channel}.",
            }
        )

    if not suggestions:
        return None

    return {"videos": suggestions}

def _persist_chat_to_firestore(
    user_id: Optional[str],
    session_id: Optional[str],
    user_message: str,
    assistant_message: str,
    document_id: Optional[str] = None,
    document_type: Optional[str] = None,
    document_name: Optional[str] = None,
) -> Optional[str]:
    """Persist user + assistant messages to Firestore. Creates or ensures session. Returns session_id to use."""
    if not user_id:
        return session_id
    try:
        title = (user_message[:50] + "...") if len(user_message) > 50 else user_message
        if session_id:
            session_id = firestore_service.ensure_chat_session(session_id, user_id, title)
        else:
            session_data: Dict[str, Any] = {"title": title}
            if document_id:
                session_data["document_context"] = {
                    "document_id": document_id,
                    "document_type": document_type,
                    "document_name": document_name,
                }
            session_id = firestore_service.create_chat_session(user_id, session_data)
        if session_id:
            firestore_service.add_chat_message(user_id, session_id, {"role": "user", "content": user_message})
            firestore_service.add_chat_message(user_id, session_id, {"role": "assistant", "content": assistant_message})
        return session_id
    except Exception as e:
        logger.warning(f"Chat Firestore persist failed: {e}")
        return session_id


async def _resolve_effective_user_id(
    requested_user_id: Optional[str],
    authorization: Optional[str],
) -> Optional[str]:
    """
    Resolve authenticated UID for chat persistence.
    - If no auth header: treat request as anonymous and ignore requested_user_id.
    - If auth header exists: use token UID and reject mismatched requested_user_id.
    """
    if not authorization:
        # In dev mode, trust client-provided user_id (same pattern as vault routes)
        from config import settings as _settings
        if requested_user_id and _settings.app_env.lower() in ("development", "dev", "local", "test"):
            return requested_user_id
        return None

    uid = await get_current_user(authorization)
    return resolve_effective_user_id(requested_user_id, uid)


# ============================================================================
# Endpoints
# ============================================================================

@router.post("/", response_model=ChatResponse)
async def chat(request: ChatRequest, authorization: Optional[str] = Header(None)):
    """
    Send a message to Clarity AI and get a response.

    The AI uses ReAct (Reasoning and Acting) to:
    1. Understand your question
    2. Decide which tools to use
    3. Gather information step by step
    4. Check compliance with Clarity guidelines
    5. Provide an educational, non-advisory response

    Available topics:
    - Market movements ("Why did NIFTY fall?")
    - Sector analysis ("How is IT sector doing?")
    - Concepts ("What is P/E ratio?")
    - News ("Any news about RBI?")
    - Historical context ("How did markets react to past rate cuts?")
    """
    try:
        effective_user_id = await _resolve_effective_user_id(request.user_id, authorization)

        # MEMORY: Create or get conversation session
        memory_session_id = request.session_id
        if MEMORY_AVAILABLE and effective_user_id:
            if not memory_session_id:
                memory_session_id = await memory_service.create_conversation_session(
                    user_id=effective_user_id,
                    feature_context="chat"
                )

        # MEMORY: Extract entities from user message and save it
        user_message_entities = {}
        user_intent = None
        if MEMORY_AVAILABLE and effective_user_id:
            user_message_entities = entity_extractor.extract_entities(request.message)
            user_intent = entity_extractor.detect_user_intent(request.message)

            # Save user message
            await memory_service.save_conversation_message(
                user_id=effective_user_id,
                session_id=memory_session_id or "default",
                role="user",
                content=request.message,
                extracted_entities=user_message_entities,
                user_intent=user_intent
            )

        # Get agent for session
        agent = agent_manager.get_agent(request.session_id)

        # Process the message
        result = await agent.chat(
            message=request.message,
            user_id=effective_user_id,
            user_context=request.user_context,
        )

        # Convert reasoning steps
        reasoning_steps = [
            ReasoningStep(
                tool=step["tool"],
                input=step["input"],
                output=step["output"]
            )
            for step in result.get("reasoning_steps", [])
        ]

        response_text = result["response"]
        session_id = _persist_chat_to_firestore(
            effective_user_id, request.session_id, request.message, response_text
        ) or request.session_id

        # MEMORY: Save assistant message
        if MEMORY_AVAILABLE and effective_user_id:
            await memory_service.save_conversation_message(
                user_id=effective_user_id,
                session_id=memory_session_id or "default",
                role="assistant",
                content=response_text,
                tools_used=result.get("tools_used", [])
            )

        # Log guardrail event (fire-and-forget)
        guardrail_action = result.get("guardrail_action", "pass")
        input_label = result.get("input_guardrail_label")
        output_metrics = result.get("output_metrics", {})
        if _should_log_guardrail(guardrail_action, input_label, output_metrics):
            try:
                firestore_service.log_guardrail_event(
                    session_id=session_id,
                    user_id=effective_user_id,
                    user_message=request.message,
                    input_result=guardrail_action,
                    input_label=input_label,
                    output_metrics=output_metrics,
                )
            except Exception:
                pass  # Never break chat for logging

        # MEMORY: Fire-and-forget fact extraction (ChatGPT-style)
        if MEMORY_AVAILABLE and effective_user_id:
            import asyncio
            asyncio.create_task(
                memory_extractor.extract_and_save(
                    user_id=effective_user_id,
                    user_message=request.message,
                    ai_response=response_text
                )
            )

        # Detect stock ticker for portfolio nudge
        detected_ticker = _detect_stock_ticker(request.message)
        portfolio_nudge = None
        if detected_ticker:
            company = TICKER_COMPANY_MAP.get(detected_ticker, detected_ticker)
            portfolio_nudge = {
                "ticker": detected_ticker,
                "company_name": company,
                "message": f"Interested in {company}? Try it in your paper portfolio — zero risk, real prices.",
            }

        # Hide tool details - only show summary instead of raw tool calls
        tools_used = result.get("tools_used", [])
        summary_reasoning = []
        if tools_used:
            # Create a single summary reasoning step instead of showing individual tool calls
            summary_reasoning = [
                ReasoningStep(
                    tool="analysis_summary",
                    input="",
                    output=f"Gathered insights from {len(tools_used)} data source(s): {', '.join(tools_used)}"
                )
            ]

        return ChatResponse(
            response=response_text,
            reasoning_steps=summary_reasoning,  # Use summary instead of detailed steps
            tools_used=tools_used,
            media=_build_video_suggestions(request.message),
            portfolio_nudge=portfolio_nudge,
            session_id=session_id,
            timestamp=datetime.utcnow(),
        )

    except Exception as e:
        # User hit their daily LLM token quota — return a friendly 429
        try:
            from services.llm_quota import LLMQuotaExceeded
            if isinstance(e, LLMQuotaExceeded):
                logger.info(
                    "User %s hit daily LLM quota (%d/%d tokens)",
                    e.user_id, e.used, e.limit,
                )
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"You've used your daily AI quota ({e.used:,} / {e.limit:,} tokens). "
                        f"It resets at midnight UTC. Need more? Contact support."
                    ),
                )
        except HTTPException:
            raise
        except Exception:
            pass
        logger.error(f"Chat error: {type(e).__name__}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal error occurred. Please try again.")


@router.get("/tools", response_model=List[ToolInfo])
async def list_tools():
    """
    List all available tools the AI can use.

    Each tool does ONE specific job:
    - search_market_data: Search NSE/BSE historical data
    - get_index_status: Get current index levels
    - get_sector_performance: Get sector performance
    - get_sector_rotation: Analyze money flow between sectors
    - search_news: Search market news
    - get_todays_summary: Get daily market brief
    - get_educational_content: Get learning material
    - explain_concept: Explain market concepts
    - get_historical_context: Get historical patterns
    - check_compliance: Ensure response follows guidelines
    """
    agent = agent_manager.get_agent()
    tools = agent.get_available_tools()
    return [ToolInfo(name=t["name"], description=t["description"]) for t in tools]


@router.post("/clear")
async def clear_session(session_id: str = Query(..., description="Session ID to clear")):
    """
    Clear conversation memory for a session.
    Use this to start a fresh conversation.
    """
    agent_manager.clear_session(session_id)
    return {"message": f"Session {session_id} cleared"}


@router.get("/health")
async def chat_health():
    """
    Check if the chat service is available.
    Returns the agent configuration and status.
    """
    agent = agent_manager.get_agent()

    return {
        "status": "ready" if agent.llm else "unavailable",
        "model_complex": agent.model_name if agent.llm else None,
        "model_light": agent.model_name_light if agent.llm_light else None,
        "tools_available": len(agent.tools),
        "memory_enabled": True,
        "message": "Chat service ready" if agent.llm else "ANTHROPIC_API_KEY not configured"
    }


# ============================================================================
# Guardrail Analytics
# ============================================================================

@router.get("/analytics/guardrails")
async def guardrail_analytics(
    days: int = Query(7, ge=1, le=90, description="Number of days to look back"),
    limit: int = Query(100, ge=1, le=1000, description="Max events to scan"),
):
    """
    Aggregated guardrail trigger summary for prompt-iteration feedback.

    Returns counts and top-phrases so the team can see what the LLM
    is still getting wrong without touching the Firestore console.
    """
    from collections import Counter
    from firebase_admin import firestore as fb_firestore
    from firebase_admin_setup import Collections

    try:
        db = firestore_service.db
        cutoff = datetime.utcnow() - timedelta(days=days)

        query = (
            db.collection(Collections.GUARDRAIL_EVENTS)
            .where("created_at", ">=", cutoff)
            .order_by("created_at", direction=fb_firestore.Query.DESCENDING)
            .limit(limit)
        )

        docs = query.stream()

        total_events = 0
        greeting_stripped_count = 0
        emoji_removal_count = 0
        llm_disclaimer_stripped_count = 0
        phrase_counter: Counter = Counter()
        input_blocks: Counter = Counter()
        input_warns: Counter = Counter()

        for doc in docs:
            data = doc.to_dict()
            total_events += 1

            if data.get("greeting_stripped"):
                greeting_stripped_count += 1

            emoji_removal_count += data.get("emojis_removed_count", 0)

            if data.get("llm_disclaimer_stripped"):
                llm_disclaimer_stripped_count += 1

            for phrase in data.get("guarantee_phrases_removed", []):
                phrase_counter[phrase] += 1
            for phrase in data.get("style_phrases_removed", []):
                phrase_counter[phrase] += 1

            input_guardrail = data.get("input_guardrail", "pass")
            trigger = data.get("input_trigger")
            if input_guardrail == "blocked" and trigger:
                input_blocks[trigger] += 1
            elif input_guardrail == "warn" and trigger:
                input_warns[trigger] += 1

        return {
            "period_days": days,
            "total_events": total_events,
            "greeting_stripped_count": greeting_stripped_count,
            "emoji_removal_count": emoji_removal_count,
            "top_phrases_removed": dict(phrase_counter.most_common(20)),
            "llm_disclaimer_stripped_count": llm_disclaimer_stripped_count,
            "input_blocks": dict(input_blocks),
            "input_warns": dict(input_warns),
        }

    except Exception as e:
        logger.error(f"Guardrail analytics error: {type(e).__name__}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal error occurred.")


# ============================================================================
# Multimodal Chat (Images & Documents)
# ============================================================================

async def process_image_with_claude(image_data: bytes, media_type: str, message: str) -> str:
    """Process image using vision API.

    DeepSeek's Anthropic-compat endpoint does NOT accept image blocks, so this path
    always uses the real Anthropic vision client. Returns a clear error if no
    ANTHROPIC_API_KEY is configured (rather than crashing).
    """
    from services.llm_client import get_anthropic_vision_client

    logger.info(f"Processing image with vision (media_type={media_type}, size={len(image_data)} bytes)")

    client = get_anthropic_vision_client()
    if client is None:
        return (
            "Image analysis requires an Anthropic API key (ANTHROPIC_API_KEY). "
            "Vision via DeepSeek is not yet wired in — see migration notes."
        )

    # Convert async client to sync for this path (matches existing behavior)
    import anthropic as _anthropic
    sync_client = _anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    # Encode image to base64
    image_base64 = base64.b64encode(image_data).decode("utf-8")

    # Create message with image — Claude Haiku for cheap vision
    response = sync_client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2000,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_base64,
                        },
                    },
                    {
                        "type": "text",
                        "text": f"""You are Clarity, an India-first market intelligence assistant. The user uploaded this image and asked: "{message}"

Look at the image carefully and answer their question directly.

Guidelines:
- If it's a chart: identify the instrument/stock, timeframe, patterns, trends, key levels, and any dates visible
- If it's a screenshot of data/prices: extract and summarize the key numbers
- If it's a news article: summarize the market impact
- If the user asks "when was this" — look for dates, timestamps, or timeframe clues in the image
- Be educational, not advisory — don't give buy/sell recommendations
- Reference specific details you can see in the image

Provide a clear, direct answer to their question."""
                    }
                ],
            }
        ],
    )

    result = response.content[0].text
    logger.info(f"Claude Vision response received ({len(result)} chars)")
    return result


async def process_image_with_gemini(image_data: bytes, media_type: str, message: str) -> str:
    """Process image using Gemini Vision API"""
    import google.generativeai as genai
    from PIL import Image
    import io

    logger.info(f"Processing image with Gemini Vision (media_type={media_type}, size={len(image_data)} bytes)")

    genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
    model = genai.GenerativeModel('gemini-1.5-flash')

    # Convert bytes to PIL Image
    image = Image.open(io.BytesIO(image_data))

    prompt = f"""You are Clarity, an India-first market intelligence assistant. The user uploaded this image and asked: "{message}"

Look at the image carefully and answer their question directly.

Guidelines:
- If it's a chart: identify the instrument/stock, timeframe, patterns, trends, key levels, and any dates visible
- If it's a screenshot of data/prices: extract and summarize the key numbers
- If it's a news article: summarize the market impact
- If the user asks "when was this" — look for dates, timestamps, or timeframe clues in the image
- Be educational, not advisory — don't give buy/sell recommendations
- Reference specific details you can see in the image

Provide a clear, direct answer to their question."""

    response = model.generate_content([prompt, image])
    result = response.text
    logger.info(f"Gemini Vision response received ({len(result)} chars)")
    return result


async def extract_text_from_pdf(pdf_data: bytes) -> str:
    """Extract text from PDF using PyMuPDF"""
    try:
        import fitz  # PyMuPDF

        # Create a temporary file
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(pdf_data)
            tmp_path = tmp.name

        # Extract text
        doc = fitz.open(tmp_path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()

        # Clean up
        os.unlink(tmp_path)

        return text[:10000]  # Limit to 10k chars

    except ImportError:
        logger.warning("PyMuPDF not installed. PDF text extraction disabled.")
        return "[PDF text extraction requires PyMuPDF. Install with: pip install pymupdf]"
    except Exception as e:
        logger.error(f"PDF extraction error: {e}")
        return f"[Error extracting PDF: {str(e)}]"


@router.post("/multimodal")
async def chat_multimodal(
    message: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[]),
    authorization: Optional[str] = Header(None),
):
    """
    Send a multimodal message with images/documents to Clarity AI.

    Supports:
    - Images (PNG, JPG, GIF, WebP) - analyzed with Vision AI
    - PDFs - text extracted and analyzed
    - Text files - content read and analyzed
    """
    try:
        effective_user_id = await _resolve_effective_user_id(user_id, authorization)

        # Files-only requests (user attaches docs without typing) default to a
        # vault-bound prompt so the existing intent flow uploads them. RN's
        # FormData drops empty-string fields, so the field arrives as None here.
        if not message or not message.strip():
            if files:
                message = "I'm uploading these to my vault — save them and tag them properly."
            else:
                raise HTTPException(status_code=400, detail="message or files required")

        # Detect vault upload intent from the user's message
        _vault_keywords = ["vault", "upload", "save", "add", "store"]
        _is_vault_intent = any(kw in message.lower() for kw in _vault_keywords) and files

        # Process files
        file_contents = []
        image_analyses = []
        uploaded_storage_urls = []  # Track files uploaded to Firebase Storage for vault

        for file in files:
            content = await file.read()
            content_type = file.content_type or ""
            filename = file.filename or "unnamed"

            logger.info(f"Processing uploaded file: {filename} (type={content_type}, size={len(content)} bytes)")

            # If vault intent detected, upload file to Firebase Storage first
            if _is_vault_intent and effective_user_id:
                try:
                    import hashlib
                    file_hash = hashlib.sha256(content).hexdigest()
                    storage_path = f"users/{effective_user_id}/vault/{file_hash}_{filename}"
                    from firebase_admin import storage as fb_storage
                    bucket = fb_storage.bucket()
                    blob = bucket.blob(storage_path)
                    blob.upload_from_string(content, content_type=content_type)
                    uploaded_storage_urls.append({
                        "storage_url": storage_path,
                        "file_name": filename,
                        "file_type": content_type,
                        "file_size": len(content),
                    })
                    logger.info(f"Uploaded {filename} to Firebase Storage for vault: {storage_path}")
                except Exception as e:
                    logger.error(f"Failed to upload {filename} to Firebase Storage: {e}")
                    # Track failed uploads so the LLM knows not to call vault tool
                    uploaded_storage_urls.append({
                        "storage_url": "__UPLOAD_FAILED__",
                        "file_name": filename,
                        "file_type": content_type,
                        "file_size": len(content),
                        "error": str(e),
                    })

            # Handle images
            if content_type.startswith("image/"):
                try:
                    if VISION_PROVIDER == "gemini" and os.getenv("GOOGLE_API_KEY"):
                        analysis = await process_image_with_gemini(content, content_type, message)
                    elif os.getenv("ANTHROPIC_API_KEY"):
                        analysis = await process_image_with_claude(content, content_type, message)
                    else:
                        analysis = "[Vision API not configured. Set ANTHROPIC_API_KEY or GOOGLE_API_KEY]"

                    image_analyses.append(f"**Analysis of {filename}:**\n{analysis}")
                except Exception as e:
                    logger.error(f"Image analysis error: {e}")
                    image_analyses.append(f"**Error analyzing {filename}:** {str(e)}")

            # Handle PDFs
            elif content_type == "application/pdf" or filename.endswith(".pdf"):
                extracted_text = await extract_text_from_pdf(content)
                file_contents.append(f"**Contents of {filename}:**\n{extracted_text[:5000]}")

            # Handle text files
            elif content_type.startswith("text/") or filename.endswith((".txt", ".md", ".csv")):
                try:
                    text = content.decode("utf-8")
                    file_contents.append(f"**Contents of {filename}:**\n{text[:5000]}")
                except Exception as e:
                    logger.warning(f"Could not decode file {filename}: {e}")
                    file_contents.append(f"[Could not decode {filename}]")

            # Handle Word docs (basic)
            elif filename.endswith((".doc", ".docx")):
                file_contents.append(f"[Word document {filename} - text extraction requires python-docx]")

        # Build augmented message
        augmented_message = message

        # If vault intent with uploaded files, include storage URLs for the vault agent
        if uploaded_storage_urls:
            succeeded = [f for f in uploaded_storage_urls if f["storage_url"] != "__UPLOAD_FAILED__"]
            failed = [f for f in uploaded_storage_urls if f["storage_url"] == "__UPLOAD_FAILED__"]

            if succeeded:
                vault_info = "\n".join(
                    f"- file_name: {f['file_name']}, file_type: {f['file_type']}, storage_url: {f['storage_url']}"
                    for f in succeeded
                )
                # Include image analysis context if available, so agent can reference it
                analysis_context = ""
                if image_analyses:
                    analysis_context = "\n\nVision analysis of the uploaded file(s):\n" + "\n".join(image_analyses) + "\n"
                augmented_message += (
                    f"\n\n---\n"
                    f"[SYSTEM] Files have been uploaded to Firebase Storage. Call the upload_to_document_vault tool NOW with these exact values:\n"
                    f"{vault_info}\n"
                    f"{analysis_context}"
                    f"Do NOT ask the user for any URLs. The storage_url values above are ready to use."
                )

            if failed:
                failed_names = ", ".join(f["file_name"] for f in failed)
                augmented_message += (
                    f"\n\n---\n**File upload failed for: {failed_names}**"
                    f"\nThe file could not be uploaded to storage due to a temporary error. "
                    f"Do NOT call the upload_to_document_vault tool. Instead, tell the user to try re-uploading "
                    f"through the Document Vault page directly, or try again in a few minutes."
                )
        elif file_contents:
            augmented_message += "\n\n---\n**Attached Documents:**\n" + "\n\n".join(file_contents)

        # --- Pre-classify using the ORIGINAL user message (not augmented) ---
        # This prevents document text (with words like "ce", "pe", "short") from
        # polluting the classifier and routing vault queries to the trading agent.
        agent = agent_manager.get_agent(session_id)
        pre_classification = None
        if hasattr(agent, 'supervisor') and agent.supervisor:
            pre_classification = agent.supervisor.classify(message)
            logger.info(f"Multimodal pre-classification on original message: {pre_classification.get('query_type', 'unknown')}")

        # Override: if vault intent was detected (file + add/upload/save keyword),
        # force classification to VAULT_QUERY regardless of what the classifier said.
        # "can u add this" with a file = vault, even though the word "vault" isn't there.
        if _is_vault_intent and effective_user_id:
            from agent.query_classifier import QueryType
            pre_classification = {
                "query_type": QueryType.VAULT_QUERY,
                "confidence": 0.99,
                "reasoning": "File upload with vault intent keyword detected",
                "tools": ["upload_to_document_vault", "search_user_documents", "query_vault_insights"],
                "raw_query": message,
            }
            logger.info(f"Overriding classification to VAULT_QUERY (vault intent with files detected)")

        # Ensure we have a session for persistence (create one if missing, like /chat/stream does)
        persisted_session_id = session_id
        if effective_user_id and not persisted_session_id:
            try:
                title = (message[:50] + "...") if len(message) > 50 else message
                persisted_session_id = firestore_service.create_chat_session(effective_user_id, {"title": title})
                logger.info(f"Multimodal: created session {persisted_session_id}")
            except Exception as e:
                logger.warning(f"Multimodal session creation failed: {e}")

        # --- Return SSE streaming response (frontend expects event-stream format) ---

        async def multimodal_event_generator():
            nonlocal persisted_session_id
            try:
                # If we have image analyses but NO vault intent, return the vision analysis directly.
                # If vault intent is detected, skip the early return and route through the agent
                # so it can call upload_to_document_vault with the Firebase Storage URL.
                if image_analyses and not uploaded_storage_urls:
                    combined_response = "\n\n".join(image_analyses)
                    logger.info(f"Image analysis complete (no vault intent). Response preview: {combined_response[:200]}")

                    # Emit as a single token event followed by done
                    yield f"event: token\ndata: {json.dumps({'type': 'token', 'content': combined_response}, ensure_ascii=False)}\n\n"

                    _persist_chat_to_firestore(effective_user_id, persisted_session_id, message, combined_response)
                    done_data = json.dumps({
                        "type": "done",
                        "full_response": combined_response,
                        "tools_used": ["vision_analysis"],
                        "session_id": persisted_session_id,
                    }, ensure_ascii=False)
                    yield f"event: done\ndata: {done_data}\n\n"
                    return

                # Route through the agent: either no images, or images with vault intent
                nonlocal agent

                # Check if agent supports streaming
                if hasattr(agent, 'chat_stream'):
                    full_response = ""
                    _VAULT_TOOLS_MM = {'manage_vault_documents', 'search_user_documents', 'upload_to_document_vault'}
                    async for chunk in agent.chat_stream(
                        message=augmented_message,
                        user_id=effective_user_id,
                        user_context=None,
                        pre_classification=pre_classification,
                    ):
                        event_type = chunk.get("type", "token")
                        if event_type == "tool_start":
                            continue
                        elif event_type == "tool_end":
                            # Emit vault_action events so the frontend can show confirmation cards
                            tool_name = chunk.get("tool", "")
                            if tool_name in _VAULT_TOOLS_MM:
                                raw_output = chunk.get("raw_output", "")
                                try:
                                    parsed = json.loads(raw_output) if isinstance(raw_output, str) else raw_output
                                    if isinstance(parsed, dict) and parsed.get("status") == "success":
                                        vault_event = {"type": "vault_action", "tool": tool_name, "raw_output": raw_output[:1000]}
                                        yield f"event: vault_action\ndata: {json.dumps(vault_event, ensure_ascii=False)}\n\n"
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            continue

                        # For "done" events: persist and inject session_id before yielding
                        if event_type == "done" and chunk.get("full_response"):
                            full_response = chunk["full_response"]
                            # Persist original message (not augmented) to keep chat history clean
                            _persist_chat_to_firestore(effective_user_id, persisted_session_id, message, full_response)
                            chunk["session_id"] = persisted_session_id

                        data = json.dumps(chunk, ensure_ascii=False)
                        yield f"event: {event_type}\ndata: {data}\n\n"
                else:
                    # Fallback: non-streaming agent.chat
                    result = await agent.chat(
                        message=augmented_message,
                        user_id=effective_user_id,
                        user_context=None,
                        is_multimodal=True,
                    )
                    response_text = result.get("response", "")
                    yield f"event: token\ndata: {json.dumps({'type': 'token', 'content': response_text}, ensure_ascii=False)}\n\n"

                    _persist_chat_to_firestore(effective_user_id, persisted_session_id, message, response_text)
                    done_data = json.dumps({
                        "type": "done",
                        "full_response": response_text,
                        "tools_used": result.get("tools_used", []),
                        "session_id": persisted_session_id,
                    }, ensure_ascii=False)
                    yield f"event: done\ndata: {done_data}\n\n"

            except Exception as e:
                logger.error(f"Multimodal stream error: {e}", exc_info=True)
                error_data = json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False)
                yield f"event: error\ndata: {error_data}\n\n"

        return StreamingResponse(
            multimodal_event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    except HTTPException:
        # 4xx errors (validation, auth) bubble up to FastAPI as-is.
        raise
    except Exception as e:
        logger.error(f"Multimodal chat error: {type(e).__name__}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal error occurred. Please try again.")


# ============================================================================
# Streaming — Server-Sent Events (SSE)
# ============================================================================

@router.post("/stream")
async def chat_stream(request: ChatRequest, authorization: Optional[str] = Header(None)):
    """
    Stream a response from Clarity AI using Server-Sent Events.
    Returns token-by-token response for real-time UX.

    SSE event types:
    - token: A text chunk from the LLM
    - tool_status: A user-facing status string for the tool currently
      running (e.g. "Searching your vault"). Emitted on each tool_start.
      Clients use this to drive a live typing indicator instead of
      pretending with canned rotating messages.
    - tool_end: A tool finished executing (raw event; tool_start is
      converted to tool_status before forwarding)
    - vault_action: Vault tool completion with raw_output (legacy)
    - replace: Output guardrails modified the response (full replacement)
    - done: Stream complete, includes tools_used and metadata
    - error: Something went wrong
    """
    effective_user_id = await _resolve_effective_user_id(request.user_id, authorization)
    agent = agent_manager.get_agent(request.session_id)

    # MEMORY: Create or retrieve conversation session (matching regular /chat endpoint)
    memory_session_id = request.session_id
    if MEMORY_AVAILABLE and effective_user_id and not memory_session_id:
        try:
            memory_session_id = await memory_service.create_conversation_session(
                user_id=effective_user_id,
                feature_context="clarity_ai_chat"
            )
            # If chat started from a document, store document_context in session metadata
            if memory_session_id and request.document_id:
                try:
                    from firebase_admin_setup import Collections
                    session_ref = Collections.user_chat_sessions_ref(
                        firestore_service.db, effective_user_id
                    ).document(memory_session_id)
                    session_ref.update({
                        "metadata.document_context": {
                            "document_id": request.document_id,
                            "document_type": request.document_type,
                            "document_name": request.document_name,
                        }
                    })
                except Exception as doc_ctx_err:
                    logger.warning(f"Failed to store document_context in session: {doc_ctx_err}")
        except Exception as sess_err:
            logger.warning(f"Failed to create stream session: {sess_err}")

    async def event_generator():
        try:
            tool_calls_seen = set()
            async for chunk in agent.chat_stream(
                message=request.message,
                user_id=effective_user_id,
                user_context=request.user_context,
            ):
                event_type = chunk.get("type", "token")

                # tool_start → emit a tool_status SSE event with the
                # user-facing label. Mobile/web treat tool_status as the
                # live source of truth for the typing indicator and freeze
                # any canned rotation while one is active. tool_end stays
                # internal (no user-facing follow-up — clients fall back to
                # "Working on it…" between tool_status events).
                # Vault tools also keep emitting vault_action on tool_end
                # for the legacy structured-output consumers.
                _VAULT_TOOLS = {'manage_vault_documents', 'search_user_documents', 'upload_to_document_vault'}
                if event_type == "tool_start":
                    tool_name = chunk.get("tool", "unknown")
                    tool_calls_seen.add(tool_name)
                    label = _TOOL_STATUS_LABELS.get(tool_name, TOOL_STATUS_FALLBACK)
                    status_event = {"type": "tool_status", "tool": tool_name, "label": label}
                    yield f"event: tool_status\ndata: {json.dumps(status_event, ensure_ascii=False)}\n\n"
                    continue
                elif event_type == "tool_end":
                    tool_name = chunk.get("tool", "")
                    # Send vault tool completions as vault_action SSE events
                    if tool_name in _VAULT_TOOLS:
                        raw_output = chunk.get("raw_output", "")
                        try:
                            parsed = json.loads(raw_output) if isinstance(raw_output, str) else raw_output
                            if isinstance(parsed, dict) and parsed.get("status") == "success":
                                vault_event = {"type": "vault_action", "tool": tool_name, "raw_output": raw_output[:1000]}
                                yield f"event: vault_action\ndata: {json.dumps(vault_event, ensure_ascii=False)}\n\n"
                        except (json.JSONDecodeError, TypeError):
                            pass
                    continue

                # For "done" events, inject session_id BEFORE yielding
                if event_type == "done":
                    if memory_session_id:
                        chunk["session_id"] = memory_session_id

                # Safety net: strip any leaked tool XML from token content
                if event_type == "token" and chunk.get("content"):
                    import re as _re
                    _tool_tag_re = _re.compile(
                        r"<(get_market_data|search_news|rag_search|generate_research_report|"
                        r"capture_chart_screenshot|detect_trade_setup|calculate_risk|"
                        r"probability_engine|manage_vault_documents|search_user_documents|"
                        r"upload_to_document_vault|vault_insights_query|moneycontrol_data|moneycontrol|"
                        r"web_search|execute_workflow|get_historical_data|youtube_search|"
                        r"search_knowledge_base|function_calls|invoke)[^>]*>[\s\S]*?</\1>",
                        _re.DOTALL
                    )
                    _func_tag_re = _re.compile(r"<function_calls>[\s\S]*?</function_calls>", _re.DOTALL)
                    content = chunk["content"]
                    if "<" in content:
                        content = _func_tag_re.sub("", content)
                        content = _tool_tag_re.sub("", content).strip()
                        if not content:
                            continue  # Skip empty token
                        chunk = {**chunk, "content": content}

                data = json.dumps(chunk, ensure_ascii=False)
                yield f"event: {event_type}\ndata: {data}\n\n"

                # Persist to Firestore and log guardrails on completion
                if event_type == "done" and chunk.get("full_response"):

                    # ----- Auto-inject PDF download options for company reports -----
                    detected_symbol = _detect_stock_ticker(request.message)
                    is_commodity = _detect_commodity(request.message)

                    if detected_symbol and _is_report_query(request.message) and not is_commodity:
                        chunk["report_download_options"] = {
                            "symbol": detected_symbol,
                            "options": COMPANY_DOCUMENT_OPTIONS,
                        }

                    # Yield the "done" event again with the updated chunk (we haven't yielded it yet in the generator)
                    # Ah, wait. The agent.chat_stream yields the 'done' chunk directly, so we modify it here before dumping to json

                    try:
                        _persist_chat_to_firestore(
                            effective_user_id, request.session_id,
                            request.message, chunk["full_response"],
                            document_id=request.document_id,
                            document_type=request.document_type,
                            document_name=request.document_name,
                        )
                    except Exception:
                        pass

                    # MEMORY: Save messages from streaming (was missing!)
                    if MEMORY_AVAILABLE and effective_user_id:
                        try:
                            import asyncio
                            user_entities = entity_extractor.extract_entities(request.message)
                            user_intent = entity_extractor.detect_user_intent(request.message)

                            asyncio.create_task(
                                memory_service.save_conversation_message(
                                    user_id=effective_user_id,
                                    session_id=memory_session_id or request.session_id,
                                    role="user",
                                    content=request.message,
                                    extracted_entities=user_entities,
                                    user_intent=user_intent
                                )
                            )
                            asyncio.create_task(
                                memory_service.save_conversation_message(
                                    user_id=effective_user_id,
                                    session_id=memory_session_id or request.session_id,
                                    role="assistant",
                                    content=chunk["full_response"],
                                    tools_used=list(tool_calls_seen)
                                )
                            )
                            # ChatGPT-style fact extraction (fire-and-forget)
                            asyncio.create_task(
                                memory_extractor.extract_and_save(
                                    user_id=effective_user_id,
                                    user_message=request.message,
                                    ai_response=chunk["full_response"]
                                )
                            )
                        except Exception as mem_err:
                            logger.warning(f"Stream memory save error: {mem_err}")

                    # Log guardrail event (fire-and-forget)
                    try:
                        stream_action = chunk.get("guardrail_action", "pass")
                        stream_input_label = chunk.get("input_guardrail_label")
                        stream_output_metrics = chunk.get("output_metrics", {})
                        if _should_log_guardrail(stream_action, stream_input_label, stream_output_metrics):
                            firestore_service.log_guardrail_event(
                                session_id=request.session_id,
                                user_id=effective_user_id,
                                user_message=request.message,
                                input_result=stream_action,
                                input_label=stream_input_label,
                                output_metrics=stream_output_metrics,
                            )
                    except Exception:
                        pass

                    # Send a separate media event with video suggestions
                    media = _build_video_suggestions(request.message)
                    if media:
                        media_data = json.dumps({"type": "media", "media": media}, ensure_ascii=False)
                        yield f"event: media\ndata: {media_data}\n\n"

        except Exception as e:
            logger.error(f"SSE stream error: {e}")
            error_data = json.dumps({"type": "error", "content": "Stream failed. Please try again."})
            yield f"event: error\ndata: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ============================================================================
# Chat History Endpoints
# ============================================================================


class UpdateSessionRequest(BaseModel):
    """Request to update a chat session title"""
    title: str = Field(..., min_length=1, max_length=200)


async def _require_authenticated_user(
    authorization: Optional[str],
    x_user_id: Optional[str] = None,
) -> str:
    """Require a valid authenticated user. Raises 401 if not authenticated.
    In dev mode, falls back to X-User-Id header (matching vault route behaviour)."""
    if authorization:
        uid = await get_current_user(authorization)
        if uid:
            return uid
    # X-User-Id fallback only in development mode
    from config import settings as _settings
    if x_user_id and _settings.app_env.lower() in ("development", "dev", "local", "test"):
        return x_user_id
    raise HTTPException(status_code=401, detail="Authentication required")


def _serialize_timestamp(value) -> Optional[str]:
    """Convert Firestore timestamp or datetime to ISO string, or return None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    # Firestore DatetimeWithNanoseconds has isoformat too
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


@router.get("/sessions")
async def list_chat_sessions(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """
    List all chat sessions for the authenticated user.
    Returns sessions ordered by most recently updated first.
    """
    try:
        user_id = await _require_authenticated_user(authorization, x_user_id)
        sessions = firestore_service.list_chat_sessions(user_id)

        return {
            "sessions": [
                {
                    "id": s.get("id"),
                    "title": s.get("title", "Untitled"),
                    "created_at": _serialize_timestamp(s.get("created_at")),
                    "updated_at": _serialize_timestamp(s.get("updated_at")),
                    "message_count": s.get("message_count", 0),
                }
                for s in sessions
            ]
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list chat sessions: {e}")
        raise HTTPException(status_code=500, detail="Failed to list chat sessions")


@router.get("/sessions/{session_id}/messages")
async def get_session_messages(
    session_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """
    Get all messages for a chat session.
    Verifies the session belongs to the authenticated user.
    """
    try:
        user_id = await _require_authenticated_user(authorization, x_user_id)

        # Verify session ownership (path is already user-scoped)
        session = firestore_service.get_chat_session(user_id, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")

        messages = firestore_service.get_chat_messages(user_id, session_id, limit=100)

        return {
            "session_id": session_id,
            "messages": [
                {
                    "id": m.get("id"),
                    "role": m.get("role"),
                    "content": m.get("content"),
                    "created_at": _serialize_timestamp(m.get("created_at")),
                }
                for m in messages
            ],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get messages for session {session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to get session messages")


@router.delete("/sessions/{session_id}")
async def delete_chat_session(
    session_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """
    Delete a chat session and all its messages.
    Verifies the session belongs to the authenticated user.
    """
    try:
        user_id = await _require_authenticated_user(authorization, x_user_id)

        # Verify session ownership (path is already user-scoped)
        session = firestore_service.get_chat_session(user_id, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")

        success = firestore_service.delete_chat_session(user_id, session_id)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to delete chat session")

        return {"success": True}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete chat session {session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete chat session")


@router.patch("/sessions/{session_id}")
async def update_chat_session(
    session_id: str,
    request: UpdateSessionRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """
    Update a chat session's title.
    Verifies the session belongs to the authenticated user.
    """
    try:
        user_id = await _require_authenticated_user(authorization, x_user_id)

        # Verify session ownership (path is already user-scoped)
        session = firestore_service.get_chat_session(user_id, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")

        success = firestore_service.update_chat_session(user_id, session_id, {"title": request.title})
        if not success:
            raise HTTPException(status_code=500, detail="Failed to update chat session")

        return {"success": True}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update chat session {session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to update chat session")


# ── Chat Export ──────────────────────────────────────────────

import re
import markdown as md_lib

def _md_to_html(text: str) -> str:
    """Convert markdown text to HTML with tables, lists, bold, etc."""
    try:
        return md_lib.markdown(text, extensions=["tables", "fenced_code", "nl2br"])
    except Exception:
        # Fallback: basic escaping
        escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f"<p>{escaped}</p>"


def _build_chat_export_html(messages: list, session_title: str, user_name: str = "You") -> str:
    """Build a styled HTML document from chat messages for PDF export."""
    now = datetime.now().strftime("%d %B %Y at %I:%M %p")

    message_blocks = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        created = msg.get("created_at")
        timestamp = ""
        if created:
            try:
                if isinstance(created, datetime):
                    timestamp = created.strftime("%H:%M")
                else:
                    dt = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
                    timestamp = dt.strftime("%H:%M")
            except Exception:
                timestamp = ""

        if role == "assistant":
            sender = "Clarity AI"
            bubble_class = "ai-bubble"
            align = "left"
        else:
            sender = user_name
            bubble_class = "user-bubble"
            align = "right"

        # Convert markdown to HTML for rich rendering
        content_html = _md_to_html(content) if content else "<p><em>No content</em></p>"

        message_blocks.append(f"""
        <div class="message-row {align}">
            <div class="{bubble_class}">
                <div class="sender">{sender}</div>
                <div class="content">{content_html}</div>
                {f'<div class="timestamp">{timestamp}</div>' if timestamp else ''}
            </div>
        </div>
        """)

    messages_html = "\n".join(message_blocks)

    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{session_title} — Clarity AI</title>
    <style>
        @page {{
            size: A4;
            margin: 1.5cm 2cm;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
            font-size: 10pt;
            line-height: 1.5;
            color: #1C1917;
            background: #FFFFFF;
        }}

        /* Cover */
        .cover {{
            text-align: center;
            padding: 4cm 2cm;
            background: linear-gradient(135deg, #C8A96F 0%, #A88A4F 100%);
            color: white;
            margin: -1.5cm -2cm 0;
            page-break-after: always;
        }}
        .cover h1 {{
            font-size: 36pt;
            font-weight: 700;
            letter-spacing: 4px;
            margin-bottom: 8px;
        }}
        .cover .tagline {{
            font-size: 12pt;
            opacity: 0.9;
            margin-bottom: 40px;
        }}
        .cover .session-title {{
            font-size: 20pt;
            font-weight: 600;
            margin-bottom: 16px;
        }}
        .cover .meta {{
            font-size: 10pt;
            opacity: 0.8;
        }}

        /* Messages */
        .messages {{ padding: 16px 0; }}
        .message-row {{
            margin-bottom: 16px;
            display: block;
        }}
        .message-row.right {{ text-align: right; }}
        .message-row.left {{ text-align: left; }}

        .ai-bubble {{
            display: inline-block;
            max-width: 85%;
            text-align: left;
            background: #F5F0E8;
            border-radius: 12px 12px 12px 2px;
            padding: 12px 16px;
        }}
        .user-bubble {{
            display: inline-block;
            max-width: 85%;
            text-align: left;
            background: #FFFFFF;
            border: 1px solid #E8E0D4;
            border-radius: 12px 12px 2px 12px;
            padding: 12px 16px;
        }}
        .sender {{
            font-size: 8pt;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: #C8A96F;
            margin-bottom: 4px;
        }}
        .user-bubble .sender {{ color: #78716C; }}
        .timestamp {{
            font-size: 7pt;
            color: #A8A29E;
            margin-top: 4px;
        }}
        .content {{
            font-size: 10pt;
            line-height: 1.6;
            color: #1C1917;
        }}
        .content p {{ margin-bottom: 6px; }}
        .content p:last-child {{ margin-bottom: 0; }}

        /* Tables in messages */
        .content table {{
            width: 100%;
            border-collapse: collapse;
            margin: 8px 0;
            font-size: 9pt;
        }}
        .content th {{
            background: #C8A96F;
            color: white;
            padding: 6px 10px;
            text-align: left;
            font-weight: 600;
            font-size: 8pt;
            text-transform: uppercase;
            letter-spacing: 0.3px;
        }}
        .content td {{
            padding: 6px 10px;
            border-bottom: 1px solid #E8E0D4;
        }}
        .content tr:nth-child(even) {{ background: #FAF8F5; }}

        /* Code blocks */
        .content pre {{
            background: #1C1917;
            color: #F5F0E8;
            padding: 10px 14px;
            border-radius: 8px;
            font-size: 8.5pt;
            overflow-x: auto;
            margin: 8px 0;
        }}
        .content code {{
            background: rgba(200,169,111,0.1);
            padding: 1px 4px;
            border-radius: 3px;
            font-size: 9pt;
        }}
        .content pre code {{
            background: none;
            padding: 0;
        }}

        /* Lists */
        .content ul, .content ol {{
            padding-left: 20px;
            margin: 6px 0;
        }}
        .content li {{ margin-bottom: 3px; }}

        /* Bold and headings in content */
        .content h1, .content h2, .content h3 {{
            color: #C8A96F;
            margin: 10px 0 6px;
        }}
        .content h1 {{ font-size: 14pt; }}
        .content h2 {{ font-size: 12pt; }}
        .content h3 {{ font-size: 11pt; }}
        .content strong {{ color: #1C1917; }}

        /* Blockquotes */
        .content blockquote {{
            border-left: 3px solid #C8A96F;
            padding-left: 12px;
            margin: 8px 0;
            color: #78716C;
            font-style: italic;
        }}

        /* Footer */
        .footer {{
            margin-top: 30px;
            padding-top: 12px;
            border-top: 1px solid #E8E0D4;
            text-align: center;
            font-size: 8pt;
            color: #A8A29E;
        }}

        /* Page break utility */
        .page-break {{ page-break-after: always; }}
    </style>
</head>
<body>
    <div class="cover">
        <h1>CLARITY</h1>
        <p class="tagline">AI-Powered Financial Intelligence</p>
        <p class="session-title">{session_title}</p>
        <p class="meta">Exported on {now}<br>{len(messages)} messages</p>
    </div>

    <div class="messages">
        {messages_html}
    </div>

    <div class="footer">
        <p>Exported from Clarity AI &bull; {now} &bull; This is a record of an AI conversation, not investment advice.</p>
    </div>
</body>
</html>"""


@router.get("/sessions/{session_id}/export")
async def export_chat_session(
    session_id: str,
    format: str = Query(default="pdf", regex="^(pdf|html)$"),
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """
    Export a chat session as a styled PDF or HTML document.
    Renders all messages with full markdown formatting including tables,
    lists, code blocks, and structured data.
    """
    try:
        user_id = await _require_authenticated_user(authorization, x_user_id)

        session = firestore_service.get_chat_session(user_id, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")

        messages = firestore_service.get_chat_messages(user_id, session_id, limit=500)
        if not messages:
            raise HTTPException(status_code=404, detail="No messages found in this session")

        session_title = session.get("title", "Chat Conversation")

        # Get user name for display
        user_profile = firestore_service.get_user_root(user_id) or {}
        user_name = user_profile.get("displayName") or user_profile.get("name") or "You"

        html_content = _build_chat_export_html(messages, session_title, user_name)

        if format == "html":
            return Response(
                content=html_content.encode("utf-8"),
                media_type="text/html",
                headers={
                    "Content-Disposition": f'attachment; filename="Clarity_Chat_{session_id[:8]}.html"'
                },
            )

        # PDF via WeasyPrint
        try:
            from weasyprint import HTML as WeasyHTML, CSS
            from weasyprint.text.fonts import FontConfiguration

            font_config = FontConfiguration()
            pdf_bytes = WeasyHTML(string=html_content).write_pdf(font_config=font_config)

            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={
                    "Content-Disposition": f'attachment; filename="Clarity_Chat_{session_id[:8]}.pdf"'
                },
            )
        except (ImportError, OSError) as e:
            logger.warning(f"WeasyPrint not available for PDF export: {e}, falling back to HTML")
            # Fallback: return HTML if WeasyPrint unavailable
            return Response(
                content=html_content.encode("utf-8"),
                media_type="text/html",
                headers={
                    "Content-Disposition": f'attachment; filename="Clarity_Chat_{session_id[:8]}.html"'
                },
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to export chat session {session_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to export chat session")


@router.post("/contextual-prompts")
async def get_contextual_prompts(request: ContextualPromptsRequest):
    """Generate context-aware prompt suggestions for the Clarity AI chat.

    Uses Claude Haiku to generate 4 personalized prompts based on the current
    page context or document data. Falls back to generic prompts on failure.
    """
    try:
        result = generate_contextual_prompts(
            page_type=request.page_type,
            document_type=request.document_type,
            document_name=request.document_name,
            extracted_data=request.extracted_data,
        )
        return result
    except Exception as e:
        logger.warning(f"Contextual prompts endpoint error: {e}")
        return {
            "greeting": "How can I help?",
            "prompts": [
                {"label": "What's my total TDS this year?", "query": "What's my total TDS this year?"},
                {"label": "Summarize my insurance coverage", "query": "Summarize my insurance coverage"},
                {"label": "Am I ready to file ITR?", "query": "Am I ready to file my ITR? What documents are missing?"},
                {"label": "Review my finances", "query": "Review my finances and tell me how I'm doing overall"},
            ],
        }
