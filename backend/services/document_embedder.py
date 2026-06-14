import logging
import json
from typing import Dict, Any, List, Optional

from pipeline.pinecone_upserter import PineconeUpserter
from pipeline.embedder import Embedder
from .document_vault_service import document_vault_service

logger = logging.getLogger(__name__)

class DocumentEmbedderService:
    """Takes parsed structured data and text and embeds them into Pinecone for AI retrieval."""
    
    def __init__(self):
        self.upserter = PineconeUpserter()
        self.embedder = Embedder()
        
    def embed_document(
        self,
        uid: str,
        doc_id: str,
        structured_data: Dict[str, Any],
        raw_text: str,
        precomputed_chunks: Optional[List[str]] = None,
        chunk_source: str = "default",
        ownership_status: str = "unverified",
    ):
        """Chunk document and upsert to a user-specific namespace in Pinecone."""
        if not self.upserter.index:
            logger.warning("Pinecone index not available, skipping embedding.")
            return
            
        logger.info(f"Generating embeddings for document {doc_id} of user {uid}")
        
        # 1. Create semantic chunks
        chunks = self._chunk_document(structured_data, raw_text, precomputed_chunks=precomputed_chunks)
        
        # 2. Embed chunks
        vectors = []
        for i, chunk in enumerate(chunks):
            # Using the Embedder class from pipeline
            vector = self.embedder.embed_text(chunk["text"])
            
            # Pinecone ID
            chunk_id = f"{doc_id}_chunk_{i}"
            
            # Metadata — SECURITY: Do NOT store full document text in Pinecone.
            # Pinecone metadata is not encrypted at rest. Store only non-sensitive
            # identifiers needed for retrieval. The actual text can be fetched from
            # Firestore (which supports field-level encryption) when needed.
            import hashlib as _hl
            metadata = {
                "source": "vault_document",
                "docId": doc_id,
                "userId": uid,
                "documentType": structured_data.get("type", "unknown"),
                "textHash": _hl.sha256(chunk["text"].encode()).hexdigest()[:16],
                "textLength": len(chunk["text"]),
                "chunkKind": chunk.get("kind", "raw_text"),
                "chunkSource": chunk_source,
                "chunkIndex": i,
                "ownershipStatus": ownership_status,
            }
            # Clean metadata (Pinecone only accepts str, int, float, bool, list of strings)
            metadata = {k: str(v) for k, v in metadata.items()}
            
            vectors.append({
                "id": chunk_id,
                "values": vector,
                "metadata": metadata
            })
            
        # 3. Upsert to Pinecone (using uid as namespace for total isolation and speed)
        NAMESPACE = f"user_{uid}"
        try:
            # Batch upsert
            batch_size = 100
            for i in range(0, len(vectors), batch_size):
                batch = vectors[i:i + batch_size]
                self.upserter.index.upsert(vectors=batch, namespace=NAMESPACE)
                
            logger.info(f"Successfully upserted {len(vectors)} chunks for {doc_id} into namespace {NAMESPACE}")
            
            # 4. Update Firestore doc to indicate embedding is done
            document_vault_service.update_document(uid, doc_id, {"embeddingId": f"ns_{NAMESPACE}_doc_{doc_id}"})
            
        except Exception as e:
            logger.error(f"Failed to upsert embeddings to Pinecone: {e}", exc_info=True)
            raise e

    def _chunk_document(
        self,
        structured_data: Dict[str, Any],
        raw_text: str,
        precomputed_chunks: Optional[List[str]] = None,
    ) -> List[Dict[str, str]]:
        """
        Creates meaningful chunks from structured JSON and raw text.
        """
        chunks = []
        
        # 1. Chunk structured JSON
        # Convert structured data into a readable semantic string block
        formatted_json = json.dumps(structured_data, indent=2)
        chunks.append({
            "text": f"Document Structured Data Summary:\n{formatted_json}",
            "kind": "structured_data",
        })
        
        # 2. Prefer parser-provided chunks when available; otherwise fall back to raw text windows.
        if precomputed_chunks:
            for chunk_text in precomputed_chunks:
                cleaned = (chunk_text or "").strip()
                if cleaned:
                    chunks.append({
                        "text": cleaned,
                        "kind": "docling_chunk",
                    })
        elif raw_text:
            chunk_size = 1000
            overlap = 200

            start = 0
            while start < len(raw_text):
                end = start + chunk_size
                chunk_text = raw_text[start:end].strip()
                if chunk_text:
                    chunks.append({
                        "text": chunk_text,
                        "kind": "raw_text_window",
                    })
                start += (chunk_size - overlap)
                
        return chunks

    def delete_document_embeddings(self, uid: str, doc_id: str):
        """Delete all chunks for a document. Uses metadata filter delete if available,
        otherwise loops with query+delete to handle documents with >1000 chunks."""
        if not self.upserter.index:
            return

        NAMESPACE = f"user_{uid}"
        try:
            # Try metadata-filter-based deletion first (supported by Pinecone serverless/pods >=v2)
            try:
                self.upserter.index.delete(
                    filter={"docId": {"$eq": doc_id}},
                    namespace=NAMESPACE,
                )
                logger.info(f"Deleted Pinecone chunks for {doc_id} via metadata filter")
                return
            except Exception:
                # Filter-based delete not supported; fall back to query-and-delete loop
                pass

            # Fallback: query-and-delete loop with max iteration limit
            dimension = getattr(self.embedder, 'dimension', 384)
            zero_vector = [0.0] * dimension
            total_deleted = 0
            max_iterations = 10

            for iteration in range(max_iterations):
                response = self.upserter.index.query(
                    vector=zero_vector,
                    top_k=1000,
                    namespace=NAMESPACE,
                    filter={"docId": {"$eq": doc_id}},
                    include_metadata=False,
                )

                ids_to_delete = [match.id for match in response.matches]
                if not ids_to_delete:
                    break

                self.upserter.index.delete(ids=ids_to_delete, namespace=NAMESPACE)
                total_deleted += len(ids_to_delete)

                # If we got fewer than 1000, we've deleted them all
                if len(ids_to_delete) < 1000:
                    break

            if total_deleted > 0:
                logger.info(f"Deleted {total_deleted} Pinecone chunks for {doc_id}")
            else:
                logger.info(f"No Pinecone chunks found to delete for {doc_id}")
        except Exception as e:
            logger.error(f"Error deleting pinecone chunks for {doc_id}: {e}", exc_info=True)

document_embedder = DocumentEmbedderService()
