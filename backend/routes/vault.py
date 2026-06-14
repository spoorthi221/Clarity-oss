import hashlib
import logging
from fastapi import APIRouter, Header, HTTPException, Request, BackgroundTasks, File, UploadFile
from fastapi.responses import StreamingResponse
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
import io

from routes.auth import get_current_user as _verify_firebase_token
from services.security_service import hash_vault_pin, verify_vault_pin, generate_vault_pin
from services.document_vault_service import document_vault_service
from services.document_classifier_service import document_classifier_service
from services.document_parser_service import document_parser_service
from services.document_embedder import document_embedder
from services.document_pipeline_service import document_pipeline_service
from services.vault_insights_service import vault_insights_service
from services.vault_alerts_service import vault_alerts_service
from services.storage_path_guard import ensure_user_scoped_storage_path
from models.vault import VaultDocumentSchema, VaultExportRequest
from middleware.audit_middleware import audit_log

try:
    from services.vault_export_service import vault_export_service
    EXPORT_SERVICE_AVAILABLE = True
except Exception as e:
    vault_export_service = None
    EXPORT_SERVICE_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning(f"Vault export service unavailable: {e}")

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/vault", tags=["Vault"])


async def get_current_user(
    authorization: Optional[str] = None,
    x_user_id: Optional[str] = None,
) -> str:
    """Resolve user ID from Authorization header (Firebase token) or X-User-Id fallback (dev only)."""
    if authorization and authorization.startswith("Bearer "):
        return await _verify_firebase_token(authorization)
    # X-User-Id fallback only in development mode
    from config import settings as _settings
    if x_user_id and _settings.app_env.lower() in ("development", "dev", "local", "test"):
        return x_user_id
    if x_user_id:
        raise HTTPException(status_code=401, detail="X-User-Id header is not allowed in production. Use Bearer token.")
    raise HTTPException(status_code=401, detail="Missing authentication. Provide Authorization header.")


async def require_vault_session(uid: str, x_vault_token: Optional[str] = None) -> str:
    """Require a valid short-lived vault session token for sensitive vault operations."""
    if not x_vault_token:
        raise HTTPException(status_code=423, detail="Vault locked. Verify your vault PIN to continue.")

    from services.otp_service import otp_service
    import secrets

    session_key = f"vault_session:{uid}"
    stored_token = otp_service._get_otp(session_key)
    if not stored_token or not secrets.compare_digest(str(stored_token), str(x_vault_token)):
        raise HTTPException(status_code=423, detail="Vault session expired. Verify your vault PIN again.")

    return uid


async def get_vault_user(
    authorization: Optional[str] = None,
    x_user_id: Optional[str] = None,
    x_vault_token: Optional[str] = None,
) -> str:
    uid = await get_current_user(authorization, x_user_id)
    return await require_vault_session(uid, x_vault_token)

# --- Vault Health / Debug Endpoint ---

@router.get("/health")
async def vault_health(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """
    Debug endpoint: shows vault status for a user.
    Returns document counts, types, statuses — useful for verifying
    that documents actually exist in Firestore.
    """
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    logger.info(f"[VaultHealth] Checking vault for user={uid}")

    try:
        stats = document_vault_service.get_vault_stats(uid)
        docs = document_vault_service.list_documents(uid)

        doc_list = []
        for d in docs[:30]:  # Cap at 30 for readability
            doc_list.append({
                "id": d.get("id"),
                "fileName": d.get("fileName"),
                "documentType": d.get("documentType"),
                "parseStatus": d.get("parseStatus"),
                "createdAt": str(d.get("createdAt", "")),
            })

        result = {
            "status": "ok",
            "user_id": uid,
            "stats": stats,
            "documents": doc_list,
            "firestore_path": f"users/{uid}/vault_documents",
        }
        logger.info(f"[VaultHealth] user={uid} — {stats.get('totalDocuments', 0)} docs found")
        return result

    except Exception as e:
        logger.error(f"[VaultHealth] Failed for user={uid}: {type(e).__name__}", exc_info=True)
        return {
            "status": "error",
            "error": "Vault health check failed. Please try again.",
        }


# --- Upload Endpoint (multi-file, with dedup) ---

ACCEPTED_MIME_TYPES = {
    "application/pdf", "image/jpeg", "image/png", "image/webp",
    "image/tiff", "image/bmp", "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    # Browser quirks
    "image/jpg",
    "application/x-pdf",
    "application/vnd.ms-excel",
    "image/tif",
    "application/octet-stream",
}
MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB

# Also accept by file extension when MIME type is ambiguous
ACCEPTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".bmp", ".csv", ".xlsx", ".docx"}

def _is_accepted_file(filename: str, content_type: str) -> bool:
    """Check if file is accepted by MIME type or extension."""
    if content_type in ACCEPTED_MIME_TYPES:
        return True
    import os
    ext = os.path.splitext(filename or "")[1].lower()
    return ext in ACCEPTED_EXTENSIONS


@router.post("/upload")
@audit_log("vault.document_uploaded", resource_type="document")
async def upload_documents(
    request: Request,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """Upload one or more files to the vault. Handles dedup, storage, and triggers pipeline."""
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)

    results = []
    duplicates = []

    for file in files:
        # --- Validation ---
        if not _is_accepted_file(file.filename or "", file.content_type or ""):
            results.append({
                "fileName": file.filename,
                "status": "rejected",
                "reason": f"Unsupported file type: {file.content_type}",
            })
            continue

        file_bytes = await file.read()
        file_size = len(file_bytes)

        if file_size > MAX_FILE_SIZE:
            results.append({
                "fileName": file.filename,
                "status": "rejected",
                "reason": f"File exceeds 25 MB limit ({file_size / (1024*1024):.1f} MB)",
            })
            continue

        if file_size == 0:
            results.append({
                "fileName": file.filename,
                "status": "rejected",
                "reason": "Empty file",
            })
            continue

        # --- Deduplication (SHA-256) ---
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        existing = document_vault_service.find_by_hash(uid, file_hash)
        if existing:
            duplicates.append({
                "fileName": file.filename,
                "existingDocId": existing["id"],
                "existingFileName": existing.get("fileName", ""),
                "message": "Duplicate file already exists in your vault",
            })
            continue

        # --- Upload to Firebase Storage ---
        # Sanitize filename: strip directory components and non-safe characters
        import os as _os
        import re as _re
        safe_name = _os.path.basename(file.filename or "document")
        safe_name = _re.sub(r'[^a-zA-Z0-9._\-]', '_', safe_name)[:128]
        storage_path = f"users/{uid}/vault/{file_hash}_{safe_name}"
        try:
            from firebase_admin import storage as fb_storage
            bucket = fb_storage.bucket()
            blob = bucket.blob(storage_path)
            blob.upload_from_string(file_bytes, content_type=file.content_type)
        except Exception as e:
            logger.error(f"Firebase upload failed for {file.filename}: {e}")
            results.append({
                "fileName": file.filename,
                "status": "failed",
                "reason": "Storage upload failed",
            })
            continue

        # --- Register in Firestore ---
        doc_schema = VaultDocumentSchema(
            fileName=file.filename,
            fileType=file.content_type,
            fileSize=file_size,
            storageUrl=storage_path,
            fileHash=file_hash,
            isPrivate=True,
            createdBy=uid,
        )
        doc_id = document_vault_service.register_document(uid, doc_schema)

        # --- Trigger background pipeline ---
        background_tasks.add_task(
            document_pipeline_service.run_document_pipeline,
            uid=uid,
            doc_id=doc_id,
            storage_url=storage_path,
            file_type=file.content_type,
        )

        results.append({
            "fileName": file.filename,
            "docId": doc_id,
            "status": "processing",
            "message": "Upload successful, classification and extraction started",
        })

    return {
        "status": "success",
        "documents": results,
        "duplicates": duplicates,
        "totalUploaded": len([r for r in results if r.get("status") == "processing"]),
        "totalDuplicates": len(duplicates),
        "totalRejected": len([r for r in results if r.get("status") == "rejected"]),
    }


# --- Reprocess Failed Documents ---

@router.post("/document/{doc_id}/reprocess")
async def reprocess_document(
    doc_id: str,
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """Re-trigger the classification/extraction pipeline for a failed or rejected document.
    Works on any document regardless of status — useful for:
    - Retrying failed documents
    - Re-processing rejected documents the user believes are financial
    - Forcing re-classification of any document
    """
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    doc = document_vault_service.get_document(uid, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    prev_status = doc.get("parseStatus", "unknown")
    document_vault_service.update_document(uid, doc_id, {
        "parseStatus": "pending",
        "rejectionReason": None,  # Clear previous rejection reason
    })
    background_tasks.add_task(
        document_pipeline_service.run_document_pipeline,
        uid=uid,
        doc_id=doc_id,
        storage_url=doc["storageUrl"],
        file_type=doc.get("fileType", "application/pdf"),
    )
    return {
        "status": "success",
        "message": "Reprocessing started",
        "docId": doc_id,
        "previousStatus": prev_status,
    }


@router.post("/reprocess-failed")
async def reprocess_all_failed(
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """Re-trigger pipeline for ALL failed and rejected documents of the current user."""
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    docs = document_vault_service.list_documents(uid)
    reprocessable_statuses = {"failed", "rejected"}
    requeued = []
    for doc in docs:
        if doc.get("parseStatus") in reprocessable_statuses:
            document_vault_service.update_document(uid, doc["id"], {
                "parseStatus": "pending",
                "rejectionReason": None,
            })
            background_tasks.add_task(
                document_pipeline_service.run_document_pipeline,
                uid=uid,
                doc_id=doc["id"],
                storage_url=doc["storageUrl"],
                file_type=doc.get("fileType", "application/pdf"),
            )
            requeued.append(doc["id"])
    return {"status": "success", "requeued": len(requeued), "docIds": requeued}


# --- Register Endpoint (existing, for pre-uploaded files) ---

# Request Models
class RegisterDocumentRequest(BaseModel):
    fileName: str
    fileType: str
    fileSize: int
    storageUrl: str
    isPrivate: bool = True

@router.post("/document")
async def register_document(
    request: RegisterDocumentRequest,
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    try:
        safe_storage_path = ensure_user_scoped_storage_path(uid, request.storageUrl)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid storage path. Path must be within your vault.")

    # Register document in Firestore
    doc_schema = VaultDocumentSchema(
        fileName=request.fileName,
        fileType=request.fileType,
        fileSize=request.fileSize,
        storageUrl=safe_storage_path,
        isPrivate=request.isPrivate,
        createdBy=uid
    )
    doc_id = document_vault_service.register_document(uid, doc_schema)

    # Trigger background pipeline
    background_tasks.add_task(
        document_pipeline_service.run_document_pipeline,
        uid=uid,
        doc_id=doc_id,
        storage_url=safe_storage_path,
        file_type=request.fileType
    )

    return {"status": "success", "docId": doc_id, "message": "Document registered and processing started"}


class UpdateDocumentRequest(BaseModel):
    documentType: Optional[str] = None
    collectionId: Optional[str] = None
    folderId: Optional[str] = None
    tags: Optional[list] = None
    summary: Optional[str] = None
    structuredData: Optional[dict] = None

@router.get("/document/{doc_id}")
@audit_log("vault.document_viewed", resource_type="document")
async def get_document(
    request: Request,
    doc_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """Get a single document's full metadata (used for polling parse status)."""
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)

    doc = document_vault_service.get_document(uid, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    return {"status": "success", "document": doc}

@router.patch("/document/{doc_id}")
async def update_document(
    doc_id: str,
    request: UpdateDocumentRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """Update document metadata (user corrections from the review step)."""
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)

    doc = document_vault_service.get_document(uid, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    updates = {k: v for k, v in request.model_dump().items() if v is not None}
    if updates:
        document_vault_service.update_document(uid, doc_id, updates)

    return {"status": "success", "message": "Document updated"}

@router.get("/documents")
async def list_documents(
    collectionId: Optional[str] = None,
    folderId: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    return {
        "status": "success",
        "documents": document_vault_service.list_documents(uid, collectionId, folderId)
    }

@router.delete("/document/{doc_id}")
@audit_log("vault.document_deleted", resource_type="document")
async def delete_document(
    request: Request,
    doc_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)

    doc = document_vault_service.get_document(uid, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete Pinecone embeddings, then clean up Firebase Storage and Firestore
    document_embedder.delete_document_embeddings(uid, doc_id)

    storage_url = doc.get("storageUrl")
    if storage_url:
        try:
            safe_storage_path = ensure_user_scoped_storage_path(uid, storage_url)
        except ValueError as e:
            logger.error(f"Skipping storage delete for doc {doc_id}: invalid storage path: {e}")
            safe_storage_path = None

        if safe_storage_path:
            try:
                from firebase_admin import storage
                bucket = storage.bucket()
                blob = bucket.blob(safe_storage_path)
                if blob.exists():
                    blob.delete()
            except Exception as e:
                logger.error(f"Failed to delete {storage_url} from Firebase Storage: {e}")

    document_vault_service.delete_document(uid, doc_id, doc.get("fileSize", 0))

    return {"status": "success", "message": "Document deleted"}

@router.get("/stats")
async def get_stats(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    uid = await get_current_user(authorization, x_user_id)
    return {
        "status": "success",
        "stats": document_vault_service.get_vault_stats(uid)
    }

@router.get("/collections")
async def get_collections(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    return {
        "status": "success",
        "collections": document_vault_service.list_collections(uid)
    }


# --- Insights Endpoints ---

@router.get("/insights")
async def get_insights(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Full insights dashboard: net worth, insurance, tax readiness, cash flow."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        insights = vault_insights_service.get_full_insights(uid)
        return {"status": "success", "insights": insights}
    except Exception as e:
        logger.error(f"Failed to compute insights for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute insights")

@router.get("/insights/net-worth")
async def get_net_worth(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Net worth breakdown from uploaded financial documents."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        return {"status": "success", "netWorth": vault_insights_service.get_net_worth(uid)}
    except Exception as e:
        logger.error(f"Failed to compute net worth for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute net worth")

@router.get("/insights/insurance")
async def get_insurance(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Insurance coverage summary from uploaded policies."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        return {"status": "success", "insurance": vault_insights_service.get_insurance_summary(uid)}
    except Exception as e:
        logger.error(f"Failed to compute insurance for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute insurance summary")

@router.get("/insights/tax-readiness")
async def get_tax_readiness(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Tax readiness score and missing document checklist."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        return {"status": "success", "taxReadiness": vault_insights_service.get_tax_readiness(uid)}
    except Exception as e:
        logger.error(f"Failed to compute tax readiness for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute tax readiness")

@router.get("/portfolio-valuation")
async def get_portfolio_valuation(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Simplified portfolio valuation for the 'View Detailed Report' screen.
    Returns net worth, per-category asset breakdown with source metadata,
    individual liability line items, and insurance totals."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        return {
            "status": "success",
            "portfolio": vault_insights_service.get_portfolio_valuation(uid),
        }
    except Exception as e:
        logger.error(f"Failed to compute portfolio valuation for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute portfolio valuation")


# --- Cross-Document Intelligence Endpoints ---

@router.get("/intelligence/tds-reconciliation")
async def tds_reconciliation(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Reconcile TDS across Form 16, Form 16A, and Form 26AS."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        data = cross_document_intelligence_service.reconcile_tds(uid, financialYear)
        return {"status": "success", "tdsReconciliation": data}
    except Exception as e:
        logger.error(f"TDS reconciliation failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to reconcile TDS")


@router.get("/intelligence/income")
async def income_aggregation(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Aggregate total income from all sources (salary, capital gains, dividends, interest)."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        data = cross_document_intelligence_service.aggregate_total_income(uid, financialYear)
        return {"status": "success", "income": data}
    except Exception as e:
        logger.error(f"Income aggregation failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to aggregate income")


@router.get("/intelligence/deductions")
async def deduction_summary(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Section 80C/80D/24(b) deduction tracker from investment proofs and loan certificates."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        data = cross_document_intelligence_service.get_deduction_summary(uid, financialYear)
        return {"status": "success", "deductions": data}
    except Exception as e:
        logger.error(f"Deduction summary failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute deductions")


@router.get("/intelligence/salary-validation")
async def salary_validation(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Compare salary slips against Form 16 gross salary."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        data = cross_document_intelligence_service.validate_salary(uid, financialYear)
        return {"status": "success", "salaryValidation": data}
    except Exception as e:
        logger.error(f"Salary validation failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to validate salary")


@router.get("/intelligence/full-report")
async def full_cross_document_report(
    financialYear: Optional[str] = None,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Full cross-document intelligence report: TDS, income, deductions, salary, deadlines."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        data = cross_document_intelligence_service.get_full_cross_document_report(uid, financialYear)
        return {"status": "success", "report": data}
    except Exception as e:
        logger.error(f"Full report failed for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate report")


@router.get("/intelligence/tax-deadlines")
async def tax_deadlines(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Upcoming Indian tax deadlines."""
    await get_current_user(authorization, x_user_id)
    try:
        from services.cross_document_intelligence_service import cross_document_intelligence_service
        deadlines = cross_document_intelligence_service._get_upcoming_tax_deadlines()
        return {"status": "success", "deadlines": deadlines}
    except Exception as e:
        logger.error(f"Tax deadlines failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get deadlines")


# --- Alerts Endpoint ---

@router.get("/alerts")
async def get_alerts(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Active alerts for the user: expiries, deadlines, missing docs."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        alerts = vault_alerts_service.get_alerts(uid)
        return {"status": "success", "alerts": alerts, "count": len(alerts)}
    except Exception as e:
        logger.error(f"Failed to compute alerts for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to compute alerts")


# --- Export Endpoint ---

@router.post("/export")
async def export_report(
    request: VaultExportRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
):
    """Generate a PDF report from vault data."""
    if not EXPORT_SERVICE_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Vault export service unavailable. Install PDF export dependencies to enable this endpoint.",
        )

    uid = await get_vault_user(authorization, x_user_id, x_vault_token)
    try:
        pdf_bytes = vault_export_service.generate_export(
            uid=uid,
            export_type=request.exportType,
            document_ids=request.documentIds,
            sections=request.sections
        )
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=clarity_report_{request.exportType}.pdf"}
        )
    except Exception as e:
        logger.error(f"Failed to generate export for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate report")


# ============================================================================
# Reminders — Document upload reminders
# ============================================================================

class CreateReminderRequest(BaseModel):
    title: str
    message: str
    dueAt: str  # ISO datetime string
    documentType: Optional[str] = None
    type: str = "document_upload"


@router.post("/reminders")
async def create_reminder(
    req: CreateReminderRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Create a new document upload reminder."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from datetime import datetime as dt
        due_at = dt.fromisoformat(req.dueAt.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid dueAt format. Use ISO 8601 datetime string.")

    try:
        from services.reminders_service import get_reminders_service
        svc = get_reminders_service()
        reminder = svc.create_reminder(
            uid=uid,
            title=req.title,
            message=req.message,
            due_at=due_at,
            document_type=req.documentType,
            source="api",
        )
        return {"status": "success", "reminder": reminder}
    except Exception as e:
        logger.error(f"Failed to create reminder for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create reminder")


@router.get("/reminders")
async def list_reminders(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    status: Optional[str] = None,
    limit: int = 20,
):
    """List reminders for the current user, optionally filtered by status."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.reminders_service import get_reminders_service
        svc = get_reminders_service()
        reminders = svc.list_reminders(uid, status=status, limit=limit)
        return {"status": "success", "reminders": reminders, "count": len(reminders)}
    except Exception as e:
        logger.error(f"Failed to list reminders for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list reminders")


@router.post("/reminders/{reminder_id}/snooze")
async def snooze_reminder(
    reminder_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    hours: int = 24,
):
    """Snooze a reminder by the given number of hours (default 24)."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.reminders_service import get_reminders_service
        svc = get_reminders_service()
        success = svc.snooze_reminder(uid, reminder_id, hours=hours)
        if not success:
            raise HTTPException(status_code=404, detail="Reminder not found or could not be snoozed")
        return {"status": "success", "message": f"Reminder snoozed for {hours} hours"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to snooze reminder {reminder_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to snooze reminder")


@router.post("/reminders/{reminder_id}/complete")
async def complete_reminder(
    reminder_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Mark a reminder as completed."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.reminders_service import get_reminders_service
        svc = get_reminders_service()
        success = svc.complete_reminder(uid, reminder_id)
        if not success:
            raise HTTPException(status_code=404, detail="Reminder not found or could not be completed")
        return {"status": "success", "message": "Reminder marked as completed"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to complete reminder {reminder_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to complete reminder")


@router.delete("/reminders/{reminder_id}")
async def dismiss_reminder(
    reminder_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Dismiss (soft-delete) a reminder."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from services.reminders_service import get_reminders_service
        svc = get_reminders_service()
        success = svc.dismiss_reminder(uid, reminder_id)
        if not success:
            raise HTTPException(status_code=404, detail="Reminder not found or could not be dismissed")
        return {"status": "success", "message": "Reminder dismissed"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to dismiss reminder {reminder_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to dismiss reminder")


# ============================================================================
# Vault Access PIN — Second-layer auth for document vault
# ============================================================================

class SetVaultPinRequest(BaseModel):
    pin: str  # 4-6 digit PIN

class VerifyVaultPinRequest(BaseModel):
    pin: str


@router.post("/pin/setup")
async def setup_vault_pin(
    request: SetVaultPinRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Set or update the vault access PIN for the current user."""
    uid = await get_current_user(authorization, x_user_id)
    pin = request.pin.strip()
    if not pin.isdigit() or len(pin) < 4 or len(pin) > 6:
        raise HTTPException(status_code=400, detail="PIN must be 4-6 digits")
    try:
        from firebase_admin_setup import get_firestore_db, Collections
        db = get_firestore_db()
        hashed = hash_vault_pin(pin)
        db.collection(Collections.USERS).document(uid).set(
            {"vaultPinHash": hashed, "vaultPinEnabled": True},
            merge=True,
        )
        return {"status": "success", "message": "Vault PIN set successfully"}
    except Exception as e:
        logger.error(f"Failed to set vault PIN for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to set vault PIN")


@router.post("/pin/verify")
async def verify_vault_pin_endpoint(
    request: VerifyVaultPinRequest,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Verify the vault access PIN. Returns a short-lived vault session token."""
    uid = await get_current_user(authorization, x_user_id)
    pin = request.pin.strip()
    try:
        from firebase_admin_setup import get_firestore_db, Collections
        db = get_firestore_db()
        user_doc = db.collection(Collections.USERS).document(uid).get()
        if not user_doc.exists:
            raise HTTPException(status_code=404, detail="User not found")
        user_data = user_doc.to_dict()
        stored_hash = user_data.get("vaultPinHash", "")
        if not stored_hash:
            raise HTTPException(status_code=400, detail="Vault PIN not set. Call /vault/pin/setup first.")
        if not verify_vault_pin(pin, stored_hash):
            raise HTTPException(status_code=401, detail="Incorrect vault PIN")
        # Generate a short-lived vault session token (stored in Redis or in-memory)
        import secrets
        vault_token = secrets.token_urlsafe(32)
        from services.otp_service import otp_service
        session_key = f"vault_session:{uid}"
        otp_service._store_otp(session_key, vault_token, expiry_minutes=30)
        return {"status": "success", "vaultToken": vault_token, "expiresIn": 1800}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to verify vault PIN for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to verify vault PIN")


@router.get("/pin/status")
async def get_vault_pin_status(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Check if the user has set up a vault PIN."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from firebase_admin_setup import get_firestore_db, Collections
        db = get_firestore_db()
        user_doc = db.collection(Collections.USERS).document(uid).get()
        if not user_doc.exists:
            return {"pinEnabled": False}
        user_data = user_doc.to_dict()
        return {"pinEnabled": bool(user_data.get("vaultPinEnabled", False))}
    except Exception as e:
        logger.error(f"Failed to check vault PIN status for {uid}: {e}", exc_info=True)
        return {"pinEnabled": False}


@router.delete("/pin")
async def remove_vault_pin(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Remove the vault PIN for the current user."""
    uid = await get_current_user(authorization, x_user_id)
    try:
        from firebase_admin_setup import get_firestore_db, Collections
        db = get_firestore_db()
        db.collection(Collections.USERS).document(uid).set(
            {"vaultPinHash": None, "vaultPinEnabled": False},
            merge=True,
        )
        return {"status": "success", "message": "Vault PIN removed"}
    except Exception as e:
        logger.error(f"Failed to remove vault PIN for {uid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to remove vault PIN")
