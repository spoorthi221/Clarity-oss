"""
Memory Service
==============
Core service for managing persistent conversation memory and user profiling.

Features:
- Save and retrieve user memory
- Log conversation messages
- Track user actions
- Get relevant context for agent
- Update user profiles
- Manage short-term and long-term memory
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from firebase_admin import firestore
import json

logger = logging.getLogger(__name__)

try:
    from firebase_admin_setup import get_firestore_db, Collections
    from models.memory import (
        UserMemoryDoc, ConversationSessionDoc, MessageDoc,
        UserActionDoc, ExtractedEntities, ConversationSummary
    )
    FIRESTORE_AVAILABLE = True
except ImportError as e:
    logger.error(f"Could not import dependencies: {e}")
    FIRESTORE_AVAILABLE = False


class MemoryService:
    """
    Manages all memory-related operations for user personalization.
    """

    def __init__(self):
        self.db = get_firestore_db() if FIRESTORE_AVAILABLE else None
        self._cache: Dict[str, Any] = {}
        self._cache_timestamps: Dict[str, datetime] = {}
        self._cache_ttl_minutes = 5  # Cache user memory for 5 minutes

    def _is_cache_valid(self, key: str) -> bool:
        """Check if cache entry is still valid"""
        if key not in self._cache_timestamps:
            return False
        elapsed = (datetime.now() - self._cache_timestamps[key]).total_seconds() / 60
        return elapsed < self._cache_ttl_minutes

    def _get_cache(self, key: str) -> Optional[Any]:
        """Get cached value if valid"""
        if self._is_cache_valid(key):
            return self._cache.get(key)
        return None

    def _set_cache(self, key: str, value: Any):
        """Set cache value with timestamp"""
        self._cache[key] = value
        self._cache_timestamps[key] = datetime.now()

    def _clear_user_cache(self, user_id: str):
        """Clear cached data for a user"""
        cache_key = f"user_memory_{user_id}"
        if cache_key in self._cache:
            del self._cache[cache_key]
        if cache_key in self._cache_timestamps:
            del self._cache_timestamps[cache_key]

    # ========================================================================
    # User Memory Operations
    # ========================================================================

    async def get_user_memory(self, user_id: str) -> Dict[str, Any]:
        """
        Get user's memory document. Creates one if doesn't exist.

        Args:
            user_id: User ID

        Returns:
            User memory document as dict
        """
        if not self.db:
            logger.error("Firestore not available")
            return self._get_empty_memory(user_id)

        # Check cache
        cache_key = f"user_memory_{user_id}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            # Get from Firestore
            memory_ref = self.db.collection("users").document(user_id)\
                .collection(Collections.USER_MEMORY_SUBCOLLECTION)\
                .document(Collections.USER_MEMORY_DOC_ID)

            memory_doc = memory_ref.get()

            if memory_doc.exists:
                memory_data = memory_doc.to_dict()
                self._set_cache(cache_key, memory_data)
                return memory_data
            else:
                # Create new memory document
                new_memory = self._get_empty_memory(user_id)
                memory_ref.set(new_memory)
                self._set_cache(cache_key, new_memory)
                logger.info(f"Created new memory document for user {user_id}")
                return new_memory

        except Exception as e:
            logger.error(f"Error getting user memory: {e}")
            return self._get_empty_memory(user_id)

    def _get_empty_memory(self, user_id: str) -> Dict[str, Any]:
        """Get empty memory structure"""
        now = datetime.now()
        return {
            "user_id": user_id,
            "created_at": now,
            "updated_at": now,
            "profile": {
                "experience_level": "beginner",
                "preferred_style": "detailed",
                "risk_tolerance": None,
                "investment_horizon": None,
                "interests": [],
                "language_preference": "simple",
                "learning_goals": []
            },
            "portfolio": {
                "has_portfolio": False,
                "main_holdings": [],
                "sectors_held": [],
                "last_updated": None
            },
            "preferences": {
                "sectors_of_interest": [],
                "topics_to_avoid": [],
                "preferred_notification_time": None,
                "briefing_style": "comprehensive",
                "memory_enabled": True,
                "memory_retention_days": 90
            },
            "patterns": {
                "common_questions": [],
                "peak_activity_hours": [],
                "favorite_features": [],
                "last_active": now,
                "total_conversations": 0,
                "total_messages": 0,
                "average_session_duration_minutes": 0.0
            },
            "recent_context": {
                "ongoing_topics": [],
                "mentioned_stocks": [],
                "mentioned_sectors": [],
                "recent_actions": [],
                "pending_questions": []
            },
            "insights": {
                "key_learnings": [],
                "common_mistakes": [],
                "growth_areas": [],
                "expertise_areas": []
            },
            "facts": []
        }

    async def update_user_memory(
        self,
        user_id: str,
        updates: Dict[str, Any],
        merge: bool = True
    ) -> bool:
        """
        Update user memory document.

        Args:
            user_id: User ID
            updates: Dictionary of updates (can use nested paths like "profile.experience_level")
            merge: If True, merge with existing data. If False, replace.

        Returns:
            True if successful
        """
        if not self.db:
            return False

        try:
            memory_ref = self.db.collection("users").document(user_id)\
                .collection(Collections.USER_MEMORY_SUBCOLLECTION)\
                .document(Collections.USER_MEMORY_DOC_ID)

            # Add updated_at timestamp
            updates["updated_at"] = datetime.now()

            if merge:
                memory_ref.set(updates, merge=True)
            else:
                memory_ref.set(updates)

            # Clear cache
            self._clear_user_cache(user_id)

            logger.info(f"Updated memory for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Error updating user memory: {e}")
            return False

    # ========================================================================
    # Conversation Operations
    # ========================================================================

    async def create_conversation_session(
        self,
        user_id: str,
        feature_context: str = "chat"
    ) -> str:
        """
        Create a new conversation session.

        Args:
            user_id: User ID
            feature_context: Where the conversation is happening (chat, community, etc.)

        Returns:
            Session ID
        """
        if not self.db:
            return "session_default"

        try:
            session_ref = Collections.user_chat_sessions_ref(self.db, user_id).document()
            session_id = session_ref.id

            session_data = {
                "session_id": session_id,
                "user_id": user_id,
                "started_at": datetime.now(),
                "ended_at": None,
                "is_active": True,
                "message_count": 0,
                "last_message_at": None,
                "summary": None,
                "metadata": {
                    "platform": "web",
                    "feature_context": feature_context,
                    "session_duration_minutes": 0.0
                }
            }

            session_ref.set(session_data)
            logger.info(f"Created conversation session {session_id} for user {user_id}")
            return session_id

        except Exception as e:
            logger.error(f"Error creating conversation session: {e}")
            return "session_error"

    async def save_conversation_message(
        self,
        user_id: str,
        session_id: str,
        role: str,
        content: str,
        extracted_entities: Optional[Dict[str, Any]] = None,
        tools_used: Optional[List[str]] = None,
        user_intent: Optional[str] = None
    ) -> str:
        """
        Save a conversation message.

        Args:
            user_id: User ID
            session_id: Conversation session ID
            role: "user" or "assistant"
            content: Message content
            extracted_entities: Extracted entities (stocks, sectors, etc.)
            tools_used: Tools used by assistant
            user_intent: Detected user intent

        Returns:
            Message ID
        """
        if not self.db:
            return "msg_error"

        try:
            message_ref = Collections.user_chat_messages_ref(self.db, user_id, session_id).document()
            message_id = message_ref.id

            message_data = {
                "message_id": message_id,
                "session_id": session_id,
                "user_id": user_id,
                "role": role,
                "content": content,
                "timestamp": datetime.now(),
                "extracted_entities": extracted_entities or {
                    "stocks": [],
                    "sectors": [],
                    "concepts": [],
                    "numbers": []
                },
                "user_intent": user_intent,
                "sentiment": None,
                "tools_used": tools_used or [],
                "sources_cited": []
            }

            message_ref.set(message_data)

            # Update session (use set+merge to avoid 404 if session doc was lost)
            session_ref = Collections.user_chat_sessions_ref(self.db, user_id).document(session_id)
            session_ref.set({
                "message_count": firestore.Increment(1),
                "last_message_at": datetime.now()
            }, merge=True)

            # Update user patterns
            await self._update_user_patterns(user_id)

            logger.info(f"Saved message {message_id} for session {session_id}")
            return message_id

        except Exception as e:
            logger.error(f"Error saving conversation message: {e}")
            return "msg_error"

    async def end_conversation_session(self, user_id: str, session_id: str):
        """Mark a conversation session as ended"""
        if not self.db:
            return

        try:
            session_ref = Collections.user_chat_sessions_ref(self.db, user_id).document(session_id)
            session_doc = session_ref.get()

            if session_doc.exists:
                session_data = session_doc.to_dict()
                started_at = session_data.get("started_at")
                duration = (datetime.now() - started_at).total_seconds() / 60 if started_at else 0

                session_ref.update({
                    "ended_at": datetime.now(),
                    "is_active": False,
                    "metadata.session_duration_minutes": duration
                })

                logger.info(f"Ended conversation session {session_id}")

        except Exception as e:
            logger.error(f"Error ending conversation session: {e}")

    # ========================================================================
    # User Actions
    # ========================================================================

    async def log_user_action(
        self,
        user_id: str,
        action_type: str,
        action_data: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Log a user action.

        Args:
            user_id: User ID
            action_type: Type of action (portfolio_add, question_asked, etc.)
            action_data: Action-specific data
            context: Context (session_id, feature, etc.)

        Returns:
            Action ID
        """
        if not self.db:
            return "action_error"

        try:
            action_ref = self.db.collection(Collections.USER_ACTIONS).document()
            action_id = action_ref.id

            action_doc = {
                "action_id": action_id,
                "user_id": user_id,
                "timestamp": datetime.now(),
                "action_type": action_type,
                "action_data": action_data,
                "context": context or {}
            }

            action_ref.set(action_doc)

            # Update recent context
            await self._add_to_recent_actions(user_id, action_type, action_data)

            logger.info(f"Logged action {action_type} for user {user_id}")
            return action_id

        except Exception as e:
            logger.error(f"Error logging user action: {e}")
            return "action_error"

    # ========================================================================
    # Context Retrieval
    # ========================================================================

    async def get_relevant_context(
        self,
        user_id: str,
        query: str,
        max_tokens: int = 1000
    ) -> str:
        """
        Get relevant memory context for a query.

        Args:
            user_id: User ID
            query: Current user query
            max_tokens: Maximum tokens to use for context

        Returns:
            Formatted context string
        """
        try:
            # Get user memory
            memory = await self.get_user_memory(user_id)

            # Build context sections
            context_parts = []

            # 1. User profile
            profile = memory.get("profile", {})
            if profile.get("experience_level"):
                context_parts.append(f"User Experience: {profile['experience_level']}")

            if profile.get("interests"):
                context_parts.append(f"Interests: {', '.join(profile['interests'][:5])}")

            # 2. Recent context
            recent = memory.get("recent_context", {})

            if recent.get("ongoing_topics"):
                context_parts.append(f"Current Learning: {', '.join(recent['ongoing_topics'][:3])}")

            if recent.get("mentioned_stocks"):
                stocks = recent["mentioned_stocks"][:10]
                context_parts.append(f"Recently Discussed Stocks: {', '.join(stocks)}")

            # 3. Portfolio context (if relevant)
            portfolio = memory.get("portfolio", {})
            if portfolio.get("has_portfolio") and portfolio.get("main_holdings"):
                holdings = portfolio["main_holdings"][:5]
                context_parts.append(f"User's Holdings: {', '.join(holdings)}")

            # 4. Preferences
            prefs = memory.get("preferences", {})
            if prefs.get("sectors_of_interest"):
                context_parts.append(f"Interested In: {', '.join(prefs['sectors_of_interest'][:5])}")

            # Join context
            if context_parts:
                context = "\n".join(context_parts)
                return f"=== USER CONTEXT ===\n{context}\n=== END CONTEXT ==="
            else:
                return ""

        except Exception as e:
            logger.error(f"Error getting relevant context: {e}")
            return ""

    # ========================================================================
    # ChatGPT-style Facts
    # ========================================================================

    async def add_user_facts(
        self,
        user_id: str,
        new_facts: List[Dict[str, Any]],
        max_facts: int = 50
    ) -> bool:
        """
        Add extracted facts to user memory. Deduplicates and caps at max_facts.

        Args:
            user_id: User ID
            new_facts: List of {"text": ..., "category": ...}
            max_facts: Maximum facts to keep per user

        Returns:
            True if successful
        """
        if not self.db or not new_facts:
            return False

        try:
            memory = await self.get_user_memory(user_id)
            existing_facts = memory.get("facts", [])

            # Deduplicate: compare lowercased text
            existing_texts = {f.get("text", "").lower().strip() for f in existing_facts}

            added = 0
            for fact in new_facts:
                fact_text = fact.get("text", "").strip()
                if not fact_text or fact_text.lower() in existing_texts:
                    continue
                existing_facts.append({
                    "text": fact_text,
                    "category": fact.get("category", "general"),
                    "created_at": datetime.now()
                })
                existing_texts.add(fact_text.lower())
                added += 1

            if added == 0:
                return True  # Nothing new to add

            # Cap at max_facts (keep newest)
            if len(existing_facts) > max_facts:
                existing_facts = existing_facts[-max_facts:]

            await self.update_user_memory(user_id, {"facts": existing_facts})
            logger.info(f"Added {added} new fact(s) for user {user_id} (total: {len(existing_facts)})")
            return True

        except Exception as e:
            logger.error(f"Error adding user facts: {e}")
            return False

    # ========================================================================
    # Helper Methods
    # ========================================================================

    async def _update_user_patterns(self, user_id: str):
        """Update user interaction patterns"""
        try:
            await self.update_user_memory(
                user_id,
                {
                    "patterns.total_messages": firestore.Increment(1),
                    "patterns.last_active": datetime.now()
                }
            )
        except Exception as e:
            logger.error(f"Error updating user patterns: {e}")

    async def _add_to_recent_actions(
        self,
        user_id: str,
        action_type: str,
        action_data: Dict[str, Any]
    ):
        """Add action to recent actions list"""
        try:
            memory = await self.get_user_memory(user_id)
            recent_actions = memory.get("recent_context", {}).get("recent_actions", [])

            # Add new action
            recent_actions.insert(0, {
                "action": action_type,
                "timestamp": datetime.now(),
                "data": action_data
            })

            # Keep only last 50
            recent_actions = recent_actions[:50]

            await self.update_user_memory(
                user_id,
                {"recent_context.recent_actions": recent_actions}
            )

        except Exception as e:
            logger.error(f"Error adding to recent actions: {e}")

    async def get_conversation_history(
        self,
        user_id: str,
        session_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
        if not self.db:
            return []

        try:
            messages_query = Collections.user_chat_messages_ref(self.db, user_id, session_id)\
                .order_by("timestamp")\
                .limit(limit)

            messages = []
            for doc in messages_query.stream():
                msg_data = doc.to_dict()
                if isinstance(msg_data.get("timestamp"), datetime):
                    msg_data["timestamp"] = msg_data["timestamp"].isoformat()
                messages.append(msg_data)

            return messages

        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []


# Global singleton
memory_service = MemoryService()
