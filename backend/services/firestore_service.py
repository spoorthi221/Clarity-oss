"""
Firestore Service Layer
Handles all Firestore database operations for Clarity MVP features
"""

from firebase_admin import firestore
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

from firebase_admin_setup import get_firestore_db, Collections
from models.user import UserRootDoc, UserProfileDoc

logger = logging.getLogger(__name__)


class FirestoreService:
    """Service for Firestore operations"""

    def __init__(self):
        self.db = get_firestore_db()

    # ============================================================================
    # DUMB QUESTIONS OPERATIONS
    # ============================================================================

    def seed_dumb_questions(self, questions: List[Dict]):
        """Seed dumb questions into Firestore"""
        try:
            batch = self.db.batch()
            for question in questions:
                doc_ref = self.db.collection(Collections.DUMB_QUESTIONS).document(question['id'])
                batch.set(doc_ref, {
                    **question,
                    'views': 0,
                    'shares': 0,
                    'created_at': firestore.SERVER_TIMESTAMP,
                    'updated_at': firestore.SERVER_TIMESTAMP
                })
            batch.commit()
            logger.info(f"✅ Seeded {len(questions)} dumb questions")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to seed questions: {str(e)}")
            return False

    def get_all_dumb_questions(self, category: Optional[str] = None) -> List[Dict]:
        """Get all dumb questions, optionally filtered by category"""
        try:
            query = self.db.collection(Collections.DUMB_QUESTIONS)

            if category:
                query = query.where('category', '==', category)

            docs = query.stream()
            questions = [doc.to_dict() for doc in docs]

            logger.info(f"📚 Retrieved {len(questions)} questions")
            return questions

        except Exception as e:
            logger.error(f"❌ Failed to get questions: {str(e)}")
            return []

    def get_dumb_question_by_id(self, question_id: str) -> Optional[Dict]:
        """Get a specific dumb question by ID"""
        try:
            doc = self.db.collection(Collections.DUMB_QUESTIONS).document(question_id).get()

            if doc.exists:
                return doc.to_dict()
            return None

        except Exception as e:
            logger.error(f"❌ Failed to get question {question_id}: {str(e)}")
            return None

    def increment_question_view(self, question_id: str, user_id: Optional[str] = None):
        """Increment view count for a question and log the view"""
        try:
            # Increment view count
            doc_ref = self.db.collection(Collections.DUMB_QUESTIONS).document(question_id)
            doc_ref.update({'views': firestore.Increment(1)})

            # Log the view
            if user_id:
                view_data = {
                    'question_id': question_id,
                    'user_id': user_id,
                    'viewed_at': firestore.SERVER_TIMESTAMP
                }
                self.db.collection(Collections.QUESTION_VIEWS).add(view_data)

            logger.info(f"👁️ Question {question_id} viewed")

        except Exception as e:
            logger.error(f"❌ Failed to log view: {str(e)}")

    def increment_question_share(self, question_id: str, platform: str):
        """Increment share count for a question"""
        try:
            doc_ref = self.db.collection(Collections.DUMB_QUESTIONS).document(question_id)
            doc_ref.update({
                'shares': firestore.Increment(1),
                f'shares_{platform}': firestore.Increment(1)
            })

            logger.info(f"📤 Question {question_id} shared on {platform}")

        except Exception as e:
            logger.error(f"❌ Failed to log share: {str(e)}")

    def get_popular_questions(self, limit: int = 10) -> List[Dict]:
        """Get most viewed questions"""
        try:
            docs = self.db.collection(Collections.DUMB_QUESTIONS) \
                .order_by('views', direction=firestore.Query.DESCENDING) \
                .limit(limit) \
                .stream()

            questions = [doc.to_dict() for doc in docs]
            logger.info(f"🔥 Retrieved {len(questions)} popular questions")
            return questions

        except Exception as e:
            logger.error(f"❌ Failed to get popular questions: {str(e)}")
            return []

    # ============================================================================
    # HISTORICAL PATTERNS OPERATIONS
    # ============================================================================

    def seed_historical_patterns(self, patterns: List[Dict]):
        """Seed historical patterns into Firestore"""
        try:
            batch = self.db.batch()
            for pattern in patterns:
                doc_ref = self.db.collection(Collections.HISTORICAL_PATTERNS).document(pattern['id'])
                batch.set(doc_ref, {
                    **pattern,
                    'created_at': firestore.SERVER_TIMESTAMP,
                    'search_count': 0
                })
            batch.commit()
            logger.info(f"✅ Seeded {len(patterns)} historical patterns")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to seed patterns: {str(e)}")
            return False

    def get_all_historical_patterns(self) -> List[Dict]:
        """Get all historical patterns"""
        try:
            docs = self.db.collection(Collections.HISTORICAL_PATTERNS).stream()
            patterns = [doc.to_dict() for doc in docs]

            logger.info(f"📊 Retrieved {len(patterns)} historical patterns")
            return patterns

        except Exception as e:
            logger.error(f"❌ Failed to get patterns: {str(e)}")
            return []

    def log_pattern_search(self, query: str, patterns_found: int, user_id: Optional[str] = None):
        """Log a pattern search query"""
        try:
            search_data = {
                'query': query,
                'patterns_found': patterns_found,
                'user_id': user_id,
                'searched_at': firestore.SERVER_TIMESTAMP
            }
            self.db.collection(Collections.PATTERN_SEARCHES).add(search_data)

            logger.info(f"🔍 Pattern search logged: '{query}' ({patterns_found} results)")

        except Exception as e:
            logger.error(f"❌ Failed to log pattern search: {str(e)}")

    # ============================================================================
    # USER PORTFOLIO OPERATIONS
    # ============================================================================

    def save_user_portfolio(self, user_id: str, holdings: List[Dict]) -> bool:
        """Save or update user's portfolio at users/{uid}/portfolio/main."""
        try:
            portfolio_data = {
                'user_id': user_id,
                'holdings': holdings,
                'total_percentage': sum(h.get('percentage', 0) for h in holdings),
                'updated_at': firestore.SERVER_TIMESTAMP,
                'created_at': firestore.SERVER_TIMESTAMP
            }

            Collections.user_portfolio_ref(self.db, user_id).set(
                portfolio_data,
                merge=True  # Update if exists, create if not
            )

            logger.info(f"💼 Portfolio saved for user {user_id} ({len(holdings)} holdings)")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to save portfolio: {str(e)}")
            return False

    def get_user_portfolio(self, user_id: str) -> Optional[Dict]:
        """Get user's portfolio from users/{uid}/portfolio/main."""
        try:
            doc = Collections.user_portfolio_ref(self.db, user_id).get()

            if doc.exists:
                return doc.to_dict()
            return None

        except Exception as e:
            logger.error(f"❌ Failed to get portfolio: {str(e)}")
            return None

    def delete_user_portfolio(self, user_id: str) -> bool:
        """Delete user's portfolio from users/{uid}/portfolio/main."""
        try:
            Collections.user_portfolio_ref(self.db, user_id).delete()
            logger.info(f"🗑️ Portfolio deleted for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to delete portfolio: {str(e)}")
            return False

    def log_portfolio_analysis(self, user_id: str, event_description: str,
                               impact_summary: str, holdings_count: int):
        """Log a portfolio analysis request"""
        try:
            analysis_data = {
                'user_id': user_id,
                'event_description': event_description,
                'impact_summary': impact_summary,
                'holdings_count': holdings_count,
                'analyzed_at': firestore.SERVER_TIMESTAMP
            }
            self.db.collection(Collections.PORTFOLIO_ANALYSES).add(analysis_data)

            logger.info(f"📊 Portfolio analysis logged for user {user_id}")

        except Exception as e:
            logger.error(f"❌ Failed to log analysis: {str(e)}")

    # ============================================================================
    # CHAT & MESSAGES OPERATIONS
    # ============================================================================

    def create_chat_session(self, user_id: str, session_data: Dict) -> str:
        """Create a new chat session (auto-generated id) under users/{uid}/chat_sessions."""
        try:
            session = {
                'user_id': user_id,
                **session_data,
                'created_at': firestore.SERVER_TIMESTAMP,
                'updated_at': firestore.SERVER_TIMESTAMP
            }

            doc_ref = Collections.user_chat_sessions_ref(self.db, user_id).add(session)
            logger.info(f"💬 Chat session created: {doc_ref[1].id}")
            return doc_ref[1].id

        except Exception as e:
            logger.error(f"❌ Failed to create chat session: {str(e)}")
            return ""

    def ensure_chat_session(self, session_id: str, user_id: str, title: str = "Chat") -> str:
        """Ensure a chat session exists with the given id (e.g. from frontend). Creates it if missing.
        Now uses users/{uid}/chat_sessions/{sid}."""
        try:
            doc_ref = Collections.user_chat_sessions_ref(self.db, user_id).document(session_id)
            existing_doc = doc_ref.get()
            if existing_doc.exists:
                existing_user_id = (existing_doc.to_dict() or {}).get("user_id")
                if existing_user_id != user_id:
                    logger.warning(
                        f"🚫 Rejected chat session write for user {user_id} on session {session_id} owned by {existing_user_id}"
                    )
                    return ""
                return session_id
            else:
                doc_ref.set({
                    'user_id': user_id,
                    'title': title,
                    'message_count': 0,
                    'created_at': firestore.SERVER_TIMESTAMP,
                    'updated_at': firestore.SERVER_TIMESTAMP,
                })
                logger.info(f"💬 Chat session ensured: {session_id}")
            return session_id
        except Exception as e:
            logger.error(f"❌ Failed to ensure chat session: {str(e)}")
            return ""

    def add_chat_message(self, user_id: Optional[str], session_id: str, message: Dict):
        """Add a message to a chat session.
        Now stores messages under users/{uid}/chat_sessions/{sid}/messages.
        user_id is required for the new subcollection path."""
        if not user_id:
            logger.warning("add_chat_message called without user_id — falling back to legacy path")
            # Legacy fallback
            self.db.collection(Collections.CHAT_MESSAGES).add({
                'session_id': session_id, **message,
                'created_at': firestore.SERVER_TIMESTAMP
            })
            self.db.collection(Collections.CHAT_SESSIONS).document(session_id).update({
                'updated_at': firestore.SERVER_TIMESTAMP,
                'message_count': firestore.Increment(1)
            })
            return
        try:
            message_data = {
                'session_id': session_id,
                **message,
                'created_at': firestore.SERVER_TIMESTAMP
            }

            Collections.user_chat_messages_ref(self.db, user_id, session_id).add(message_data)

            # Update session timestamp
            Collections.user_chat_sessions_ref(self.db, user_id).document(session_id).update({
                'updated_at': firestore.SERVER_TIMESTAMP,
                'message_count': firestore.Increment(1)
            })

            logger.info(f"💬 Message added to session {session_id}")

        except Exception as e:
            logger.error(f"❌ Failed to add message: {str(e)}")

    def get_chat_messages(self, user_id: Optional[str], session_id: str, limit: int = 50) -> List[Dict]:
        """Get messages for a chat session.
        Now reads from users/{uid}/chat_sessions/{sid}/messages.
        user_id is required for the new subcollection path."""
        if not user_id:
            logger.warning("get_chat_messages called without user_id — falling back to legacy path")
            try:
                docs = self.db.collection(Collections.CHAT_MESSAGES) \
                    .where('session_id', '==', session_id) \
                    .order_by('created_at') \
                    .limit(limit) \
                    .stream()
                messages = []
                for doc in docs:
                    msg = doc.to_dict()
                    msg['id'] = doc.id
                    messages.append(msg)
                return messages
            except Exception:
                return []
        try:
            docs = Collections.user_chat_messages_ref(self.db, user_id, session_id) \
                .order_by('created_at') \
                .limit(limit) \
                .stream()

            messages = []
            for doc in docs:
                msg = doc.to_dict()
                msg['id'] = doc.id
                messages.append(msg)
            logger.info(f"💬 Retrieved {len(messages)} messages for session {session_id}")
            return messages

        except Exception as e:
            logger.error(f"❌ Failed to get messages: {str(e)}")
            return []

    def list_chat_sessions(self, user_id: str) -> List[Dict]:
        """List all chat sessions for a user, ordered by updated_at descending.
        Now reads from users/{uid}/chat_sessions (no where filter needed)."""
        try:
            docs = Collections.user_chat_sessions_ref(self.db, user_id) \
                .order_by('updated_at', direction=firestore.Query.DESCENDING) \
                .stream()

            sessions = []
            for doc in docs:
                session = doc.to_dict()
                session['id'] = doc.id
                sessions.append(session)
            logger.info(f"💬 Listed {len(sessions)} chat sessions for user {user_id}")
            return sessions

        except Exception as e:
            logger.error(f"❌ Failed to list chat sessions: {str(e)}")
            return []

    def get_chat_session(self, user_id: Optional[str], session_id: str) -> Optional[Dict]:
        """Get a single chat session by ID.
        Now reads from users/{uid}/chat_sessions/{sid} when user_id is provided."""
        if not user_id:
            logger.warning("get_chat_session called without user_id — falling back to legacy path")
            try:
                doc = self.db.collection(Collections.CHAT_SESSIONS).document(session_id).get()
                if doc.exists:
                    session = doc.to_dict()
                    session['id'] = doc.id
                    return session
                return None
            except Exception as e:
                logger.error(f"❌ Failed to get chat session {session_id}: {str(e)}")
                return None
        try:
            doc = Collections.user_chat_sessions_ref(self.db, user_id).document(session_id).get()
            if doc.exists:
                session = doc.to_dict()
                session['id'] = doc.id
                return session
            return None
        except Exception as e:
            logger.error(f"❌ Failed to get chat session {session_id}: {str(e)}")
            return None

    def update_chat_session(self, user_id: Optional[str], session_id: str, update_data: Dict) -> bool:
        """Update a chat session's fields.
        Uses user-scoped path when user_id is provided."""
        try:
            if user_id:
                doc_ref = Collections.user_chat_sessions_ref(self.db, user_id).document(session_id)
            else:
                logger.warning("update_chat_session called without user_id — falling back to legacy path")
                doc_ref = self.db.collection(Collections.CHAT_SESSIONS).document(session_id)
            doc_ref.update({
                **update_data,
                'updated_at': firestore.SERVER_TIMESTAMP,
            })
            logger.info(f"💬 Chat session updated: {session_id}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to update chat session {session_id}: {str(e)}")
            return False

    def delete_chat_session(self, user_id: Optional[str], session_id: str) -> bool:
        """Delete a chat session and all its messages.
        Messages are now a subcollection of the session doc when user_id is provided."""
        if not user_id:
            logger.warning("delete_chat_session called without user_id — falling back to legacy path")
            try:
                messages = self.db.collection(Collections.CHAT_MESSAGES) \
                    .where('session_id', '==', session_id) \
                    .stream()
                batch = self.db.batch()
                count = 0
                for msg_doc in messages:
                    batch.delete(msg_doc.reference)
                    count += 1
                    if count % 450 == 0:
                        batch.commit()
                        batch = self.db.batch()
                batch.delete(self.db.collection(Collections.CHAT_SESSIONS).document(session_id))
                batch.commit()
                return True
            except Exception as e:
                logger.error(f"❌ Failed to delete chat session {session_id}: {str(e)}")
                return False
        try:
            # Delete all messages in the subcollection
            messages = Collections.user_chat_messages_ref(self.db, user_id, session_id).stream()

            batch = self.db.batch()
            count = 0
            for msg_doc in messages:
                batch.delete(msg_doc.reference)
                count += 1
                # Firestore batches are limited to 500 operations
                if count % 450 == 0:
                    batch.commit()
                    batch = self.db.batch()

            # Delete the session document
            batch.delete(Collections.user_chat_sessions_ref(self.db, user_id).document(session_id))
            batch.commit()

            logger.info(f"🗑️ Deleted chat session {session_id} and {count} messages")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to delete chat session {session_id}: {str(e)}")
            return False

    # ============================================================================
    # USER MANAGEMENT OPERATIONS
    # ============================================================================

    def create_user(self, email: str, name: str, phone: str, password: str,
                    investor_type: str, interests: List[str], is_verified: bool = False,
                    firebase_uid: str = "") -> str:
        """
        Create a new user. Root doc in users collection; profile in subcollection.

        Args:
            email: User email
            name: User name
            phone: Phone number
            password: User password (should be hashed in production)
            investor_type: Investor type
            interests: List of investment interests
            is_verified: Whether email is verified

        Returns:
            User ID
        """
        try:
            root_data = UserRootDoc(email=email, created_at=firestore.SERVER_TIMESTAMP)
            root_dict = root_data.model_dump()
            root_dict["created_at"] = firestore.SERVER_TIMESTAMP
            root_dict["name"] = name
            root_dict["phone"] = phone
            root_dict["investor_type"] = investor_type
            root_dict["photoUrl"] = None
            root_dict["onboardingCompleted"] = False
            if firebase_uid:
                root_dict["firebase_uid"] = firebase_uid

            doc_ref = self.db.collection(Collections.USERS).add(root_dict)
            user_id = doc_ref[1].id

            profile_data = UserProfileDoc(
                name=name,
                phone=phone,
                password=password,
                investor_type=investor_type,
                interests=interests,
                is_verified=is_verified,
                updated_at=firestore.SERVER_TIMESTAMP,
                last_login=None,
            )
            profile_dict = profile_data.model_dump()
            profile_dict["updated_at"] = firestore.SERVER_TIMESTAMP
            profile_dict["last_login"] = None

            profile_ref = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection(Collections.USER_PROFILE_SUBCOLLECTION)
                .document(Collections.USER_PROFILE_DOC_ID)
            )
            profile_ref.set(profile_dict)

            logger.info(f"✅ User created: {email} ({user_id})")
            return user_id

        except Exception as e:
            logger.error(f"❌ Failed to create user: {str(e)}")
            return ""

    def get_user(self, user_id: str) -> Optional[Dict]:
        """Get user by ID (root + profile from subcollection)."""
        try:
            root_doc = self.db.collection(Collections.USERS).document(user_id).get()
            if not root_doc.exists:
                return None

            profile_ref = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection(Collections.USER_PROFILE_SUBCOLLECTION)
                .document(Collections.USER_PROFILE_DOC_ID)
            )
            profile_doc = profile_ref.get()
            if not profile_doc.exists:
                return None

            root = root_doc.to_dict() or {}
            profile = profile_doc.to_dict() or {}
            return {"id": user_id, **root, **profile}

        except Exception as e:
            logger.error(f"❌ Failed to get user {user_id}: {str(e)}")
            return None

    def get_user_by_email(self, email: str) -> Optional[Dict]:
        """Get user by email (query root, then load profile subcollection)."""
        try:
            docs = (
                self.db.collection(Collections.USERS)
                .where("email", "==", email)
                .limit(1)
                .stream()
            )
            for doc in docs:
                return self.get_user(doc.id)
            return None

        except Exception as e:
            logger.error(f"❌ Failed to get user by email {email}: {str(e)}")
            return None

    def get_user_by_firebase_uid(self, firebase_uid: str) -> Optional[Dict]:
        """Get user by Firebase Auth UID (resolves Firebase UID → Firestore doc ID)."""
        try:
            docs = (
                self.db.collection(Collections.USERS)
                .where("firebase_uid", "==", firebase_uid)
                .limit(1)
                .stream()
            )
            for doc in docs:
                data = doc.to_dict() or {}
                data["id"] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"❌ Failed to get user by firebase_uid {firebase_uid}: {str(e)}")
            return None

    def update_user(self, user_id: str, update_data: Dict) -> bool:
        """Update user data (writes to profile subcollection)."""
        try:
            profile_ref = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection(Collections.USER_PROFILE_SUBCOLLECTION)
                .document(Collections.USER_PROFILE_DOC_ID)
            )
            profile_ref.update({
                **update_data,
                "updated_at": firestore.SERVER_TIMESTAMP,
            })

            logger.info(f"✅ User updated: {user_id}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to update user {user_id}: {str(e)}")
            return False

    def log_user_login(self, user_id: str) -> bool:
        """Log user login (update profile subcollection)."""
        try:
            profile_ref = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection(Collections.USER_PROFILE_SUBCOLLECTION)
                .document(Collections.USER_PROFILE_DOC_ID)
            )
            profile_ref.update({"last_login": firestore.SERVER_TIMESTAMP})
            return True

        except Exception as e:
            logger.error(f"❌ Failed to log login: {str(e)}")
            return False

    # ============================================================================
    # GUARDRAIL EVENT LOGGING
    # ============================================================================

    def log_guardrail_event(self, session_id: Optional[str], user_id: Optional[str],
                            user_message: str, input_result: str, input_label: Optional[str],
                            output_metrics: Dict) -> None:
        """Log a guardrail event for analytics. Fire-and-forget — never breaks chat."""
        try:
            doc = {
                "session_id": session_id,
                "user_id": user_id,
                "user_message_prefix": user_message[:100],
                "input_guardrail": input_result,
                "input_trigger": input_label,
                "greeting_stripped": output_metrics.get("greeting_stripped", False),
                "emojis_removed_count": output_metrics.get("emojis_removed_count", 0),
                "guarantee_phrases_removed": output_metrics.get("guarantee_phrases_removed", []),
                "style_phrases_removed": output_metrics.get("style_phrases_removed", []),
                "llm_disclaimer_stripped": output_metrics.get("llm_disclaimer_stripped", False),
                "disclaimer_type": output_metrics.get("disclaimer_type"),
                "created_at": firestore.SERVER_TIMESTAMP,
            }
            self.db.collection(Collections.GUARDRAIL_EVENTS).add(doc)
            logger.info(f"📊 Guardrail event logged for session {session_id}")
        except Exception as e:
            logger.warning(f"Failed to log guardrail event: {e}")

    # ============================================================================
    # ANALYTICS & INSIGHTS
    # ============================================================================

    def get_analytics_summary(self) -> Dict:
        """Get overall analytics summary"""
        try:
            summary = {}

            # Question views
            question_docs = self.db.collection(Collections.DUMB_QUESTIONS).stream()
            total_views = sum(doc.to_dict().get('views', 0) for doc in question_docs)
            summary['total_question_views'] = total_views

            # Pattern searches
            pattern_docs = self.db.collection(Collections.PATTERN_SEARCHES).stream()
            summary['total_pattern_searches'] = sum(1 for _ in pattern_docs)

            # Portfolios (now user-scoped subcollections — use collection group query)
            try:
                portfolio_docs = self.db.collection_group("portfolio").stream()
                summary['total_portfolios'] = sum(1 for _ in portfolio_docs)
            except Exception:
                summary['total_portfolios'] = 0

            # Portfolio analyses
            analysis_docs = self.db.collection(Collections.PORTFOLIO_ANALYSES).stream()
            summary['total_portfolio_analyses'] = sum(1 for _ in analysis_docs)

            logger.info(f"📊 Analytics summary generated")
            return summary

        except Exception as e:
            logger.error(f"❌ Failed to get analytics: {str(e)}")
            return {}


    # ============================================================================
    # USER ROOT & SETTINGS OPERATIONS
    # ============================================================================

    def get_user_root(self, user_id: str) -> Optional[Dict]:
        """Get the root document for a user (users/{uid})."""
        try:
            doc = self.db.collection(Collections.USERS).document(user_id).get()
            if doc.exists:
                return doc.to_dict()
            return None
        except Exception as e:
            logger.error(f"Failed to get user root {user_id}: {e}")
            return None

    def update_user_root(self, user_id: str, data: Dict) -> bool:
        """Update fields on the user root document (users/{uid})."""
        try:
            self.db.collection(Collections.USERS).document(user_id).set(
                {**data, "updated_at": firestore.SERVER_TIMESTAMP},
                merge=True,
            )
            return True
        except Exception as e:
            logger.error(f"Failed to update user root {user_id}: {e}")
            return False

    def get_user_settings(self, user_id: str) -> Optional[Dict]:
        """Get user app settings from users/{uid}/settings/app."""
        try:
            doc = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection("settings")
                .document("app")
                .get()
            )
            if doc.exists:
                return doc.to_dict()
            return None
        except Exception as e:
            logger.error(f"Failed to get user settings {user_id}: {e}")
            return None

    def update_user_settings(self, user_id: str, data: Dict) -> bool:
        """Save user app settings to users/{uid}/settings/app."""
        try:
            (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection("settings")
                .document("app")
                .set(
                    {**data, "updated_at": firestore.SERVER_TIMESTAMP},
                    merge=True,
                )
            )
            return True
        except Exception as e:
            logger.error(f"Failed to update user settings {user_id}: {e}")
            return False

    # ============================================================================
    # LEARNING & EDUCATION OPERATIONS
    # ============================================================================

    def update_learning_progress(self, user_id: str, video_id: str, 
                               timestamp_seconds: int, total_duration: int,
                               completed: bool = False, video_meta: Dict = None) -> bool:
        """
        Update user's progress on a specific video.
        Stores in users/{user_id}/learning_progress/{video_id}
        """
        try:
            # We store progress in a subcollection under the user
            # This makes it easy to fetch "all in-progress videos for this user"
            progress_ref = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection(Collections.LEARNING_PROGRESS)
                .document(video_id)
            )
            
            data = {
                'video_id': video_id,
                'user_id': user_id,
                'timestamp': timestamp_seconds,
                'total_duration': total_duration,
                'completed': completed,
                'last_watched': firestore.SERVER_TIMESTAMP,
            }
            
            if video_meta:
                 data.update({
                     'title': video_meta.get('title', ''),
                     'thumbnail': video_meta.get('thumbnail', ''),
                     'channel': video_meta.get('channelTitle', '')
                 })
            
            progress_ref.set(data, merge=True)
            logger.info(f"📚 Updated learning progress for user {user_id}: {video_id} @ {timestamp_seconds}s")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to update learning progress: {str(e)}")
            return False

    def get_user_learning_progress(self, user_id: str, limit: int = 10) -> List[Dict]:
        """Get user's learning history, sorted by most recently watched"""
        try:
            docs = (
                self.db.collection(Collections.USERS)
                .document(user_id)
                .collection(Collections.LEARNING_PROGRESS)
                .order_by('last_watched', direction=firestore.Query.DESCENDING)
                .limit(limit)
                .stream()
            )
            
            history = [doc.to_dict() for doc in docs]
            logger.info(f"📚 Retrieved {len(history)} learning items for user {user_id}")
            return history
            
        except Exception as e:
            logger.error(f"❌ Failed to get learning progress: {str(e)}")
            return []


# Singleton instance
firestore_service = FirestoreService()
