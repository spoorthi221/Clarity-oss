"""
Tool Execution Enforcer - Ensures mandatory tools are called

This module implements Layer 3 of the anti-hallucination architecture.
It validates that required tools were called and retries with enforcement prompts if not.
"""

import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)


class ToolEnforcer:
    """Enforces mandatory tool execution with retry logic"""

    def __init__(self, max_retries: int = 2):
        """
        Initialize the tool enforcer.

        Args:
            max_retries: Maximum number of retry attempts (default: 2)
        """
        self.max_retries = max_retries

    def validate_tool_execution(
        self,
        mandatory_tools: List[str],
        messages_result: List,
        query: str
    ) -> Dict[str, Any]:
        """
        Check if mandatory tools were called in the agent execution.

        Args:
            mandatory_tools: List of tool names that must be called
            messages_result: Message history from agent execution
            query: Original user query

        Returns:
            {
                "valid": bool,
                "tools_called": List[str],
                "tools_missing": List[str],
                "retry_prompt": str  # Prompt to force missing tools
            }
        """
        if not mandatory_tools:
            return {
                "valid": True,
                "tools_called": [],
                "tools_missing": [],
                "retry_prompt": ""
            }

        # Extract tool calls from message history
        tools_called = self._extract_tool_calls(messages_result)

        # Check if all mandatory tools were called
        tools_missing = [
            tool for tool in mandatory_tools
            if not self._tool_was_called(tool, tools_called)
        ]

        if tools_missing:
            retry_prompt = self._generate_retry_prompt(tools_missing, query)
            logger.warning(
                f"Tool enforcement failed: missing {tools_missing}. "
                f"Tools called: {tools_called}"
            )
            return {
                "valid": False,
                "tools_called": tools_called,
                "tools_missing": tools_missing,
                "retry_prompt": retry_prompt
            }

        logger.info(f"Tool enforcement passed: all mandatory tools called {tools_called}")
        return {
            "valid": True,
            "tools_called": tools_called,
            "tools_missing": [],
            "retry_prompt": ""
        }

    def _extract_tool_calls(self, messages_result: List) -> List[str]:
        """
        Extract tool names from message history.

        Handles different message formats from LangChain/LangGraph.
        """
        tools_called = []

        for msg in messages_result:
            # Check for tool_calls attribute (LangChain format)
            if hasattr(msg, "tool_calls") and msg.tool_calls:
                for tool_call in msg.tool_calls:
                    if isinstance(tool_call, dict):
                        tool_name = tool_call.get("name", "")
                    else:
                        tool_name = getattr(tool_call, "name", "")

                    if tool_name:
                        tools_called.append(tool_name)

            # Check for additional_kwargs (alternative format)
            if hasattr(msg, "additional_kwargs"):
                kwargs = msg.additional_kwargs
                if "tool_calls" in kwargs:
                    for tool_call in kwargs["tool_calls"]:
                        tool_name = tool_call.get("function", {}).get("name", "")
                        if tool_name:
                            tools_called.append(tool_name)

            # Check message type (ToolMessage)
            if hasattr(msg, "type") and msg.type == "tool":
                # Tool result message, previous message should have tool call
                if hasattr(msg, "name"):
                    tools_called.append(msg.name)

        return tools_called

    def _tool_was_called(self, required_tool: str, tools_called: List[str]) -> bool:
        """
        Check if a required tool was called (with fuzzy matching).

        Args:
            required_tool: Tool name that should have been called
            tools_called: List of actual tool names called

        Returns:
            True if tool was called (exact or fuzzy match)
        """
        required_lower = required_tool.lower()

        for tool_called in tools_called:
            tool_called_lower = tool_called.lower()

            # Exact match
            if required_lower == tool_called_lower:
                return True

            # Fuzzy match: "get_market_data" matches "market_data"
            if required_lower in tool_called_lower or tool_called_lower in required_lower:
                return True

        return False

    def _generate_retry_prompt(self, tools_missing: List[str], query: str) -> str:
        """
        Generate an enforcement prompt to force tool execution.

        Args:
            tools_missing: List of tools that weren't called
            query: Original user query

        Returns:
            Enforcement prompt string
        """
        if not tools_missing:
            return ""

        # Create a strong enforcement message
        tools_list = ", ".join(tools_missing)
        first_tool = tools_missing[0]

        prompt = f"""
🚨 CRITICAL TOOL ENFORCEMENT 🚨

You MUST call {tools_list} to answer this query accurately.

User query: "{query}"

This query requires actual data retrieval. You CANNOT respond with:
- Guessed or memorized data
- Approximate values
- Historical knowledge from training

REQUIRED ACTION:
1. Call {first_tool} RIGHT NOW
2. Wait for the tool output
3. Use ONLY the tool output data in your response
4. Do NOT proceed until you have tool output

FORBIDDEN:
❌ Responding without calling {first_tool}
❌ Making up sample data
❌ Using phrases like "typically" or "usually" or "around"
❌ Citing any number not in the tool output

Call {first_tool} now. Do not respond until you have tool output.
"""

        return prompt

    def create_enforcement_message(self, retry_prompt: str) -> Dict[str, str]:
        """
        Create a system message for retry enforcement.

        Args:
            retry_prompt: The enforcement prompt

        Returns:
            Message dict compatible with LangChain
        """
        return {
            "role": "system",
            "content": retry_prompt
        }

    def should_retry(self, current_attempt: int) -> bool:
        """Check if we should retry based on current attempt number"""
        return current_attempt < self.max_retries

    def get_failure_response(self, tools_missing: List[str]) -> str:
        """
        Generate a safe error response when tool enforcement fails after all retries.

        Args:
            tools_missing: List of tools that couldn't be enforced

        Returns:
            Safe error message for the user (no internal tool names)
        """
        return (
            "I wasn't able to fetch the live data needed to answer that accurately right now. "
            "Please try again in a moment, or rephrase your question."
        )
