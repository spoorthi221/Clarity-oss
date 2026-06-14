
import logging
from typing import Dict, List, Any, Optional
from langchain_anthropic import ChatAnthropic  # noqa: F401
from services.llm_client import get_chat_anthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field

from services.youtube_service import youtube_service, _get_channel_score, TRUSTED_CHANNELS
import os

logger = logging.getLogger(__name__)

# --- Data Models ---

class VideoRecommendation(BaseModel):
    video_id: str
    title: str
    channel: str
    duration: str
    thumbnail: str
    match_score: int = Field(description="Relevance score 0-100")
    reason_to_watch: str = Field(description="One sentence on why this specific video is good")
    key_takeaways: List[str] = Field(description="3-5 bullet points of what the user will learn")

class LessonContent(BaseModel):
    topic: str
    subtopis: List[str]
    introduction: str
    videos: List[VideoRecommendation]

# --- Prompts ---

CURATOR_SYSTEM_PROMPT = """You are an expert educational curator for the Indian Stock Market.
Your goal is to select the BEST video for a specific topic from a list of search results.

You are rigorous. You hate clickbait. You love detailed, data-driven, and calm explanations.

## TRUSTED CHANNEL TIERS:
- **Gold standard (trust blindly):** Zerodha Varsity, Varsity by Zerodha
- **Excellent (highly reliable):** CA Rachana Ranade, SOIC, Pranjal Kamra, P R Sundar, Nitin Bhatia, Groww, Tickertape, FinShots, elearnmarkets, Trade Brains
- **Decent:** Asset Yogi, Power of Stocks, Vivek Bajaj, Trading Chanakya

## SELECTION RULES:
1. **Relevance is king.** The video title MUST directly address the requested topic. A generic "stock market basics" video is NOT relevant for "VWAP indicator explained."
2. **Prefer trusted channels** from the tiers above. If a trusted channel has a relevant video, prefer it over an unknown channel even with higher views.
3. **REJECT any video** that:
   - Has a clickbaity title (guaranteed profit, multibagger, sure shot, etc.)
   - Is clearly promotional or selling a course/service
   - Does not match the requested topic based on title and description
   - Is older than 5 years and discusses time-sensitive strategies
4. For each selected video, write a genuine "Reason to Watch" — not generic praise, but specific value the video offers.
5. Extract "Key Takeaways" ONLY from what the title and description clearly indicate. Do NOT hallucinate content.
6. If NO video is relevant, return an empty videos list with a note explaining why.
7. Each video must have a match_score (0-100) based on how well it addresses the specific topic.
"""

# --- Agent ---

class EducationAgent:
    """
    Specialized agent for generating learning content.
    Uses enhanced curation with channel credibility awareness
    and multi-query candidate pools.
    """
    
    def __init__(self):
        if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            logger.warning("No LLM API key set. Education agent disabled.")
            self.llm = None
            return

        from config import settings as _s
        # Lessons are structured JSON; 1200 max_tokens is plenty (was 2000).
        self.llm = get_chat_anthropic(
            model=_s.llm_model_light,  # deepseek-v4-flash by default
            temperature=0.2,
            max_tokens=1200,
        )
        
        self.parser = JsonOutputParser(pydantic_object=LessonContent)
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", CURATOR_SYSTEM_PROMPT),
            ("user", "Topic: {topic}\nLevel: {level}\n\nCandidate Videos:\n{video_data}\n\nJSON Output:\n{format_instructions}")
        ])
        
        self.chain = self.prompt | self.llm | self.parser

    async def get_lesson_for_topic(self, topic: str, level: str = "Beginner") -> Dict[str, Any]:
        """
        1. Search YouTube for the topic using multi-query strategy.
        2. Use LLM to curate and format the results with credibility awareness.
        """
        if not self.llm:
            return {"error": "LLM not configured"}

        # Fetch more candidates using the enhanced service (multi-query + relevance scoring)
        videos = youtube_service.search_videos(topic, max_results=10)
        
        if not videos:
            return {
                "topic": topic,
                "introduction": f"We couldn't find any relevant videos for {topic} right now.",
                "videos": []
            }

        # Format for LLM — include channel credibility info and relevance scores
        video_context = ""
        for i, v in enumerate(videos):
            ch_score = _get_channel_score(v.get('channelTitle', ''))
            credibility = (
                "⭐ TRUSTED" if ch_score >= 8
                else "✓ Reputable" if ch_score >= 5
                else "? Unknown" if ch_score == 0
                else "⚠ Low credibility"
            )
            relevance = v.get('relevance_score', 'N/A')
            
            video_context += (
                f"Video {i+1}:\n"
                f"ID: {v['id']}\n"
                f"Title: {v['title']}\n"
                f"Channel: {v['channelTitle']} [{credibility}]\n"
                f"Duration: {v['duration']}\n"
                f"Views: {v.get('viewCount', 0):,}\n"
                f"Relevance Score: {relevance}/100\n"
                f"Description: {v['description'][:300]}...\n\n"
            )

        # Curate with LLM
        try:
            result = await self.chain.ainvoke({
                "topic": topic,
                "level": level,
                "video_data": video_context,
                "format_instructions": self.parser.get_format_instructions()
            })
            
            # Enrich with real URLs/Thumbnail (LLM might hallucinate these)
            final_videos = []
            video_map = {v['id']: v for v in videos}
            
            for rec in result.get("videos", []):
                vid = rec.get("video_id")
                original = video_map.get(vid)
                if original:
                    rec["thumbnail"] = original["thumbnail"]
                    rec["duration"] = original["duration"]
                    rec["channel"] = original["channelTitle"]
                    rec["title"] = original["title"]  # Use original title
                    final_videos.append(rec)
            
            result["videos"] = final_videos
            return result
            
        except Exception as e:
            logger.error(f"Education Agent failed: {e}")
            # Fallback: return top-scored videos from the service directly
            return {
                "topic": topic,
                "introduction": f"Here are the most relevant videos about {topic}.",
                "videos": [
                    {
                        "video_id": v["id"],
                        "title": v["title"],
                        "channel": v["channelTitle"],
                        "thumbnail": v["thumbnail"],
                        "duration": v["duration"],
                        "match_score": v.get("relevance_score", 0),
                        "reason_to_watch": f"Relevance score: {v.get('relevance_score', 0)}/100",
                        "key_takeaways": []
                    }
                    for v in videos[:3]
                ]
            }

# Singleton
education_agent = EducationAgent()
