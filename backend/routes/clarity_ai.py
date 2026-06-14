"""
Clarity AI Intelligence Router
==============================
REST endpoints for Clarity AI intelligence features.
Calls lakshmi_intelligence_service directly (not through the chat pipeline).
"""

import logging
from fastapi import APIRouter, Header, HTTPException
from typing import Optional

from routes.auth import get_current_user as _verify_firebase_token
from services.lakshmi_intelligence_service import lakshmi_intelligence_service
from services.vault_insights_service import vault_insights_service
from services.vault_alerts_service import vault_alerts_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/clarity-ai", tags=["Clarity AI"])


async def get_current_user(
    authorization: Optional[str] = None,
    x_user_id: Optional[str] = None,
) -> str:
    """Resolve user ID from Authorization header (Firebase token) or X-User-Id fallback (dev only)."""
    if authorization and authorization.startswith("Bearer "):
        return await _verify_firebase_token(authorization)
    from config import settings as _settings
    if x_user_id and _settings.app_env.lower() in ("development", "dev", "local", "test"):
        return x_user_id
    if x_user_id:
        raise HTTPException(status_code=401, detail="X-User-Id header is not allowed in production. Use Bearer token.")
    raise HTTPException(status_code=401, detail="Missing authentication. Provide Authorization header.")


@router.get("/anomalies")
async def get_anomalies(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Detect anomalies and mismatches across uploaded financial documents."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.detect_anomalies(uid, financial_year=financialYear)
        return {"status": "success", "anomalies": data}
    except Exception as e:
        logger.error(f"Anomaly detection failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to detect anomalies")


@router.get("/calendar")
async def get_calendar(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Get financial calendar with important dates from uploaded documents."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.get_financial_calendar(uid)
        return {"status": "success", "calendar": data}
    except Exception as e:
        logger.error(f"Financial calendar failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get financial calendar")


@router.get("/smart-requests")
async def get_smart_requests(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Get prioritized suggestions for what documents to upload next."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.get_smart_document_requests(uid)
        return {"status": "success", "smartRequests": data}
    except Exception as e:
        logger.error(f"Smart document requests failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get smart document requests")


@router.get("/compare-years")
async def compare_years(
    fy1: str,
    fy2: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Compare two financial years side-by-side (income, tax, deductions)."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.compare_years(uid, fy1, fy2)
        return {"status": "success", "comparison": data}
    except Exception as e:
        logger.error(f"Year comparison failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compare years")


@router.get("/expenses")
async def get_expenses(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Categorize expenses from bank and credit card statements."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.categorize_expenses(uid)
        return {"status": "success", "expenses": data}
    except Exception as e:
        logger.error(f"Expense categorization failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to categorize expenses")


@router.get("/goals")
async def get_goals(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Track progress toward financial goals (80C, insurance, emergency fund)."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.track_goals(uid, financial_year=financialYear)
        return {"status": "success", "goals": data}
    except Exception as e:
        logger.error(f"Goal tracking failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to track goals")


@router.get("/itr-prefill")
async def get_itr_prefill(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Map uploaded documents to ITR schedules (what's ready vs missing)."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.get_itr_prefill(uid, financial_year=financialYear)
        return {"status": "success", "itrPrefill": data}
    except Exception as e:
        logger.error(f"ITR pre-fill failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get ITR pre-fill")


@router.get("/family")
async def get_family(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Family-wide financial view using document tags (self, spouse, parent)."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        data = lakshmi_intelligence_service.get_family_finance(uid)
        return {"status": "success", "familyFinance": data}
    except Exception as e:
        logger.error(f"Family finance failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get family finance")


@router.get("/overview")
async def get_overview(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Combined overview: full insights + alerts + goal tracking."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        insights = vault_insights_service.get_full_insights(uid)
        alerts = vault_alerts_service.get_alerts(uid)
        goals = lakshmi_intelligence_service.track_goals(uid)
        return {
            "status": "success",
            "overview": {
                "insights": insights,
                "alerts": alerts,
                "goals": goals,
            },
        }
    except Exception as e:
        logger.error(f"Overview failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get overview")
