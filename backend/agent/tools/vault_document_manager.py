"""
Vault Document Manager Tool
============================
Gives Lakshmi full CRUD access to the user's Document Vault:
list, search, get details, update metadata, and delete documents.
"""

import json
import logging
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from services.document_vault_service import document_vault_service
from services.document_embedder import document_embedder
from services.storage_path_guard import ensure_user_scoped_storage_path
from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class VaultDocManagerInput(BaseModel):
    action: str = Field(
        description=(
            "Action to perform. Must be one of: "
            "'list' (list all or filtered documents), "
            "'get' (get full details of a single document by doc_id), "
            "'search' (keyword search across document names, types, tags), "
            "'update' (update document metadata like tags, summary, documentType), "
            "'delete' (permanently delete a document and its embeddings/storage), "
            "'stats' (get vault statistics — total docs, breakdown by type/status)."
        )
    )
    doc_id: Optional[str] = Field(
        default=None,
        description="Document ID. Required for 'get', 'update', and 'delete' actions."
    )
    query: Optional[str] = Field(
        default=None,
        description="Search query string. Required for 'search' action."
    )
    updates: Optional[dict] = Field(
        default=None,
        description=(
            "Fields to update. Required for 'update' action. "
            "Allowed keys: 'tags' (list of strings), 'summary' (string), "
            "'documentType' (string), 'collectionId' (string), 'folderId' (string)."
        )
    )
    collection_id: Optional[str] = Field(
        default=None,
        description="Filter by collection ID for 'list' action."
    )
    folder_id: Optional[str] = Field(
        default=None,
        description="Filter by folder ID for 'list' action."
    )


# Allowed update fields to prevent overwriting critical pipeline fields
ALLOWED_UPDATE_FIELDS = {"tags", "summary", "documentType", "collectionId", "folderId"}


class VaultDocumentManagerTool(BaseTool):
    """Manage documents in the user's vault — list, search, view details, update metadata, and delete."""

    name: str = "manage_vault_documents"
    description: str = (
        "List, get details, update metadata, delete, or get stats for vault documents. "
        "Use for CRUD operations — 'show my documents', 'delete this', 'tag this as FY2025'. "
        "Not for searching content (use search_user_documents) or financial analysis (use vault_intelligence)."
    )
    args_schema: Type[BaseModel] = VaultDocManagerInput

    def _run(
        self,
        action: str,
        doc_id: Optional[str] = None,
        query: Optional[str] = None,
        updates: Optional[dict] = None,
        collection_id: Optional[str] = None,
        folder_id: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[VaultDocManager] action={action}, user_id={user_id}, tool_id={id(self)}")
        if not user_id:
            logger.error(f"[VaultDocManager] FAILED — no user_id from any source!")
            return json.dumps({"status": "auth_error", "message": "Unable to identify user. This is an internal error — do NOT tell the user their vault is empty. Retry or escalate."})

        try:
            if action == "list":
                return self._list_documents(user_id, collection_id, folder_id)
            elif action == "get":
                return self._get_document(user_id, doc_id)
            elif action == "search":
                return self._search_documents(user_id, query)
            elif action == "update":
                return self._update_document(user_id, doc_id, updates)
            elif action == "delete":
                return self._delete_document(user_id, doc_id)
            elif action == "stats":
                return self._get_stats(user_id)
            else:
                return json.dumps({
                    "status": "error",
                    "message": f"Unknown action '{action}'. Must be: list, get, search, update, delete, stats."
                })
        except Exception as e:
            logger.error(f"VaultDocumentManager action={action} failed for {user_id}: {e}", exc_info=True)
            return json.dumps({"status": "error", "message": f"Failed to {action}: {str(e)}"})

    def _list_documents(self, user_id: str, collection_id: Optional[str], folder_id: Optional[str]) -> str:
        docs = document_vault_service.list_documents(user_id, collection_id, folder_id)
        summary = []
        for d in docs:
            summary.append({
                "id": d.get("id"),
                "fileName": d.get("fileName"),
                "documentType": d.get("documentType", "unknown"),
                "parseStatus": d.get("parseStatus", "pending"),
                "tags": d.get("tags", []),
                "financialYear": d.get("financialYear"),
                "createdAt": str(d.get("createdAt", "")),
            })
        return json.dumps({
            "status": "success",
            "action": "list",
            "count": len(summary),
            "documents": summary,
            "note": "Present this as a clean list. Group by documentType if many documents."
        }, indent=2)

    def _get_document(self, user_id: str, doc_id: Optional[str]) -> str:
        if not doc_id:
            return json.dumps({"status": "error", "message": "doc_id is required for 'get' action."})
        doc = document_vault_service.get_document(user_id, doc_id)
        if not doc:
            return json.dumps({"status": "error", "message": f"Document {doc_id} not found."})
        return json.dumps({
            "status": "success",
            "action": "get",
            "document": doc,
            "note": "Present the document details clearly. Include structured data if available."
        }, indent=2, default=str)

    def _search_documents(self, user_id: str, query: Optional[str]) -> str:
        if not query:
            return json.dumps({"status": "error", "message": "query is required for 'search' action."})
        results = document_vault_service.search_documents(user_id, query)
        summary = []
        for d in results:
            summary.append({
                "id": d.get("id"),
                "fileName": d.get("fileName"),
                "documentType": d.get("documentType", "unknown"),
                "summary": d.get("summary", ""),
                "tags": d.get("tags", []),
            })
        return json.dumps({
            "status": "success",
            "action": "search",
            "query": query,
            "count": len(summary),
            "results": summary,
        }, indent=2)

    def _update_document(self, user_id: str, doc_id: Optional[str], updates: Optional[dict]) -> str:
        if not doc_id:
            return json.dumps({"status": "error", "message": "doc_id is required for 'update' action."})
        if not updates:
            return json.dumps({"status": "error", "message": "updates dict is required for 'update' action."})

        logger.info(f"[VaultDocManager] _update_document: doc_id={doc_id}, raw_updates={updates}")

        # Sanitize: only allow safe fields
        safe_updates = {k: v for k, v in updates.items() if k in ALLOWED_UPDATE_FIELDS}
        logger.info(f"[VaultDocManager] _update_document: safe_updates={safe_updates} (filtered from {list(updates.keys())})")

        if not safe_updates:
            logger.warning(f"[VaultDocManager] All update fields were filtered! raw={list(updates.keys())}, allowed={sorted(ALLOWED_UPDATE_FIELDS)}")
            return json.dumps({
                "status": "error",
                "message": f"No allowed fields in updates. Allowed: {sorted(ALLOWED_UPDATE_FIELDS)}"
            })

        doc = document_vault_service.get_document(user_id, doc_id)
        if not doc:
            return json.dumps({"status": "error", "message": f"Document {doc_id} not found."})

        success = document_vault_service.update_document(user_id, doc_id, safe_updates)
        file_name = doc.get('fileName', doc_id)
        logger.info(f"[VaultDocManager] update result: success={success}, file={file_name}, fields={list(safe_updates.keys())}, values={safe_updates}")

        return json.dumps({
            "status": "success",
            "action": "update",
            "doc_id": doc_id,
            "fileName": file_name,
            "updated_fields": list(safe_updates.keys()),
            "message": f"Successfully updated {', '.join(safe_updates.keys())} for '{file_name}'."
        }, indent=2)

    def _delete_document(self, user_id: str, doc_id: Optional[str]) -> str:
        if not doc_id:
            return json.dumps({"status": "error", "message": "doc_id is required for 'delete' action."})

        doc = document_vault_service.get_document(user_id, doc_id)
        if not doc:
            return json.dumps({"status": "error", "message": f"Document {doc_id} not found."})

        file_name = doc.get("fileName", doc_id)

        # 1. Delete Pinecone embeddings
        try:
            document_embedder.delete_document_embeddings(user_id, doc_id)
        except Exception as e:
            logger.warning(f"Failed to delete embeddings for {doc_id}: {e}")

        # 2. Delete from Firebase Storage
        storage_url = doc.get("storageUrl")
        if storage_url:
            try:
                safe_path = ensure_user_scoped_storage_path(user_id, storage_url)
                from firebase_admin import storage
                bucket = storage.bucket()
                blob = bucket.blob(safe_path)
                if blob.exists():
                    blob.delete()
            except Exception as e:
                logger.warning(f"Failed to delete storage for {doc_id}: {e}")

        # 3. Delete from Firestore
        document_vault_service.delete_document(user_id, doc_id, doc.get("fileSize", 0))

        return json.dumps({
            "status": "success",
            "action": "delete",
            "doc_id": doc_id,
            "message": f"Permanently deleted '{file_name}' and all associated data (embeddings, storage)."
        }, indent=2)

    def _get_stats(self, user_id: str) -> str:
        stats = document_vault_service.get_vault_stats(user_id)
        return json.dumps({
            "status": "success",
            "action": "stats",
            "stats": stats,
            "note": "Present total documents, breakdown by type, and status overview."
        }, indent=2)

    async def _arun(self, **kwargs: Any) -> str:
        return self._run(**kwargs)


VaultDocumentManager = VaultDocumentManagerTool()
