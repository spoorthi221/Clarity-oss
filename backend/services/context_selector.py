"""
Context Selector Service
=========================
Intelligently selects and prioritizes memory context to inject into agent prompts
while staying within token budgets.

Priority Order:
1. Recent context (last 7 days) - most relevant
2. User profile and preferences
3. Portfolio context (if query-relevant)
4. Semantically similar past conversations
5. Long-term insights

Token Budget Management:
- Estimates token count for context
- Prioritizes most relevant information
- Truncates gracefully when exceeding budget
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

try:
    from services.memory_service import memory_service
    from services.entity_extractor import entity_extractor
    SERVICES_AVAILABLE = True
except ImportError:
    SERVICES_AVAILABLE = False


class ContextSelector:
    """
    Selects optimal memory context for agent prompts.
    """

    def __init__(self):
        self.memory_service = memory_service if SERVICES_AVAILABLE else None
        self.entity_extractor = entity_extractor if SERVICES_AVAILABLE else None

    async def select_relevant_context(
        self,
        user_id: str,
        query: str,
        max_tokens: int = 1000
    ) -> Dict[str, Any]:
        """
        Select most relevant context within token budget.

        Args:
            user_id: User ID
            query: Current user query
            max_tokens: Maximum tokens for context

        Returns:
            Dictionary with context string and metadata
        """
        if not self.memory_service:
            return {"context": "", "tokens_used": 0, "sources": []}

        try:
            # Get user memory
            memory = await self.memory_service.get_user_memory(user_id)

            # Extract entities from query
            query_entities = self.entity_extractor.extract_entities(query) if self.entity_extractor else {}

            # Build prioritized context sections
            context_sections = await self._build_context_sections(
                memory,
                query,
                query_entities
            )

            # Fit within token budget
            selected_context, tokens_used = self._fit_to_budget(
                context_sections,
                max_tokens
            )

            return {
                "context": selected_context,
                "tokens_used": tokens_used,
                "sources": [s["source"] for s in context_sections if s.get("included", False)]
            }

        except Exception as e:
            logger.error(f"Error selecting context: {e}")
            return {"context": "", "tokens_used": 0, "sources": []}

    async def _build_context_sections(
        self,
        memory: Dict[str, Any],
        query: str,
        query_entities: Dict[str, List[Any]]
    ) -> List[Dict[str, Any]]:
        """
        Build prioritized list of context sections.

        Each section has:
        - content: The actual context text
        - priority: Priority score (higher = more important)
        - source: Source identifier
        - tokens: Estimated token count
        """
        sections = []

        # 0. Onboarding Answers (HIGHEST priority — from users/{uid} doc)
        onboarding_context = await self._build_onboarding_context(memory.get("user_id", ""))
        if onboarding_context:
            sections.append({
                "content": onboarding_context,
                "priority": 110,  # Higher than profile (100)
                "source": "onboarding",
                "tokens": self._estimate_tokens(onboarding_context)
            })

        # 0.5. ChatGPT-style extracted facts (HIGH priority)
        facts_context = self._build_facts_context(memory.get("facts", []))
        if facts_context:
            sections.append({
                "content": facts_context,
                "priority": 105,  # Between onboarding (110) and profile (100)
                "source": "extracted_facts",
                "tokens": self._estimate_tokens(facts_context)
            })

        # 1. User Profile (HIGH priority - always relevant)
        profile_context = self._build_profile_context(memory.get("profile", {}))
        if profile_context:
            sections.append({
                "content": profile_context,
                "priority": 100,
                "source": "user_profile",
                "tokens": self._estimate_tokens(profile_context)
            })

        # 2. Recent Context (VERY HIGH priority for recency)
        recent_context = self._build_recent_context(
            memory.get("recent_context", {}),
            query_entities
        )
        if recent_context:
            sections.append({
                "content": recent_context,
                "priority": 95,
                "source": "recent_activity",
                "tokens": self._estimate_tokens(recent_context)
            })

        # 3. Portfolio Context (HIGH priority if query is portfolio-related)
        portfolio_relevant = self._is_portfolio_query(query, query_entities)
        if portfolio_relevant:
            portfolio_context = self._build_portfolio_context(memory.get("portfolio", {}))
            if portfolio_context:
                sections.append({
                    "content": portfolio_context,
                    "priority": 90,
                    "source": "portfolio",
                    "tokens": self._estimate_tokens(portfolio_context)
                })

        # 4. User Preferences (MEDIUM priority)
        pref_context = self._build_preferences_context(memory.get("preferences", {}))
        if pref_context:
            sections.append({
                "content": pref_context,
                "priority": 70,
                "source": "preferences",
                "tokens": self._estimate_tokens(pref_context)
            })

        # 5. Interaction Patterns (LOW priority - nice to have)
        pattern_context = self._build_patterns_context(memory.get("patterns", {}))
        if pattern_context:
            sections.append({
                "content": pattern_context,
                "priority": 50,
                "source": "usage_patterns",
                "tokens": self._estimate_tokens(pattern_context)
            })

        # 6. Long-term Insights (MEDIUM priority)
        insights_context = self._build_insights_context(memory.get("insights", {}))
        if insights_context:
            sections.append({
                "content": insights_context,
                "priority": 60,
                "source": "learning_insights",
                "tokens": self._estimate_tokens(insights_context)
            })

        # Sort by priority (highest first)
        sections.sort(key=lambda x: x["priority"], reverse=True)

        return sections

    async def _build_onboarding_context(self, user_id: str) -> str:
        """Build context from onboarding answers stored in users/{uid} doc."""
        if not user_id or not self.memory_service or not self.memory_service.db:
            return ""
        try:
            # Read from users/{uid} root doc (onboarding is saved there by the frontend)
            user_ref = self.memory_service.db.collection("users").document(user_id)
            user_doc = user_ref.get()
            if not user_doc.exists:
                return ""

            onboarding = user_doc.to_dict().get("onboarding", {})
            if not onboarding:
                return ""

            parts = []

            # Map interest IDs to readable labels
            INTEREST_LABELS = {
                "indices": "Market Indices (NIFTY, SENSEX, BankNIFTY)",
                "banking": "Banking Sector",
                "it": "IT & Tech",
                "auto": "Automobile",
                "pharma": "Pharma",
                "energy": "Energy",
                "fmcg": "FMCG",
                "macro": "Macro & Policy (RBI, Budget, Inflation)",
                "global": "Global Markets",
                "ipo": "IPOs & New Listings",
            }
            interests = onboarding.get("interests", [])
            if interests:
                labels = [INTEREST_LABELS.get(i, i) for i in interests]
                parts.append(f"User Interests: {', '.join(labels)}")

            exp = onboarding.get("experience")
            if exp:
                parts.append(f"Experience Level: {exp}")

            style = onboarding.get("explanationStyle")
            if style:
                STYLE_MAP = {
                    "simple": "simple, jargon-free",
                    "balanced": "balanced detail",
                    "detailed": "deep & detailed with full context",
                }
                parts.append(f"Preferred Explanation Style: {STYLE_MAP.get(style, style)}")

            freq = onboarding.get("checkFrequency")
            if freq:
                FREQ_MAP = {
                    "occasional": "checks markets occasionally",
                    "daily": "checks markets daily",
                    "multiple": "checks markets multiple times a day",
                    "realtime": "tracks markets in real-time",
                }
                parts.append(f"Market Engagement: {FREQ_MAP.get(freq, freq)}")

            return " | ".join(parts) if parts else ""

        except Exception as e:
            logger.error(f"Error reading onboarding data: {e}")
            return ""

    def _build_facts_context(self, facts: list) -> str:
        """Build context from ChatGPT-style extracted user facts"""
        if not facts:
            return ""

        # Take most recent 15 facts
        recent_facts = facts[-15:]
        fact_texts = [f.get("text", "") for f in recent_facts if f.get("text")]

        if not fact_texts:
            return ""

        return "User Facts (learned from conversations): " + " | ".join(fact_texts)

    def _build_profile_context(self, profile: Dict[str, Any]) -> str:
        """Build context from user profile"""
        parts = []

        if profile.get("experience_level"):
            parts.append(f"Experience Level: {profile['experience_level']}")

        if profile.get("preferred_style"):
            parts.append(f"Prefers {profile['preferred_style']} explanations")

        if profile.get("interests"):
            interests = profile["interests"][:5]
            parts.append(f"Interests: {', '.join(interests)}")

        if profile.get("learning_goals"):
            goals = profile["learning_goals"][:3]
            parts.append(f"Learning Goals: {', '.join(goals)}")

        return " | ".join(parts) if parts else ""

    def _build_recent_context(
        self,
        recent: Dict[str, Any],
        query_entities: Dict[str, List[Any]]
    ) -> str:
        """Build context from recent activity"""
        parts = []

        # Ongoing topics
        if recent.get("ongoing_topics"):
            topics = recent["ongoing_topics"][:3]
            parts.append(f"Currently Learning: {', '.join(topics)}")

        # Mentioned stocks (prioritize if in query)
        mentioned_stocks = recent.get("mentioned_stocks", [])
        query_stocks = set(query_entities.get("stocks", []))

        # Intersect with query stocks
        relevant_stocks = [s for s in mentioned_stocks if s in query_stocks]
        if relevant_stocks:
            parts.append(f"Recently Discussed (Query-Relevant): {', '.join(relevant_stocks[:5])}")
        elif mentioned_stocks:
            parts.append(f"Recently Discussed: {', '.join(mentioned_stocks[:5])}")

        # Mentioned sectors
        if recent.get("mentioned_sectors"):
            sectors = recent["mentioned_sectors"][:5]
            parts.append(f"Recent Sector Focus: {', '.join(sectors)}")

        # Recent actions (last few)
        if recent.get("recent_actions"):
            actions = recent["recent_actions"][:3]
            action_summary = []
            for action in actions:
                action_type = action.get("action", "")
                if action_type:
                    action_summary.append(action_type.replace("_", " "))
            if action_summary:
                parts.append(f"Recent Actions: {', '.join(action_summary)}")

        return " | ".join(parts) if parts else ""

    def _build_portfolio_context(self, portfolio: Dict[str, Any]) -> str:
        """Build context from portfolio"""
        if not portfolio.get("has_portfolio"):
            return ""

        parts = []

        if portfolio.get("main_holdings"):
            holdings = portfolio["main_holdings"][:5]
            parts.append(f"Portfolio Holdings: {', '.join(holdings)}")

        if portfolio.get("sectors_held"):
            sectors = portfolio["sectors_held"][:5]
            parts.append(f"Portfolio Sectors: {', '.join(sectors)}")

        return " | ".join(parts) if parts else ""

    def _build_preferences_context(self, preferences: Dict[str, Any]) -> str:
        """Build context from preferences"""
        parts = []

        if preferences.get("sectors_of_interest"):
            sectors = preferences["sectors_of_interest"][:5]
            parts.append(f"Interested In: {', '.join(sectors)}")

        if preferences.get("briefing_style"):
            parts.append(f"Prefers {preferences['briefing_style']} briefings")

        return " | ".join(parts) if parts else ""

    def _build_patterns_context(self, patterns: Dict[str, Any]) -> str:
        """Build context from usage patterns"""
        parts = []

        if patterns.get("favorite_features"):
            features = patterns["favorite_features"][:3]
            parts.append(f"Frequently Uses: {', '.join(features)}")

        if patterns.get("total_conversations"):
            total = patterns["total_conversations"]
            parts.append(f"{total} previous conversations")

        return " | ".join(parts) if parts else ""

    def _build_insights_context(self, insights: Dict[str, Any]) -> str:
        """Build context from long-term insights"""
        parts = []

        if insights.get("expertise_areas"):
            expertise = insights["expertise_areas"][:3]
            parts.append(f"Strong In: {', '.join(expertise)}")

        if insights.get("growth_areas"):
            growth = insights["growth_areas"][:3]
            parts.append(f"Learning: {', '.join(growth)}")

        return " | ".join(parts) if parts else ""

    def _is_portfolio_query(
        self,
        query: str,
        query_entities: Dict[str, List[Any]]
    ) -> bool:
        """Check if query is portfolio-related"""
        query_lower = query.lower()

        # Portfolio keywords
        portfolio_keywords = [
            "portfolio", "holding", "holdings", "my stocks",
            "bought", "sold", "added", "removed"
        ]

        if any(kw in query_lower for kw in portfolio_keywords):
            return True

        # If query mentions specific stocks, might be portfolio-related
        if query_entities.get("stocks"):
            return True

        return False

    def _fit_to_budget(
        self,
        sections: List[Dict[str, Any]],
        max_tokens: int
    ) -> tuple[str, int]:
        """
        Fit context sections within token budget.

        Args:
            sections: Prioritized list of context sections
            max_tokens: Maximum allowed tokens

        Returns:
            (context_string, tokens_used)
        """
        selected_sections = []
        total_tokens = 0

        # Add header (always included)
        header = "=== USER CONTEXT ===\n"
        footer = "\n=== END CONTEXT ==="
        header_tokens = self._estimate_tokens(header + footer)
        total_tokens += header_tokens

        # Add sections in priority order until budget exhausted
        for section in sections:
            section_tokens = section["tokens"]

            if total_tokens + section_tokens <= max_tokens:
                selected_sections.append(section["content"])
                total_tokens += section_tokens
                section["included"] = True
            else:
                # Check if we can fit a truncated version
                remaining_tokens = max_tokens - total_tokens
                if remaining_tokens > 50:  # At least 50 tokens worth
                    truncated = self._truncate_to_tokens(
                        section["content"],
                        remaining_tokens
                    )
                    selected_sections.append(truncated + "...")
                    total_tokens += remaining_tokens
                    section["included"] = True
                break

        # Build final context
        if selected_sections:
            context = header + "\n".join(selected_sections) + footer
        else:
            context = ""
            total_tokens = 0

        return context, total_tokens

    def _estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.
        Rule of thumb: ~4 characters per token for English
        """
        if not text:
            return 0
        return max(1, len(text) // 4)

    def _truncate_to_tokens(self, text: str, max_tokens: int) -> str:
        """Truncate text to approximately max_tokens"""
        max_chars = max_tokens * 4
        if len(text) <= max_chars:
            return text
        return text[:max_chars]


# Global singleton
context_selector = ContextSelector()
