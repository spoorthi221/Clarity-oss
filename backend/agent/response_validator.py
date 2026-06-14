"""
Response Validator - Lightweight price hallucination check

Only validates that index prices (NIFTY/BANKNIFTY/SENSEX) trace to tool outputs.
All other validation (narratives, concepts, analysis) has been removed to allow
the AI to answer freely using its knowledge + available data.
"""

import re
import json
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


# Maps each violation type to the tool(s) that can provide the correct data
VIOLATION_TOOL_MAP = {
    "fabricated_price": ["get_market_data"],
}


class ResponseValidator:
    """Validates agent responses — only checks for fabricated index prices."""

    PATTERNS = {
        "fabricated_price": r"(?:NIFTY|BANKNIFTY|SENSEX).*?(\d{1,2},?\d{3}(?:\.\d{1,2})?)",
    }

    def __init__(self):
        self.compiled_patterns = {
            name: re.compile(pattern, re.IGNORECASE)
            for name, pattern in self.PATTERNS.items()
        }

    def validate_response(
        self,
        response_text: str,
        tool_outputs: List[Dict],
        query_classification: Dict,
        prefetched_context: str = "",
    ) -> Dict[str, Any]:
        """
        Validate response for fabricated index prices only.

        Returns:
            {
                "valid": bool,
                "violations": List[Dict],
                "cleaned_response": str,
                "confidence": float
            }
        """
        if not response_text:
            return {
                "valid": True,
                "violations": [],
                "cleaned_response": response_text,
                "confidence": 1.0
            }

        # Convert tool outputs to searchable text
        tool_outputs_text = self._flatten_tool_outputs(tool_outputs)

        # Include pre-fetched context
        combined_outputs_text = tool_outputs_text
        if prefetched_context:
            combined_outputs_text += " " + prefetched_context.lower()

        # Only check fabricated prices
        violations = self._check_fabricated_prices(response_text, combined_outputs_text, tool_outputs)

        is_valid = len(violations) == 0
        confidence = 1.0 if is_valid else max(0.3, 1.0 - len(violations) * 0.2)

        collection_goals = []
        if not is_valid:
            collection_goals = self._map_violations_to_collection_goals(violations)

        result = {
            "valid": is_valid,
            "violations": violations,
            "cleaned_response": response_text,
            "confidence": confidence,
            "collection_goals": collection_goals,
        }

        if not is_valid:
            logger.warning(
                f"Response validation: {len(violations)} fabricated price(s) detected. "
                f"Confidence: {confidence:.2f}"
            )
            for v in violations:
                logger.warning(f"  - {v['type']}: {v['text']}")

        return result

    def _flatten_tool_outputs(self, tool_outputs: List[Dict]) -> str:
        """Convert tool outputs to searchable text"""
        text_parts = []
        for output in tool_outputs:
            if isinstance(output.get("output"), str):
                text_parts.append(output["output"])
            elif isinstance(output.get("output"), dict):
                text_parts.append(json.dumps(output["output"]))
        return " ".join(text_parts).lower()

    def _check_fabricated_prices(
        self,
        response_text: str,
        tool_outputs_text: str,
        tool_outputs: List[Dict]
    ) -> List[Dict]:
        """Check if index price mentions appear in tool outputs"""
        violations = []
        matches = self.compiled_patterns["fabricated_price"].finditer(response_text)

        for match in matches:
            price_text = match.group(0)
            price_value = match.group(1).replace(",", "")

            price_variations = [
                price_value,
                f"{price_value}",
                price_value.replace(".", ""),
            ]

            found_in_tool = any(
                variation in tool_outputs_text.replace(",", "")
                for variation in price_variations
            )

            # Also check if any market data tool was called
            has_market_data_call = any(
                output.get("tool", "").lower() in [
                    "get_market_data", "market_data",
                    "moneycontrol", "moneycontrol_data",
                ]
                for output in tool_outputs
            )

            if not found_in_tool and not has_market_data_call:
                violations.append({
                    "type": "fabricated_price",
                    "text": price_text,
                    "value": price_value,
                    "severity": "high",
                    "reasoning": "Index price cited without market data tool call or tool output match"
                })

        return violations

    def _map_violations_to_collection_goals(self, violations: List[Dict]) -> List[Dict[str, str]]:
        """Convert violations into collection goals for retry."""
        seen_tools = set()
        goals = []

        for violation in violations:
            vtype = violation.get("type", "")
            tools_needed = VIOLATION_TOOL_MAP.get(vtype, ["get_market_data"])

            for tool in tools_needed:
                if tool not in seen_tools:
                    seen_tools.add(tool)
                    goals.append({
                        "tool": tool,
                        "reason": violation.get("reasoning", f"Unverified {vtype}"),
                    })

        return goals
