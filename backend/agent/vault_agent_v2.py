"""
Vault Agent v2 — Clarity AI, the Personal Finance CFO
=======================================================
Single Sonnet agent with all 10 vault tools.
Replaces: vault_agent, lakshmi_agent (sub_agents).

Tools (10):
  search_user_documents, query_vault_insights, cross_document_intelligence,
  lakshmi_intelligence, manage_vault_documents, upload_to_document_vault,
  create_reminder, web_search, explain_concept, get_market_data
"""

import logging
import importlib
from typing import List, Dict, Any

from agent.sub_agents.base import BaseSubAgent
from agent.clarity_v8_prompt import VAULT_AGENT_ADDON
from services.document_vault_service import document_vault_service

logger = logging.getLogger(__name__)


class VaultAgentV2(BaseSubAgent):
    name = "vault_v2"
    description = (
        "Clarity AI — personal finance CFO. Full vault access: upload, delete, "
        "search, cross-document analysis, ITR prefill, goal tracking, and more."
    )
    model_tier = "sonnet"

    def get_tools(self) -> List:
        """Load all 10 vault tools."""
        tools = []
        tool_imports = [
            ("agent.tools.document_retrieval", "DocumentRetrievalTool"),
            ("agent.tools.vault_insights_query", "VaultInsightsQueryTool"),
            ("agent.tools.cross_document_intelligence", "CrossDocumentIntelligenceTool"),
            ("agent.tools.lakshmi_intelligence", "LakshmiIntelligenceTool"),
            ("agent.tools.vault_document_manager", "VaultDocumentManagerTool"),
            ("agent.tools.upload_to_vault", "UploadToVaultTool"),
            ("agent.tools.create_reminder", "CreateReminderTool"),
            ("agent.tools.web_search", "WebSearchTool"),
            ("agent.tools.education", "EducationTool"),
            ("agent.tools.market_data", "MarketDataTool"),
        ]
        for module_path, class_name in tool_imports:
            try:
                mod = importlib.import_module(module_path)
                tool_cls = getattr(mod, class_name)
                instance = tool_cls() if isinstance(tool_cls, type) else tool_cls
                tools.append(instance)
            except Exception as e:
                logger.warning(f"[VaultAgentV2] Could not load {module_path}.{class_name}: {e}")
        return tools

    def get_system_prompt_addon(self) -> str:
        return VAULT_AGENT_ADDON

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch vault stats so agent knows what documents exist."""
        from agent.tools._user_context import get_current_user_id
        user_id = get_current_user_id()
        if not user_id:
            logger.warning("[VaultAgentV2] prefetch_data: no user_id in context — skipping vault prefetch")
            return {"data": {}, "tools_prefetched": []}

        try:
            stats = document_vault_service.get_vault_stats(user_id)
            total = stats.get("totalDocuments", 0)
            by_type = stats.get("documentsByType", {})
            by_status = stats.get("documentsByStatus", {})

            docs = document_vault_service.list_documents(user_id)
            completed = [d for d in docs if d.get("parseStatus") == "completed"]

            summaries = [
                f"- {d.get('fileName', '?')} ({d.get('documentType', 'unknown')}) "
                f"FY:{d.get('financialYear', 'N/A')} tags:{d.get('tags', [])}"
                for d in completed[:15]
            ]

            vault_context = (
                f"VAULT: {total} total, {len(completed)} completed.\n"
                f"By type: {by_type}\n"
                f"By status: {by_status}\n"
            )
            if summaries:
                vault_context += "Documents:\n" + "\n".join(summaries)
            else:
                vault_context += "No completed documents yet."

            logger.info(f"[VaultAgentV2] Prefetched vault: {total} total, {len(completed)} completed for user={user_id}")
            return {
                "data": {"vault_overview": vault_context},
                "tools_prefetched": ["vault_prefetch"],
            }
        except Exception as e:
            logger.error(f"[VaultAgentV2] Prefetch failed: {e}", exc_info=True)
            return {"data": {"vault_overview_error": f"Failed to prefetch vault data: {e}"}, "tools_prefetched": []}
