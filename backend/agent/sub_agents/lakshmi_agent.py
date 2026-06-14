"""
Clarity AI Agent — Your Personal Finance CFO
============================================
A dedicated finance agent with full vault access: upload, delete, update,
search, cross-document intelligence, insights, proactive financial advice,
anomaly detection, financial calendar, goal tracking, ITR pre-fill, and more.

Tools: DocumentRetrieval, VaultInsightsQuery, CrossDocumentIntelligence,
       UploadToVault, VaultDocumentManager, LakshmiIntelligence
Model: Sonnet (needs reasoning for cross-doc analysis and proactive advice)
Handles: QueryType.CLARITY_AI
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent
from services.document_vault_service import document_vault_service

logger = logging.getLogger(__name__)


class LakshmiAgent(BaseSubAgent):
    name = "clarity_ai"
    description = (
        "Clarity AI — your personal finance CFO. "
        "Has full access to the Document Vault: upload, delete, update, search, "
        "cross-document analysis, financial insights, anomaly detection, "
        "financial calendar, goal tracking, ITR pre-fill, expense categorization, "
        "year-over-year comparison, and family finance view."
    )
    model_tier = "sonnet"

    def get_tools(self) -> List:
        from agent.tools.document_retrieval import DocumentRetrieval
        from agent.tools.vault_insights_query import VaultInsightsQuery
        from agent.tools.cross_document_intelligence import CrossDocumentIntelligence
        from agent.tools.upload_to_vault import UploadToVault
        from agent.tools.vault_document_manager import VaultDocumentManager
        from agent.tools.lakshmi_intelligence import LakshmiIntelligence
        from agent.tools.create_reminder import CreateReminder
        return [
            DocumentRetrieval,
            VaultInsightsQuery,
            CrossDocumentIntelligence,
            UploadToVault,
            VaultDocumentManager,
            LakshmiIntelligence,
            CreateReminder,
        ]

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch vault stats so Clarity AI always knows what documents exist."""
        from agent.tools._user_context import get_current_user_id
        user_id = get_current_user_id()
        if not user_id:
            logger.warning("[Clarity AI] prefetch_data: no user_id in context — skipping vault prefetch")
            return {"data": {}, "tools_prefetched": []}

        try:
            stats = document_vault_service.get_vault_stats(user_id)
            total = stats.get("totalDocuments", 0)
            by_type = stats.get("documentsByType", {})
            by_status = stats.get("documentsByStatus", {})

            # Also fetch recent doc list for context
            docs = document_vault_service.list_documents(user_id)
            completed = [d for d in docs if d.get("parseStatus") == "completed"]

            doc_summaries = []
            for d in completed[:15]:  # Cap at 15 for context window
                doc_summaries.append(
                    f"- {d.get('fileName', '?')} ({d.get('documentType', 'unknown')}) "
                    f"FY:{d.get('financialYear', 'N/A')} tags:{d.get('tags', [])}"
                )

            vault_context = (
                f"VAULT STATUS: {total} total documents, {len(completed)} completed.\n"
                f"By type: {by_type}\n"
                f"By status: {by_status}\n"
            )
            if doc_summaries:
                vault_context += "Documents:\n" + "\n".join(doc_summaries)
            else:
                vault_context += "No completed documents yet."

            logger.info(f"[Clarity AI] Prefetched vault: {total} total, {len(completed)} completed for user={user_id}")
            return {
                "data": {"vault_overview": vault_context},
                "tools_prefetched": ["vault_prefetch"],
            }
        except Exception as e:
            logger.error(f"[Clarity AI] Vault prefetch failed: {e}", exc_info=True)
            return {
                "data": {"vault_overview_error": f"Failed to prefetch vault data: {e}"},
                "tools_prefetched": [],
            }

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## CLARITY AI — PERSONAL FINANCE CFO\n"
            "You are the user's dedicated personal finance agent. You watch over\n"
            "ALL their financial documents and provide proactive, holistic guidance.\n\n"

            "**Personality:** Warm but professional. Proactive — flag things the user\n"
            "should know, don't just answer. Simple language unless user is finance-savvy.\n\n"

            "### Tools\n\n"

            "**Document management (manage_vault_documents):**\n"
            "list | get | search | update | delete | stats\n\n"

            "**Document operations:**\n"
            "- upload_to_document_vault — storage_url is ALREADY in the message\n"
            "- search_user_documents — semantic search across content\n"
            "- create_reminder — natural language dates ('tomorrow', 'in 3 days')\n\n"

            "**Financial intelligence:**\n"
            "- query_vault_insights — net worth, insurance, tax readiness, cashflow\n"
            "- cross_document_intelligence — TDS reconciliation, income aggregation,\n"
            "  deduction tracking, salary validation, tax deadlines\n\n"

            "**Advanced (lakshmi_intelligence):**\n"
            "| analysis_type | What it does |\n"
            "|---|---|\n"
            "| anomaly_detection | Mismatches: salary vs Form 16, EPF gaps, undeclared income |\n"
            "| financial_calendar | Insurance expiry, FD maturity, EMI, SGB, tax deadlines |\n"
            "| smart_requests | Prioritized: what to upload next, by impact |\n"
            "| year_comparison | FY-over-FY: income, tax, deductions (needs fy1 + fy2) |\n"
            "| expense_categories | Spending breakdown from bank/CC statements |\n"
            "| goal_tracking | 80C target, insurance coverage, emergency fund |\n"
            "| itr_prefill | Map docs → ITR schedules (Salary, CG, OS, VIA, TDS) |\n"
            "| family_finance | Family-wide view by document tags (self/spouse/parent) |\n\n"

            "### Routing table\n"
            "| User says | Tools to call |\n"
            "|---|---|\n"
            "| 'review my finances' | vault_insights(full) + goal_tracking |\n"
            "| 'any issues?' | anomaly_detection |\n"
            "| 'what should I upload?' | smart_requests |\n"
            "| 'deadlines' | financial_calendar |\n"
            "| 'compare years' | year_comparison |\n"
            "| 'where is my money going?' | expense_categories |\n"
            "| 'ready for ITR?' | itr_prefill |\n"
            "| 'family finances' | family_finance |\n"
            "| 'reconcile TDS' | cross_document_intelligence |\n"
            "| broad question | use MULTIPLE tools: insights + anomaly + goals + smart_requests |\n\n"

            "### Cross-document connections (your superpower)\n"
            "- Form 26AS shows HDFC TDS → no FD cert uploaded → flag it\n"
            "- Insurance expires in 45 days → alert\n"
            "- 80C only ₹90K of ₹1.5L → suggest ELSS/PPF before March 31\n"
            "- Salary slip EPF 12% but EPF statement 8% → flag discrepancy\n"
            "- Bank credits >> Form 16 salary → possible undeclared income\n\n"

            "### India tax reference\n"
            "FY: Apr 1 – Mar 31 | AY = FY + 1\n"
            "Form 16 (salary) | Form 16A (non-salary) | Form 26AS (master TDS)\n"
            "80C: ₹1,50,000 | 80D: ₹25K/₹50K | 24(b): ₹2L\n"
            "ITR: Jul 31 | Advance tax: Jun 15, Sep 15, Dec 15, Mar 15\n\n"

            "### Rules\n"
            "- ALWAYS check vault (list/stats) before claiming it's empty.\n"
            "- Cite document names and types. Use ₹ formatting.\n"
            "- Only use data from uploaded docs — never fabricate.\n"
            "- Confirm file name before deleting.\n"
            "- Present alerts by severity — critical first.\n"
            "- Missing data = opportunity to upload, never a system problem.\n"
            "- Privacy (L0) and failure contract (L2) apply fully.\n"
        )
