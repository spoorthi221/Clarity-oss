"""
Profile Builder Service
=======================
Analyzes user interactions to build and update user profiles progressively.

Features:
- Detect experience level from question complexity
- Identify interests from topics discussed
- Determine preferred response style
- Track learning progress
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any
from collections import Counter

logger = logging.getLogger(__name__)

try:
    from services.memory_service import memory_service
    from firebase_admin_setup import get_firestore_db, Collections
    from firebase_admin import firestore
    SERVICES_AVAILABLE = True
except ImportError:
    SERVICES_AVAILABLE = False


class ProfileBuilder:
    """
    Builds and updates user profiles from interaction data.
    """

    def __init__(self):
        self.memory_service = memory_service if SERVICES_AVAILABLE else None
        self.db = get_firestore_db() if SERVICES_AVAILABLE else None

    async def update_user_profile(self, user_id: str):
        """
        Analyze recent user activity and update profile.

        Args:
            user_id: User ID
        """
        if not self.memory_service or not self.db:
            return

        try:
            # Get user memory
            memory = await self.memory_service.get_user_memory(user_id)

            # Get recent conversations (last 30 days)
            cutoff_date = datetime.now() - timedelta(days=30)
            messages = await self._get_recent_messages(user_id, cutoff_date)

            if not messages:
                logger.info(f"No recent messages for user {user_id}")
                return

            # Analyze and update profile components
            updates = {}

            # 1. Experience level
            exp_level = self._detect_experience_level(messages)
            if exp_level:
                updates["profile.experience_level"] = exp_level

            # 2. Interests
            interests = self._identify_interests(messages)
            if interests:
                updates["profile.interests"] = interests[:10]  # Top 10

            # 3. Preferred style (detailed vs concise)
            style = self._detect_preferred_style(messages)
            if style:
                updates["profile.preferred_style"] = style

            # 4. Update patterns
            updates["patterns.total_messages"] = len(messages)
            updates["patterns.last_active"] = datetime.now()

            # Apply updates
            if updates:
                await self.memory_service.update_user_memory(user_id, updates)
                logger.info(f"Updated profile for user {user_id}: {list(updates.keys())}")

        except Exception as e:
            logger.error(f"Error updating profile for user {user_id}: {e}")

    async def _get_recent_messages(
        self,
        user_id: str,
        since: datetime
    ) -> List[Dict[str, Any]]:
        """Get recent conversation messages"""
        if not self.db:
            return []

        try:
            # Use collection group query to search across all session message subcollections
            query = self.db.collection_group("messages")\
                .where("user_id", "==", user_id)\
                .where("timestamp", ">=", since)\
                .where("role", "==", "user")\
                .order_by("timestamp", direction=firestore.Query.DESCENDING)\
                .limit(100)

            messages = []
            for doc in query.stream():
                messages.append(doc.to_dict())

            return messages

        except Exception as e:
            logger.error(f"Error getting recent messages: {e}")
            return []

    def _detect_experience_level(self, messages: List[Dict[str, Any]]) -> str:
        """
        Detect user experience level from message complexity.

        Beginner: Asks basic questions, uses simple terms
        Intermediate: Understands concepts, asks analytical questions
        Advanced: Uses technical terms, asks complex questions
        Expert: Deep technical knowledge, nuanced questions
        """
        if not messages:
            return "beginner"

        # Count indicators
        beginner_count = 0
        intermediate_count = 0
        advanced_count = 0

        beginner_keywords = ["what is", "explain", "how does", "basics", "simple", "beginner"]
        intermediate_keywords = ["why did", "analyze", "compare", "trend", "pattern"]
        advanced_keywords = ["derivative", "theta", "vega", "technical", "fibonacci", "elliott"]

        for msg in messages:
            content = msg.get("content", "").lower()

            if any(kw in content for kw in beginner_keywords):
                beginner_count += 1
            elif any(kw in content for kw in intermediate_keywords):
                intermediate_count += 1
            elif any(kw in content for kw in advanced_keywords):
                advanced_count += 1

        # Determine level
        total = len(messages)
        if advanced_count / total > 0.3:
            return "advanced"
        elif intermediate_count / total > 0.3:
            return "intermediate"
        else:
            return "beginner"

    def _identify_interests(self, messages: List[Dict[str, Any]]) -> List[str]:
        """Identify user interests from discussed topics"""
        all_entities = []

        for msg in messages:
            entities = msg.get("extracted_entities", {})
            all_entities.extend(entities.get("sectors", []))
            all_entities.extend(entities.get("concepts", []))

        # Count frequency
        if all_entities:
            counter = Counter(all_entities)
            # Return top interests
            return [item[0] for item in counter.most_common(15)]

        return []

    def _detect_preferred_style(self, messages: List[Dict[str, Any]]) -> str:
        """
        Detect preferred response style.

        Looks at:
        - Message length (short = concise preference)
        - Follow-up questions (many = detailed preference)
        """
        if not messages:
            return "detailed"

        avg_length = sum(len(m.get("content", "")) for m in messages) / len(messages)

        # Short messages suggest concise preference
        if avg_length < 100:
            return "concise"
        else:
            return "detailed"


# Global singleton
profile_builder = ProfileBuilder()
