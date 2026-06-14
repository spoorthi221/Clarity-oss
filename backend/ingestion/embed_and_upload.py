"""
Embedding and Upload Pipeline
Embeds processed documents and uploads to Pinecone
"""

import asyncio
import logging
from typing import List, Dict, Any
from pathlib import Path
import json
from datetime import datetime
import os

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)


class EmbeddingPipeline:
    """
    Pipeline to embed documents and upload to Pinecone

    Steps:
    1. Load processed documents
    2. Generate embeddings (batch)
    3. Upload to Pinecone with metadata
    4. Track progress
    """

    def __init__(self):
        # Try to import required services
        try:
            from pipeline.embedder import DocumentEmbedder
            from pipeline.pinecone_upserter import PineconeUpserter
            self.embedder = DocumentEmbedder()
            self.upserter = PineconeUpserter()
            self.available = True
        except Exception as e:
            logger.warning(f"Embedding services not available: {e}")
            self.available = False

        self.stats = {
            "documents_processed": 0,
            "embeddings_generated": 0,
            "vectors_uploaded": 0,
            "errors": 0,
        }

    async def process_and_upload(
        self,
        chunks: List[Dict[str, Any]],
        namespace: str = "indian_market_data",
        batch_size: int = 100,
    ):
        """
        Process chunks: embed and upload to Pinecone

        Args:
            chunks: List of document chunks from processor
            namespace: Pinecone namespace
            batch_size: Number of docs to process at once
        """
        if not self.available:
            logger.error("Embedding services not available. Check Pinecone config.")
            return

        logger.info(f"Processing {len(chunks)} chunks for upload...")

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]

            try:
                # 1. Generate embeddings
                texts = [chunk["text"] for chunk in batch]
                embeddings = await self._batch_embed(texts)

                # 2. Prepare vectors for Pinecone
                vectors = []
                for j, chunk in enumerate(batch):
                    # Embeddings are already lists, no need to call .tolist()
                    embedding = embeddings[j]
                    if hasattr(embedding, 'tolist'):
                        embedding = embedding.tolist()

                    vector = {
                        "id": chunk["id"],
                        "values": embedding,
                        "metadata": {
                            **chunk["metadata"],
                            "text_preview": chunk["text"][:200],  # First 200 chars
                            "uploaded_at": datetime.now().isoformat(),
                        }
                    }
                    vectors.append(vector)

                # 3. Upload to Pinecone
                self.upserter.upsert_vectors(vectors, namespace=namespace)

                self.stats["documents_processed"] += len(batch)
                self.stats["embeddings_generated"] += len(embeddings)
                self.stats["vectors_uploaded"] += len(vectors)

                logger.info(
                    f"Uploaded batch {i // batch_size + 1}: "
                    f"{len(vectors)} vectors to namespace '{namespace}'"
                )

            except Exception as e:
                logger.error(f"Error processing batch {i // batch_size + 1}: {e}")
                self.stats["errors"] += 1

        logger.info(f"✅ Upload complete! Stats: {self.stats}")

        return self.stats

    async def _batch_embed(self, texts: List[str]) -> List:
        """Generate embeddings for batch of texts"""
        # Use existing embedder
        embeddings = []

        for text in texts:
            try:
                embedding = self.embedder.embed_text(text)
                embeddings.append(embedding)
            except Exception as e:
                logger.error(f"Error embedding text: {e}")
                # Use zero vector as fallback
                embeddings.append([0.0] * 384)

        return embeddings


# Orchestrator function
async def ingest_data_pipeline(
    scraper_output_dir: str,
    namespace: str = "indian_market_data",
):
    """
    Complete data ingestion pipeline

    1. Load scraped data
    2. Process into chunks
    3. Embed
    4. Upload to Pinecone

    Args:
        scraper_output_dir: Directory with scraped JSONL files
        namespace: Pinecone namespace to upload to
    """
    from ingestion.processors.document_processor import DocumentProcessor

    output_dir = Path(scraper_output_dir)

    if not output_dir.exists():
        logger.error(f"Output directory not found: {output_dir}")
        return

    # Initialize
    processor = DocumentProcessor()
    pipeline = EmbeddingPipeline()

    # Find all JSONL files
    jsonl_files = list(output_dir.glob("*.jsonl"))

    logger.info(f"Found {len(jsonl_files)} data files to process")

    all_chunks = []

    # Process each file
    for jsonl_file in jsonl_files:
        logger.info(f"Processing {jsonl_file.name}...")

        raw_docs = []

        # Load JSONL
        with jsonl_file.open() as f:
            for line in f:
                try:
                    doc = json.loads(line)
                    raw_docs.append(doc)
                except Exception as e:
                    logger.error(f"Error loading line: {e}")

        # Process into chunks
        chunks = processor.process_batch(raw_docs)
        all_chunks.extend(chunks)

        logger.info(f"  → {len(raw_docs)} docs → {len(chunks)} chunks")

    logger.info(f"\nTotal: {len(all_chunks)} chunks ready for embedding")

    # Embed and upload
    if all_chunks:
        stats = await pipeline.process_and_upload(all_chunks, namespace=namespace)
        return stats
    else:
        logger.warning("No chunks to upload")
        return {}


if __name__ == "__main__":
    # Test pipeline
    logging.basicConfig(level=logging.INFO)

    # Example: Process NSE data
    asyncio.run(ingest_data_pipeline(
        scraper_output_dir="ingestion/data/nse",
        namespace="nse_data"
    ))
