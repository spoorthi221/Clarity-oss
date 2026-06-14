"""
Embedding Generator
Converts text chunks into vector embeddings using Sentence Transformers
"""

import json
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple

import json
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from . import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Embedder:
    """Generate semantic embeddings for text chunks"""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initialize embedder with Sentence Transformer model
        
        Args:
            model_name: HuggingFace model identifier
                - all-MiniLM-L6-v2: 384 dims (fast, good quality)
                - all-mpnet-base-v2: 768 dims (slower, better quality)
        """
        self.model_name = model_name
        self.model = None
        self.dimension = 384  # Default for MiniLM
        
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(f"Loading embedding model: {model_name}")
            self.model = SentenceTransformer(model_name)
            self.dimension = self.model.get_sentence_embedding_dimension()
            logger.info(f"✓ Model loaded. Dimension: {self.dimension}")
        except ImportError:
            logger.error("sentence-transformers not installed. Install with: pip install sentence-transformers")
        except Exception as e:
            logger.error(f"Error loading model: {e}")
    
    def embed_text(self, text: str) -> np.ndarray:

        """
        Generate embedding for single text
        
        Args:
            text: Input text to embed
            
        Returns:
            Numpy array of embeddings (1D)
        """
        try:
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding
        except Exception as e:
            logger.error(f"Error embedding text: {e}")
            return np.zeros(self.dimension)
    
    def embed_batch(self, texts: List[str], batch_size: int = 32) -> List[np.ndarray]:
        """
        Generate embeddings for multiple texts efficiently
        
        Args:
            texts: List of texts to embed
            batch_size: Batch size for processing
            
        Returns:
            List of embeddings (each 1D numpy array)
        """
        try:
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                show_progress_bar=True
            )
            return [emb for emb in embeddings]
        except Exception as e:
            logger.error(f"Error batch embedding: {e}")
            return [np.zeros(self.dimension) for _ in texts]
    
    def load_chunks(self, source: str) -> List[Dict]:
        """
        Load chunks from processed data directory
        
        Args:
            source: 'nse', 'bse', or 'documents'
            
        Returns:
            List of chunk dictionaries
        """
        if source == 'nse':
            chunk_dir = config.DATA_PROCESSED_NSE
        elif source == 'bse':
            chunk_dir = config.DATA_PROCESSED_BSE
        elif source == 'documents':
            chunk_dir = config.DATA_PROCESSED_DOCUMENTS
        else:
            logger.error(f"Unknown source: {source}")
            return []
        
        if not chunk_dir.exists():
            logger.warning(f"Directory not found: {chunk_dir}")
            return []
        
        chunks = []
        json_files = list(chunk_dir.glob("*.json"))
        logger.info(f"Found {len(json_files)} JSON files in {source}")
        
        for json_file in json_files:
            try:
                with open(json_file, 'r') as f:
                    file_chunks = json.load(f)
                    chunks.extend(file_chunks)
                logger.info(f"✓ Loaded {len(file_chunks)} chunks from {json_file.name}")
            except Exception as e:
                logger.error(f"Error loading {json_file.name}: {e}")
        
        return chunks
    
    def embed_chunks(self, chunks: List[Dict], source: str) -> Tuple[List[str], List[Dict], List[np.ndarray]]:
        """
        Embed all chunks with metadata preserved
        
        Args:
            chunks: List of chunk dictionaries with 'text' and 'metadata'
            source: Source name for tracking
            
        Returns:
            Tuple of (ids, metadatas, embeddings)
        """
        if not chunks:
            logger.warning("No chunks to embed")
            return [], [], []
        
        # Extract texts
        texts = [chunk['text'] for chunk in chunks]
        metadatas = [chunk['metadata'] for chunk in chunks]
        
        logger.info(f"Embedding {len(texts)} chunks from {source}")
        embeddings = self.embed_batch(texts)
        
        # Generate IDs
        ids = [f"{source}_{i}" for i in range(len(chunks))]
        
        logger.info(f"✓ Created {len(embeddings)} embeddings")
        return ids, metadatas, embeddings
    
    def save_embeddings(self, ids: List[str], metadatas: List[Dict], 
                       embeddings: List[np.ndarray], source: str) -> bool:
        """
        Save embeddings and metadata to disk
        
        Args:
            ids: Vector IDs
            metadatas: Metadata dictionaries
            embeddings: Embedding vectors
            source: Source name
            
        Returns:
            Success boolean
        """
        try:
            output_file = config.DATA_EMBEDDINGS / f"{source}_embeddings.json"
            
            # Prepare data
            data = {
                'ids': ids,
                'embeddings': [emb.tolist() for emb in embeddings],
                'metadatas': metadatas,
                'model': self.model_name,
                'dimension': self.dimension,
                'count': len(ids)
            }
            
            with open(output_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            logger.info(f"✓ Saved {len(ids)} embeddings to {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving embeddings: {e}")
            return False
    
    def process_source(self, source: str) -> Tuple[int, str]:
        """
        Complete pipeline: Load chunks → Embed → Save
        
        Args:
            source: 'nse', 'bse', or 'documents'
            
        Returns:
            Tuple of (count, status_message)
        """
        logger.info(f"\n🔄 Processing {source} embeddings")
        
        # Load chunks
        chunks = self.load_chunks(source)
        if not chunks:
            return 0, f"No chunks found for {source}"
        
        # Embed
        ids, metadatas, embeddings = self.embed_chunks(chunks, source)
        
        # Save
        success = self.save_embeddings(ids, metadatas, embeddings, source)
        
        if success:
            return len(ids), f"✓ Embedded {len(ids)} chunks"
        else:
            return 0, f"✗ Failed to save embeddings"
    
    def process_all_sources(self) -> Dict[str, int]:
        """Process all available sources"""
        logger.info("\n🚀 Processing all sources")
        
        results = {}
        for source in ['nse', 'bse', 'documents']:
            count, message = self.process_source(source)
            results[source] = count
            logger.info(message)
        
        total = sum(results.values())
        logger.info(f"\n✅ Total embeddings created: {total}")
        
        return results


def main():
    """Example usage"""
    embedder = Embedder(model_name=config.EMBEDDING_MODEL)
    embedder.process_all_sources()


if __name__ == "__main__":
    main()
