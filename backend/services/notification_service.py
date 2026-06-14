"""
Notification Service
====================
Manages user notifications (in-app) and Expo push delivery.

Features:
- Create in-app notifications (Firestore) for replies, likes, follows, mentions, system alerts
- Register/unregister Expo push tokens per user
- Fan out push delivery via Expo Push API when in-app notifications are created
- Mark notifications as read, get unread count
"""

import asyncio
import hashlib
import logging
import os
from datetime import datetime
from typing import List, Dict, Any, Optional, Iterable

import httpx
from firebase_admin import firestore

logger = logging.getLogger(__name__)

try:
    from firebase_admin_setup import get_firestore_db, Collections
    FIRESTORE_AVAILABLE = True
except ImportError:
    FIRESTORE_AVAILABLE = False
    logger.warning("Firestore not available for notification service")


EXPO_PUSH_ENDPOINT = "https://exp.host/--/api/v2/push/send"
EXPO_BATCH_SIZE = 100
EXPO_TIMEOUT_SECONDS = 10.0


def _hash_token(token: str) -> str:
    """SHA-256 hash of an Expo push token — used as a stable Firestore doc ID."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class NotificationService:
    """
    Service for managing user notifications.
    """

    def __init__(self):
        self.db = get_firestore_db() if FIRESTORE_AVAILABLE else None
        self._access_token = os.getenv("EXPO_PUSH_ACCESS_TOKEN") or None

    # ── Device token management ────────────────────────────────────────────

    async def register_device_token(
        self,
        user_id: str,
        token: str,
        platform: str,
        app_version: Optional[str] = None,
    ) -> bool:
        """Register an Expo push token for a user.

        Idempotent: re-registering the same token bumps `last_seen_at` and
        clears `active=False`. Tokens are keyed by SHA-256 hash to avoid
        Firestore-illegal characters in `ExponentPushToken[...]` strings.
        """
        if not self.db:
            return False
        if not token or not token.startswith("ExponentPushToken["):
            logger.warning("Rejected non-Expo push token for user %s", user_id)
            return False
        try:
            token_id = _hash_token(token)
            doc_ref = Collections.user_device_tokens_ref(self.db, user_id).document(token_id)
            now = datetime.utcnow()
            doc_ref.set(
                {
                    "token": token,
                    "platform": platform,
                    "app_version": app_version,
                    "active": True,
                    "last_seen_at": now,
                    "created_at": firestore.SERVER_TIMESTAMP,
                },
                merge=True,
            )
            return True
        except Exception as e:
            logger.error("register_device_token failed for %s: %s", user_id, e)
            return False

    async def unregister_device_token(self, user_id: str, token: str) -> bool:
        """Mark a device token inactive (soft delete).

        We keep the doc for audit / reactivation rather than deleting outright.
        """
        if not self.db:
            return False
        try:
            token_id = _hash_token(token)
            doc_ref = Collections.user_device_tokens_ref(self.db, user_id).document(token_id)
            doc_ref.set(
                {"active": False, "last_seen_at": datetime.utcnow()},
                merge=True,
            )
            return True
        except Exception as e:
            logger.error("unregister_device_token failed for %s: %s", user_id, e)
            return False

    def _active_tokens_for(self, user_id: str) -> List[str]:
        """Return all active Expo push tokens for a user."""
        if not self.db:
            return []
        try:
            query = Collections.user_device_tokens_ref(self.db, user_id).where("active", "==", True)
            return [doc.to_dict().get("token") for doc in query.stream() if doc.to_dict().get("token")]
        except Exception as e:
            logger.error("_active_tokens_for failed for %s: %s", user_id, e)
            return []

    # ── Expo Push delivery ─────────────────────────────────────────────────

    async def send_push(
        self,
        user_id: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Send a push notification to all active devices of a user.

        Returns the number of receipts received (not necessarily delivered —
        Expo's response splits send-acceptance from delivery receipts).
        Failures are logged but never raised: push is best-effort.
        """
        tokens = self._active_tokens_for(user_id)
        if not tokens:
            return 0
        return await self._send_expo_messages(user_id, tokens, title, body, data or {})

    async def _send_expo_messages(
        self,
        user_id: str,
        tokens: Iterable[str],
        title: str,
        body: str,
        data: Dict[str, Any],
    ) -> int:
        messages = [
            {"to": t, "title": title, "body": body, "data": data, "sound": "default"}
            for t in tokens
        ]
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"

        receipts_received = 0
        async with httpx.AsyncClient(timeout=EXPO_TIMEOUT_SECONDS) as client:
            for i in range(0, len(messages), EXPO_BATCH_SIZE):
                batch = messages[i : i + EXPO_BATCH_SIZE]
                try:
                    resp = await client.post(EXPO_PUSH_ENDPOINT, json=batch, headers=headers)
                    resp.raise_for_status()
                    payload = resp.json()
                    tickets = payload.get("data", []) if isinstance(payload, dict) else []
                    receipts_received += len(tickets)
                    await self._handle_tickets(user_id, batch, tickets)
                except httpx.HTTPError as e:
                    logger.warning("Expo push HTTP error for user %s: %s", user_id, e)
                except Exception as e:
                    logger.error("Expo push unexpected error for user %s: %s", user_id, e)
        return receipts_received

    async def _handle_tickets(
        self,
        user_id: str,
        batch: List[Dict[str, Any]],
        tickets: List[Dict[str, Any]],
    ) -> None:
        """Deactivate tokens that Expo rejects (DeviceNotRegistered etc.)."""
        for msg, ticket in zip(batch, tickets):
            if ticket.get("status") == "error":
                details = ticket.get("details") or {}
                error_code = details.get("error")
                if error_code in {"DeviceNotRegistered", "InvalidCredentials"}:
                    await self.unregister_device_token(user_id, msg["to"])
                    logger.info(
                        "Deactivated push token for user %s (%s)", user_id, error_code
                    )

    async def create_notification(
        self,
        user_id: str,
        type: str,
        title: str,
        message: str,
        link: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        push: bool = True,
    ) -> Dict[str, Any]:
        """
        Create a new notification.

        Args:
            user_id: User to notify
            type: Notification type (reply, like, follow, mention, system)
            title: Notification title
            message: Notification message
            link: Optional link (e.g., /community/disc_123)
            metadata: Optional metadata (e.g., discussion_id, reply_id)

        Returns:
            Created notification document
        """
        if not self.db:
            logger.error("Firestore not available")
            return {}

        try:
            # Generate notification ID
            notification_ref = Collections.user_notifications_ref(self.db, user_id).document()
            notification_id = notification_ref.id

            notification = {
                "id": notification_id,
                "user_id": user_id,
                "type": type,
                "title": title,
                "message": message,
                "link": link,
                "is_read": False,
                "created_at": datetime.now(),
                "metadata": metadata or {}
            }

            notification_ref.set(notification)

            logger.info(f"Notification created for user {user_id}: {title}")

            if push:
                push_data: Dict[str, Any] = {"type": type, "notification_id": notification_id}
                if link:
                    push_data["route"] = link
                if metadata:
                    for k, v in metadata.items():
                        push_data.setdefault(k, v)
                # Fire-and-forget so callers don't wait on the Expo round trip.
                asyncio.create_task(self.send_push(user_id, title, message, push_data))

            return notification

        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            return {}

    async def get_user_notifications(
        self,
        user_id: str,
        limit: int = 20,
        unread_only: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Get notifications for a user.

        Args:
            user_id: User ID
            limit: Maximum number of notifications to return
            unread_only: If True, only return unread notifications

        Returns:
            List of notification documents
        """
        if not self.db:
            return []

        try:
            query = Collections.user_notifications_ref(self.db, user_id)\
                .order_by("created_at", direction=firestore.Query.DESCENDING)\
                .limit(limit)

            if unread_only:
                query = query.where("is_read", "==", False)

            notifications = []
            for doc in query.stream():
                notification = doc.to_dict()
                # Convert datetime to ISO string
                if isinstance(notification.get("created_at"), datetime):
                    notification["created_at"] = notification["created_at"].isoformat()
                notifications.append(notification)

            return notifications

        except Exception as e:
            logger.error(f"Error getting notifications for user {user_id}: {e}")
            return []

    async def get_unread_count(self, user_id: str) -> int:
        """
        Get count of unread notifications for a user.

        Args:
            user_id: User ID

        Returns:
            Number of unread notifications
        """
        if not self.db:
            return 0

        try:
            query = Collections.user_notifications_ref(self.db, user_id)\
                .where("is_read", "==", False)

            # Count documents
            count = len(list(query.stream()))
            return count

        except Exception as e:
            logger.error(f"Error getting unread count for user {user_id}: {e}")
            return 0

    async def mark_as_read(self, user_id: str, notification_id: str) -> bool:
        """
        Mark a notification as read.

        Args:
            user_id: User ID (required for user-scoped path)
            notification_id: Notification ID

        Returns:
            True if successful, False otherwise
        """
        if not self.db:
            return False

        try:
            notification_ref = Collections.user_notifications_ref(self.db, user_id).document(notification_id)
            notification_ref.update({"is_read": True})

            logger.info(f"Notification {notification_id} marked as read")
            return True

        except Exception as e:
            logger.error(f"Error marking notification as read: {e}")
            return False

    async def mark_all_as_read(self, user_id: str) -> int:
        """
        Mark all notifications for a user as read.

        Args:
            user_id: User ID

        Returns:
            Number of notifications marked as read
        """
        if not self.db:
            return 0

        try:
            query = Collections.user_notifications_ref(self.db, user_id)\
                .where("is_read", "==", False)

            count = 0
            batch = self.db.batch()

            for doc in query.stream():
                batch.update(doc.reference, {"is_read": True})
                count += 1

            if count > 0:
                batch.commit()

            logger.info(f"Marked {count} notifications as read for user {user_id}")
            return count

        except Exception as e:
            logger.error(f"Error marking all notifications as read: {e}")
            return 0

    async def delete_notification(self, user_id: str, notification_id: str) -> bool:
        """
        Delete a notification.

        Args:
            user_id: User ID (required for user-scoped path)
            notification_id: Notification ID

        Returns:
            True if successful, False otherwise
        """
        if not self.db:
            return False

        try:
            notification_ref = Collections.user_notifications_ref(self.db, user_id).document(notification_id)
            notification_ref.delete()

            logger.info(f"Notification {notification_id} deleted")
            return True

        except Exception as e:
            logger.error(f"Error deleting notification: {e}")
            return False

    async def create_reply_notification(
        self,
        discussion_id: str,
        discussion_title: str,
        discussion_author_id: str,
        replier_name: str,
        reply_id: str
    ):
        """
        Helper: Create a notification when someone replies to a discussion.

        Args:
            discussion_id: Discussion ID
            discussion_title: Discussion title
            discussion_author_id: Original discussion author
            replier_name: Name of person who replied
            reply_id: Reply ID
        """
        await self.create_notification(
            user_id=discussion_author_id,
            type="reply",
            title="New reply on your discussion",
            message=f'{replier_name} replied to "{discussion_title[:50]}..."',
            link=f"/community/{discussion_id}",
            metadata={
                "discussion_id": discussion_id,
                "reply_id": reply_id
            }
        )

    async def create_like_notification(
        self,
        target_type: str,
        target_id: str,
        target_title: str,
        target_author_id: str,
        liker_name: str
    ):
        """
        Helper: Create a notification when someone likes a discussion/reply.

        Args:
            target_type: "discussion" or "reply"
            target_id: Discussion or reply ID
            target_title: Title or content preview
            target_author_id: Author of the liked content
            liker_name: Name of person who liked
        """
        await self.create_notification(
            user_id=target_author_id,
            type="like",
            title=f"Someone liked your {target_type}",
            message=f'{liker_name} liked your {target_type}: "{target_title[:50]}..."',
            link=f"/community/{target_id}",
            metadata={
                "target_type": target_type,
                "target_id": target_id
            }
        )

    async def create_follow_notification(
        self,
        followed_user_id: str,
        follower_name: str,
        follower_id: str
    ):
        """
        Helper: Create a notification when someone follows a user.

        Args:
            followed_user_id: User being followed
            follower_name: Name of follower
            follower_id: Follower user ID
        """
        await self.create_notification(
            user_id=followed_user_id,
            type="follow",
            title="New follower",
            message=f"{follower_name} started following you",
            link=f"/profile/{follower_id}",
            metadata={
                "follower_id": follower_id
            }
        )


# Global singleton
notification_service = NotificationService()
