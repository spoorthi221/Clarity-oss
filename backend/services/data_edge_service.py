import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import firebase_admin
from firebase_admin import firestore

logger = logging.getLogger(__name__)

class DataEdgeService:
    """Service for managing the user's personal Data Edge documents/items."""
    
    def __init__(self):
        self.collection_name = "data_edge"
    
    def _get_db(self):
        return firestore.client()
        
    def add_item(self, user_id: str, title: str, content: str, item_type: str = "note", storage_url: str = None) -> str:
        """Add a new item to the user's Data Edge."""
        try:
            db = self._get_db()
            doc_ref = db.collection("users").document(user_id).collection(self.collection_name).document()
            
            data = {
                "id": doc_ref.id,
                "title": title,
                "content": content,
                "type": item_type,
                "storageUrl": storage_url,
                "createdAt": datetime.now(timezone.utc),
                "updatedAt": datetime.now(timezone.utc)
            }
            
            doc_ref.set(data)
            logger.info(f"Added new item {doc_ref.id} to {user_id}'s Data Edge.")
            return doc_ref.id
            
        except Exception as e:
            logger.error(f"Error adding item to Data Edge for {user_id}: {e}")
            raise

    def get_items(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve items from the user's Data Edge."""
        try:
            db = self._get_db()
            docs = db.collection("users").document(user_id).collection(self.collection_name)\
                     .order_by("createdAt", direction=firestore.Query.DESCENDING).limit(limit).stream()
            
            items = []
            for doc in docs:
                data = doc.to_dict()
                # Clean up datetimes for JSON serialization
                for key in ["createdAt", "updatedAt"]:
                    if key in data and data[key]:
                        data[key] = data[key].isoformat()
                items.append(data)
                
            return items
            
        except Exception as e:
            logger.error(f"Error retrieving Data Edge items for {user_id}: {e}")
            raise
            
    def update_item(self, user_id: str, item_id: str, updates: Dict[str, Any]) -> bool:
        """Update an existing item in the Data Edge."""
        try:
            db = self._get_db()
            doc_ref = db.collection("users").document(user_id).collection(self.collection_name).document(item_id)
            
            if "updatedAt" not in updates:
                updates["updatedAt"] = datetime.now(timezone.utc)
                
            doc_ref.update(updates)
            logger.info(f"Updated item {item_id} in {user_id}'s Data Edge.")
            return True
            
        except Exception as e:
            logger.error(f"Error updating item {item_id} in Data Edge for {user_id}: {e}")
            raise
            
    def delete_item(self, user_id: str, item_id: str) -> bool:
        """Delete an item from the Data Edge."""
        try:
            db = self._get_db()
            doc_ref = db.collection("users").document(user_id).collection(self.collection_name).document(item_id)
            doc_ref.delete()
            logger.info(f"Deleted item {item_id} from {user_id}'s Data Edge.")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting item {item_id} from Data Edge for {user_id}: {e}")
            raise

data_edge_service = DataEdgeService()
