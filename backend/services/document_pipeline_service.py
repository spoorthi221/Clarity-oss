import logging
from datetime import datetime
from typing import Optional
from services.document_vault_service import document_vault_service
from services.document_classifier_service import document_classifier_service
from services.document_parser_service import document_parser_service
from services.document_embedder import document_embedder
from services.storage_path_guard import ensure_user_scoped_storage_path
from services.retry_utils import retry_async
from services.document_ownership_service import verify_ownership

logger = logging.getLogger(__name__)


class DocumentPipelineService:
    """Coordinates the document processing pipeline from classification to embedding."""

    # --- Cross-Document Auto-Linking Rules ---
    # Maps document types to their related types and the relationship kind
    RELATIONSHIP_RULES = {
        "form_16": [
            {"relatedType": "form_26as", "relationship": "validates"},
            {"relatedType": "salary_slip", "relationship": "series"},
        ],
        "form_26as": [
            {"relatedType": "form_16", "relationship": "validates"},
            {"relatedType": "form_16a", "relationship": "validates"},
        ],
        "form_16a": [
            {"relatedType": "form_26as", "relationship": "validates"},
        ],
        "salary_slip": [
            {"relatedType": "form_16", "relationship": "series"},
        ],
        "cams_statement": [
            {"relatedType": "capital_gains_statement", "relationship": "related"},
        ],
        "capital_gains_statement": [
            {"relatedType": "cams_statement", "relationship": "related"},
            {"relatedType": "demat_statement", "relationship": "related"},
            {"relatedType": "broker_contract_note", "relationship": "related"},
        ],
        "investment_proof": [
            {"relatedType": "itr_acknowledgement", "relationship": "related"},
        ],
        "home_loan_interest_certificate": [
            {"relatedType": "loan_sanction", "relationship": "related"},
            {"relatedType": "itr_acknowledgement", "relationship": "related"},
        ],
        "loan_sanction": [
            {"relatedType": "home_loan_interest_certificate", "relationship": "related"},
            {"relatedType": "loan_repayment_schedule", "relationship": "series"},
        ],
        "epf_statement": [
            {"relatedType": "form_16", "relationship": "related"},
        ],
    }

    async def run_document_pipeline(self, uid: str, doc_id: str, storage_url: str, file_type: str):
        """Zero-Input Autonomous Pipeline: Classify -> Parse -> Embed -> Link"""
        try:
            logger.info(f"Starting pipeline for {doc_id} (user {uid})")
            safe_storage_url = ensure_user_scoped_storage_path(uid, storage_url)

            # Phase 1: Classification & Gamification (with retry for transient errors)
            classification = await retry_async(
                document_classifier_service.classify_document,
                uid, doc_id, safe_storage_url, file_type,
                max_attempts=3,
                base_delay=1.0,
                operation_name=f"Classification of {doc_id}",
            )
            document_type = classification.get("documentType", "unknown")
            financial_relevance = classification.get("financialRelevance", "ACCEPTED")

            # Reject clearly non-financial docs (keep record with rejected status for user visibility)
            if financial_relevance == "REJECTED" or document_type == "REJECTED_NON_FINANCIAL":
                reason = classification.get("rejectionReason", "Not a financial document")
                logger.warning(f"Document {doc_id} rejected: {reason}")
                document_vault_service.update_document(uid, doc_id, {
                    "parseStatus": "rejected",
                    "rejectionReason": reason,
                    "documentType": "REJECTED_NON_FINANCIAL",
                })
                return

            # Phases 2-4: Parse, Embed, Link
            await self.run_post_classification_pipeline(uid, doc_id, safe_storage_url, file_type, document_type)

        except Exception as e:
            logger.error(f"Background pipeline failed for user {uid} / doc {doc_id}: {e}", exc_info=True)
            try:
                document_vault_service.update_document(uid, doc_id, {"parseStatus": "failed"})
            except Exception:
                pass

    async def run_post_classification_pipeline(self, uid: str, doc_id: str, storage_url: str, file_type: str, document_type: str):
        """Run pipeline phases 2-4 (Parse, Embed, Link) after classification is already done.

        Called by run_document_pipeline internally, or by UploadToVaultTool when
        classification was awaited inline for immediate user feedback.
        """
        parse_result = None

        if document_type != "unknown":
            parse_result = await retry_async(
                document_parser_service.parse_document,
                uid, doc_id, storage_url, document_type, file_type,
                max_attempts=3,
                base_delay=1.0,
                operation_name=f"Parsing of {doc_id}",
            )
            structured_data = parse_result.structured_data
        else:
            structured_data = {}
            logger.info(f"Skipping parser for {doc_id} as document type is unknown")

        # Phase 2.5: Ownership Verification
        ownership_status = "unverified"
        try:
            ownership_result = await verify_ownership(uid, structured_data)
            ownership_status = ownership_result.status
            ownership_fields = {
                "ownershipStatus": ownership_result.status,
                "ownershipConfidence": ownership_result.confidence,
                "ownershipVerifiedAt": datetime.utcnow().isoformat() + "Z",
            }
            if ownership_result.detected_name:
                from services.security_service import encrypt_value
                ownership_fields["detectedOwnerName"] = encrypt_value(ownership_result.detected_name)
            if ownership_result.warning_message:
                ownership_fields["ownershipWarning"] = ownership_result.warning_message
            document_vault_service.update_document(uid, doc_id, ownership_fields)
            logger.info(f"Ownership check for {doc_id}: {ownership_result.status} (confidence={ownership_result.confidence})")
        except Exception as own_err:
            logger.warning(f"Ownership verification failed for {doc_id} (non-fatal): {own_err}")

        # Phase 3: Embedding
        doc = document_vault_service.get_document(uid, doc_id)
        raw_text = parse_result.raw_text if parse_result else (doc.get("extractedText", "") if doc else "")
        precomputed_chunks = parse_result.chunks if parse_result else None
        chunk_source = parse_result.parser_engine if parse_result else "default"
        document_embedder.embed_document(
            uid,
            doc_id,
            structured_data,
            raw_text,
            precomputed_chunks=precomputed_chunks,
            chunk_source=chunk_source,
            ownership_status=ownership_status,
        )

        # Phase 4: Cross-Document Auto-Linking
        try:
            self._auto_link_documents(uid, doc_id, document_type, doc)
        except Exception as link_err:
            logger.warning(f"Auto-linking failed for {doc_id} (non-fatal): {link_err}")

        logger.info(f"Completed pipeline for {doc_id} (user {uid})")

    def _auto_link_documents(self, uid: str, doc_id: str, document_type: str, current_doc: Optional[dict] = None):
        """Automatically link related documents based on type and financial year.

        Uses Firestore batch writes to atomically update all links,
        preventing race conditions when multiple documents are uploaded concurrently.
        """
        rules = self.RELATIONSHIP_RULES.get(document_type)
        if not rules:
            return

        current_fy = (current_doc or {}).get("financialYear")
        all_docs = document_vault_service.list_documents(uid)

        new_links = []
        reverse_updates: dict[str, list] = {}  # other_id -> list of reverse links to add

        for rule in rules:
            related_type = rule["relatedType"]
            relationship = rule["relationship"]

            for other_doc in all_docs:
                if other_doc.get("id") == doc_id:
                    continue
                if other_doc.get("parseStatus") != "completed":
                    continue

                other_type = other_doc.get("documentType", "")
                if other_type != related_type:
                    continue

                # If both have financial years, only link if they match
                other_fy = other_doc.get("financialYear")
                if current_fy and other_fy and current_fy != other_fy:
                    continue

                other_id = other_doc["id"]
                new_links.append({
                    "docId": other_id,
                    "relationship": relationship,
                    "type": related_type,
                })

                # Collect reverse link updates (don't write yet)
                other_existing_links = other_doc.get("relatedDocuments", [])
                already_linked = any(l.get("docId") == doc_id for l in other_existing_links)
                if not already_linked:
                    reverse_link = {
                        "docId": doc_id,
                        "relationship": relationship,
                        "type": document_type,
                    }
                    if other_id not in reverse_updates:
                        reverse_updates[other_id] = list(other_existing_links)
                    reverse_updates[other_id].append(reverse_link)

        if not new_links:
            return

        # Build final forward links
        existing_links = (current_doc or {}).get("relatedDocuments", [])
        existing_ids = {l.get("docId") for l in existing_links}
        for link in new_links:
            if link["docId"] not in existing_ids:
                existing_links.append(link)

        # Atomic batch write: update current doc + all reverse-linked docs together
        db = document_vault_service.db
        batch = db.batch()

        current_ref = db.collection("users").document(uid).collection("vault_documents").document(doc_id)
        batch.update(current_ref, {"relatedDocuments": existing_links})

        for other_id, links in reverse_updates.items():
            other_ref = db.collection("users").document(uid).collection("vault_documents").document(other_id)
            batch.update(other_ref, {"relatedDocuments": links})

        batch.commit()
        logger.info(f"Auto-linked {doc_id} to {len(new_links)} related document(s) (batch write)")


document_pipeline_service = DocumentPipelineService()
