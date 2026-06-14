"""
Memory Extractor Service
=========================
ChatGPT-style automatic fact extraction from conversations.

Uses Claude Haiku to extract personal facts, preferences, and investment
details from user conversations and saves them to user memory.

Facts are:
- Extracted after each conversation turn (fire-and-forget)
- Deduplicated before saving
- Capped at 50 per user
- Injected into agent context for personalization
"""

import logging
import os
import json
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

try:
    from anthropic import Anthropic  # noqa: F401  (still used as the SDK class via factory)
    from services.llm_client import get_sync_llm_client
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    from services.memory_service import memory_service
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False


EXTRACTION_PROMPT = """You extract personal facts from a conversation between a user and an AI assistant about Indian stock markets.

Given a user message and AI response, extract any NEW personal facts the user reveals about themselves. Only extract facts explicitly stated or strongly implied by the user.

Categories:
- personal: demographics, profession, location (e.g. "works in IT", "based in Mumbai")
- investment: portfolio, holdings, experience (e.g. "holds TCS and Reliance", "invested 5 lakhs")
- preference: style preferences, interests (e.g. "prefers long-term investing", "interested in pharma stocks")
- goal: financial goals, learning objectives (e.g. "wants to learn options trading", "saving for retirement")

Rules:
1. Only extract facts about the USER, not general market info
2. Skip greetings, questions, and generic messages — return empty list
3. Each fact should be a short, clear statement (max 10 words)
4. Do NOT repeat or rephrase facts that are already in the existing facts list
5. Return valid JSON only

Existing user facts (do not duplicate these):
{existing_facts}

User message: {user_message}

AI response: {ai_response}

Return a JSON array of extracted facts. If no new facts, return [].
Example: [{"text": "works in IT sector", "category": "personal"}, {"text": "interested in pharma stocks", "category": "preference"}]

JSON array:"""


class MemoryExtractor:
    """
    Extracts personal facts from conversations using Claude Haiku.
    Designed to run as a fire-and-forget background task after each chat.
    """

    def __init__(self):
        # Routed via services.llm_client — defaults to DeepSeek V4 Flash.
        # Falls back to None if no key configured for the active provider.
        if ANTHROPIC_AVAILABLE and (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            try:
                self.claude = get_sync_llm_client()
            except Exception as e:
                logger.warning("LLM client unavailable for memory extraction: %s", e)
                self.claude = None
        else:
            self.claude = None
            logger.warning("LLM not available for memory extraction (no API key)")

        self.memory_service = memory_service if MEMORY_AVAILABLE else None
        self.min_message_length = 20  # Skip very short messages

    async def extract_and_save(
        self,
        user_id: str,
        user_message: str,
        ai_response: str
    ) -> List[Dict[str, Any]]:
        """
        Extract facts from a conversation turn and save to user memory.

        Args:
            user_id: User ID
            user_message: The user's message
            ai_response: The AI's response

        Returns:
            List of extracted facts (empty if none found)
        """
        if not self.claude or not self.memory_service:
            return []

        # Skip very short messages (greetings, "ok", "thanks")
        if len(user_message.strip()) < self.min_message_length:
            return []

        try:
            # Get existing facts for dedup context
            memory = await self.memory_service.get_user_memory(user_id)
            existing_facts = memory.get("facts", [])
            existing_facts_text = ", ".join(
                f.get("text", "") for f in existing_facts[-20:]  # Last 20 for context
            ) if existing_facts else "None yet"

            # Build extraction prompt
            prompt = EXTRACTION_PROMPT.format(
                existing_facts=existing_facts_text,
                user_message=user_message[:500],  # Limit input
                ai_response=ai_response[:500]
            )

            # Light tier (deepseek-v4-flash by default, claude-haiku-* if LLM_PROVIDER=anthropic)
            from config import settings as _s
            response = self.claude.messages.create(
                model=_s.llm_model_light,
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}]
            )

            # Safely extract text from response
            block = response.content[0] if response.content else None
            if block is None:
                return []
            result_text = getattr(block, "text", None)
            if not result_text:
                return []
            result_text = result_text.strip()

            # Parse JSON response
            facts = self._parse_facts(result_text)

            if not facts:
                return []

            # Save to user memory
            await self.memory_service.add_user_facts(user_id, facts)
            logger.info(f"Extracted {len(facts)} fact(s) for user {user_id}: {[f.get('text', '?') for f in facts]}")
            return facts

        except Exception as e:
            logger.error(f"Memory extraction error for user {user_id}: {e}")
            return []

    def _parse_facts(self, text: str) -> List[Dict[str, Any]]:
        """Parse Claude's JSON response into a list of facts."""
        try:
            # Handle potential markdown wrapping
            text = text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.strip()

            facts = json.loads(text)

            if not isinstance(facts, list):
                return []

            # Validate each fact
            valid_facts = []
            valid_categories = {"personal", "investment", "preference", "goal", "general"}
            for fact in facts:
                if not isinstance(fact, dict):
                    continue
                fact_text = fact.get("text")
                if not fact_text:
                    continue
                category = fact.get("category", "general")
                if category not in valid_categories:
                    category = "general"
                valid_facts.append({
                    "text": str(fact_text)[:100],
                    "category": category
                })

            return valid_facts

        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(f"Could not parse extraction response: {e}")
            return []


# Global singleton
memory_extractor = MemoryExtractor()
