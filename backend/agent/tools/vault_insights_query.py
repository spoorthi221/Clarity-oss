import json
import logging
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from services.vault_insights_service import vault_insights_service
from services.vault_alerts_service import vault_alerts_service
from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class VaultInsightsInput(BaseModel):
    query_type: str = Field(
        description=(
            "Type of insight to retrieve. Must be one of: "
            "'full' (complete dashboard), 'net_worth', 'insurance', 'tax_readiness', 'cashflow', 'alerts'. "
            "For cross-document analysis (TDS reconciliation, total income, deductions), "
            "use the 'cross_document_intelligence' tool instead."
        )
    )


class VaultInsightsQueryTool(BaseTool):
    """Query the user's financial insights computed from their uploaded vault documents."""

    name: str = "query_vault_insights"
    description: str = (
        "Get pre-computed financial insights from the user's Document Vault. "
        "Use this tool when the user asks about their net worth, insurance coverage, tax readiness, "
        "monthly cash flow, or financial alerts. This gives aggregated answers from ALL their uploaded documents. "
        "For questions about specific document content, use 'search_user_documents' instead. "
        "This tool is faster and more accurate for aggregate questions."
    )
    args_schema: Type[BaseModel] = VaultInsightsInput

    def _run(self, query_type: str, config: Optional[RunnableConfig] = None, **kwargs: Any) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[VaultInsights] query_type={query_type}, user_id={user_id}")
        if not user_id:
            logger.error("[VaultInsights] FAILED — no user_id from any source!")
            return json.dumps({"status": "auth_error", "message": "Unable to identify user. This is an internal error — do NOT tell the user their vault is empty. Retry or escalate."})

        try:
            if query_type == "full":
                data = vault_insights_service.get_full_insights(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "full_insights",
                    "data": data,
                    "note": "Present this data clearly. Use the net worth, insurance, tax readiness, and cashflow sections. Cite actual numbers."
                }, indent=2)

            elif query_type == "net_worth":
                data = vault_insights_service.get_net_worth(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "net_worth",
                    "data": data,
                    "note": "Present the net worth breakdown with assets and liabilities. Use ₹ formatting."
                }, indent=2)

            elif query_type == "insurance":
                data = vault_insights_service.get_insurance_summary(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "insurance_summary",
                    "data": data,
                    "note": "Present insurance coverage with total life/health cover and annual premium. List individual policies if available."
                }, indent=2)

            elif query_type == "tax_readiness":
                data = vault_insights_service.get_tax_readiness(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "tax_readiness",
                    "data": data,
                    "note": "Present the tax readiness score and highlight missing documents. Suggest what to upload next."
                }, indent=2)

            elif query_type == "cashflow":
                data = vault_insights_service.get_monthly_cashflow(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "cashflow",
                    "data": data,
                    "note": "Present cash flow with income, expenses, and savings rate. If no data, suggest uploading bank statements."
                }, indent=2)

            elif query_type == "alerts":
                data = vault_alerts_service.get_alerts(user_id)
                return json.dumps({
                    "status": "success",
                    "type": "alerts",
                    "alerts": data,
                    "count": len(data),
                    "note": "Present alerts by severity (critical first). Be helpful about suggested actions."
                }, indent=2)

            else:
                return json.dumps({
                    "status": "error",
                    "message": f"Unknown query_type '{query_type}'. Must be: full, net_worth, insurance, tax_readiness, cashflow, alerts."
                }, indent=2)

        except Exception as e:
            logger.error(f"Vault insights query failed for {user_id}: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to retrieve insights: {str(e)}"
            }, indent=2)

    async def _arun(self, query_type: str, config: Optional[RunnableConfig] = None, **kwargs: Any) -> str:
        return self._run(query_type, config=config, **kwargs)


VaultInsightsQuery = VaultInsightsQueryTool()
