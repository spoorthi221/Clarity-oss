"""Notification endpoints — device-token registration + in-app inbox.

Mobile (clarity-mobile) calls `POST /notifications/device-tokens` after
permission grant and `DELETE /notifications/device-tokens` on sign-out;
see `clarity-mobile/src/api/notifications.ts`.

Push delivery happens via the Expo Push API in `services/notification_service.py`.
"""

import logging
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from routes.auth import get_current_user
from services.notification_service import notification_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["notifications"])


class DeviceTokenPayload(BaseModel):
    token: str = Field(..., min_length=1)
    platform: str = Field(..., min_length=1, max_length=16)
    app_version: Optional[str] = Field(None, max_length=32)
    active: Optional[bool] = True


class StatusResponse(BaseModel):
    status: str


class NotificationItem(BaseModel):
    id: str
    type: str
    title: str
    message: str
    link: Optional[str] = None
    is_read: bool
    created_at: Optional[str] = None
    metadata: Optional[dict] = None


class NotificationListResponse(BaseModel):
    notifications: List[NotificationItem]
    count: int


class UnreadCountResponse(BaseModel):
    unread: int


@router.post("/device-tokens", response_model=StatusResponse)
async def register_device_token(
    payload: DeviceTokenPayload,
    user_id: str = Depends(get_current_user),
) -> StatusResponse:
    ok = await notification_service.register_device_token(
        user_id=user_id,
        token=payload.token,
        platform=payload.platform,
        app_version=payload.app_version,
    )
    if not ok:
        raise HTTPException(status_code=400, detail="Failed to register push token.")
    return StatusResponse(status="registered")


@router.delete("/device-tokens", response_model=StatusResponse)
async def unregister_device_token(
    payload: DeviceTokenPayload,
    user_id: str = Depends(get_current_user),
) -> StatusResponse:
    ok = await notification_service.unregister_device_token(
        user_id=user_id, token=payload.token
    )
    if not ok:
        raise HTTPException(status_code=400, detail="Failed to unregister push token.")
    return StatusResponse(status="unregistered")


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    limit: int = Query(20, ge=1, le=100),
    unread_only: bool = Query(False),
    user_id: str = Depends(get_current_user),
) -> NotificationListResponse:
    items = await notification_service.get_user_notifications(
        user_id=user_id, limit=limit, unread_only=unread_only
    )
    return NotificationListResponse(
        notifications=[NotificationItem(**i) for i in items],
        count=len(items),
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def unread_count(user_id: str = Depends(get_current_user)) -> UnreadCountResponse:
    return UnreadCountResponse(unread=await notification_service.get_unread_count(user_id))


@router.post("/{notification_id}/read", response_model=StatusResponse)
async def mark_read(
    notification_id: str,
    user_id: str = Depends(get_current_user),
) -> StatusResponse:
    ok = await notification_service.mark_as_read(user_id, notification_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return StatusResponse(status="read")


@router.post("/read-all", response_model=StatusResponse)
async def mark_all_read(user_id: str = Depends(get_current_user)) -> StatusResponse:
    count = await notification_service.mark_all_as_read(user_id)
    return StatusResponse(status=f"read:{count}")
