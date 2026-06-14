"""
Unified Agent — All tools, no routing
======================================
Single agent with access to every Clarity tool.
Claude picks the right tool itself — no classifier needed.
"""

from typing import List
from .base import BaseSubAgent


class UnifiedAgent(BaseSubAgent):
    name = "unified"
    description = "All-tools agent — Claude picks the right tool"
    model_tier = "sonnet"  # Use the smart model since it handles everything

    def get_tools(self) -> List:
        from agent.tools import CLARITY_TOOLS
        from agent.tools.vault_document_manager import VaultDocumentManager
        from agent.tools.create_reminder import CreateReminder

        # Start with all registered tools
        all_tools = list(CLARITY_TOOLS)

        # Add extras if not already present
        existing_names = {getattr(t, 'name', str(t)) for t in all_tools}
        extras = [VaultDocumentManager, CreateReminder]
        for tool in extras:
            tool_name = getattr(tool, 'name', str(tool))
            if tool_name not in existing_names:
                all_tools.append(tool)
                existing_names.add(tool_name)

        return all_tools

    def get_system_prompt_addon(self) -> str:
        from agent.clarity_v8_prompt import MARKET_AGENT_ADDON, VAULT_AGENT_ADDON
        # Combine both addons so Claude has context for both domains
        return "\n\n" + MARKET_AGENT_ADDON.strip() + "\n\n" + VAULT_AGENT_ADDON.strip()

    def get_temperature(self) -> float:
        return 0.3
