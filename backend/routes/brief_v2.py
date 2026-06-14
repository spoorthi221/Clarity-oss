"""
Morning Brief API Routes (V2)
==============================
Production-ready comprehensive morning brief endpoints.

Endpoints:
- GET /api/brief/ - Get comprehensive morning brief
- POST /api/brief/refresh - Force refresh (clear cache)
"""

from fastapi import APIRouter, Query, Header, HTTPException
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# Import the comprehensive brief service
try:
    from services.comprehensive_brief_service import comprehensive_brief_service
    SERVICE_AVAILABLE = True
except ImportError as e:
    logger.error(f"Could not import comprehensive_brief_service: {e}")
    SERVICE_AVAILABLE = False

router = APIRouter(prefix="/api/brief", tags=["morning_brief"])


# --- Auth helper ---
async def _resolve_user(authorization: Optional[str] = None) -> Optional[str]:
    """Resolve user from Bearer token. Returns None if no auth (anonymous allowed)."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    try:
        from routes.auth import get_current_user as _verify
        return await _verify(authorization)
    except Exception:
        return None


@router.get("/")
async def get_brief(
    user_id: Optional[str] = Query(None, description="User ID for Kite-authenticated data"),
    authorization: Optional[str] = Header(None),
):
    """
    Get comprehensive morning brief with 6 sections.

    Sections:
    1. FII/DII - Institutional flow data
    2. Global Cues - US futures, Asian markets, GIFT Nifty
    3. Sector Rotation - Top/bottom performing sectors
    4. Key Levels - NIFTY/BANKNIFTY support/resistance
    5. Sentiment - VIX, Put/Call Ratio
    6. Calendar - Upcoming events (RBI, earnings, IPOs)

    Data sources:
    - Authenticated users: Kite Connect (real-time) + Web search
    - Non-authenticated: Yahoo Finance + Web search

    Response format matches frontend expectations exactly.
    """
    if not SERVICE_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Brief service not available. Check backend logs."
        )

    try:
        # Prefer authenticated user_id over query param
        effective_uid = await _resolve_user(authorization) or user_id
        brief = await comprehensive_brief_service.generate_brief(user_id=effective_uid)
        return brief
    except Exception as e:
        logger.error(f"Brief generation error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate brief: {str(e)}"
        )


@router.post("/refresh")
async def refresh_brief(user_id: Optional[str] = Query(None), authorization: Optional[str] = Header(None)):
    """
    Force refresh brief by clearing cache.

    Use this when:
    - User wants latest data immediately
    - Stale data detected
    - After market events (like RBI policy announcement)

    Response:
    - Returns fresh brief with cleared cache
    """
    if not SERVICE_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Brief service not available. Check backend logs."
        )

    try:
        # Clear cache
        await comprehensive_brief_service.clear_cache()
        logger.info(f"Brief cache cleared for user: {user_id or 'public'}")

        # Generate fresh brief
        brief = await comprehensive_brief_service.generate_brief(user_id=user_id)
        brief["refreshed"] = True

        return brief
    except Exception as e:
        logger.error(f"Brief refresh error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to refresh brief: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """
    Health check endpoint for brief service.

    Returns:
    - service_available: Whether service is initialized
    - cache_size: Number of cached sections
    """
    if not SERVICE_AVAILABLE:
        return {
            "status": "error",
            "service_available": False,
            "message": "Comprehensive brief service not imported"
        }

    try:
        cache_size = len(comprehensive_brief_service._cache)
        return {
            "status": "healthy",
            "service_available": True,
            "cache_size": cache_size,
            "cache_ttl_minutes": comprehensive_brief_service._cache_ttl_minutes
        }
    except Exception as e:
        return {
            "status": "error",
            "service_available": False,
            "error": str(e)
        }
