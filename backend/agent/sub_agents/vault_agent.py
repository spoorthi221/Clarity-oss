"""
Vault Agent — Personal document vault, portfolio insights, cross-document intelligence
======================================================================================
Tools: DocumentRetrieval, VaultInsightsQuery, CrossDocumentIntelligence, UploadToVault
Model: Haiku (simple retrieval)
Handles: QueryType.PORTFOLIO_QUERY
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class VaultAgent(BaseSubAgent):
    name = "vault"
    description = "Handles personal document vault queries, portfolio insights, cross-document reconciliation, and uploads"
    model_tier = "haiku"

    def get_tools(self) -> List:
        from agent.tools.document_retrieval import DocumentRetrieval
        from agent.tools.vault_insights_query import VaultInsightsQuery
        from agent.tools.cross_document_intelligence import CrossDocumentIntelligence
        from agent.tools.upload_to_vault import UploadToVault
        from agent.tools.create_reminder import CreateReminder
        return [DocumentRetrieval, VaultInsightsQuery, CrossDocumentIntelligence, UploadToVault, CreateReminder]

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## VAULT AGENT — DOMAIN FOCUS\n"
            "You are an expert Indian personal finance document specialist.\n\n"
            "**Tool selection:**\n"
            "- search_user_documents → find content in a single document\n"
            "- query_vault_insights → aggregated financial summaries\n"
            "- cross_document_intelligence → analyze ACROSS documents:\n"
            "  TDS reconciliation, total income, 80C/80D tracking, ITR readiness,\n"
            "  salary validation, tax deadlines\n"
            "- upload_to_document_vault → storage_url is ALREADY in the message\n"
            "  (look for 'Files uploaded to Firebase Storage'). Never ask for it.\n"
            "- create_reminder → remind user to upload/complete tasks later\n\n"
            "**India tax reference:**\n"
            "- FY: Apr 1 – Mar 31 | AY = FY + 1\n"
            "- Form 16 (salary TDS) | Form 16A (non-salary) | Form 26AS (master TDS)\n"
            "- 80C: ₹1,50,000 | 80D: ₹25K/₹50K | 24(b): ₹2L | ITR deadline: Jul 31\n"
            "- If Form 26AS is missing, always recommend uploading it.\n\n"
            "**Rules:**\n"
            "- Cite document names and types. Use ₹ formatting.\n"
            "- Only use data from uploaded documents — never fabricate values.\n"
            "- Always mention financial year when showing income.\n"
            "- Privacy contract (L0) applies — only access current user's docs.\n"
        )
