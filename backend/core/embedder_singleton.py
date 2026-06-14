"""
Embedder Singleton
Ensures only one embedder instance is loaded (saves 240MB RAM)
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Singleton instance
_embedder_instance: Optional['DocumentEmbedder'] = None


def get_embedder():
    """
    Get singleton embedder instance

    Benefits:
    - Single model load (80MB RAM instead of 320MB for 4 specialists)
    - Faster specialist initialization (no model loading)
    - Shared cache across specialists

    Returns:
        DocumentEmbedder instance
    """
    global _embedder_instance

    if _embedder_instance is None:
        from pipeline.embedder import DocumentEmbedder

        logger.info("🔧 Initializing singleton embedder (first use)...")
        _embedder_instance = DocumentEmbedder()
        logger.info("✅ Singleton embedder ready (shared across all specialists)")

    return _embedder_instance


def reset_embedder():
    """Reset embedder (useful for testing)"""
    global _embedder_instance
    _embedder_instance = None
