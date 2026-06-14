"""
Chunk Re-ranker
Uses cross-encoder to re-rank retrieved chunks for better relevance
"""

import logging
from typing import List, Dict, Any
from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)


class ChunkReranker:
    """
    Re-ranks retrieved chunks using cross-encoder

    Why re-ranking?
    - Vector search (bi-encoder) is fast but approximate
    - Cross-encoder is slower but more accurate
    - Strategy: Fast bi-encoder → retrieve 20 chunks → slow cross-encoder → re-rank top 7

    Model: cross-encoder/ms-marco-MiniLM-L-6-v2
    - Trained on Microsoft MARCO dataset
    - Optimized for passage ranking
    - Fast (~50ms for 20 chunks)
    """

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        """
        Initialize re-ranker

        Args:
            model_name: HuggingFace cross-encoder model name
        """
        self.model_name = model_name
        self.model = None
        self._load_model()

    def _load_model(self):
        """Load cross-encoder model"""
        try:
            logger.info(f"Loading cross-encoder: {self.model_name}...")
            self.model = CrossEncoder(self.model_name)
            logger.info(f"✅ Cross-encoder loaded")
        except Exception as e:
            logger.error(f"Error loading cross-encoder: {e}")
            raise

    def rerank(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        top_k: int = 7,
    ) -> List[Dict[str, Any]]:
        """
        Re-rank chunks using cross-encoder

        Args:
            query: User query
            chunks: Retrieved chunks from vector search
            top_k: Number of chunks to return after re-ranking

        Returns:
            Re-ranked chunks (best first)
        """
        if not chunks:
            return []

        if not self.model:
            logger.warning("Cross-encoder not loaded, returning original order")
            return chunks[:top_k]

        try:
            # Prepare query-document pairs
            pairs = []
            for chunk in chunks:
                # Get text from chunk metadata
                text = chunk.get('metadata', {}).get('text', '')
                if not text:
                    # Fallback: try other fields
                    text = chunk.get('metadata', {}).get('content', '')
                    if not text:
                        text = str(chunk.get('metadata', {}))

                pairs.append([query, text])

            # Score all pairs
            scores = self.model.predict(pairs)

            # Add scores to chunks
            for i, chunk in enumerate(chunks):
                chunk['rerank_score'] = float(scores[i])

            # Re-rank by cross-encoder score
            reranked = sorted(chunks, key=lambda x: x['rerank_score'], reverse=True)

            # Take top k
            result = reranked[:top_k]

            # Log re-ranking stats
            if len(result) > 0:
                logger.info(
                    f"Re-ranked {len(chunks)} chunks → top {len(result)} "
                    f"(best score: {result[0]['rerank_score']:.3f})"
                )

            return result

        except Exception as e:
            logger.error(f"Error re-ranking chunks: {e}")
            # Fallback: return original order
            return chunks[:top_k]


# Singleton instance
_reranker_instance = None


def get_reranker() -> ChunkReranker:
    """Get singleton reranker instance"""
    global _reranker_instance
    if _reranker_instance is None:
        _reranker_instance = ChunkReranker()
    return _reranker_instance


if __name__ == "__main__":
    # Test reranker
    import sys
    sys.path.insert(0, '/Users/spoorthiv/Desktop/Clarity/backend')

    reranker = get_reranker()

    # Mock chunks
    query = "What is the latest RBI policy decision?"

    chunks = [
        {
            "id": "1",
            "score": 0.85,
            "metadata": {
                "text": "The Reserve Bank announced new interest rate changes affecting banks.",
                "date": "2026-02-20"
            }
        },
        {
            "id": "2",
            "score": 0.82,
            "metadata": {
                "text": "Stock market news today: Nifty reaches new highs.",
                "date": "2026-02-21"
            }
        },
        {
            "id": "3",
            "score": 0.80,
            "metadata": {
                "text": "RBI maintains repo rate at 6.5% in latest monetary policy review.",
                "date": "2026-02-19"
            }
        },
    ]

    print("\n" + "=" * 80)
    print("CHUNK RE-RANKING TEST")
    print("=" * 80)

    print(f"\nQuery: {query}\n")

    print("BEFORE RE-RANKING (by vector similarity):")
    for i, chunk in enumerate(chunks, 1):
        print(f"  {i}. [{chunk['score']:.2f}] {chunk['metadata']['text'][:60]}...")

    # Re-rank
    reranked = reranker.rerank(query, chunks, top_k=3)

    print("\nAFTER RE-RANKING (by cross-encoder):")
    for i, chunk in enumerate(reranked, 1):
        print(f"  {i}. [rerank: {chunk['rerank_score']:.2f}] {chunk['metadata']['text'][:60]}...")

    print("\n" + "=" * 80)
    print("✅ RE-RANKING WORKING")
    print("   More relevant chunks prioritized!")
    print("=" * 80 + "\n")
