"""
Knowledge Base Tool (Consolidated)
Single tool for all RAG queries — basic search and contextual search with filters.
Queries Pinecone vector database for relevant context about Indian markets.
Uses a singleton pattern so the heavy embedding model is loaded ONCE.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type, List, Dict, Any
import json
import logging
import os

logger = logging.getLogger(__name__)

# Try to import Pinecone and embedder
try:
    from sys import path as sys_path
    from pathlib import Path
    sys_path.insert(0, str(Path(__file__).parent.parent.parent.parent))
    from pipeline.pinecone_upserter import PineconeUpserter
    from pipeline.embedder import Embedder
    PINECONE_AVAILABLE = True
except Exception as e:
    PINECONE_AVAILABLE = False
    logger.warning(f"Pinecone/Embedder not available: {e}")


# ── Singleton clients ────────────────────────────────────────────────
_shared_upserter = None
_shared_embedder = None
_initialized = False


def _get_shared_clients():
    """Lazily initialize Pinecone + Embedder exactly once."""
    global _shared_upserter, _shared_embedder, _initialized
    if _initialized:
        return _shared_upserter, _shared_embedder

    _initialized = True

    if not PINECONE_AVAILABLE:
        logger.warning("RAG: Pinecone deps not installed — skipping")
        return None, None

    try:
        logger.info("RAG: initializing Pinecone + Embedder (one-time)…")
        _shared_upserter = PineconeUpserter()
        _shared_embedder = Embedder()

        if not _shared_upserter.index:
            logger.error("RAG: Pinecone index not found")
            _shared_upserter = None
        else:
            logger.info(f"✓ RAG: Pinecone connected → {_shared_upserter.index_name}")

        if _shared_embedder:
            logger.info("✓ RAG: Embedder ready")
        else:
            _shared_embedder = None
    except Exception as e:
        logger.error(f"RAG init failed: {e}", exc_info=True)
        _shared_upserter = None
        _shared_embedder = None

    return _shared_upserter, _shared_embedder


# ── Consolidated Knowledge Base Tool ─────────────────────────────────

class KnowledgeBaseInput(BaseModel):
    """Input for knowledge base search"""
    query: str = Field(description="Search query to find relevant market information")
    context_type: Optional[str] = Field(
        default=None,
        description="Optional filter: 'historical', 'technical', 'fundamental', 'news', or 'general'"
    )
    time_period: Optional[str] = Field(
        default=None,
        description="Optional time filter (e.g. '2023', 'last 5 years', 'COVID period')"
    )
    top_k: int = Field(default=5, description="Number of results to retrieve (1-10)")


class KnowledgeBaseTool(BaseTool):
    """Search the Clarity knowledge base (Pinecone) for Indian market information, historical patterns, and context."""

    name: str = "search_knowledge_base"
    description: str = (
        "Search Pinecone RAG for historical Indian market data "
        "(NSE announcements, news, FII/DII flows, 2020-2024). "
        "Use for context the LLM doesn't know — past events, specific dates, old corporate actions. "
        "Not for live data."
    )
    args_schema: Type[BaseModel] = KnowledgeBaseInput

    def _run(
        self,
        query: str,
        context_type: Optional[str] = None,
        time_period: Optional[str] = None,
        top_k: int = 5,
    ) -> str:
        top_k = max(1, min(10, top_k))
        upserter, embedder = _get_shared_clients()

        if not upserter or not embedder:
            return json.dumps({
                "status": "unavailable",
                "message": "Knowledge base not connected.",
                "suggestion": "Use web_search or get_historical_context instead.",
            }, indent=2)

        # Enhance query with context filters
        enhanced = query
        if context_type:
            modifiers = {
                "historical": "historical patterns trends past performance",
                "technical": "price movement chart patterns technical indicators",
                "fundamental": "earnings revenue valuation financial metrics",
                "news": "recent news announcements developments",
                "general": "overview context explanation",
            }
            enhanced += " " + modifiers.get(context_type.lower(), "")
        if time_period:
            enhanced += " " + time_period
        enhanced += " Indian market"

        try:
            vec = embedder.embed_text(enhanced)
            # SECURITY: Explicitly query only shared knowledge base namespaces.
            # NEVER query user_* namespaces — those contain private vault documents.
            # The shared namespaces are: nse_data, news_data, default.
            matches = upserter.query_index(vec, top_k=top_k, namespace="nse_data")
            # Also search news namespace and merge results
            news_matches = upserter.query_index(vec, top_k=top_k, namespace="news_data")
            matches.extend(news_matches)
            # Sort by score descending and keep top_k
            matches.sort(key=lambda m: m.get("score", 0), reverse=True)
            matches = matches[:top_k]

            if not matches:
                return json.dumps({
                    "status": "no_results",
                    "query": query,
                    "message": "No relevant documents found.",
                    "suggestion": "Try rephrasing or use web_search.",
                }, indent=2)

            results = []
            for i, m in enumerate(matches, 1):
                md = m.get("metadata", {})
                r = {
                    "rank": i,
                    "relevance_score": round(m.get("score", 0), 4),
                    "source": md.get("source", "unknown"),
                    "ticker": md.get("ticker"),
                    "date_range": f"{md.get('start_date', 'N/A')} to {md.get('end_date', 'N/A')}",
                    "content_preview": (md.get("text_preview") or md.get("text") or "N/A")[:500],
                    "document_type": md.get("document_type", "market_data"),
                }
                r = {k: v for k, v in r.items() if v is not None and v != "N/A to N/A"}
                results.append(r)

            resp = {
                "status": "success",
                "query": query,
                "results_count": len(results),
                "results": results,
                "note": "Use this context to ground your response. Always cite sources.",
            }
            if context_type or time_period:
                resp["search_parameters"] = {
                    "context_type": context_type,
                    "time_period": time_period,
                    "enhanced_query": enhanced,
                }
            return json.dumps(resp, indent=2)

        except Exception as e:
            logger.error(f"RAG search error: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": str(e),
                "suggestion": "Use web_search or get_historical_context.",
            }, indent=2)

    async def _arun(self, query: str, context_type: Optional[str] = None, time_period: Optional[str] = None, top_k: int = 5) -> str:
        return self._run(query, context_type, time_period, top_k)


# ── Module-level singleton ───────────────────────────────────────────
RAGTool = KnowledgeBaseTool()
