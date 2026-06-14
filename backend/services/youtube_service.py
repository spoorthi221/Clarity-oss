
import os
import re
import logging
from typing import List, Dict, Optional, Any, Tuple
from googleapiclient.discovery import build
import isodate
import json
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


# ============================================================================
# TRUSTED CHANNEL CREDIBILITY — Indian Finance Education
# ============================================================================
# Scores: 10 = gold standard, 7-9 = very reliable, 4-6 = decent, 1-3 = okay
# Channels NOT in this list get score 0 (unknown) — not penalized, just unscored.

TRUSTED_CHANNELS = {
    # Gold standard (10)
    "zerodha":          10, "zerodha varsity":    10, "varsity by zerodha": 10,
    # Excellent educators (8-9)
    "ca rachana ranade":  9, "rachana ranade":    9,
    "soic":               9,
    "pranjal kamra":      8,
    "p r sundar":         8, "pr sundar":         8,
    "nitin bhatia":       8,
    "groww":              8,
    "tickertape":         8,
    "finshots":           8,
    "elearnmarkets":      7, "elearn markets":    7,
    "trade brains":       7,
    "asset yogi":         7,
    "power of stocks":    7,
    # Decent channels (5-6)
    "labur law adviser":  6, "labour law adviser": 6,
    "pushkar raj thakur": 5,
    "vivek bajaj":        5,
    "face2face":          5,
    "trading chanakya":   5,
    "booming bulls":      4,
}

# Channels to heavily penalize (known clickbait/spam)
SPAM_CHANNELS = {
    "stock guru", "free tips", "jackpot calls", "intraday king",
    "multibagger stocks", "penny stock guru", "nifty tips",
}

# Clickbait title patterns — penalize these heavily
_CLICKBAIT_TITLE_RE = re.compile(
    r"(?:"
    r"\bjackpot\b|\bmultibagger\b|\b100%\s*sure\b|\bguaranteed\s*profit\b"
    r"|\bfree\s*tips?\b|\bjoin\s*telegram\b|\bpakka\s*(tip|call|profit)\b"
    r"|\bsure\s*shot\b|\bsecret\s*stock\b|\boperator\s*stock\b"
    r"|\bearning\s*\d+\s*(lakh|crore)\s*(daily|monthly|weekly)\b"
    r"|\bstock\s*of\s*the\s*day\b|\btarget\s*\d+%\b"
    r")",
    re.IGNORECASE,
)


def _get_channel_score(channel_name: str) -> int:
    """Get credibility score for a YouTube channel (0-10)."""
    if not channel_name:
        return 0
    name_lower = channel_name.lower().strip()

    # Check spam list first
    for spam in SPAM_CHANNELS:
        if spam in name_lower:
            return -10  # Heavy penalty

    # Check trusted list
    for trusted, score in TRUSTED_CHANNELS.items():
        if trusted in name_lower:
            return score

    return 0  # Unknown channels — neutral


def _is_clickbait_title(title: str) -> bool:
    """Check if a video title is clickbaity."""
    return bool(_CLICKBAIT_TITLE_RE.search(title or ""))


def _keyword_overlap(query: str, text: str) -> float:
    """
    Calculate keyword overlap ratio between query and text.
    Returns 0.0 to 1.0 — what fraction of meaningful query words appear in text.
    """
    if not query or not text:
        return 0.0

    # Stop words to ignore
    stop_words = {
        "what", "is", "the", "a", "an", "how", "to", "do", "does", "in",
        "for", "of", "and", "or", "with", "about", "explain", "show", "me",
        "video", "youtube", "tutorial", "learn", "tell", "can", "you",
        "please", "i", "want", "need", "understand", "this", "that",
        "india", "indian", "market", "stock", "trading", "share",
    }

    query_words = {
        w.lower() for w in re.findall(r'\b[a-zA-Z]{2,}\b', query)
        if w.lower() not in stop_words
    }
    text_lower = text.lower()

    if not query_words:
        return 0.0

    matches = sum(1 for w in query_words if w in text_lower)
    return matches / len(query_words)


def _score_video_relevance(
    video: Dict[str, Any],
    query: str,
    query_keywords: List[str],
) -> int:
    """
    Score a video's relevance to a query (0-100).

    Breakdown:
    - Title keyword match:    0-30 points
    - Channel credibility:    0-25 points
    - Engagement quality:     0-20 points
    - Recency:                0-10 points
    - Description match:      0-15 points
    """
    score = 0
    title = video.get("title", "")
    description = video.get("description", "")
    channel = video.get("channelTitle", "")
    view_count = video.get("viewCount", 0)
    like_count = video.get("likeCount", 0)
    published = video.get("publishedAt", "")

    # 1. Title keyword match (0-30)
    title_overlap = _keyword_overlap(query, title)
    # Also check mandatory keywords from LLM
    keyword_hits = 0
    if query_keywords:
        title_lower = title.lower()
        for kw in query_keywords:
            if kw.lower() in title_lower:
                keyword_hits += 1
        keyword_ratio = keyword_hits / len(query_keywords)
    else:
        keyword_ratio = title_overlap

    # Combine: raw overlap + keyword precision
    title_score = int((title_overlap * 0.4 + keyword_ratio * 0.6) * 30)
    score += min(30, title_score)

    # 2. Channel credibility (0-25)
    ch_score = _get_channel_score(channel)
    if ch_score < 0:
        score += ch_score  # Penalty for spam channels
    else:
        score += min(25, int(ch_score * 2.5))

    # 3. Engagement quality (0-20)
    if view_count > 0:
        # Like ratio (healthy videos have >3% like rate)
        like_ratio = like_count / view_count if view_count > 0 else 0
        engagement_score = 0

        # View count tiers
        if view_count >= 1_000_000:
            engagement_score += 10
        elif view_count >= 100_000:
            engagement_score += 8
        elif view_count >= 10_000:
            engagement_score += 5
        elif view_count >= 1_000:
            engagement_score += 2

        # Like ratio bonus
        if like_ratio >= 0.05:
            engagement_score += 10
        elif like_ratio >= 0.03:
            engagement_score += 7
        elif like_ratio >= 0.01:
            engagement_score += 4

        score += min(20, engagement_score)

    # 4. Recency (0-10) — prefer videos from last 3 years
    if published:
        try:
            pub_date = datetime.fromisoformat(published.replace("Z", "+00:00"))
            age_days = (datetime.now(pub_date.tzinfo) - pub_date).days
            if age_days <= 365:
                score += 10
            elif age_days <= 730:
                score += 7
            elif age_days <= 1095:
                score += 4
            elif age_days <= 1825:
                score += 2
            # Older than 5 years: 0 points
        except (ValueError, TypeError):
            score += 3  # Default if we can't parse

    # 5. Description match (0-15)
    desc_overlap = _keyword_overlap(query, description)
    if query_keywords:
        desc_lower = description.lower()
        desc_keyword_hits = sum(1 for kw in query_keywords if kw.lower() in desc_lower)
        desc_keyword_ratio = desc_keyword_hits / len(query_keywords) if query_keywords else 0
        desc_score = int((desc_overlap * 0.3 + desc_keyword_ratio * 0.7) * 15)
    else:
        desc_score = int(desc_overlap * 15)
    score += min(15, desc_score)

    # Penalty: clickbait title
    if _is_clickbait_title(title):
        score -= 30

    return max(0, min(100, score))


def _generate_search_queries(topic: str) -> List[str]:
    """
    Generate multiple optimized search queries for a topic.
    Returns 2-3 queries that capture different angles of the same intent.
    """
    topic_clean = topic.strip()

    # Base query — add educational/Indian context markers
    queries = [
        f"{topic_clean} explained Indian stock market",
    ]

    # Detect intent and generate secondary query
    topic_lower = topic_clean.lower()

    # Concept explanation queries
    if any(kw in topic_lower for kw in ["what is", "explain", "meaning", "kya hai", "kya hota"]):
        # User wants a concept explained
        concept = re.sub(r"^(what\s+is|explain|meaning\s+of|kya\s+hai|kya\s+hota\s+hai)\s*", "", topic_lower, flags=re.IGNORECASE).strip()
        queries.append(f"{concept} tutorial for beginners Hindi")
    # Strategy/how-to queries
    elif any(kw in topic_lower for kw in ["how to", "strategy", "kaise", "setup"]):
        queries.append(f"{topic_clean} step by step tutorial")
    # Comparison queries
    elif any(kw in topic_lower for kw in ["vs", "versus", "difference", "compare"]):
        queries.append(f"{topic_clean} comparison analysis")
    else:
        # General — add educational variant
        queries.append(f"{topic_clean} complete guide tutorial")

    return queries[:3]  # Cap at 3


class YouTubeService:
    """
    Service for interacting with YouTube Data API v3.
    Features:
    - Multi-query search strategy for better coverage
    - Channel credibility scoring (Indian finance education)
    - Composite relevance scoring (title, channel, engagement, recency, description)
    - Confidence-based re-query fallback
    - 24-hour in-memory cache
    """

    def __init__(self):
        self.api_key = os.getenv("YOUTUBE_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            logger.warning("YouTube API key not found. YouTube features will be disabled.")
            self.youtube = None
            return

        try:
            self.youtube = build("youtube", "v3", developerKey=self.api_key)
            self._cache = {}  # {cache_key: {timestamp: dt, results: []}}
            self._cache_duration = timedelta(hours=24)
        except Exception as e:
            logger.error(f"Failed to initialize YouTube service: {e}")
            self.youtube = None

    # Quality thresholds
    MIN_VIEWS = 500           # Slightly lower — good niche content may have fewer views
    MIN_DURATION_SECONDS = 60     # Skip shorts/spam (< 1 min)
    MAX_DURATION_SECONDS = 3600   # Skip overly long content (> 1 hour)
    MIN_RELEVANCE_SCORE = 15      # Minimum composite score to include in results
    REQUERY_THRESHOLD = 35        # If best video scores below this, attempt re-query

    def search_videos(
        self,
        topic: str,
        max_results: int = 5,
        region_code: str = "IN",
        query_keywords: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for high-quality, RELEVANT educational videos on a topic.

        Uses multi-query strategy, relevance scoring, and channel credibility
        to return genuinely useful results instead of generic popular videos.

        Args:
            topic: Search topic
            max_results: Number of results to return (1-10)
            region_code: YouTube region code
            query_keywords: Optional list of mandatory keywords from LLM optimization
                           (used for relevance scoring)

        Returns:
            List of video dicts sorted by relevance score (highest first)
        """
        if not self.youtube:
            return []

        # Check cache (includes query_keywords in cache key)
        kw_hash = "_".join(sorted(query_keywords)) if query_keywords else "none"
        cache_key = f"search_{topic}_{max_results}_{kw_hash}"
        if cache_key in self._cache:
            entry = self._cache[cache_key]
            if datetime.now() - entry["timestamp"] < self._cache_duration:
                logger.info(f"Returning cached YouTube results for '{topic}'")
                return entry["results"]

        try:
            # Step 1: Generate multiple search queries
            search_queries = _generate_search_queries(topic)
            logger.info(f"YouTube multi-query search for '{topic}': {search_queries}")

            # Step 2: Fetch candidates from all queries
            all_video_ids = []
            seen_ids = set()

            for sq in search_queries:
                try:
                    fetch_count = max_results * 3  # Overfetch for filtering
                    search_response = self.youtube.search().list(
                        q=sq,
                        part="id,snippet",
                        maxResults=fetch_count,
                        type="video",
                        relevanceLanguage="en",
                        regionCode=region_code,
                        videoEmbeddable="true",
                        order="relevance",
                    ).execute()

                    for item in search_response.get("items", []):
                        vid = item["id"]["videoId"]
                        if vid not in seen_ids:
                            all_video_ids.append(vid)
                            seen_ids.add(vid)
                except Exception as e:
                    logger.warning(f"YouTube query failed for '{sq}': {e}")
                    continue

            if not all_video_ids:
                return []

            # Step 3: Get detailed stats for all unique candidates
            # YouTube API allows up to 50 IDs per call
            all_details = []
            for i in range(0, len(all_video_ids), 50):
                batch = all_video_ids[i:i+50]
                details = self.get_video_details(batch)
                all_details.extend(details)

            # Step 4: Apply quality filters
            filtered = [
                v for v in all_details
                if v.get("viewCount", 0) >= self.MIN_VIEWS
                and self.MIN_DURATION_SECONDS <= v.get("duration_seconds", 0) <= self.MAX_DURATION_SECONDS
                and not _is_clickbait_title(v.get("title", ""))
            ]

            # Step 5: Score relevance
            for v in filtered:
                v["relevance_score"] = _score_video_relevance(
                    v, topic, query_keywords or []
                )

            # Step 6: Filter out very low relevance
            relevant = [v for v in filtered if v["relevance_score"] >= self.MIN_RELEVANCE_SCORE]

            # Step 7: Confidence check — re-query if top results are weak
            if relevant:
                best_score = max(v["relevance_score"] for v in relevant)
                if best_score < self.REQUERY_THRESHOLD and not query_keywords:
                    logger.info(
                        f"Low confidence ({best_score}) for '{topic}', "
                        f"attempting refined re-query"
                    )
                    refined = self._requery_refined(topic, region_code, max_results)
                    if refined:
                        # Score the refined results too
                        for v in refined:
                            v["relevance_score"] = _score_video_relevance(
                                v, topic, query_keywords or []
                            )
                        # Merge and deduplicate
                        existing_ids = {v["id"] for v in relevant}
                        for v in refined:
                            if v["id"] not in existing_ids and v["relevance_score"] >= self.MIN_RELEVANCE_SCORE:
                                relevant.append(v)
                                existing_ids.add(v["id"])

            # Step 8: Sort by relevance score (highest first) and take top N
            relevant.sort(key=lambda v: v["relevance_score"], reverse=True)
            results = relevant[:max_results]

            logger.info(
                f"YouTube results for '{topic}': "
                f"{len(results)} returned (scores: {[v['relevance_score'] for v in results]})"
            )

            # Cache results
            self._cache[cache_key] = {
                "timestamp": datetime.now(),
                "results": results,
            }

            return results

        except Exception as e:
            logger.error(f"YouTube search failed: {e}")
            return []

    def _requery_refined(
        self,
        topic: str,
        region_code: str,
        max_results: int,
    ) -> List[Dict[str, Any]]:
        """
        Fallback re-query with a more specific or broader search.
        Called when initial results have low confidence scores.
        """
        try:
            # Try a more specific educational query
            refined_query = f'"{topic}" tutorial explained'
            logger.info(f"Re-querying YouTube with: {refined_query}")

            search_response = self.youtube.search().list(
                q=refined_query,
                part="id,snippet",
                maxResults=max_results * 2,
                type="video",
                relevanceLanguage="en",
                regionCode=region_code,
                videoEmbeddable="true",
                order="relevance",
            ).execute()

            video_ids = [item["id"]["videoId"] for item in search_response.get("items", [])]
            if not video_ids:
                return []

            details = self.get_video_details(video_ids)

            # Apply quality filters
            return [
                v for v in details
                if v.get("viewCount", 0) >= self.MIN_VIEWS
                and self.MIN_DURATION_SECONDS <= v.get("duration_seconds", 0) <= self.MAX_DURATION_SECONDS
                and not _is_clickbait_title(v.get("title", ""))
            ]

        except Exception as e:
            logger.warning(f"YouTube re-query failed: {e}")
            return []

    def get_video_details(self, video_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Get detailed info for a list of video IDs.
        """
        if not self.youtube or not video_ids:
            return []

        try:
            response = self.youtube.videos().list(
                part="snippet,contentDetails,statistics",
                id=",".join(video_ids)
            ).execute()

            videos = []
            for item in response.get("items", []):
                snippet = item["snippet"]
                statistics = item["statistics"]
                content_details = item["contentDetails"]

                # Parse duration (ISO 8601)
                duration_iso = content_details["duration"]
                duration_obj = isodate.parse_duration(duration_iso)
                if isinstance(duration_obj, timedelta):
                    total_seconds = int(duration_obj.total_seconds())
                    minutes = total_seconds // 60
                    seconds = total_seconds % 60
                    duration_str = f"{minutes}:{seconds:02d}"
                else:
                    duration_str = str(duration_obj)

                video = {
                    "id": item["id"],
                    "title": snippet["title"],
                    "description": snippet["description"],
                    "thumbnail": snippet["thumbnails"]["high"]["url"],
                    "channelTitle": snippet["channelTitle"],
                    "publishedAt": snippet["publishedAt"],
                    "viewCount": int(statistics.get("viewCount", 0)),
                    "likeCount": int(statistics.get("likeCount", 0)),
                    "duration": duration_str,
                    "duration_seconds": int(isodate.parse_duration(duration_iso).total_seconds()),
                }
                videos.append(video)

            return videos

        except Exception as e:
            error_str = str(e)
            if "403" in error_str or "forbidden" in error_str.lower():
                logger.warning(
                    "YouTube API returned 403 Forbidden. This usually means:\n"
                    "  1. YouTube Data API v3 is NOT enabled in your Google Cloud Console, or\n"
                    "  2. Your API quota is exhausted.\n"
                    "  → Enable it at: https://console.cloud.google.com/apis/library/youtube.googleapis.com"
                )
            else:
                logger.error(f"Failed to get video details: {e}")
            return []


# Singleton instance
youtube_service = YouTubeService()
