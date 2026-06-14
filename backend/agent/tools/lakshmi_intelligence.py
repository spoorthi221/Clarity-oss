"""
Lakshmi Intelligence Tool
==========================
Advanced financial intelligence for the Lakshmi agent:
anomaly detection, financial calendar, smart document requests,
year-over-year comparison, expense categorization, goal tracking,
ITR pre-fill readiness, and family finance view.
"""

import json
import logging
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from services.lakshmi_intelligence_service import lakshmi_intelligence_service
from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class LakshmiIntelligenceInput(BaseModel):
    analysis_type: str = Field(
        description=(
            "Type of analysis to perform. Must be one of: "
            "'anomaly_detection' (find mismatches across documents — salary vs Form 16, EPF gaps, unmatched TDS), "
            "'financial_calendar' (all important dates — insurance expiry, FD maturity, EMI due, tax deadlines), "
            "'smart_requests' (what documents to upload next, prioritized by impact), "
            "'year_comparison' (compare income, TDS, deductions across two financial years), "
            "'expense_categories' (categorize spending from bank/CC statements), "
            "'goal_tracking' (progress toward 80C, insurance coverage, emergency fund targets), "
            "'itr_prefill' (map documents to ITR schedules — Salary, CG, OS, VIA, TDS), "
            "'family_finance' (aggregate data across family members using document tags)."
        )
    )
    financial_year: Optional[str] = Field(
        default=None,
        description="Financial year filter, e.g. '2024-25'. Used by anomaly_detection, goal_tracking, itr_prefill."
    )
    compare_fy1: Optional[str] = Field(
        default=None,
        description="First financial year for year_comparison, e.g. '2023-24'."
    )
    compare_fy2: Optional[str] = Field(
        default=None,
        description="Second financial year for year_comparison, e.g. '2024-25'."
    )


class LakshmiIntelligenceTool(BaseTool):
    """Advanced financial intelligence — anomaly detection, calendar, goals, ITR pre-fill, and more."""

    name: str = "lakshmi_intelligence"
    description: str = (
        "Lakshmi's advanced financial analysis toolkit. Use this for: "
        "detecting anomalies across documents (salary mismatch, EPF gaps, unmatched TDS); "
        "building a financial calendar (insurance expiry, FD maturity, EMI, tax deadlines); "
        "suggesting which documents to upload next (prioritized by financial impact); "
        "comparing two financial years (income growth, tax changes, deduction trends); "
        "categorizing expenses from bank/CC statements; "
        "tracking progress toward financial goals (80C, insurance, emergency fund); "
        "mapping uploaded documents to ITR schedules for pre-fill readiness; "
        "aggregating family finances across tagged documents (self, spouse, parent)."
    )
    args_schema: Type[BaseModel] = LakshmiIntelligenceInput

    def _run(
        self,
        analysis_type: str,
        financial_year: Optional[str] = None,
        compare_fy1: Optional[str] = None,
        compare_fy2: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[LakshmiIntel] analysis_type={analysis_type}, user_id={user_id}")
        if not user_id:
            logger.error("[LakshmiIntel] FAILED — no user_id from any source!")
            return json.dumps({"status": "auth_error", "message": "Unable to identify user. This is an internal error — do NOT tell the user their vault is empty. Retry or escalate."})

        try:
            if analysis_type == "anomaly_detection":
                data = lakshmi_intelligence_service.detect_anomalies(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "anomaly_detection",
                    "data": data,
                    "note": (
                        "Present anomalies by severity (warning first). For each anomaly, explain "
                        "what it means and what action the user should take. Be specific about amounts."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "financial_calendar":
                data = lakshmi_intelligence_service.get_financial_calendar(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "financial_calendar",
                    "data": data,
                    "note": (
                        "Present as a timeline. Show overdue items first (critical), then upcoming 30 days, "
                        "then 90 days. Use dates and amounts. Flag items needing immediate attention."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "smart_requests":
                data = lakshmi_intelligence_service.get_smart_document_requests(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "smart_requests",
                    "data": data,
                    "note": (
                        "Present as a prioritized checklist. For each suggestion, explain WHY it matters "
                        "and HOW to get the document. Critical items first."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "year_comparison":
                if not compare_fy1 or not compare_fy2:
                    return json.dumps({
                        "status": "error",
                        "message": "Both compare_fy1 and compare_fy2 are required for year_comparison. E.g., '2023-24' and '2024-25'."
                    })
                data = lakshmi_intelligence_service.compare_years(user_id, compare_fy1, compare_fy2)
                return json.dumps({
                    "status": "success",
                    "type": "year_comparison",
                    "data": data,
                    "note": (
                        "Present as a side-by-side comparison table. Highlight growth/decline with percentages. "
                        "Include the insights section — these are actionable observations."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "expense_categories":
                data = lakshmi_intelligence_service.categorize_expenses(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "expense_categories",
                    "data": data,
                    "note": (
                        "Present as a spending breakdown with percentages. Highlight the top 3 categories. "
                        "If no data, suggest uploading bank or credit card statements."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "goal_tracking":
                data = lakshmi_intelligence_service.track_goals(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "goal_tracking",
                    "data": data,
                    "note": (
                        "Present each goal with a progress indicator (percentage). "
                        "For incomplete goals, include the specific suggestion. "
                        "Show overall score prominently."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "itr_prefill":
                data = lakshmi_intelligence_service.get_itr_prefill(user_id, financial_year)
                return json.dumps({
                    "status": "success",
                    "type": "itr_prefill",
                    "data": data,
                    "note": (
                        "Present ITR readiness as a schedule-by-schedule checklist. "
                        "Show which schedules are ready (green), partial (yellow), or missing (red). "
                        "Include estimated income, TDS, and deduction totals. "
                        "Tell user exactly what to upload to complete their ITR pre-fill."
                    ),
                }, indent=2, default=str)

            elif analysis_type == "family_finance":
                data = lakshmi_intelligence_service.get_family_finance(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "family_finance",
                    "data": data,
                    "note": (
                        "Present family finances grouped by member (self, spouse, parent). "
                        "Show combined totals for income, insurance, and investments. "
                        "Include family-level insights (80D for parents, coverage gaps). "
                        "If no family tags found, suggest tagging documents with 'spouse', 'parent', etc."
                    ),
                }, indent=2, default=str)

            else:
                return json.dumps({
                    "status": "error",
                    "message": (
                        f"Unknown analysis_type '{analysis_type}'. Must be: "
                        "anomaly_detection, financial_calendar, smart_requests, year_comparison, "
                        "expense_categories, goal_tracking, itr_prefill, family_finance."
                    ),
                })

        except Exception as e:
            logger.error(f"Lakshmi intelligence {analysis_type} failed for {user_id}: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to perform {analysis_type}: {str(e)}"
            })

    async def _arun(self, **kwargs: Any) -> str:
        return self._run(**kwargs)


LakshmiIntelligence = LakshmiIntelligenceTool()
