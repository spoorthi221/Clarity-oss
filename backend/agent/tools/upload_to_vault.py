import json
import logging
import asyncio
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from services.document_vault_service import document_vault_service
from services.document_pipeline_service import document_pipeline_service
from services.document_classifier_service import document_classifier_service
from services.storage_path_guard import ensure_user_scoped_storage_path
from services.retry_utils import retry_async
from models.vault import VaultDocumentSchema
from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


def _handle_pipeline_error(task, user_id, doc_id):
    exc = task.exception()
    if exc:
        logger.error(f"Post-classification pipeline failed for {doc_id}: {exc}")
        try:
            document_vault_service.update_document(user_id, doc_id, {
                "parseStatus": "failed",
                "error": str(exc)
            })
        except Exception as e2:
            logger.error(f"Failed to update parseStatus for {doc_id}: {e2}")


class UploadToVaultInput(BaseModel):
    storage_url: str = Field(description="The Firebase Storage blob path provided in the message (e.g., 'users/uid/vault/hash_file.pdf'). This is NOT a URL the user provides — it is automatically included in the augmented message by the system.")
    file_name: str = Field(description="The original file name (e.g., statement.pdf).")
    file_type: str = Field(default="application/pdf", description="MIME type of the file (e.g., application/pdf, image/jpeg).")


class UploadToVaultTool(BaseTool):
    """Save an attached document into the user's Document Vault and start the AI extraction pipeline."""

    name: str = "upload_to_document_vault"
    description: str = (
        "Save an attached file to the user's vault and trigger AI classification and extraction. "
        "Only use when the user explicitly asks to save, upload, or add an attachment. "
        "The storage_url is in the message metadata."
    )
    args_schema: Type[BaseModel] = UploadToVaultInput

    def _run(self, storage_url: str, file_name: str, file_type: str, config: Optional[RunnableConfig] = None, **kwargs: Any) -> str:
        """Sync fallback — runs full pipeline in background (no classification wait)."""
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[UploadToVault] file={file_name}, user_id={user_id}")

        if not storage_url or not user_id:
            return json.dumps({
                "status": "error",
                "message": "Missing storage_url or user_id required to upload. User must be logged in."
            }, indent=2)

        try:
            safe_storage_url = ensure_user_scoped_storage_path(user_id, storage_url)

            doc_schema = VaultDocumentSchema(
                fileName=file_name,
                fileType=file_type,
                fileSize=0,
                storageUrl=safe_storage_url,
                isPrivate=True,
                createdBy=user_id
            )
            doc_id = document_vault_service.register_document(user_id, doc_schema)

            loop = asyncio.get_event_loop()
            loop.create_task(
                document_pipeline_service.run_document_pipeline(
                    uid=user_id,
                    doc_id=doc_id,
                    storage_url=safe_storage_url,
                    file_type=file_type
                )
            )

            return json.dumps({
                "status": "success",
                "doc_id": doc_id,
                "message": f"Successfully added {file_name} to the vault. Our AI is now processing and extracting key details from it in the background.",
                "note": "Tell the user it's been uploaded and they will earn points for this upload shortly."
            }, indent=2)

        except Exception as e:
            logger.error(f"Failed to upload doc to vault from chat: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to add document: {str(e)}"
            }, indent=2)

    async def _arun(self, storage_url: str, file_name: str, file_type: str, config: Optional[RunnableConfig] = None, **kwargs: Any) -> str:
        """Async version — awaits classification before returning so the user
        gets accurate feedback (accepted vs rejected) immediately."""
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[UploadToVault] file={file_name}, user_id={user_id}")

        if not storage_url or not user_id:
            return json.dumps({
                "status": "error",
                "message": "Missing storage_url or user_id required to upload. User must be logged in."
            }, indent=2)

        try:
            safe_storage_url = ensure_user_scoped_storage_path(user_id, storage_url)

            # 1. Register document in Firestore
            doc_schema = VaultDocumentSchema(
                fileName=file_name,
                fileType=file_type,
                fileSize=0,
                storageUrl=safe_storage_url,
                isPrivate=True,
                createdBy=user_id
            )
            doc_id = document_vault_service.register_document(user_id, doc_schema)

            # 2. Await classification so we can tell the user the real result
            try:
                classification = await retry_async(
                    document_classifier_service.classify_document,
                    user_id, doc_id, safe_storage_url, file_type,
                    max_attempts=3,
                    base_delay=1.0,
                    operation_name=f"Classification of {doc_id}",
                )
            except Exception as cls_err:
                logger.error(f"[UploadToVault] Classification failed for {doc_id}: {cls_err}", exc_info=True)
                document_vault_service.delete_document(user_id, doc_id)
                return json.dumps({
                    "status": "error",
                    "message": f"Failed to process {file_name}. The file may be encrypted, corrupted, or unreadable — please try re-uploading an unlocked version.",
                    "note": "Tell the user the upload failed. Do NOT say it was saved or added to the vault."
                }, indent=2)

            document_type = classification.get("documentType", "unknown")
            financial_relevance = classification.get("financialRelevance", "ACCEPTED")

            # 3. Handle rejection — keep record with status, notify user
            if financial_relevance == "REJECTED" or document_type == "REJECTED_NON_FINANCIAL":
                reason = classification.get("rejectionReason", "Not a financial document")
                summary = classification.get("summary", "")
                document_vault_service.update_document(user_id, doc_id, {
                    "parseStatus": "rejected",
                    "rejectionReason": reason,
                    "documentType": "REJECTED_NON_FINANCIAL",
                })
                return json.dumps({
                    "status": "rejected",
                    "message": f"{file_name} was rejected: {reason}",
                    "summary": summary,
                    "note": "Tell the user this document was rejected because it does not appear to be a financial document. The document is kept in their vault with 'rejected' status in case they want to review it."
                }, indent=2)

            # 4. Classification succeeded — fire remaining pipeline (parse, embed, link) in background
            loop = asyncio.get_running_loop()
            task = loop.create_task(
                document_pipeline_service.run_post_classification_pipeline(
                    uid=user_id,
                    doc_id=doc_id,
                    storage_url=safe_storage_url,
                    file_type=file_type,
                    document_type=document_type,
                )
            )
            task.add_done_callback(lambda t: _handle_pipeline_error(t, user_id, doc_id))

            summary = classification.get("summary", "")
            is_encrypted = "encrypted" in file_name.lower()
            encrypted_note = " The file is encrypted — if extraction fails, you may need to re-upload an unlocked version for full analysis." if is_encrypted else ""

            return json.dumps({
                "status": "success",
                "doc_id": doc_id,
                "documentType": document_type,
                "message": f"{file_name} has been added to your vault. Our AI is now processing and extracting key details from it in the background — you'll earn points for this upload shortly!",
                "summary": summary,
                "encrypted_warning": encrypted_note if is_encrypted else None,
                "note": f"Tell the user the document was uploaded successfully. It was classified as a {document_type}. Once processing is complete, they can ask questions about it."
            }, indent=2)

        except Exception as e:
            logger.error(f"Failed to upload doc to vault from chat: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to add document: {str(e)}"
            }, indent=2)

UploadToVault = UploadToVaultTool()
