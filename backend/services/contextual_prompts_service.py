"""
Contextual Prompts Service
Generates personalized AI prompt suggestions based on the user's current page
and document data using Claude Haiku. Stateless — no data is logged or persisted.
"""

import json
import logging
from typing import Any, Dict, Optional

import anthropic

from config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fallback prompts — returned on any error, never crash
# ---------------------------------------------------------------------------

FALLBACK_PROMPTS: Dict[str, Any] = {
    "greeting": "How can I help with your finances today?",
    "prompts": [
        {
            "label": "Summarise my financial health",
            "query": "Give me a quick summary of my overall financial health based on my uploaded documents.",
        },
        {
            "label": "What taxes can I save?",
            "query": "What tax-saving opportunities am I missing based on my current documents and income profile?",
        },
        {
            "label": "Review my investments",
            "query": "Review my investment portfolio and tell me if my asset allocation looks appropriate.",
        },
        {
            "label": "Any upcoming deadlines?",
            "query": "Are there any important financial or tax deadlines I should be aware of right now?",
        },
    ],
}

# ---------------------------------------------------------------------------
# Page-level fallbacks (no document context)
# ---------------------------------------------------------------------------

_PAGE_FALLBACKS: Dict[str, Dict[str, Any]] = {
    "home": {
        "greeting": "Good to see you! What would you like to explore?",
        "prompts": [
            {
                "label": "Summarise my financial health",
                "query": "Give me a quick summary of my overall financial health based on my uploaded documents.",
            },
            {
                "label": "What taxes can I save?",
                "query": "What tax-saving opportunities am I missing based on my current documents and income profile?",
            },
            {
                "label": "Review my investments",
                "query": "Review my investment portfolio and suggest if my asset allocation looks appropriate.",
            },
            {
                "label": "Any upcoming deadlines?",
                "query": "Are there any important financial or tax deadlines I should be aware of right now?",
            },
        ],
    },
    "markets": {
        "greeting": "What's on your radar in the markets today?",
        "prompts": [
            {
                "label": "What's moving in markets today?",
                "query": "What are the major movers and themes in Indian markets today? Cover Nifty, Sensex, sector rotation and FII/DII flows.",
            },
            {
                "label": "Top NSE gainers and losers",
                "query": "Show me the top NSE gainers and losers today with brief reasons for their moves.",
            },
            {
                "label": "FII/DII activity this week",
                "query": "Summarise FII and DII buying/selling activity in Indian markets this week and what it signals.",
            },
            {
                "label": "Any big corporate news?",
                "query": "What are the most important corporate announcements or results from NSE/BSE in the last 48 hours?",
            },
        ],
    },
    "vault": {
        "greeting": "What would you like to know about your documents?",
        "prompts": [
            {
                "label": "What documents do I have?",
                "query": "List all the financial documents I have uploaded and give a quick overview of what each contains.",
            },
            {
                "label": "Am I ITR-ready?",
                "query": "Based on my uploaded documents, am I ready to file my ITR? What's missing?",
            },
            {
                "label": "Cross-check my TDS",
                "query": "Cross-check TDS across my Form 16, Form 16A and Form 26AS. Are all credits matching?",
            },
            {
                "label": "Insurance coverage gaps",
                "query": "Review my insurance documents and tell me if I have adequate life and health coverage.",
            },
        ],
    },
    "tax": {
        "greeting": "Let's optimise your taxes.",
        "prompts": [
            {
                "label": "Compare old vs new regime",
                "query": "Based on my income and deductions from uploaded documents, which tax regime — old or new — saves me more tax?",
            },
            {
                "label": "Section 80C utilisation",
                "query": "How much of my ₹1.5L Section 80C limit have I utilised? What investments would top it up?",
            },
            {
                "label": "Estimate my tax liability",
                "query": "Estimate my total income tax liability for the current financial year based on my uploaded documents.",
            },
            {
                "label": "Any advance tax due?",
                "query": "Do I have any advance tax liability? When are the due dates and how much should I pay?",
            },
        ],
    },
    "workbench": {
        "greeting": "What research would you like to run?",
        "prompts": [
            {
                "label": "Start an equity report",
                "query": "I want to generate a full equity research report for an NSE-listed stock. How do I start?",
            },
            {
                "label": "Build a DCF model",
                "query": "Help me build a DCF model for a company. What inputs do I need?",
            },
            {
                "label": "Compare two stocks",
                "query": "I want to compare two NSE stocks on valuation, growth, profitability and debt. Which stocks should I pick?",
            },
            {
                "label": "Run a sector analysis",
                "query": "Run a sector-level analysis for one of the major NSE sectors and identify the best and worst performers.",
            },
        ],
    },
    "research": {
        "greeting": "What would you like to research?",
        "prompts": [
            {
                "label": "Analyse a stock",
                "query": "Provide a comprehensive analysis of an NSE-listed stock including fundamentals, valuation and recent news.",
            },
            {
                "label": "Insider trading alerts",
                "query": "Show me recent insider trading disclosures from SEBI PIT filings for large-cap stocks.",
            },
            {
                "label": "Historical corporate actions",
                "query": "Fetch historical corporate actions (dividends, splits, bonuses) for a stock I'm researching.",
            },
            {
                "label": "Bulk and block deals",
                "query": "What significant bulk and block deals happened on NSE/BSE in the past week?",
            },
        ],
    },
}

# ---------------------------------------------------------------------------
# Model constant
# ---------------------------------------------------------------------------

_HAIKU_MODEL = settings.llm_model_light  # deepseek-v4-flash by default

from services.llm_client import get_sync_llm_client
_client = get_sync_llm_client()

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

_DOCUMENT_SYSTEM_PROMPT = """You are a concise financial assistant for an Indian personal finance app called Clarity.

Your job: given a financial document's type, name, and extracted data, generate exactly 4 smart prompt suggestions for the user.

Rules:
1. Return ONLY valid JSON — no markdown fences, no extra text.
2. Structure: {"greeting": "...", "prompts": [{"label": "...", "query": "..."}, ...]}
3. greeting: one sentence, ≤12 words, reference the document name or type naturally.
4. label: ≤8 words, specific, actionable. Reference actual numbers/names from extracted data.
5. query: detailed enough for an AI agent to act on. Include actual values (salary, TDS, employer, FY, etc.) from the document so the agent has full context.
6. Use Indian currency formatting: ₹X.XL for lakhs (e.g. ₹12L), ₹X.XCr for crores.
7. Never invent data that is not present in the extracted_data. If a field is null, skip it.
8. Make prompts practically useful — tax savings, cross-checks, optimisations, what-ifs.
9. All 4 prompts must be distinct — no overlap in intent."""

_PAGE_SYSTEM_PROMPT = """You are a concise financial assistant for an Indian personal finance app called Clarity.

Your job: given the user's current page context, generate exactly 4 smart prompt suggestions.

Rules:
1. Return ONLY valid JSON — no markdown fences, no extra text.
2. Structure: {"greeting": "...", "prompts": [{"label": "...", "query": "..."}, ...]}
3. greeting: one sentence, ≤12 words, welcoming and relevant to the page.
4. label: ≤8 words, specific, actionable.
5. query: detailed enough for an AI agent to act on with Indian market context (NSE/BSE, SEBI, Indian tax law).
6. All 4 prompts must be distinct — no overlap in intent."""

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _parse_response(raw: str) -> Dict[str, Any]:
    """
    Parse Claude's response into the expected dict.
    Strips markdown fences if present, validates required keys.
    Raises ValueError if the structure is invalid.
    """
    text = raw.strip()

    # Strip ```json ... ``` or ``` ... ``` fences
    if text.startswith("```"):
        lines = text.splitlines()
        # Remove opening fence (```json or ```)
        lines = lines[1:]
        # Remove closing fence
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    data = json.loads(text)

    if not isinstance(data, dict):
        raise ValueError("Response is not a JSON object")
    if "greeting" not in data or "prompts" not in data:
        raise ValueError("Missing required keys: greeting, prompts")
    if not isinstance(data["prompts"], list) or len(data["prompts"]) != 4:
        raise ValueError(f"Expected 4 prompts, got {len(data.get('prompts', []))}")
    for i, p in enumerate(data["prompts"]):
        if "label" not in p or "query" not in p:
            raise ValueError(f"Prompt {i} missing label or query")

    return data


def _generate_document_prompts(
    document_type: str,
    document_name: str,
    extracted_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Call Haiku with document-specific context and return parsed prompts.
    Raises on any API or parse error — caller handles fallback.
    """
    data_summary = {}
    for key, val in extracted_data.items():
        if val is None or val == "":
            continue
        if isinstance(val, (list, dict)):
            continue
        data_summary[key] = val

    user_message = json.dumps(
        {
            "document_type": document_type,
            "document_name": document_name,
            "extracted_data": data_summary,
        },
        ensure_ascii=False,
        default=str,
    )

    response = _client.messages.create(
        model=_HAIKU_MODEL,
        max_tokens=300,
        temperature=0.0,
        system=_DOCUMENT_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw = response.content[0].text if response.content else ""
    return _parse_response(raw)


def _generate_page_prompts(
    page_type: str,
) -> Dict[str, Any]:
    """
    Call Haiku with page-level context and return parsed prompts.
    Raises on any API or parse error — caller handles fallback.
    """
    user_message = f"Current page: {page_type}"

    response = _client.messages.create(
        model=_HAIKU_MODEL,
        max_tokens=300,
        temperature=0.0,
        system=_PAGE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw = response.content[0].text if response.content else ""
    return _parse_response(raw)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate_contextual_prompts(
    page_type: str,
    document_type: Optional[str] = None,
    document_name: Optional[str] = None,
    extracted_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate 4 contextual prompt suggestions for the Clarity AI chat.

    Args:
        page_type: One of "home", "markets", "vault", "document", "workbench",
                   "tax", "research".
        document_type: e.g. "form_16", "bank_statement". Only used when
                       page_type == "document".
        document_name: Human-readable document name shown in the vault.
        extracted_data: Structured extraction dict from Firestore. Only used
                        when page_type == "document".

    Returns:
        Dict with keys "greeting" (str) and "prompts" (list of 4 dicts,
        each with "label" and "query").
        Never raises — falls back to FALLBACK_PROMPTS on any error.
    """
    try:
        # Document-specific path — requires all three fields to be meaningful
        if (
            page_type == "document"
            and document_type
            and document_name
            and extracted_data
        ):
            logger.info(
                "Generating document-level prompts for type=%s name=%s",
                document_type,
                document_name,
            )
            return _generate_document_prompts(
                document_type=document_type,
                document_name=document_name,
                extracted_data=extracted_data,
            )

        # Page-level path — use static fallback first, LLM as enhancement
        page_fallback = _PAGE_FALLBACKS.get(page_type)
        if page_fallback:
            # Return static page-level prompts (fast, no LLM call needed
            # for non-document pages — LLM adds little value over curated copy)
            logger.info("Returning static page prompts for page_type=%s", page_type)
            return page_fallback

        # Unknown page type — call Haiku for best-effort
        logger.info(
            "Unknown page_type=%s, calling Haiku for page prompts", page_type
        )
        return _generate_page_prompts(page_type=page_type)

    except Exception as exc:
        logger.warning(
            "contextual_prompts failed (page=%s doc_type=%s): %s — using fallback",
            page_type,
            document_type,
            exc,
        )
        return FALLBACK_PROMPTS
