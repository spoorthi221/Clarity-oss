"""
Vault Intelligence Tool (unified)
==================================
Merges vault_insights_query + cross_document_intelligence + lakshmi_intelligence
into a single tool with 21 query types. Claude no longer has to guess which
vault analysis tool to pick.
"""

import json
import logging
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class VaultIntelligenceInput(BaseModel):
    query_type: str = Field(
        description=(
            "Type of vault analysis. Must be one of:\n"
            "--- Aggregated Insights ---\n"
            "'full_insights' (complete financial dashboard), "
            "'net_worth' (assets vs liabilities), "
            "'insurance' (coverage summary), "
            "'tax_readiness' (filing readiness score), "
            "'cashflow' (monthly income vs expenses), "
            "'alerts' (expiry dates, deadlines, missing docs),\n"
            "--- Cross-Document Analysis ---\n"
            "'tds_reconciliation' (Form 16/16A vs Form 26AS), "
            "'total_income' (salary + capital gains + dividends + interest), "
            "'cross_doc_tax_readiness' (FY-aware with cross-doc scoring), "
            "'salary_validation' (salary slips vs Form 16), "
            "'deduction_summary' (Section 80C/80D/24b tracker), "
            "'full_cross_report' (all cross-document analysis combined), "
            "'tax_deadlines' (upcoming Indian tax deadlines),\n"
            "--- Advanced Intelligence ---\n"
            "'anomaly_detection' (mismatches across documents), "
            "'financial_calendar' (insurance expiry, FD maturity, EMI, deadlines), "
            "'smart_requests' (what documents to upload next), "
            "'year_comparison' (compare two financial years — requires compare_fy1 and compare_fy2), "
            "'expense_categories' (categorize spending from bank/CC statements), "
            "'goal_tracking' (progress toward 80C, insurance, emergency fund), "
            "'itr_prefill' (map documents to ITR schedules), "
            "'family_finance' (aggregate across family members)."
        )
    )
    financial_year: Optional[str] = Field(
        default=None,
        description="Financial year filter, e.g. '2024-25'. Used by most query types."
    )
    compare_fy1: Optional[str] = Field(
        default=None,
        description="First financial year for 'year_comparison', e.g. '2023-24'."
    )
    compare_fy2: Optional[str] = Field(
        default=None,
        description="Second financial year for 'year_comparison', e.g. '2024-25'."
    )


# Maps query_type → (service_module, service_instance, method, note)
_DISPATCH = {
    # --- Vault Insights ---
    "full_insights": ("vault_insights", "get_full_insights", "Present net worth, insurance, tax readiness, and cashflow sections. Cite actual numbers."),
    "net_worth": ("vault_insights", "get_net_worth", "Present assets and liabilities breakdown. Use ₹ formatting."),
    "insurance": ("vault_insights", "get_insurance_summary", "Present total life/health cover and annual premium. List individual policies."),
    "tax_readiness": ("vault_insights", "get_tax_readiness", "Present tax readiness score and highlight missing documents."),
    "cashflow": ("vault_insights", "get_monthly_cashflow", "Present income, expenses, savings rate. If no data, suggest uploading bank statements."),
    "alerts": ("vault_alerts", "get_alerts", "Present alerts by severity (critical first). Be helpful about suggested actions."),
    # --- Cross-Document Intelligence ---
    "tds_reconciliation": ("cross_doc", "reconcile_tds", "Present TDS from Form 16 vs Form 26AS. Highlight discrepancies. Use ₹ formatting."),
    "total_income": ("cross_doc", "aggregate_total_income", "Present income from ALL sources. Mention which documents each figure comes from."),
    "cross_doc_tax_readiness": ("cross_doc", "get_tax_readiness", "Present tax readiness score with cross-document scoring and missing documents."),
    "salary_validation": ("cross_doc", "validate_salary", "Compare salary slip totals vs Form 16. Flag any mismatch >5%."),
    "deduction_summary": ("cross_doc", "get_deduction_summary", "Present 80C (limit ₹1.5L), 80D, 24(b). Show utilization and remaining."),
    "full_cross_report": ("cross_doc", "get_full_cross_document_report", "Start with total income, then TDS, deductions, tax readiness. Highlight critical issues."),
    "tax_deadlines": ("cross_doc", "_get_upcoming_tax_deadlines", "Present upcoming deadlines with days remaining. Highlight any within 30 days."),
    # --- Lakshmi Intelligence ---
    "anomaly_detection": ("lakshmi", "detect_anomalies", "Present anomalies by severity. Explain each mismatch clearly."),
    "financial_calendar": ("lakshmi", "get_financial_calendar", "Present all important dates chronologically. Highlight upcoming ones."),
    "smart_requests": ("lakshmi", "get_smart_document_requests", "Present document suggestions prioritized by financial impact."),
    "year_comparison": ("lakshmi", "compare_years", "Present YoY changes in income, assets, tax. Highlight significant shifts."),
    "expense_categories": ("lakshmi", "categorize_expenses", "Present expense categories with totals. Show top spending categories."),
    "goal_tracking": ("lakshmi", "track_goals", "Present goal progress with percentage completion. Suggest actions for lagging goals."),
    "itr_prefill": ("lakshmi", "get_itr_prefill", "Map documents to ITR schedules. Show which schedules are ready vs missing."),
    "family_finance": ("lakshmi", "get_family_finance", "Aggregate family finances. Show per-member and total views."),
}


class VaultIntelligenceTool(BaseTool):
    """Unified vault analysis — insights, cross-document intelligence, and advanced analytics in one tool."""

    name: str = "vault_intelligence"
    description: str = (
        "All financial analysis over the user's vault: net worth, insurance, tax readiness, "
        "cashflow, alerts, TDS reconciliation, total income, deductions, anomalies, "
        "ITR pre-fill, goals, year comparison, family finance. "
        "Use for any analytical question about the user's finances."
    )
    args_schema: Type[BaseModel] = VaultIntelligenceInput

    def _run(
        self,
        query_type: str,
        financial_year: Optional[str] = None,
        compare_fy1: Optional[str] = None,
        compare_fy2: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[VaultIntelligence] query_type={query_type}, user_id={user_id}")
        if not user_id:
            return json.dumps({"status": "auth_error", "message": "Unable to identify user. Retry or escalate."})

        if query_type not in _DISPATCH:
            valid = ", ".join(sorted(_DISPATCH.keys()))
            return json.dumps({"status": "error", "message": f"Unknown query_type '{query_type}'. Must be one of: {valid}"})

        service_key, method_name, note = _DISPATCH[query_type]

        try:
            service = self._get_service(service_key)
            method = getattr(service, method_name)

            # Route with correct args based on service
            if service_key == "vault_alerts":
                data = method(user_id)
            elif service_key == "lakshmi" and query_type == "year_comparison":
                fy1 = compare_fy1 or "2023-24"
                fy2 = compare_fy2 or "2024-25"
                data = method(user_id, fy1, fy2)
            elif service_key in ("cross_doc", "lakshmi") and query_type != "tax_deadlines":
                data = method(user_id, financial_year)
            elif query_type == "tax_deadlines":
                data = method()
            elif service_key == "vault_insights":
                data = method(user_id)
            else:
                data = method(user_id)

            # Alerts returns a list, everything else returns a dict
            if query_type == "alerts":
                return json.dumps({
                    "status": "success",
                    "type": query_type,
                    "alerts": data,
                    "count": len(data) if isinstance(data, list) else 0,
                    "note": note,
                }, indent=2)

            return json.dumps({
                "status": "success",
                "type": query_type,
                "data": data,
                "note": note,
            }, indent=2, default=str)

        except Exception as e:
            logger.error(f"[VaultIntelligence] {query_type} failed for {user_id}: {e}", exc_info=True)
            return json.dumps({"status": "error", "message": f"Failed: {str(e)}"})

    def _get_service(self, key: str):
        if key == "vault_insights":
            from services.vault_insights_service import vault_insights_service
            return vault_insights_service
        elif key == "vault_alerts":
            from services.vault_alerts_service import vault_alerts_service
            return vault_alerts_service
        elif key == "cross_doc":
            from services.cross_document_intelligence_service import cross_document_intelligence_service
            return cross_document_intelligence_service
        elif key == "lakshmi":
            from services.lakshmi_intelligence_service import lakshmi_intelligence_service
            return lakshmi_intelligence_service
        raise ValueError(f"Unknown service key: {key}")

    async def _arun(self, **kwargs: Any) -> str:
        return self._run(**kwargs)


VaultIntelligence = VaultIntelligenceTool()
