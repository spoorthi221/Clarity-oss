"""
Pinecone Upserter
Upload embeddings to Pinecone vector database
"""

import os
import logging
from typing import List, Dict, Any, Optional
from pinecone import Pinecone, ServerlessSpec
import time

logger = logging.getLogger(__name__)


class PineconeUpserter:
    """
    Upload vectors to Pinecone

    Handles:
    - Index creation
    - Batch upserts
    - Namespace management
    - Error handling
    """

    def __init__(
        self,
        index_name: Optional[str] = None,
        dimension: int = 384,  # Updated for sentence-transformers/all-MiniLM-L6-v2
        metric: str = "cosine",
        cloud: str = "aws",
        region: str = "us-east-1",
    ):
        """
        Initialize Pinecone upserter

        Args:
            index_name: Pinecone index name (from env if not provided)
            dimension: Vector dimension
            metric: Distance metric (cosine, euclidean, dotproduct)
            cloud: Cloud provider
            region: Cloud region
        """
        # Get API key
        api_key = os.getenv("PINECONE_API_KEY")
        if not api_key:
            raise ValueError("PINECONE_API_KEY not found in environment")

        # Get index name
        self.index_name = index_name or os.getenv("PINECONE_INDEX_NAME", "clarity-knowledge-base")
        self.dimension = dimension
        self.metric = metric
        self.cloud = cloud
        self.region = region

        # Initialize Pinecone
        self.pc = Pinecone(api_key=api_key)

        # Connect to or create index
        self._ensure_index_exists()

        logger.info(f"✅ PineconeUpserter initialized: {self.index_name}")

    def _ensure_index_exists(self):
        """Create index if it doesn't exist"""
        try:
            # Check if index exists
            existing_indexes = [idx.name for idx in self.pc.list_indexes()]

            if self.index_name in existing_indexes:
                logger.info(f"Index '{self.index_name}' already exists")
                self.index = self.pc.Index(self.index_name)
            else:
                logger.info(f"Creating index '{self.index_name}'...")

                # Create serverless index
                self.pc.create_index(
                    name=self.index_name,
                    dimension=self.dimension,
                    metric=self.metric,
                    spec=ServerlessSpec(
                        cloud=self.cloud,
                        region=self.region,
                    ),
                )

                # Wait for index to be ready
                while not self.pc.describe_index(self.index_name).status['ready']:
                    logger.info("Waiting for index to be ready...")
                    time.sleep(1)

                self.index = self.pc.Index(self.index_name)
                logger.info(f"✅ Index '{self.index_name}' created")

        except Exception as e:
            logger.error(f"Error ensuring index exists: {e}")
            raise

    def upsert_vectors(
        self,
        vectors: List[Dict[str, Any]],
        namespace: str = "default",
        batch_size: int = 100,
    ) -> Dict[str, int]:
        """
        Upload vectors to Pinecone

        Args:
            vectors: List of dicts with 'id', 'values', 'metadata'
            namespace: Pinecone namespace
            batch_size: Vectors per batch

        Returns:
            Stats dict with upserted_count
        """
        if not vectors:
            logger.warning("No vectors to upsert")
            return {"upserted_count": 0}

        try:
            total_upserted = 0

            # Upsert in batches
            for i in range(0, len(vectors), batch_size):
                batch = vectors[i:i + batch_size]

                # Format for Pinecone
                upsert_batch = []
                for vec in batch:
                    upsert_batch.append({
                        "id": vec["id"],
                        "values": vec["values"],
                        "metadata": vec.get("metadata", {}),
                    })

                # Upsert
                response = self.index.upsert(
                    vectors=upsert_batch,
                    namespace=namespace,
                )

                total_upserted += response.upserted_count
                logger.info(f"Upserted batch {i//batch_size + 1}: {response.upserted_count} vectors")

            logger.info(f"✅ Total upserted: {total_upserted} vectors to namespace '{namespace}'")

            return {
                "upserted_count": total_upserted,
                "namespace": namespace,
            }

        except Exception as e:
            logger.error(f"Error upserting vectors: {e}")
            return {"upserted_count": 0, "error": str(e)}

    def query(
        self,
        vector: List[float],
        namespace: str = "default",
        top_k: int = 5,
        filter: Optional[Dict] = None,
        include_metadata: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Query vectors by similarity

        Args:
            vector: Query vector
            namespace: Pinecone namespace
            top_k: Number of results
            filter: Metadata filter
            include_metadata: Include metadata in results

        Returns:
            List of matches with id, score, metadata
        """
        try:
            response = self.index.query(
                vector=vector,
                namespace=namespace,
                top_k=top_k,
                filter=filter,
                include_metadata=include_metadata,
            )

            matches = []
            for match in response.matches:
                matches.append({
                    "id": match.id,
                    "score": match.score,
                    "metadata": match.metadata if include_metadata else {},
                })

            return matches

        except Exception as e:
            logger.error(f"Error querying vectors: {e}")
            return []

    def query_index(
        self,
        query_vector: List[float],
        top_k: int = 5,
        namespace: str = "default",
        filter: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        """
        Backward-compatible query wrapper used by existing RAG tooling.

        Mirrors the signature used in other PineconeUpserter implementations.
        """
        return self.query(
            vector=query_vector,
            namespace=namespace,
            top_k=top_k,
            filter=filter,
            include_metadata=True,
        )

    def delete_namespace(self, namespace: str):
        """Delete all vectors in a namespace"""
        try:
            self.index.delete(delete_all=True, namespace=namespace)
            logger.info(f"✅ Deleted namespace '{namespace}'")
        except Exception as e:
            logger.error(f"Error deleting namespace: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """Get index statistics"""
        try:
            stats = self.index.describe_index_stats()
            return {
                "total_vector_count": stats.total_vector_count,
                "dimension": stats.dimension,
                "namespaces": stats.namespaces,
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {}


if __name__ == "__main__":
    # Test Pinecone upserter
    logging.basicConfig(level=logging.INFO)

    upserter = PineconeUpserter()

    # Test vector
    test_vectors = [
        {
            "id": "test-1",
            "values": [0.1] * 384,
            "metadata": {
                "text": "Test document 1",
                "source": "TEST",
            },
        },
        {
            "id": "test-2",
            "values": [0.2] * 384,
            "metadata": {
                "text": "Test document 2",
                "source": "TEST",
            },
        },
    ]

    # Upsert
    result = upserter.upsert_vectors(test_vectors, namespace="test")
    print(f"\nUpsert result: {result}")

    # Get stats
    stats = upserter.get_stats()
    print(f"\nIndex stats: {stats}")

    # Clean up test data
    upserter.delete_namespace("test")
    print("\nTest cleanup complete")
