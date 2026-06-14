"""
Reminders Service — Document Upload Reminders
===============================================
Manages user reminders for document uploads and financial tasks.
Stores reminders in Firestore under users/{uid}/reminders/{id}.
"""

import uuid
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Lazy Firestore imports (matches vault_alerts_service pattern)
try:
    from firebase_admin_setup import get_firestore_db, Collections
    FIRESTORE_AVAILABLE = True
except Exception as e:
    FIRESTORE_AVAILABLE = False
    logger.warning(f"Firestore not available for RemindersService: {e}")


class RemindersService:
    """Manages document upload reminders stored in Firestore."""

    def _get_ref(self, uid: str):
        """Get the reminders collection reference for a user."""
        db = get_firestore_db()
        return Collections.user_reminders_ref(db, uid)

    def create_reminder(
        self,
        uid: str,
        title: str,
        message: str,
        due_at: datetime,
        document_type: str = None,
        source: str = "chat",
    ) -> Dict[str, Any]:
        """Create a new reminder and store in Firestore. Returns the reminder dict."""
        if not FIRESTORE_AVAILABLE:
            raise RuntimeError("Firestore not available")

        reminder_id = str(uuid.uuid4())
        now = datetime.utcnow()

        doc_data = {
            "id": reminder_id,
            "type": "document_upload",
            "title": title,
            "message": message,
            "documentType": document_type,
            "dueAt": due_at,
            "status": "pending",
            "snoozedUntil": None,
            "createdAt": now,
            "updatedAt": now,
            "createdBy": uid,
            "source": source,
        }

        try:
            ref = self._get_ref(uid)
            ref.document(reminder_id).set(doc_data)
            logger.info(f"[Reminders] Created reminder {reminder_id} for user={uid}, due={due_at.isoformat()}")
        except Exception as e:
            logger.error(f"[Reminders] Failed to create reminder for user={uid}: {e}", exc_info=True)
            raise

        return self._serialize(doc_data)

    def list_reminders(self, uid: str, status: str = None, limit: int = 20) -> List[Dict[str, Any]]:
        """List reminders for a user, optionally filtered by status, ordered by dueAt."""
        if not FIRESTORE_AVAILABLE:
            return []

        try:
            ref = self._get_ref(uid)
            query = ref.order_by("dueAt")

            if status:
                query = ref.where("status", "==", status).order_by("dueAt")

            docs = query.limit(limit).stream()
            return [self._serialize(doc.to_dict()) for doc in docs]
        except Exception as e:
            logger.error(f"[Reminders] Failed to list reminders for user={uid}: {e}", exc_info=True)
            return []

    def get_reminder(self, uid: str, reminder_id: str) -> Optional[Dict[str, Any]]:
        """Get a single reminder by ID."""
        if not FIRESTORE_AVAILABLE:
            return None

        try:
            ref = self._get_ref(uid)
            doc = ref.document(reminder_id).get()
            if doc.exists:
                return self._serialize(doc.to_dict())
            return None
        except Exception as e:
            logger.error(f"[Reminders] Failed to get reminder {reminder_id}: {e}", exc_info=True)
            return None

    def snooze_reminder(self, uid: str, reminder_id: str, hours: int = 24) -> bool:
        """Snooze a reminder by the given number of hours."""
        if not FIRESTORE_AVAILABLE:
            return False

        try:
            now = datetime.utcnow()
            new_due = now + timedelta(hours=hours)
            ref = self._get_ref(uid)
            ref.document(reminder_id).update({
                "status": "snoozed",
                "dueAt": new_due,
                "snoozedUntil": new_due,
                "updatedAt": now,
            })
            logger.info(f"[Reminders] Snoozed reminder {reminder_id} for {hours}h, new due={new_due.isoformat()}")
            return True
        except Exception as e:
            logger.error(f"[Reminders] Failed to snooze reminder {reminder_id}: {e}", exc_info=True)
            return False

    def complete_reminder(self, uid: str, reminder_id: str) -> bool:
        """Mark a reminder as completed."""
        if not FIRESTORE_AVAILABLE:
            return False

        try:
            ref = self._get_ref(uid)
            ref.document(reminder_id).update({
                "status": "completed",
                "updatedAt": datetime.utcnow(),
            })
            logger.info(f"[Reminders] Completed reminder {reminder_id}")
            return True
        except Exception as e:
            logger.error(f"[Reminders] Failed to complete reminder {reminder_id}: {e}", exc_info=True)
            return False

    def dismiss_reminder(self, uid: str, reminder_id: str) -> bool:
        """Mark a reminder as dismissed."""
        if not FIRESTORE_AVAILABLE:
            return False

        try:
            ref = self._get_ref(uid)
            ref.document(reminder_id).update({
                "status": "dismissed",
                "updatedAt": datetime.utcnow(),
            })
            logger.info(f"[Reminders] Dismissed reminder {reminder_id}")
            return True
        except Exception as e:
            logger.error(f"[Reminders] Failed to dismiss reminder {reminder_id}: {e}", exc_info=True)
            return False

    def get_due_reminders(self, uid: str) -> List[Dict[str, Any]]:
        """Return pending reminders where dueAt <= now."""
        if not FIRESTORE_AVAILABLE:
            return []

        try:
            now = datetime.utcnow()
            ref = self._get_ref(uid)
            docs = (
                ref.where("status", "==", "pending")
                .where("dueAt", "<=", now)
                .order_by("dueAt")
                .stream()
            )
            return [self._serialize(doc.to_dict()) for doc in docs]
        except Exception as e:
            logger.error(f"[Reminders] Failed to get due reminders for user={uid}: {e}", exc_info=True)
            return []

    @staticmethod
    def _serialize(data: Dict[str, Any]) -> Dict[str, Any]:
        """Convert Firestore timestamps to ISO strings for JSON serialization."""
        result = dict(data)
        for key in ("dueAt", "snoozedUntil", "createdAt", "updatedAt"):
            val = result.get(key)
            if val is None:
                continue
            if isinstance(val, datetime):
                result[key] = val.isoformat()
            elif hasattr(val, "isoformat"):
                result[key] = val.isoformat()
            elif hasattr(val, "timestamp"):
                # Firestore DatetimeWithNanoseconds
                result[key] = datetime.fromtimestamp(val.timestamp()).isoformat()
        return result


# Singleton
_reminders_service: Optional[RemindersService] = None


def get_reminders_service() -> RemindersService:
    global _reminders_service
    if _reminders_service is None:
        _reminders_service = RemindersService()
    return _reminders_service
