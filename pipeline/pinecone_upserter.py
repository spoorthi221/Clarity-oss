"""
Pinecone Upserter
Uploads embeddings and metadata to Pinecone vector database
"""

import json
import logging
import uuid
from typing import List, Dict, Tuple, Optional
from pathlib import Path
import time

try:
    from pinecone import Pinecone, ServerlessSpec
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False
    logging.warning("Pinecone not installed. Install with: pip install pinecone-client")

from . import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PineconeUpserter:
    """Upload embeddings to Pinecone vector database"""
    
    def __init__(self, api_key: Optional[str] = None, 
                 index_name: Optional[str] = None,
                 dimension: int = 384):
        """
        Initialize Pinecone upserter
        
        Args:
            api_key: Pinecone API key (defaults to config)
            index_name: Index name (defaults to config)
            dimension: Vector dimension (384 for all-MiniLM-L6-v2)
        """
        if not PINECONE_AVAILABLE:
            logger.error("Pinecone not installed!")
            self.pc = None
            return
        
        self.api_key = api_key or config.PINECONE_API_KEY
        self.index_name = index_name or config.PINECONE_INDEX_NAME
        self.dimension = dimension
        
        if self.api_key == "your-api-key-here":
            logger.warning("⚠️  Pinecone API key not set in .env")
            self.pc = None
            return
        
        try:
            self.pc = Pinecone(api_key=self.api_key)
            logger.info(f"✓ Connected to Pinecone")
            self.index = self.pc.Index(self.index_name)
            logger.info(f"✓ Using index: {self.index_name}")
        except Exception as e:
            logger.error(f"Error connecting to Pinecone: {e}")
            self.pc = None
    
    def create_index_if_needed(self) -> bool:
        """Create Pinecone index if it doesn't exist"""
        if not self.pc:
            logger.error("Pinecone not connected")
            return False
        
        try:
            # List existing indexes
            indexes = self.pc.list_indexes()
            index_names = [idx.name for idx in indexes.indexes] if hasattr(indexes, 'indexes') else []
            
            if self.index_name in index_names:
                logger.info(f"✓ Index '{self.index_name}' already exists")
                return True
            
            logger.info(f"Creating index: {self.index_name}")
            self.pc.create_index(
                name=self.index_name,
                dimension=self.dimension,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1")
            )
            
            # Wait for index to be ready
            time.sleep(30)
            logger.info(f"✓ Index created successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            return False
    
    def load_embeddings(self, source: str) -> Optional[Dict]:
        """Load embeddings from disk"""
        embedding_file = config.DATA_EMBEDDINGS / f"{source}_embeddings.json"
        
        if not embedding_file.exists():
            logger.error(f"Embeddings file not found: {embedding_file}")
            return None
        
        try:
            with open(embedding_file, 'r') as f:
                data = json.load(f)
            logger.info(f"✓ Loaded {len(data['ids'])} embeddings for {source}")
            return data
        except Exception as e:
            logger.error(f"Error loading embeddings: {e}")
            return None
    
    def prepare_vectors(self, embeddings_data: Dict) -> List[Tuple]:
        """
        Prepare vectors for Pinecone upsert
        
        Returns:
            List of (id, vector, metadata) tuples
        """
        vectors = []
        ids = embeddings_data['ids']
        embeddings = embeddings_data['embeddings']
        metadatas = embeddings_data['metadatas']
        
        for i, (vid, embedding, metadata) in enumerate(zip(ids, embeddings, metadatas)):
            # Ensure metadata is serializable
            clean_metadata = {
                k: float(v) if isinstance(v, (int, float)) else str(v)
                for k, v in metadata.items()
            }
            vectors.append((vid, embedding, clean_metadata))
        
        return vectors
    
    def upsert_batch(self, vectors: List[Tuple], batch_size: int = 100) -> int:
        """
        Upsert vectors to Pinecone in batches
        
        Args:
            vectors: List of (id, embedding, metadata) tuples
            batch_size: Number of vectors per batch
            
        Returns:
            Total number of vectors upserted
        """
        if not self.index:
            logger.error("Index not available")
            return 0
        
        total_upserted = 0
        
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            
            # Convert to Pinecone format
            pinecone_vectors = [
                {
                    'id': vid,
                    'values': emb,
                    'metadata': meta
                }
                for vid, emb, meta in batch
            ]
            
            try:
                response = self.index.upsert(vectors=pinecone_vectors)
                upserted = response.upserted_count if hasattr(response, 'upserted_count') else len(batch)
                total_upserted += upserted
                
                logger.info(f"✓ Upserted batch {i//batch_size + 1}: {upserted} vectors")
                
            except Exception as e:
                logger.error(f"Error upserting batch: {e}")
        
        return total_upserted
    
    def upload_source(self, source: str) -> Tuple[int, str]:
        """
        Complete pipeline: Load → Prepare → Upsert
        
        Args:
            source: 'nse', 'bse', or 'documents'
            
        Returns:
            Tuple of (count, status_message)
        """
        logger.info(f"\n📤 Uploading {source} to Pinecone")
        
        # Load embeddings
        embeddings_data = self.load_embeddings(source)
        if not embeddings_data:
            return 0, f"Failed to load embeddings for {source}"
        
        # Prepare vectors
        vectors = self.prepare_vectors(embeddings_data)
        
        # Upsert
        total_upserted = self.upsert_batch(vectors)
        
        if total_upserted > 0:
            return total_upserted, f"✓ Upserted {total_upserted} vectors for {source}"
        else:
            return 0, f"✗ Failed to upsert {source}"
    
    def upload_all_sources(self) -> Dict[str, int]:
        """Upload all sources to Pinecone"""
        logger.info("\n🚀 Uploading all sources to Pinecone")
        
        if not self.pc:
            logger.error("Pinecone not connected. Check API key in .env")
            return {}
        
        # Create index if needed
        if not self.create_index_if_needed():
            logger.error("Failed to create/access index")
            return {}
        
        results = {}
        for source in ['nse', 'bse', 'documents']:
            count, message = self.upload_source(source)
            results[source] = count
            logger.info(message)
        
        total = sum(results.values())
        logger.info(f"\n✅ Total vectors uploaded: {total}")
        
        return results
    
    def query_index(self, query_vector: List[float], top_k: int = 5) -> List[Dict]:
        """
        Query the Pinecone index
        
        Args:
            query_vector: Query embedding vector
            top_k: Number of results to return
            
        Returns:
            List of matching documents with scores
        """
        if not self.index:
            logger.error("Index not available")
            return []
        
        try:
            results = self.index.query(
                vector=query_vector,
                top_k=top_k,
                include_metadata=True
            )
            
            matches = []
            for match in results.matches:
                matches.append({
                    'id': match.id,
                    'score': match.score,
                    'metadata': match.metadata
                })
            
            return matches
            
        except Exception as e:
            logger.error(f"Error querying index: {e}")
            return []


def main():
    """Example usage"""
    upserter = PineconeUpserter()
    upserter.upload_all_sources()


if __name__ == "__main__":
    main()
