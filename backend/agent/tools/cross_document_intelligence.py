"""
Cross-Document Intelligence Tool
=================================
Gives the vault agent the ability to reconcile, aggregate, and analyze
data across multiple uploaded documents — the killer feature.
"""

import json
import logging
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from services.cross_document_intelligence_service import cross_document_intelligence_service
from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class CrossDocIntelInput(BaseModel):
    query_type: str = Field(
        description=(
            "Type of cross-document analysis. Must be one of: "
            "'tds_reconciliation' (compare Form 16/16A vs Form 26AS), "
            "'total_income' (aggregate salary + capital gains + dividends + interest), "
            "'tax_readiness' (FY-aware filing readiness with missing docs), "
            "'salary_validation' (compare salary slips vs Form 16), "
            "'deduction_summary' (Section 80C/80D/24b tracker), "
            "'full_report' (everything combined), "
            "'tax_deadlines' (upcoming Indian tax deadlines)."
        )
    )
    financial_year: Optional[str] = Field(
        default=None,
        description=(
            "Financial year to filter by, e.g. '2024-25'. "
            "If not provided, analyzes all available documents."
        ),
    )


class CrossDocumentIntelligenceTool(BaseTool):
    """Analyze and reconcile data across multiple uploaded documents."""

    name: str = "cross_document_intelligence"
    description: str = (
        "Analyze data ACROSS multiple uploaded documents. Use this when the user asks about: "
        "TDS reconciliation (Form 16 vs Form 26AS), total income from all sources, "
        "tax readiness for a specific financial year, salary slip vs Form 16 validation, "
        "Section 80C/80D deduction tracking, or upcoming tax deadlines. "
        "This tool connects dots between documents that 'search_user_documents' cannot. "
        "Use 'search_user_documents' for single-document lookups, use THIS tool for cross-document questions."
    )
    args_schema: Type[BaseModel] = CrossDocIntelInput

    def _run(
        self,
        query_type: str,
        financial_year: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[CrossDocIntel] query_type={query_type}, user_id={user_id}")
        if not user_id:
            logger.error("[CrossDocIntel] FAILED — no user_id from any source!")
            return json.dumps({"status": "auth_error", "message": "Unable to identify user. This is an internal error — do NOT tell the user their vault is empty. Retry or escalate."})

        try:
            if query_type == "tds_reconciliation":
                data = cross_document_intelligence_service.reconcile_tds(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "tds_reconciliation",
                    "data": data,
                    "note": (
                        "Present TDS from Form 16 (employer) and Form 16A (non-salary) vs Form 26AS (master). "
                        "Highlight any discrepancy. If Form 26AS is missing, strongly recommend uploading it. "
                        "Use ₹ formatting for all amounts."
                    ),
                }, indent=2)

            elif query_type == "total_income":
                data = cross_document_intelligence_service.aggregate_total_income(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "total_income",
                    "data": data,
                    "note": (
                        "Present income from ALL sources: salary, capital gains (STCG/LTCG), dividends, interest. "
                        "Mention which documents each figure comes from. Flag if any income source might be missing."
                    ),
                }, indent=2)

            elif query_type == "tax_readiness":
                data = cross_document_intelligence_service.get_tax_readiness(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "tax_readiness",
                    "data": data,
                    "note": (
                        "Present the tax readiness score (0-100), missing documents, and TDS reconciliation status. "
                        "Highlight the most important missing document first. Show upcoming deadlines."
                    ),
                }, indent=2)

            elif query_type == "salary_validation":
                data = cross_document_intelligence_service.validate_salary(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "salary_validation",
                    "data": data,
                    "note": (
                        "Compare salary slip totals vs Form 16. Flag any mismatch >5%. "
                        "Note if salary slips are missing (should be 12 for full year)."
                    ),
                }, indent=2)

            elif query_type == "deduction_summary":
                data = cross_document_intelligence_service.get_deduction_summary(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "deduction_summary",
                    "data": data,
                    "note": (
                        "Present Section 80C (limit ₹1.5L), 80D, and 24(b) deductions. "
                        "Show how much of each limit is utilized and remaining. "
                        "If 80C is under-utilized, suggest investments (PPF, ELSS, NPS)."
                    ),
                }, indent=2)

            elif query_type == "full_report":
                data = cross_document_intelligence_service.get_full_cross_document_report(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "full_report",
                    "data": data,
                    "note": (
                        "Present a comprehensive financial summary. Start with total income, then TDS status, "
                        "then deductions, then tax readiness score. Highlight critical issues first."
                    ),
                }, indent=2)

            elif query_type == "tax_deadlines":
                deadlines = cross_document_intelligence_service._get_upcoming_tax_deadlines()
                return json.dumps({
                    "status": "success",
                    "type": "tax_deadlines",
                    "deadlines": deadlines,
                    "note": "Present upcoming deadlines with days remaining. Highlight any within 30 days as urgent.",
                }, indent=2)

            else:
                return json.dumps({
                    "status": "error",
                    "message": (
                        f"Unknown query_type '{query_type}'. Must be: "
                        "tds_reconciliation, total_income, tax_readiness, salary_validation, "
                        "deduction_summary, full_report, tax_deadlines."
                    ),
                }, indent=2)

        except Exception as e:
            logger.error(f"Cross-document intelligence failed for {user_id}: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to perform cross-document analysis: {str(e)}",
            }, indent=2)

    async def _arun(
        self,
        query_type: str,
        financial_year: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        return self._run(query_type, financial_year=financial_year, config=config, **kwargs)


CrossDocumentIntelligence = CrossDocumentIntelligenceTool()
