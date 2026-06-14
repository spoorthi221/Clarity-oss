import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from google.cloud import firestore

from firebase_admin_setup import get_firestore_db
from models.vault import VaultCollectionSchema, VaultFolderSchema, VaultDocumentSchema

logger = logging.getLogger(__name__)

class DocumentVaultService:
    """Service to handle document vault CRUD operations in Firestore."""
    
    def __init__(self):
        self.db = get_firestore_db()

    # --- Collection Management ---

    def _collection_ref(self, uid: str) -> firestore.CollectionReference:
        return self.db.collection('users').document(uid).collection('vault_collections')

    def create_collection(self, uid: str, name: str, icon: str = "📁", color: str = "#6B7280") -> str:
        coll_data = VaultCollectionSchema(name=name, icon=icon, color=color).model_dump(exclude={"id"})
        _, doc_ref = self._collection_ref(uid).add(coll_data)
        logger.info(f"Created collection {name} for user {uid}")
        return doc_ref.id

    def list_collections(self, uid: str) -> List[Dict[str, Any]]:
        docs = self._collection_ref(uid).stream()
        collections = []
        for doc in docs:
            d = doc.to_dict()
            d['id'] = doc.id
            collections.append(d)
        return collections

    def get_or_create_collection(self, uid: str, name: str, icon: str = "📁", color: str = "#6B7280") -> str:
        """Find a collection by name, or create if it doesn't exist (used for auto-classification)."""
        existing = self._collection_ref(uid).where("name", "==", name).limit(1).stream()
        for doc in existing:
            return doc.id
        return self.create_collection(uid, name, icon, color)

    def delete_collection(self, uid: str, collection_id: str):
        """Delete collection. Docs will become uncategorized (client/service should handle doc updates separately)."""
        self._collection_ref(uid).document(collection_id).delete()
        logger.info(f"Deleted collection {collection_id} for user {uid}")

    # --- Folder Management ---

    def _folder_ref(self, uid: str, collection_id: str) -> firestore.CollectionReference:
        return self._collection_ref(uid).document(collection_id).collection('folders')

    def create_folder(self, uid: str, collection_id: str, name: str, parent_folder_id: Optional[str] = None) -> str:
        folder_data = VaultFolderSchema(name=name, parentFolderId=parent_folder_id).model_dump(exclude={"id"})
        _, doc_ref = self._folder_ref(uid, collection_id).add(folder_data)
        return doc_ref.id

    def list_folders(self, uid: str, collection_id: str) -> List[Dict[str, Any]]:
        docs = self._folder_ref(uid, collection_id).stream()
        folders = []
        for doc in docs:
            d = doc.to_dict()
            d['id'] = doc.id
            folders.append(d)
        return folders

    def get_or_create_folder(self, uid: str, collection_id: str, name: str) -> str:
        """Find a folder by name, or create if it doesn't exist (used for auto-classification)."""
        existing = self._folder_ref(uid, collection_id).where("name", "==", name).limit(1).stream()
        for doc in existing:
            return doc.id
        return self.create_folder(uid, collection_id, name)


    # --- Document Management ---

    def _doc_ref(self, uid: str) -> firestore.CollectionReference:
        return self.db.collection('users').document(uid).collection('vault_documents')

    def register_document(self, uid: str, doc_data: VaultDocumentSchema) -> str:
        """Register a new document in the vault. Typically starts in _inbox state (collectionId=None)."""
        data = doc_data.model_dump(exclude={"id"})
        # Remove empty optionals to let Firestore handle them or to save space
        data = {k: v for k, v in data.items() if v is not None}

        _, doc_ref = self._doc_ref(uid).add(data)
        logger.info(f"Registered document {doc_data.fileName} for user {uid}")

        # Increment total counts in vault_meta — catch errors so a failed counter
        # doesn't crash the pipeline (the document is already registered above)
        try:
            meta_ref = self.db.collection('users').document(uid).collection('vault_meta').document('stats')
            meta_ref.set({"totalDocs": firestore.Increment(1), "totalSize": firestore.Increment(doc_data.fileSize)}, merge=True)
        except Exception as e:
            logger.error(f"Failed to update vault_meta counters for user {uid} (document {doc_ref.id} was registered successfully): {e}", exc_info=True)

        return doc_ref.id

    def find_by_hash(self, uid: str, file_hash: str) -> Optional[Dict[str, Any]]:
        """Return the first existing document with this SHA-256 hash, or None."""
        try:
            docs = self._doc_ref(uid).where("fileHash", "==", file_hash).limit(1).stream()
            for doc in docs:
                d = doc.to_dict()
                d["id"] = doc.id
                return d
        except Exception as e:
            logger.warning(f"find_by_hash query failed for user {uid}: {e}")
        return None

    def get_document(self, uid: str, doc_id: str) -> Optional[Dict[str, Any]]:
        doc = self._doc_ref(uid).document(doc_id).get()
        if doc.exists:
            d = doc.to_dict()
            d['id'] = doc.id
            return d
        return None

    def list_documents(self, uid: str, collection_id: Optional[str] = None, folder_id: Optional[str] = None, tags: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        query = self._doc_ref(uid)
        if collection_id:
            query = query.where("collectionId", "==", collection_id)
        if folder_id:
            query = query.where("folderId", "==", folder_id)
        if tags and len(tags) > 0:
            query = query.where("tags", "array_contains_any", tags)
            
        docs = query.stream()
        results = []
        for doc in docs:
            d = doc.to_dict()
            d['id'] = doc.id
            results.append(d)
        return results

    def update_document(self, uid: str, doc_id: str, updates: Dict[str, Any]) -> bool:
        """Update a document in the vault. Returns True on success, False on failure."""
        try:
            updates['updatedAt'] = datetime.utcnow()
            self._doc_ref(uid).document(doc_id).update(updates)
            return True
        except Exception as e:
            logger.error(f"Failed to update document {doc_id} for user {uid}: {e}", exc_info=True)
            return False

    def delete_document(self, uid: str, doc_id: str, file_size: int = 0):
        self._doc_ref(uid).document(doc_id).delete()
        if file_size > 0:
            meta_ref = self.db.collection('users').document(uid).collection('vault_meta').document('stats')
            meta_ref.set({"totalDocs": firestore.Increment(-1), "totalSize": firestore.Increment(-file_size)}, merge=True)
        
    def search_documents(self, uid: str, query: str) -> List[Dict[str, Any]]:
        """Search documents by fileName, documentType, summary, and tags (keyword matching)."""
        if not query or not query.strip():
            return []
        
        query_lower = query.lower().strip()
        results = []
        
        try:
            docs = self._doc_ref(uid).stream()
            for doc in docs:
                data = doc.to_dict()
                if not data:
                    continue
                
                # Check if query matches any searchable fields
                file_name = data.get("fileName", "").lower()
                doc_type = data.get("documentType", "").lower()
                summary = data.get("summary", "").lower()
                tags = [tag.lower() for tag in data.get("tags", [])]
                collection_name = data.get("collection", "").lower()
                
                # Match if query found in any field
                if (query_lower in file_name or 
                    query_lower in doc_type or 
                    query_lower in summary or
                    query_lower in collection_name or
                    any(query_lower in tag for tag in tags)):
                    
                    # Add document ID and include search context
                    result = data.copy()
                    result["id"] = doc.id
                    results.append(result)
            
            # Return most recent first
            results.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
            return results[:20]  # Limit to 20 results
            
        except Exception as e:
            logger.error(f"Error searching documents for user {uid}: {e}", exc_info=True)
            return []

    def get_vault_stats(self, uid: str) -> Dict[str, Any]:
        # Base counters from vault_meta (fast path)
        meta_doc = self.db.collection('users').document(uid).collection('vault_meta').document('stats').get()
        base = meta_doc.to_dict() if meta_doc.exists else {}

        # Compute breakdown from actual documents
        documents_by_type: Dict[str, int] = {}
        documents_by_status: Dict[str, int] = {}
        total_fields = 0

        try:
            docs = self._doc_ref(uid).stream()
            doc_count = 0
            for doc in docs:
                doc_count += 1
                d = doc.to_dict() or {}
                # Count by type
                doc_type = d.get("documentType", "unknown") or "unknown"
                documents_by_type[doc_type] = documents_by_type.get(doc_type, 0) + 1
                # Count by status
                status = d.get("parseStatus", "pending") or "pending"
                documents_by_status[status] = documents_by_status.get(status, 0) + 1
                # Estimate fields from structured data
                structured = d.get("structuredData")
                if isinstance(structured, dict):
                    total_fields += len(structured)
        except Exception as e:
            logger.warning(f"Failed to compute detailed vault stats for {uid}: {e}")
            doc_count = base.get("totalDocs", 0)

        # Count collections
        collections_count = 0
        try:
            for _ in self._collection_ref(uid).stream():
                collections_count += 1
        except Exception:
            pass

        return {
            "totalDocuments": doc_count or base.get("totalDocs", 0),
            "totalDocs": doc_count or base.get("totalDocs", 0),  # backward compat
            "totalSize": base.get("totalSize", 0),
            "totalFields": total_fields,
            "documentsByType": documents_by_type,
            "documentsByStatus": documents_by_status,
            "collectionsCount": collections_count,
        }

document_vault_service = DocumentVaultService()
