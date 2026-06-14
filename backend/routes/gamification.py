import logging
from fastapi import APIRouter, Header, HTTPException
from typing import Optional

from services.gamification_service import gamification_service
from routes.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gamification", tags=["Gamification"])

@router.get("/profile")
async def get_profile(authorization: Optional[str] = Header(None)):
    """Fetch user's total score, current level, badges, and streaks."""
    uid = await get_current_user(authorization)
    
    profile = gamification_service.get_user_score(uid)
    return {"status": "success", "profile": profile}

@router.get("/history")
async def get_history(authorization: Optional[str] = Header(None), limit: int = 20):
    """Fetch recent points-earning events."""
    uid = await get_current_user(authorization)
    
    events_coll = gamification_service.db.collection('users').document(uid).collection('gamification_events')
    docs = events_coll.order_by("timestamp", direction="DESCENDING").limit(limit).stream()
    
    events = []
    for doc in docs:
        d = doc.to_dict()
        d["id"] = doc.id
        events.append(d)
        
    return {"status": "success", "events": events}

@router.get("/badges")
async def list_all_badges(authorization: Optional[str] = Header(None)):
    """Returns all earnable badges to display lock/unlock states."""
    all_badges = [
        {"id": "first_upload", "name": "📄 First Upload", "desc": "Upload 1st document"},
        {"id": "financial_snapshot", "name": "💰 Financial Snapshot", "desc": "Upload CAMS + Demat + Bank stmt"},
        {"id": "fully_insured", "name": "🛡️ Fully Insured", "desc": "Upload Life + Health insurance"},
        {"id": "tax_ready", "name": "📋 Tax Ready", "desc": "Upload ITR + Form 16 + TDS cert"},
        {"id": "homeowner", "name": "🏠 Homeowner", "desc": "Upload property deed + insurance"},
        {"id": "verified_identity", "name": "🪪 Verified Identity", "desc": "Upload PAN + Aadhaar"},
        {"id": "7_day_streak", "name": "🔥 7-Day Streak", "desc": "Upload on 7 consecutive days"},
        {"id": "30_day_streak", "name": "⭐ 30-Day Streak", "desc": "Upload on 30 consecutive days"},
        {"id": "vault_master", "name": "🏆 Vault Master", "desc": "Reach 5,000 points"}
    ]
    return {"status": "success", "badges": all_badges}
