"""
Document Embedder
Generates embeddings for text chunks using sentence-transformers (local, no API needed)
"""

import logging
from typing import List
import asyncio
import numpy as np

logger = logging.getLogger(__name__)


class DocumentEmbedder:
    """
    Generate embeddings for documents using sentence-transformers

    Uses all-MiniLM-L6-v2 by default:
    - Runs locally (no API needed)
    - Fast inference
    - 384 dimensions
    - Good for semantic search
    """

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        batch_size: int = 32,
    ):
        """
        Initialize embedder

        Args:
            model_name: HuggingFace model name
            batch_size: Texts to process at once
        """
        self.model_name = model_name
        self.batch_size = batch_size
        self.model = None
        self._dimension = None

        # Lazy load model
        self._load_model()

        logger.info(f"✅ DocumentEmbedder initialized: {model_name} ({self.embedding_dimension}d)")

    def _load_model(self):
        """Lazy load the sentence-transformers model"""
        if self.model is not None:
            return

        try:
            from sentence_transformers import SentenceTransformer

            logger.info(f"Loading model: {self.model_name}...")
            self.model = SentenceTransformer(self.model_name)

            # Get embedding dimension
            test_embedding = self.model.encode("test", show_progress_bar=False)
            self._dimension = len(test_embedding)

            logger.info(f"✅ Model loaded: {self._dimension}d embeddings")

        except ImportError:
            logger.error("sentence-transformers not installed. Run: pip install sentence-transformers")
            raise
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise

    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for a single text

        Args:
            text: Text to embed

        Returns:
            Embedding vector (list of floats)
        """
        try:
            # Clean text
            text = text.strip()
            if not text:
                # Return zero vector for empty text
                return [0.0] * self.embedding_dimension

            # Generate embedding
            embedding = self.model.encode(
                text,
                show_progress_bar=False,
                convert_to_numpy=True,
            )

            return embedding.tolist()

        except Exception as e:
            logger.error(f"Error embedding text: {e}")
            # Return zero vector on error
            return [0.0] * self.embedding_dimension

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts (async wrapper)

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        # Run in thread pool to not block event loop
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._embed_batch_sync, texts)

    def _embed_batch_sync(self, texts: List[str]) -> List[List[float]]:
        """Synchronous batch embedding"""
        try:
            # Clean texts
            texts = [t.strip() if t else "" for t in texts]

            if not texts:
                return []

            # Generate embeddings
            embeddings = self.model.encode(
                texts,
                batch_size=self.batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
            )

            return embeddings.tolist()

        except Exception as e:
            logger.error(f"Error embedding batch: {e}")
            # Return zero vectors on error
            return [[0.0] * self.embedding_dimension for _ in texts]

    def embed_documents(self, documents: List[dict]) -> List[dict]:
        """
        Embed documents with text field

        Args:
            documents: List of dicts with 'text' field

        Returns:
            Documents with 'embedding' field added
        """
        texts = [doc.get("text", "") for doc in documents]
        embeddings = self._embed_batch_sync(texts)

        for doc, embedding in zip(documents, embeddings):
            doc["embedding"] = embedding

        return documents

    @property
    def embedding_dimension(self) -> int:
        """Return the embedding dimension"""
        if self._dimension is None:
            self._load_model()
        return self._dimension


# Legacy compatibility class
class Embedder(DocumentEmbedder):
    """Alias for DocumentEmbedder (backwards compatibility)"""
    pass


# Convenience function
def embed_text(text: str, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> List[float]:
    """
    Quick function to embed a single text

    Usage:
        vector = embed_text("This is a test")
    """
    embedder = DocumentEmbedder(model_name=model_name)
    return embedder.embed_text(text)


async def embed_batch(
    texts: List[str],
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> List[List[float]]:
    """
    Quick function to embed multiple texts

    Usage:
        vectors = await embed_batch(["text 1", "text 2", "text 3"])
    """
    embedder = DocumentEmbedder(model_name=model_name)
    return await embedder.embed_batch(texts)


if __name__ == "__main__":
    # Test embedder
    import asyncio
    logging.basicConfig(level=logging.INFO)

    embedder = DocumentEmbedder()

    # Test single embedding
    text = "This is a test document about Indian stock markets"
    embedding = embedder.embed_text(text)
    print(f"Single embedding dimension: {len(embedding)}")
    print(f"First 5 values: {embedding[:5]}")

    # Test batch embedding
    texts = [
        "Nifty 50 index rises to new high",
        "RBI keeps repo rate unchanged",
        "FII inflows surge in February",
    ]

    async def test_batch():
        embeddings = await embedder.embed_batch(texts)
        print(f"\nBatch embeddings: {len(embeddings)} vectors")
        for i, emb in enumerate(embeddings):
            print(f"  Text {i+1}: {len(emb)}d vector")

    asyncio.run(test_batch())
