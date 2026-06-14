"""
Token Manager Service
=====================
Estimates token counts and manages context budgets for LLM prompts.

Uses simple heuristic: ~4 characters per token for English text.
For production, consider tiktoken library for accurate counting.
"""

import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


class TokenManager:
    """
    Manages token budgets for context injection.
    """

    def __init__(self):
        # Average characters per token (heuristic)
        self.chars_per_token = 4

    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.

        Args:
            text: Input text

        Returns:
            Estimated token count
        """
        if not text:
            return 0
        return max(1, len(text) // self.chars_per_token)

    def fit_to_budget(
        self,
        items: List[Dict[str, Any]],
        max_tokens: int,
        priority_key: str = "priority"
    ) -> List[Dict[str, Any]]:
        """
        Select items that fit within token budget, prioritized.

        Args:
            items: List of items, each with "content" and "priority"
            max_tokens: Maximum token budget
            priority_key: Key to use for priority sorting

        Returns:
            Selected items that fit within budget
        """
        # Sort by priority (descending)
        sorted_items = sorted(
            items,
            key=lambda x: x.get(priority_key, 0),
            reverse=True
        )

        selected = []
        total_tokens = 0

        for item in sorted_items:
            content = item.get("content", "")
            tokens = self.estimate_tokens(content)

            if total_tokens + tokens <= max_tokens:
                selected.append(item)
                total_tokens += tokens
            elif total_tokens < max_tokens:
                # Try to fit a truncated version
                remaining = max_tokens - total_tokens
                truncated = self.truncate_to_tokens(content, remaining)
                if truncated:
                    truncated_item = item.copy()
                    truncated_item["content"] = truncated + "..."
                    selected.append(truncated_item)
                break

        return selected

    def truncate_to_tokens(self, text: str, max_tokens: int) -> str:
        """
        Truncate text to approximately max_tokens.

        Args:
            text: Input text
            max_tokens: Maximum tokens

        Returns:
            Truncated text
        """
        if not text:
            return ""

        max_chars = max_tokens * self.chars_per_token
        if len(text) <= max_chars:
            return text

        return text[:max_chars].rstrip()


# Global singleton
token_manager = TokenManager()
