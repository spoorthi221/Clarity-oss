"""
YouTube Search Tool — Intent-Aware (v2)
========================================
Agent-callable tool for searching educational YouTube videos about Indian markets.
Uses LLM-powered query optimization for semantic intent understanding,
then wraps the enhanced YouTubeService with post-retrieval relevance filtering.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type, List, Dict, Any
import json
import logging
import os
import re

logger = logging.getLogger(__name__)


# ============================================================================
# LLM Query Optimizer — understands intent, generates optimized search query
# ============================================================================

def _optimize_query_with_llm(user_query: str) -> Dict[str, Any]:
    """
    Use Claude Haiku to understand the user's intent and generate:
    1. An optimized YouTube search query
    2. Mandatory keywords that relevant results MUST contain
    3. A brief intent description

    Falls back to basic optimization if LLM is unavailable.

    Returns:
        {
            "optimized_query": str,
            "must_contain_keywords": List[str],
            "intent": str,
            "method": "llm" | "rule_based"
        }
    """
    try:
        if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            return _optimize_query_rule_based(user_query)

        from services.llm_client import get_sync_llm_client
        from config import settings as _s
        client = get_sync_llm_client()
        # max_retries / timeout aren't propagated through the factory; that's fine —
        # query optimization is best-effort and rule-based fallback handles failures.

        response = client.messages.create(
            model=_s.llm_model_light,  # deepseek-v4-flash by default
            max_tokens=300,
            temperature=0,
            system=(
                "You optimize user queries for YouTube search. "
                "Given a user's question about Indian stock markets or finance, output JSON with:\n"
                '1. "optimized_query": a YouTube search query (max 10 words) that will find '
                "the most educational, relevant video. Add context like 'Indian stock market' or  "
                "'trading' if helpful. Remove filler words.\n"
                '2. "must_contain_keywords": 2-4 key terms that a relevant video title MUST '
                "contain (e.g. for 'what is VWAP?', keywords would be ['VWAP']). "
                "Use the most specific, non-generic terms.\n"
                '3. "intent": one of "concept_explanation", "tutorial", "comparison", '
                '"strategy", "news_analysis", "general"\n'
                "Output ONLY valid JSON, no markdown."
            ),
            messages=[{
                "role": "user",
                "content": f"User query: {user_query}"
            }],
        )

        raw = response.content[0].text.strip()
        # Strip markdown code fences if present
        raw = re.sub(r'^```(?:json)?\s*', '', raw)
        raw = re.sub(r'\s*```$', '', raw)

        result = json.loads(raw)
        result["method"] = "llm"

        logger.info(
            f"LLM query optimization: '{user_query}' → "
            f"'{result.get('optimized_query')}' "
            f"(keywords: {result.get('must_contain_keywords')}, "
            f"intent: {result.get('intent')})"
        )

        return result

    except json.JSONDecodeError as e:
        logger.warning(f"LLM returned invalid JSON for query optimization: {e}")
        return _optimize_query_rule_based(user_query)
    except Exception as e:
        logger.warning(f"LLM query optimization failed, using rule-based: {e}")
        return _optimize_query_rule_based(user_query)


def _optimize_query_rule_based(user_query: str) -> Dict[str, Any]:
    """
    Rule-based fallback for query optimization when LLM is unavailable.
    Extracts meaningful keywords and generates a clean search query.
    """
    query_lower = user_query.lower().strip()

    # Remove common filler phrases
    filler_patterns = [
        r"^(show me|find me|search for|get me|i want|i need|can you|please)\s+",
        r"^(a |an |the )\s*",
        r"\s*(video|youtube|on youtube|tutorial)\s*",
        r"^(explain|what is|what are|how to|how does)\s+",
    ]
    cleaned = query_lower
    for pattern in filler_patterns:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip()

    # Extract meaningful keywords (words >2 chars that aren't stop words)
    stop_words = {
        "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
        "have", "has", "had", "do", "does", "did", "will", "would", "could",
        "should", "may", "might", "can", "shall", "about", "with", "from",
        "for", "and", "but", "or", "nor", "not", "this", "that", "these",
        "those", "then", "than", "when", "where", "which", "who", "whom",
        "how", "what", "why", "all", "each", "every", "both", "few", "more",
        "most", "other", "some", "such", "only", "own", "same", "so", "very",
        "just", "because", "between", "after", "before", "during", "through",
        "india", "indian", "market", "stock", "share", "trading",
    }

    words = re.findall(r'\b[a-zA-Z0-9]{2,}\b', cleaned)
    keywords = [w for w in words if w.lower() not in stop_words]

    # Determine intent
    if any(k in query_lower for k in ["what is", "explain", "meaning", "kya hai"]):
        intent = "concept_explanation"
    elif any(k in query_lower for k in ["how to", "strategy", "kaise"]):
        intent = "tutorial"
    elif any(k in query_lower for k in ["vs", "versus", "compare", "difference"]):
        intent = "comparison"
    else:
        intent = "general"

    # Build optimized query
    optimized = f"{cleaned} explained Indian stock market" if cleaned else user_query

    return {
        "optimized_query": optimized,
        "must_contain_keywords": keywords[:4],  # Top 4 keywords
        "intent": intent,
        "method": "rule_based",
    }


def _generate_relevance_reason(video: Dict[str, Any], query: str) -> str:
    """Generate a brief reason why this video is relevant."""
    title = video.get("title", "")
    channel = video.get("channelTitle", "")
    views = video.get("viewCount", 0)
    score = video.get("relevance_score", 0)

    parts = []
    if score >= 70:
        parts.append("Highly relevant")
    elif score >= 50:
        parts.append("Good match")
    else:
        parts.append("Partial match")

    if views >= 100_000:
        parts.append(f"{views:,} views")

    from services.youtube_service import _get_channel_score
    ch_score = _get_channel_score(channel)
    if ch_score >= 8:
        parts.append(f"trusted channel ({channel})")
    elif ch_score >= 5:
        parts.append(f"reputable channel ({channel})")

    return " · ".join(parts)


# ============================================================================
# Tool Definition
# ============================================================================

class YouTubeSearchInput(BaseModel):
    """Input for YouTube search"""
    query: str = Field(
        description="Topic to search for (e.g., 'theta decay options', 'VWAP trading strategy', 'RSI indicator India')"
    )
    max_results: int = Field(
        default=3,
        description="Number of videos to return (1-5)"
    )


class YouTubeSearchTool(BaseTool):
    """
    🎥 SEARCH YOUTUBE (Intent-Aware)

    What it does: Searches YouTube for the MOST RELEVANT educational videos about
    Indian market concepts. Uses semantic intent understanding, optimized search
    queries, channel credibility scoring, and multi-signal relevance ranking.

    When to use:
    - User asks to "show me a video about X"
    - After explaining a concept, to offer visual learning
    - When a visual explanation would enhance understanding
    - For topics like chart patterns, candlestick formations, trading strategies

    When NOT to use:
    - For current prices or live data (use get_market_data)
    - For news (use web_search)
    """

    name: str = "search_youtube"
    description: str = (
        "Search YouTube for educational videos about Indian market concepts. "
        "ONLY use for educational/concept queries (e.g. 'What is VWAP?', 'Explain theta decay'). "
        "Do NOT use for trading queries, news, or live price questions. "
        "Input: query (specific concept to search, e.g. 'VWAP indicator explained'), max_results (1-5). "
        "Output: Video titles, channels, links, view counts, durations, and relevance scores."
    )
    args_schema: Type[BaseModel] = YouTubeSearchInput

    def _run(self, query: str, max_results: int = 3, *args, **kwargs) -> str:
        """Search YouTube for educational videos with intent-aware optimization"""
        try:
            from services.youtube_service import youtube_service

            if not youtube_service.youtube:
                return json.dumps({
                    "error": True,
                    "error_type": "YOUTUBE_UNAVAILABLE",
                    "message": "YouTube search is not configured. GOOGLE_API_KEY or YOUTUBE_API_KEY not set.",
                    "data": None
                }, indent=2)

            max_results = max(1, min(5, max_results))

            # Step 1: Optimize query using LLM
            optimization = _optimize_query_with_llm(query)
            optimized_query = optimization.get("optimized_query", query)
            must_contain = optimization.get("must_contain_keywords", [])
            intent = optimization.get("intent", "general")
            opt_method = optimization.get("method", "unknown")

            logger.info(
                f"YouTube search: original='{query}', optimized='{optimized_query}', "
                f"keywords={must_contain}, intent={intent}, method={opt_method}"
            )

            # Step 2: Search with optimized query and keyword-aware scoring
            videos = youtube_service.search_videos(
                topic=optimized_query,
                max_results=max_results * 2,  # Overfetch for post-filtering
                region_code="IN",
                query_keywords=must_contain,
            )

            if not videos:
                # Fallback: try with original query if optimized failed
                logger.info(f"No results for optimized query, falling back to original: '{query}'")
                videos = youtube_service.search_videos(
                    topic=query,
                    max_results=max_results,
                    region_code="IN",
                    query_keywords=must_contain,
                )

            if not videos:
                return json.dumps({
                    "status": "no_results",
                    "query": query,
                    "optimized_query": optimized_query,
                    "message": f"No relevant videos found for '{query}'.",
                    "videos": []
                }, indent=2)

            # Step 3: Post-retrieval keyword filter (must contain at least 1 keyword)
            if must_contain:
                keyword_filtered = []
                for video in videos:
                    title_lower = video.get("title", "").lower()
                    desc_lower = video.get("description", "").lower()
                    # Check if any mandatory keyword appears in title OR description
                    has_keyword = any(
                        kw.lower() in title_lower or kw.lower() in desc_lower
                        for kw in must_contain
                    )
                    if has_keyword:
                        keyword_filtered.append(video)

                # Only use filtered if we have results, otherwise fall back to all
                if keyword_filtered:
                    videos = keyword_filtered
                else:
                    logger.info(
                        f"Keyword filter removed all results for '{query}', "
                        f"keeping original {len(videos)} results"
                    )

            # Step 4: Take top N after all filtering
            videos = videos[:max_results]

            # Step 5: Format results for the agent
            formatted_videos = []
            for video in videos:
                relevance_score = video.get("relevance_score", 0)
                formatted_videos.append({
                    "title": video.get("title", ""),
                    "channel": video.get("channelTitle", ""),
                    "url": f"https://www.youtube.com/watch?v={video.get('id', '')}",
                    "duration": video.get("duration", "N/A"),
                    "views": f"{video.get('viewCount', 0):,}",
                    "likes": f"{video.get('likeCount', 0):,}",
                    "relevance_score": relevance_score,
                    "why_relevant": _generate_relevance_reason(video, query),
                })

            return json.dumps({
                "status": "success",
                "query": query,
                "optimized_query": optimized_query,
                "intent": intent,
                "optimization_method": opt_method,
                "results_count": len(formatted_videos),
                "videos": formatted_videos,
                "note": (
                    "Videos are ranked by relevance score (0-100). Higher scores indicate "
                    "better match to the user's intent. Only show the top 1-2 videos to "
                    "the user. If the top video's relevance_score is below 40, mention that "
                    "exact match videos were hard to find and the results are approximate."
                ),
            }, indent=2)

        except Exception as e:
            logger.error(f"YouTube search error: {e}")
            return json.dumps({
                "error": True,
                "error_type": "YOUTUBE_ERROR",
                "message": f"YouTube search failed: {str(e)}",
                "data": None
            }, indent=2)

    async def _arun(self, query: str, max_results: int = 3, *args, **kwargs) -> str:
        return self._run(query, max_results, *args, **kwargs)


# Export
youtube_search_tool = YouTubeSearchTool()
