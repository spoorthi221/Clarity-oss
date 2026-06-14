import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime, timezone, timedelta
from google.cloud import firestore

from firebase_admin_setup import get_firestore_db

logger = logging.getLogger(__name__)

class GamificationService:
    """Service to handle points, streaks, levels, and badges for user document uploads."""

    POINT_VALUES = {
        "cams_statement": 50,
        "demat_statement": 50,
        "broker_contract_note": 35,
        "insurance_policy": 40,
        "tax_return": 45,
        "form_16": 30,
        "bank_statement": 35,
        "property_document": 40,
        "identity_kyc": 20,
        "receipt": 10,
        "photo": 5,
        "generic": 10,
        "unknown": 5,
    }

    LEVELS = [
        {"key": "starter",    "name": "🌱 Starter",    "threshold": 0},
        {"key": "organized",  "name": "📂 Organized",  "threshold": 100},
        {"key": "proactive",  "name": "📊 Proactive",  "threshold": 500},
        {"key": "master",     "name": "🏅 Master",     "threshold": 1500},
        {"key": "guardian",   "name": "🛡️ Guardian",   "threshold": 5000},
    ]

    def __init__(self):
        self.db = get_firestore_db()

    # --- Core Point Calculation ---

    def _get_level(self, total_score: int) -> Dict[str, Any]:
        current_level = self.LEVELS[0]
        next_level_at = self.LEVELS[1]["threshold"]
        
        for i, level in enumerate(self.LEVELS):
            if total_score >= level["threshold"]:
                current_level = level
                if i + 1 < len(self.LEVELS):
                    next_level_at = self.LEVELS[i + 1]["threshold"]
                else:
                    next_level_at = None
        
        return {
            "level": current_level["key"],
            "levelName": current_level["name"],
            "nextLevelAt": next_level_at
        }

    def _calculate_streak(self, last_upload_date: Optional[str], today: str, current_streak: int) -> Tuple[int, int]:
        """Calculates new streak and bonus points. Dates should be 'YYYY-MM-DD'."""
        if not last_upload_date:
            return 1, 0  # First ever upload
            
        last_date = datetime.strptime(last_upload_date, "%Y-%m-%d").date()
        today_date = datetime.strptime(today, "%Y-%m-%d").date()
        diff = (today_date - last_date).days
        
        if diff == 0:
            return current_streak, 0  # Already uploaded today, keep streak, no extra daily bonus
        elif diff == 1:
            new_streak = current_streak + 1
            # Calculate streak bonus
            bonus = 0
            if 2 <= new_streak <= 3:
                bonus = 5
            elif 4 <= new_streak <= 6:
                bonus = 10
            elif new_streak >= 7:
                bonus = 20
                
            if new_streak == 30:
                bonus += 500
                
            return new_streak, bonus
        else:
            return 1, 0  # Streak broken

    def award_upload_points(self, uid: str, doc_id: str, document_type: str, file_type: str, collection_id: str) -> Dict[str, Any]:
        """Calculates points for a document upload and updates Firestore in a transaction."""
        doc_ref = self.db.collection('users').document(uid).collection('gamification').document('profile')
        events_coll = self.db.collection('users').document(uid).collection('gamification_events')
        
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        @firestore.transactional
        def _update_in_transaction(transaction, doc_ref):
            snapshot = doc_ref.get(transaction=transaction)
            
            data = snapshot.to_dict() if snapshot.exists else {
                "totalScore": 0, "uploadCount": 0, "currentStreak": 0, "longestStreak": 0,
                "lastUploadDate": None, "badges": [], "collectionScores": {}
            }

            # 1. Base points
            base_points = self.POINT_VALUES.get(document_type, self.POINT_VALUES["unknown"])
            
            # 2. Multipliers
            multiplier = 1.0
            is_first_upload = data["uploadCount"] == 0
            
            coll_data = data.get("collectionScores", {}).get(collection_id, {"docCount": 0})
            is_first_in_collection = coll_data["docCount"] == 0
            
            if is_first_upload:
                multiplier *= 2.0
            if is_first_in_collection:
                multiplier *= 1.5
            if file_type == "application/pdf":
                multiplier *= 1.2
                
            points_after_mult = int(base_points * multiplier)
            
            # 3. Streak Bonus
            new_streak, streak_bonus = self._calculate_streak(data.get("lastUploadDate"), today_str, data.get("currentStreak", 0))
            longest_streak = max(data.get("longestStreak", 0), new_streak)
            
            total_earned = points_after_mult + streak_bonus
            new_total = data.get("totalScore", 0) + total_earned
            
            # 4. Levels
            level_info = self._get_level(new_total)
            
            # 5. Badges (Checks)
            badges_earned = []
            existing_badges = [b["id"] for b in data.get("badges", [])]
            
            if is_first_upload and "first_upload" not in existing_badges:
                badges_earned.append({"id": "first_upload", "earnedAt": datetime.now(timezone.utc), "bonus": 50})
                
            if new_streak >= 7 and "7_day_streak" not in existing_badges:
                badges_earned.append({"id": "7_day_streak", "earnedAt": datetime.now(timezone.utc), "bonus": 100})
                
            if new_streak >= 30 and "30_day_streak" not in existing_badges:
                badges_earned.append({"id": "30_day_streak", "earnedAt": datetime.now(timezone.utc), "bonus": 500})
                
            # Complex Badges - Calculate based on user's current documents + this new one
            user_docs_ref = self.db.collection('users').document(uid).collection('vault_documents')
            # Fetch all user document types to check combinations
            existing_docs = [doc.to_dict().get("documentType") for doc in user_docs_ref.stream(transaction=transaction)]
            # Include the current document being processed
            all_doc_types = set(existing_docs + [document_type])
            
            if "verified_identity" not in existing_badges and "pan_card" in all_doc_types and "aadhaar_card" in all_doc_types:
                badges_earned.append({"id": "verified_identity", "earnedAt": datetime.now(timezone.utc), "bonus": 100})
                
            if "tax_ready" not in existing_badges and "tax_return" in all_doc_types and "form_16" in all_doc_types and "tds_certificate" in all_doc_types:
                badges_earned.append({"id": "tax_ready", "earnedAt": datetime.now(timezone.utc), "bonus": 200})
                
            if "fully_insured" not in existing_badges and "life_insurance" in all_doc_types and "health_insurance" in all_doc_types:
                badges_earned.append({"id": "fully_insured", "earnedAt": datetime.now(timezone.utc), "bonus": 150})
                
            if "homeowner" not in existing_badges and "property_document" in all_doc_types and "property_insurance" in all_doc_types:
                badges_earned.append({"id": "homeowner", "earnedAt": datetime.now(timezone.utc), "bonus": 150})
                
            if "financial_snapshot" not in existing_badges and "cams_statement" in all_doc_types and "demat_statement" in all_doc_types and "bank_statement" in all_doc_types:
                badges_earned.append({"id": "financial_snapshot", "earnedAt": datetime.now(timezone.utc), "bonus": 200})
                
            if "vault_master" not in existing_badges and new_total >= 5000:
                badges_earned.append({"id": "vault_master", "earnedAt": datetime.now(timezone.utc), "bonus": 0})
                
            # Add badge bonuses
            for b in badges_earned:
                total_earned += b["bonus"]
                new_total += b["bonus"]
                data["badges"].append({"id": b["id"], "earnedAt": b["earnedAt"]})

            # 6. Update document
            # Recompute level in case badges pushed it over
            level_info = self._get_level(new_total)
            
            updates = {
                "totalScore": new_total,
                "level": level_info["level"],
                "levelName": level_info["levelName"],
                "nextLevelAt": level_info["nextLevelAt"],
                "uploadCount": data["uploadCount"] + 1,
                "currentStreak": new_streak,
                "longestStreak": longest_streak,
                "lastUploadDate": today_str,
                "badges": data["badges"],
                "collectionScores": data.get("collectionScores", {})
            }
            
            # Update collection doc count
            if collection_id not in updates["collectionScores"]:
                updates["collectionScores"][collection_id] = {"docCount": 0, "score": 0}
            updates["collectionScores"][collection_id]["docCount"] += 1
            updates["collectionScores"][collection_id]["score"] += total_earned
            
            if snapshot.exists:
                transaction.update(doc_ref, updates)
            else:
                transaction.set(doc_ref, updates)
                
            # Log event
            event_id = events_coll.document().id
            event_data = {
                "action": "document_upload",
                "docId": doc_id,
                "documentType": document_type,
                "basePoints": base_points,
                "multiplier": multiplier,
                "streakBonus": streak_bonus,
                "badgeBonus": sum(b["bonus"] for b in badges_earned),
                "totalPoints": total_earned,
                "newTotalScore": new_total,
                "newLevel": level_info["level"],
                "badgesEarned": [b["id"] for b in badges_earned],
                "timestamp": datetime.now(timezone.utc)
            }
            transaction.set(events_coll.document(event_id), event_data)
            
            return {
                "pointsEarned": total_earned,
                "newTotalScore": new_total,
                "level": level_info["levelName"],
                "badgesEarned": [b["id"] for b in badges_earned],
                "streak": new_streak,
                "isFirstUpload": is_first_upload
            }

        try:
            transaction = self.db.transaction()
            result = _update_in_transaction(transaction, doc_ref)
            logger.info(f"Awarded {result['pointsEarned']} pts to {uid} for {document_type} (Doc: {doc_id})")
            return result
        except Exception as e:
            logger.error(f"Failed to award points for doc {doc_id}: {e}")
            return {"error": str(e)}

    def get_user_score(self, uid: str) -> Dict[str, Any]:
        """Read the user's gamification profile."""
        doc = self.db.collection('users').document(uid).collection('gamification').document('profile').get()
        if doc.exists:
            return doc.to_dict()
        return {
            "totalScore": 0,
            "level": self.LEVELS[0]["key"],
            "levelName": self.LEVELS[0]["name"],
            "nextLevelAt": self.LEVELS[1]["threshold"],
            "uploadCount": 0,
            "currentStreak": 0,
            "longestStreak": 0,
            "badges": [],
            "collectionScores": {}
        }
        
gamification_service = GamificationService()
