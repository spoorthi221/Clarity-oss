"""
Background Moderation Agent
Periodically scans approved community content through AI moderation.
Auto-removes violations and notifies the author.

Runs as an asyncio background task inside the FastAPI lifespan.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta
from typing import Optional

from google.cloud.firestore_v1.base_query import FieldFilter, BaseCompositeFilter

# Delay before first scan so startup doesn't burst with event monitor + news (saves API calls)
FIRST_RUN_DELAY_SECONDS = int(os.getenv("BACKGROUND_MODERATION_DELAY_SECONDS", "120"))

logger = logging.getLogger(__name__)


class ModerationAgent:
    """
    Background agent that:
    1. Scans recently approved discussions & replies
    2. Runs them through AI moderation (Layer 2)
    3. Auto-removes violations
    4. Creates a notification for the author explaining why
    """

    SCAN_INTERVAL_SECONDS = 300  # 5 minutes
    BATCH_SIZE = 20  # docs per scan cycle

    def __init__(self):
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._db = None
        self._moderation = None

    def _get_db(self):
        """Lazy-load Firestore client."""
        if self._db is None:
            try:
                from firebase_admin_setup import get_firestore_db
                self._db = get_firestore_db()
            except Exception as e:
                logger.warning(f"Firestore not available for moderation agent: {e}")
        return self._db

    def _get_moderation(self):
        """Lazy-load moderation service."""
        if self._moderation is None:
            from services.moderation import moderation_service
            self._moderation = moderation_service
        return self._moderation

    async def start(self):
        """Start the background scanning loop."""
        if self._running:
            logger.info("Moderation agent already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._scan_loop())
        logger.info("Moderation agent started (scanning every %ds)", self.SCAN_INTERVAL_SECONDS)

    async def stop(self):
        """Stop the background scanning loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Moderation agent stopped")

    async def _scan_loop(self):
        """Main loop — scan, sleep, repeat. Delays first run to avoid API burst at startup."""
        if FIRST_RUN_DELAY_SECONDS > 0:
            logger.info(
                "Moderation agent: delaying first scan by %ds to avoid startup API burst",
                FIRST_RUN_DELAY_SECONDS,
            )
            await asyncio.sleep(FIRST_RUN_DELAY_SECONDS)
        while self._running:
            try:
                await self._run_scan()
            except Exception as e:
                logger.error(f"Moderation scan error: {e}", exc_info=True)

            await asyncio.sleep(self.SCAN_INTERVAL_SECONDS)

    async def _run_scan(self):
        """Run one scan cycle: check recent approved content."""
        db = self._get_db()
        if not db:
            return

        mod = self._get_moderation()
        removed_count = 0

        # Scan discussions approved in the last hour that haven't been AI-checked
        removed_count += await self._scan_collection(
            db, mod, "discussions", "title", "content"
        )

        # Scan replies
        removed_count += await self._scan_collection(
            db, mod, "replies", None, "content"
        )

        if removed_count > 0:
            logger.info(f"Moderation agent removed {removed_count} items this cycle")

    async def _scan_collection(self, db, mod, collection_name, title_field, content_field):
        """Scan a Firestore collection for violations."""
        removed = 0
        try:
            cutoff = datetime.utcnow() - timedelta(hours=24)

            # Query approved content that hasn't been AI-scanned yet
            query = (
                db.collection(collection_name)
                .where(
                    filter=BaseCompositeFilter(
                        "AND",
                        [
                            FieldFilter("moderation_status", "==", "approved"),
                            FieldFilter("ai_moderated", "==", False),
                        ],
                    )
                )
                .limit(self.BATCH_SIZE)
            )

            docs = query.stream()

            for doc in docs:
                data = doc.to_dict()
                doc_id = doc.id

                # Build text to check
                parts = []
                if title_field and data.get(title_field):
                    parts.append(data[title_field])
                if data.get(content_field):
                    parts.append(data[content_field])
                text = "\n".join(parts)

                if not text.strip():
                    # Mark as checked, nothing to scan
                    doc.reference.update({"ai_moderated": True})
                    continue

                # Run AI moderation (this is sync — run in executor to not block)
                result = await asyncio.get_event_loop().run_in_executor(
                    None, lambda t=text: mod.check_content(t, deep=True)
                )

                if not result.is_compliant:
                    # === AUTO-REMOVE ===
                    doc.reference.update({
                        "moderation_status": "removed",
                        "moderation_note": "; ".join(result.issues),
                        "moderation_layer": result.moderation_layer,
                        "ai_moderated": True,
                        "removed_at": datetime.utcnow().isoformat(),
                    })

                    # Create notification for the author
                    author_id = data.get("author_id", data.get("user_id"))
                    if author_id:
                        self._notify_author(
                            db, author_id, doc_id, collection_name,
                            result.issues, result.suggestions,
                            data.get("title", data.get("content", "")[:60])
                        )

                    removed += 1
                    logger.info(
                        f"Auto-removed {collection_name}/{doc_id}: {result.issues}"
                    )
                else:
                    # Mark as AI-checked so we don't re-scan
                    doc.reference.update({"ai_moderated": True})

        except Exception as e:
            # If the query fails (e.g. ai_moderated field doesn't exist yet),
            # fall back to scanning without the filter
            if "no matching index" in str(e).lower() or "requires an index" in str(e).lower():
                logger.warning(
                    f"Firestore index needed for {collection_name} moderation query. "
                    f"Falling back to unfiltered scan."
                )
                removed += await self._scan_collection_fallback(
                    db, mod, collection_name, title_field, content_field
                )
            else:
                logger.error(f"Error scanning {collection_name}: {e}")

        return removed

    async def _scan_collection_fallback(self, db, mod, collection_name, title_field, content_field):
        """Fallback scan without composite index — just checks approved docs."""
        removed = 0
        try:
            query = (
                db.collection(collection_name)
                .where(filter=FieldFilter("moderation_status", "==", "approved"))
                .limit(self.BATCH_SIZE)
            )
            docs = query.stream()

            for doc in docs:
                data = doc.to_dict()

                # Skip already AI-moderated
                if data.get("ai_moderated"):
                    continue

                doc_id = doc.id
                parts = []
                if title_field and data.get(title_field):
                    parts.append(data[title_field])
                if data.get(content_field):
                    parts.append(data[content_field])
                text = "\n".join(parts)

                if not text.strip():
                    doc.reference.update({"ai_moderated": True})
                    continue

                result = await asyncio.get_event_loop().run_in_executor(
                    None, lambda t=text: mod.check_content(t, deep=True)
                )

                if not result.is_compliant:
                    doc.reference.update({
                        "moderation_status": "removed",
                        "moderation_note": "; ".join(result.issues),
                        "moderation_layer": result.moderation_layer,
                        "ai_moderated": True,
                        "removed_at": datetime.utcnow().isoformat(),
                    })

                    author_id = data.get("author_id", data.get("user_id"))
                    if author_id:
                        self._notify_author(
                            db, author_id, doc_id, collection_name,
                            result.issues, result.suggestions,
                            data.get("title", data.get("content", "")[:60])
                        )
                    removed += 1
                    logger.info(f"Auto-removed {collection_name}/{doc_id}: {result.issues}")
                else:
                    doc.reference.update({"ai_moderated": True})

        except Exception as e:
            logger.error(f"Fallback scan error for {collection_name}: {e}")

        return removed

    def _notify_author(self, db, author_id, content_id, content_type,
                       issues, suggestions, content_preview):
        """Create a notification in Firestore telling the author why their post was removed."""
        try:
            notification = {
                "user_id": str(author_id),
                "type": "moderation_removal",
                "title": "Your post was removed",
                "message": (
                    f"Your {content_type.rstrip('s')} was automatically removed because it "
                    f"doesn't match our community guidelines.\n\n"
                    f"Reason: {'; '.join(issues)}\n\n"
                    f"How to fix: {'; '.join(suggestions) if suggestions else 'Rephrase without giving direct financial advice.'}"
                ),
                "content_id": content_id,
                "content_type": content_type,
                "content_preview": content_preview[:100],
                "issues": issues,
                "suggestions": suggestions,
                "read": False,
                "created_at": datetime.utcnow().isoformat(),
            }
            db.collection("notifications").add(notification)
        except Exception as e:
            logger.error(f"Failed to create moderation notification: {e}")

    async def scan_single(self, content_id: str, collection: str = "discussions") -> dict:
        """
        Manually trigger a scan on a single document.
        Returns the moderation result.
        """
        db = self._get_db()
        mod = self._get_moderation()

        if not db:
            return {"error": "Firestore not available"}

        doc = db.collection(collection).document(content_id).get()
        if not doc.exists:
            return {"error": f"{collection}/{content_id} not found"}

        data = doc.to_dict()
        parts = []
        if data.get("title"):
            parts.append(data["title"])
        if data.get("content"):
            parts.append(data["content"])
        text = "\n".join(parts)

        result = mod.check_content(text, deep=True)

        if not result.is_compliant:
            doc.reference.update({
                "moderation_status": "removed",
                "moderation_note": "; ".join(result.issues),
                "moderation_layer": result.moderation_layer,
                "ai_moderated": True,
                "removed_at": datetime.utcnow().isoformat(),
            })

            author_id = data.get("author_id", data.get("user_id"))
            if author_id:
                self._notify_author(
                    db, author_id, content_id, collection,
                    result.issues, result.suggestions,
                    data.get("title", data.get("content", "")[:60])
                )

        else:
            doc.reference.update({"ai_moderated": True})

        return {
            "content_id": content_id,
            "collection": collection,
            "is_compliant": result.is_compliant,
            "issues": result.issues,
            "suggestions": result.suggestions,
            "flagged_phrases": result.flagged_phrases,
            "action": "removed" if not result.is_compliant else "approved",
            "moderation_layer": result.moderation_layer,
        }


# Singleton
moderation_agent = ModerationAgent()
