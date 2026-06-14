"""
Firebase Admin SDK Setup for Clarity Backend
Handles Firestore database operations
"""

import firebase_admin
from firebase_admin import credentials, firestore
from typing import Optional
import os
import logging

logger = logging.getLogger(__name__)

# Global Firestore client
_db: Optional[firestore.client] = None


def initialize_firebase():
    """Initialize Firebase Admin SDK with service account credentials"""
    global _db

    if _db is not None:
        logger.info("Firebase already initialized")
        return _db

    try:
        # Get credentials from environment
        project_id = os.getenv("FIREBASE_PROJECT_ID")
        private_key = os.getenv("FIREBASE_PRIVATE_KEY")
        client_email = os.getenv("FIREBASE_CLIENT_EMAIL")

        if not all([project_id, private_key, client_email]):
            raise ValueError("Missing Firebase credentials in environment variables")

        # Create credentials object
        cred_dict = {
            "type": "service_account",
            "project_id": project_id,
            "private_key": private_key.replace('\\n', '\n'),  # Fix newlines
            "client_email": client_email,
            "token_uri": "https://oauth2.googleapis.com/token"
        }

        cred = credentials.Certificate(cred_dict)

        options = {}
        storage_bucket = os.getenv("FIREBASE_STORAGE_BUCKET")
        if storage_bucket:
            options["storageBucket"] = storage_bucket

        # Initialize app
        firebase_admin.initialize_app(cred, options)

        # Get Firestore client
        _db = firestore.client()

        logger.info(f"✅ Firebase initialized successfully - Project: {project_id}")
        return _db

    except Exception as e:
        logger.error(f"❌ Failed to initialize Firebase: {str(e)}")
        raise


def get_firestore_db() -> firestore.client:
    """Get Firestore database client"""
    global _db

    if _db is None:
        _db = initialize_firebase()

    return _db


# Collection names (centralized)
# User-scoped data lives under users/{uid}/ subcollections for security + clean access.
class Collections:
    """Firestore collection and subcollection names."""

    # ── Auth & Users ──────────────────────────────────────────────
    USERS = "users"
    USER_PROFILE_SUBCOLLECTION = "profile"       # users/{uid}/profile/main
    USER_PROFILE_DOC_ID = "main"
    OTP_VERIFICATIONS = "otp_verifications"       # root (ephemeral, keyed by email)
    MAIL = "mail"                                   # root — Firebase Trigger Email extension watches this
    KITE_SESSIONS = "kite_sessions"               # root (broker sessions)

    # ── User-Scoped Subcollections (under users/{uid}/) ───────────
    # Chat
    USER_CHAT_SESSIONS = "chat_sessions"          # users/{uid}/chat_sessions/{sid}
    USER_CHAT_MESSAGES = "messages"               # users/{uid}/chat_sessions/{sid}/messages/{mid}

    # Portfolio
    USER_PORTFOLIO_SUBCOLLECTION = "portfolio"    # users/{uid}/portfolio/main
    USER_PORTFOLIO_DOC_ID = "main"

    # Workbench
    USER_WORKBENCH_SESSIONS = "workbench_sessions"  # users/{uid}/workbench_sessions/{id}

    # Notifications
    USER_NOTIFICATIONS = "notifications"          # users/{uid}/notifications/{id}

    # Reminders
    USER_REMINDERS = "reminders"                  # users/{uid}/reminders/{id}

    # Memory & Personalization
    USER_MEMORY_SUBCOLLECTION = "memory"          # users/{uid}/memory/main
    USER_MEMORY_DOC_ID = "main"

    # Vault (already user-scoped — no change)
    # users/{uid}/vault_documents, vault_collections, vault_meta, vault_cache

    # Gamification (already user-scoped — no change)
    # users/{uid}/gamification/profile, gamification_events

    # Settings (already user-scoped — no change)
    # users/{uid}/settings/app

    # Learning (already user-scoped — no change)
    # users/{uid}/learning_progress/{videoId}

    # ── Global Collections (analytics / content — not user-scoped) ─
    HISTORICAL_PATTERNS = "historical_patterns"
    PATTERN_SEARCHES = "pattern_searches"
    PORTFOLIO_ANALYSES = "portfolio_analyses"
    TRANSACTIONS = "transactions"
    DAILY_BRIEFS = "daily_briefs"
    SAVED_INSIGHTS = "saved_insights"
    GUARDRAIL_EVENTS = "guardrail_events"
    USER_ACTIONS = "user_actions"
    MEMORY_EMBEDDINGS = "memory_embeddings"

    # ── LEGACY (kept as aliases for migration, will be removed) ────
    CHAT_SESSIONS = "chat_sessions"               # DEPRECATED: use user subcollection
    CHAT_MESSAGES = "chat_messages"                # DEPRECATED: use user subcollection
    CONVERSATION_SESSIONS = "conversation_sessions"  # DEPRECATED: merged into chat_sessions
    CONVERSATION_MESSAGES = "conversation_messages"  # DEPRECATED: merged into chat_sessions
    WORKBENCH_SESSIONS = "workbench_sessions"     # DEPRECATED: use user subcollection
    NOTIFICATIONS = "notifications"               # DEPRECATED: use user subcollection
    USER_PORTFOLIOS = "user_portfolios"           # DEPRECATED: use user subcollection
    USER_MEMORY = "user_memory"                   # DEPRECATED: use memory subcollection

    # ── Helper Methods ─────────────────────────────────────────────
    @staticmethod
    def user_ref(db, uid: str):
        """Get the user root document reference."""
        return db.collection("users").document(uid)

    @staticmethod
    def user_chat_sessions_ref(db, uid: str):
        """Get users/{uid}/chat_sessions collection ref."""
        return db.collection("users").document(uid).collection("chat_sessions")

    @staticmethod
    def user_chat_messages_ref(db, uid: str, session_id: str):
        """Get users/{uid}/chat_sessions/{sid}/messages collection ref."""
        return (db.collection("users").document(uid)
                .collection("chat_sessions").document(session_id)
                .collection("messages"))

    @staticmethod
    def user_workbench_sessions_ref(db, uid: str):
        """Get users/{uid}/workbench_sessions collection ref."""
        return db.collection("users").document(uid).collection("workbench_sessions")

    @staticmethod
    def user_notifications_ref(db, uid: str):
        """Get users/{uid}/notifications collection ref."""
        return db.collection("users").document(uid).collection("notifications")

    @staticmethod
    def user_device_tokens_ref(db, uid: str):
        """Get users/{uid}/device_tokens collection ref (Expo push tokens)."""
        return db.collection("users").document(uid).collection("device_tokens")

    @staticmethod
    def user_reminders_ref(db, uid: str):
        """Get users/{uid}/reminders collection ref."""
        return db.collection("users").document(uid).collection("reminders")

    @staticmethod
    def user_portfolio_ref(db, uid: str):
        """Get users/{uid}/portfolio/main document ref."""
        return (db.collection("users").document(uid)
                .collection("portfolio").document("main"))
