"""
Conversation Summarizer Service
================================
Summarizes conversations using Claude for efficient long-term storage.

Features:
- Summarize conversation sessions
- Extract key learning outcomes
- Compress old memories
- Identify action items
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import os

logger = logging.getLogger(__name__)

try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    from services.memory_service import memory_service
    from firebase_admin_setup import get_firestore_db, Collections
    SERVICES_AVAILABLE = True
except ImportError:
    SERVICES_AVAILABLE = False


class ConversationSummarizer:
    """
    Summarizes conversations for efficient memory storage.
    """

    def __init__(self):
        self.memory_service = memory_service if SERVICES_AVAILABLE else None
        self.db = get_firestore_db() if SERVICES_AVAILABLE else None

        # Routed via services.llm_client — defaults to DeepSeek V4 Flash.
        if ANTHROPIC_AVAILABLE and (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            try:
                from services.llm_client import get_sync_llm_client
                self.claude = get_sync_llm_client()
            except Exception as e:
                logger.warning("LLM client unavailable for summarization: %s", e)
                self.claude = None
        else:
            self.claude = None
            logger.warning("LLM not available for summarization (no API key)")

    async def summarize_conversation(
        self,
        session_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Summarize a conversation session.

        Args:
            session_id: Conversation session ID

        Returns:
            Summary dict with main_topic, key_points, learning_outcomes
        """
        if not self.claude or not self.memory_service:
            return None

        try:
            # Get conversation messages
            messages = await self.memory_service.get_conversation_history(
                user_id="",  # Will be filled from session
                session_id=session_id,
                limit=100
            )

            if not messages:
                return None

            # Build conversation text
            conversation_text = "\n".join([
                f"{m['role'].upper()}: {m['content']}"
                for m in messages
            ])

            # Create summarization prompt
            prompt = f"""Summarize this conversation between a user and an AI assistant about Indian stock markets.

Conversation:
{conversation_text[:4000]}  # Limit to avoid token overflow

Provide a structured summary with:
1. Main topic (one sentence)
2. Key points discussed (3-5 bullet points)
3. Action items if any
4. Learning outcomes for the user
5. Stocks mentioned
6. Sectors discussed

Format your response as JSON."""

            # Light/cheap model for summarization (settings.llm_model_light = deepseek-v4-flash by default).
            # 300 tokens is plenty for a JSON conversation summary (was 500).
            from config import settings as _s
            response = self.claude.messages.create(
                model=_s.llm_model_light,
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}]
            )

            summary_text = response.content[0].text

            # Parse summary (simplified - in production, use structured output)
            summary = {
                "main_topic": "Conversation about Indian markets",
                "key_points": [],
                "action_items": [],
                "learning_outcomes": [],
                "stocks_discussed": [],
                "sectors_discussed": [],
                "raw_summary": summary_text
            }

            logger.info(f"Summarized conversation {session_id}")
            return summary

        except Exception as e:
            logger.error(f"Error summarizing conversation: {e}")
            return None

    async def compress_old_memories(
        self,
        user_id: str,
        days_old: int = 30
    ):
        """
        Compress conversations older than N days.

        Keeps only summaries, discards full message content.

        Args:
            user_id: User ID
            days_old: Only compress conversations older than this
        """
        if not self.db:
            return

        try:
            cutoff_date = datetime.now() - timedelta(days=days_old)

            # Get old sessions
            old_sessions = Collections.user_chat_sessions_ref(self.db, user_id)\
                .where("ended_at", "<", cutoff_date)\
                .where("is_active", "==", False)\
                .stream()

            compressed_count = 0
            for session_doc in old_sessions:
                session_data = session_doc.to_dict()
                session_id = session_data.get("session_id")

                # Check if already has summary
                if session_data.get("summary"):
                    continue

                # Generate summary
                summary = await self.summarize_conversation(session_id)

                if summary:
                    # Update session with summary
                    session_doc.reference.update({"summary": summary})

                    # Optionally: Delete individual messages to save space
                    # (Not implemented for safety)

                    compressed_count += 1

            logger.info(f"Compressed {compressed_count} old conversations for user {user_id}")

        except Exception as e:
            logger.error(f"Error compressing old memories: {e}")


# Global singleton
conversation_summarizer = ConversationSummarizer()
