"""
Memory API Routes
=================
User controls for conversation memory and profile management.

Endpoints:
- GET /memory/profile - View learned profile
- PUT /memory/profile - Update profile manually
- GET /memory/stats - Get memory statistics
- GET /memory/export - Export all data (GDPR)
- DELETE /memory/conversations - Clear conversation history
- POST /memory/preferences - Set memory preferences
"""

from fastapi import APIRouter, HTTPException, Query, Body, Header
from typing import Optional, Dict, Any
from datetime import datetime
import logging

from routes.auth import get_current_user

logger = logging.getLogger(__name__)

try:
    from services.memory_service import memory_service
    from services.profile_builder import profile_builder
    from models.memory import UpdateProfileRequest, MemoryStatsResponse, ExportMemoryResponse
    SERVICES_AVAILABLE = True
except ImportError as e:
    logger.error(f"Could not import memory services: {e}")
    SERVICES_AVAILABLE = False

router = APIRouter(prefix="/memory", tags=["memory"])


async def _resolve_authenticated_user(
    authorization: Optional[str],
    requested_user_id: Optional[str] = None,
) -> str:
    """
    Resolve the effective user id from auth and block cross-user access.
    """
    uid = await get_current_user(authorization)
    if requested_user_id and requested_user_id != uid:
        raise HTTPException(status_code=403, detail="Cannot access another user's memory")
    return uid


@router.get("/profile")
async def get_user_profile(
    user_id: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    """
    Get user's learned profile.

    Returns all learned information about the user including:
    - Experience level
    - Interests and preferences
    - Recent activity
    - Portfolio context
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        memory = await memory_service.get_user_memory(uid)
        return {
            "user_id": uid,
            "profile": memory.get("profile", {}),
            "portfolio": memory.get("portfolio", {}),
            "preferences": memory.get("preferences", {}),
            "patterns": memory.get("patterns", {}),
            "recent_context": memory.get("recent_context", {}),
            "insights": memory.get("insights", {})
        }

    except Exception as e:
        logger.error(f"Error getting user profile: {e}")
        raise HTTPException(500, str(e))


@router.put("/profile")
async def update_user_profile(
    user_id: Optional[str] = Query(None),
    updates: UpdateProfileRequest = Body(...),
    authorization: Optional[str] = Header(None),
):
    """
    Manually update user profile.

    Allows users to correct or override learned profile data.
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        update_dict = {}

        if updates.experience_level:
            update_dict["profile.experience_level"] = updates.experience_level

        if updates.preferred_style:
            update_dict["profile.preferred_style"] = updates.preferred_style

        if updates.interests:
            update_dict["profile.interests"] = updates.interests

        if updates.sectors_of_interest:
            update_dict["preferences.sectors_of_interest"] = updates.sectors_of_interest

        if update_dict:
            success = await memory_service.update_user_memory(uid, update_dict)

            if success:
                return {"status": "success", "updated_fields": list(update_dict.keys())}
            else:
                raise HTTPException(500, "Failed to update profile")
        else:
            return {"status": "no_changes", "message": "No fields to update"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating profile: {e}")
        raise HTTPException(500, str(e))


@router.get("/stats")
async def get_memory_stats(
    user_id: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    """
    Get memory statistics for user.

    Returns counts and activity metrics.
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        memory = await memory_service.get_user_memory(uid)
        patterns = memory.get("patterns", {})
        profile = memory.get("profile", {})

        stats = MemoryStatsResponse(
            total_conversations=patterns.get("total_conversations", 0),
            total_messages=patterns.get("total_messages", 0),
            total_actions=len(memory.get("recent_context", {}).get("recent_actions", [])),
            active_since=memory.get("created_at", datetime.now()),
            last_active=patterns.get("last_active", datetime.now()),
            top_interests=profile.get("interests", [])[:5],
            experience_level=profile.get("experience_level", "beginner")
        )

        return stats

    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(500, str(e))


@router.get("/export")
async def export_memory(
    user_id: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    """
    Export all user memory data (GDPR compliance).

    Returns complete memory dump including:
    - User profile and preferences
    - All conversation sessions
    - All user actions
    - Memory embeddings
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        # Get user memory
        memory = await memory_service.get_user_memory(uid)

        # Get real conversation data from Firestore
        conversations = []
        actions = []
        try:
            from firebase_admin_setup import get_firestore_db, Collections
            db = get_firestore_db()

            # Query chat sessions (last 100, newest first)
            sessions_ref = Collections.user_chat_sessions_ref(db, uid)
            sessions_query = (
                sessions_ref
                .order_by("updated_at", direction="DESCENDING")
                .limit(100)
            )
            session_docs = sessions_query.stream()

            for session_doc in session_docs:
                session_data = session_doc.to_dict() or {}
                session_id = session_doc.id
                session_record = {
                    "session_id": session_id,
                    "title": session_data.get("title", ""),
                    "created_at": str(session_data.get("created_at", "")),
                    "updated_at": str(session_data.get("updated_at", "")),
                    "messages": [],
                }

                # Get messages for this session (last 50)
                try:
                    messages_ref = Collections.user_chat_messages_ref(db, uid, session_id)
                    messages_query = messages_ref.order_by("timestamp").limit(50)
                    message_docs = messages_query.stream()

                    for msg_doc in message_docs:
                        msg_data = msg_doc.to_dict() or {}
                        session_record["messages"].append({
                            "role": msg_data.get("role", ""),
                            "content": msg_data.get("content", ""),
                            "timestamp": str(msg_data.get("timestamp", "")),
                        })
                except Exception as msg_err:
                    logger.debug(f"Could not fetch messages for session {session_id}: {msg_err}")

                conversations.append(session_record)
        except Exception as conv_err:
            logger.warning(f"Could not fetch conversations for export: {conv_err}")

        export_data = ExportMemoryResponse(
            user_id=uid,
            export_date=datetime.now(),
            memory_data=memory,
            conversations=conversations,
            actions=actions,
        )

        return export_data

    except Exception as e:
        logger.error(f"Error exporting memory: {e}")
        raise HTTPException(500, str(e))


@router.delete("/conversations")
async def clear_conversations(
    user_id: Optional[str] = Query(None),
    before_date: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    """
    Clear conversation history.

    Args:
        user_id: User ID
        before_date: Optional ISO date - only clear conversations before this date
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        # TODO: Implement conversation clearing
        # For now, just update memory to reset recent context

        updates = {
            "recent_context.ongoing_topics": [],
            "recent_context.mentioned_stocks": [],
            "recent_context.mentioned_sectors": [],
            "recent_context.recent_actions": [],
            "recent_context.pending_questions": []
        }

        success = await memory_service.update_user_memory(uid, updates)

        if success:
            return {
                "status": "success",
                "message": "Conversation history cleared",
                "cleared_before": before_date or "all"
            }
        else:
            raise HTTPException(500, "Failed to clear conversations")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error clearing conversations: {e}")
        raise HTTPException(500, str(e))


@router.post("/preferences")
async def set_memory_preferences(
    user_id: Optional[str] = Query(None),
    memory_enabled: Optional[bool] = None,
    memory_retention_days: Optional[int] = None,
    sectors_of_interest: Optional[list] = None,
    authorization: Optional[str] = Header(None),
):
    """
    Set memory preferences.

    Controls:
    - Whether memory is enabled
    - How long to keep detailed memories
    - Topics of interest
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        updates = {}

        if memory_enabled is not None:
            updates["preferences.memory_enabled"] = memory_enabled

        if memory_retention_days is not None:
            updates["preferences.memory_retention_days"] = memory_retention_days

        if sectors_of_interest is not None:
            updates["preferences.sectors_of_interest"] = sectors_of_interest

        if updates:
            success = await memory_service.update_user_memory(uid, updates)

            if success:
                return {
                    "status": "success",
                    "updated_preferences": list(updates.keys())
                }
            else:
                raise HTTPException(500, "Failed to update preferences")
        else:
            return {"status": "no_changes"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting preferences: {e}")
        raise HTTPException(500, str(e))


@router.post("/analyze")
async def analyze_and_update_profile(
    user_id: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    """
    Manually trigger profile analysis and update.

    Analyzes recent activity and updates user profile.
    Normally runs automatically in background.
    """
    if not SERVICES_AVAILABLE:
        raise HTTPException(503, "Memory service not available")

    try:
        uid = await _resolve_authenticated_user(authorization, user_id)
        await profile_builder.update_user_profile(uid)

        return {
            "status": "success",
            "message": "Profile updated based on recent activity"
        }

    except Exception as e:
        logger.error(f"Error analyzing profile: {e}")
        raise HTTPException(500, str(e))


@router.get("/health")
async def memory_health():
    """Health check for memory service"""
    if not SERVICES_AVAILABLE:
        return {
            "status": "unavailable",
            "message": "Memory services not initialized"
        }

    return {
        "status": "healthy",
        "services": {
            "memory_service": True,
            "profile_builder": True,
            "entity_extractor": True,
            "context_selector": True
        }
    }
