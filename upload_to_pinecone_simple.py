#!/usr/bin/env python3
"""
Simple Pinecone Uploader
Uses simple embeddings (hash-based or random) for now, can be replaced with real embeddings later
"""

import os
import sys
import json
import logging
from pathlib import Path
import uuid
import hashlib
import numpy as np

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_EMBEDDINGS = PROJECT_ROOT / "data" / "embeddings"

def generate_simple_embedding(text: str, dimension: int = 384) -> list:
    """Generate a simple embedding based on text hash (for testing)"""
    hash_obj = hashlib.sha256(text.encode())
    hash_bytes = hash_obj.digest()
    
    # Convert hash to float array
    np.random.seed(int.from_bytes(hash_bytes[:4], 'big'))
    embedding = np.random.normal(0, 1, dimension)
    
    # Normalize
    embedding = embedding / np.linalg.norm(embedding)
    
    return embedding.tolist()

def generate_and_save_embeddings(chunk_files: list) -> int:
    """Generate simple embeddings for all chunks"""
    logger.info(f"\n🔄 Generating embeddings for {len(chunk_files)} chunk files...")
    
    DATA_EMBEDDINGS.mkdir(parents=True, exist_ok=True)
    total_embeddings = 0
    
    for chunk_file in chunk_files:
        try:
            with open(chunk_file, 'r') as f:
                chunks = json.load(f)
            
            logger.info(f"  Processing: {chunk_file.name}")
            
            embeddings_data = []
            for chunk in chunks:
                text = chunk['text']
                embedding = generate_simple_embedding(text, dimension=384)
                
                embeddings_data.append({
                    'id': str(uuid.uuid4()),
                    'text': text[:200],  # Preview
                    'embedding': embedding,
                    'metadata': chunk.get('metadata', {})
                })
            
            # Save
            output_file = DATA_EMBEDDINGS / chunk_file.name
            with open(output_file, 'w') as f:
                json.dump(embeddings_data, f)
            
            total_embeddings += len(embeddings_data)
            logger.info(f"    ✓ {len(embeddings_data)} embeddings")
        
        except Exception as e:
            logger.error(f"    ✗ Error: {e}")
    
    logger.info(f"✅ Total embeddings generated: {total_embeddings}")
    return total_embeddings

def upload_to_pinecone(embedding_files: list) -> int:
    """Upload to Pinecone"""
    logger.info(f"\n🚀 Uploading {len(embedding_files)} files to Pinecone...")
    
    # Load .env
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / "backend" / ".env")
    load_dotenv(PROJECT_ROOT / ".env")
    
    api_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX_NAME", "clarity-knowledge-base")
    
    if not api_key or api_key == "your-api-key-here":
        logger.error("✗ PINECONE_API_KEY not set")
        return 0
    
    try:
        from pinecone import Pinecone, ServerlessSpec
        
        pc = Pinecone(api_key=api_key)
        logger.info(f"✓ Connected to Pinecone")
        
        # Create/get index
        try:
            indexes = pc.list_indexes()
            index_names = [idx.name for idx in indexes.indexes] if hasattr(indexes, 'indexes') else []
            
            if index_name not in index_names:
                logger.info(f"  Creating index: {index_name}...")
                pc.create_index(
                    name=index_name,
                    dimension=384,
                    metric="cosine",
                    spec=ServerlessSpec(cloud="aws", region="us-east-1")
                )
                import time
                time.sleep(5)  # Wait for index creation
            
            logger.info(f"✓ Using index: {index_name}")
        except Exception as e:
            logger.warning(f"Index creation: {e}")
        
        index = pc.Index(index_name)
        
        # Upload embeddings
        total_vectors = 0
        for emb_file in embedding_files:
            try:
                with open(emb_file, 'r') as f:
                    embeddings_data = json.load(f)
                
                logger.info(f"  Uploading {emb_file.name}...")
                
                # Prepare vectors
                vectors = []
                for item in embeddings_data:
                    vectors.append({
                        'id': item['id'],
                        'values': item['embedding'],
                        'metadata': {
                            **item['metadata'],
                            'text_preview': item['text']
                        }
                    })
                
                # Upsert in batches
                batch_size = 50
                for i in range(0, len(vectors), batch_size):
                    batch = vectors[i:i+batch_size]
                    try:
                        index.upsert(vectors=batch)
                    except Exception as e:
                        logger.warning(f"    Batch upsert: {e}")
                
                total_vectors += len(vectors)
                logger.info(f"    ✓ {len(vectors)} vectors")
            
            except Exception as e:
                logger.error(f"    ✗ Error: {e}")
        
        logger.info(f"\n✅ Total vectors uploaded: {total_vectors}")
        return total_vectors
    
    except ImportError:
        logger.error("✗ pinecone-client not installed")
        return 0
    except Exception as e:
        logger.error(f"✗ Upload failed: {e}")
        return 0

def main():
    logger.info("="*70)
    logger.info("EMBEDDINGS + PINECONE UPLOAD (Simple Mode)")
    logger.info("="*70)
    
    # Find chunk files
    chunk_files = sorted(DATA_PROCESSED.rglob("*_chunks.json"))
    if not chunk_files:
        logger.error("✗ No chunk files found")
        return False
    
    logger.info(f"Found {len(chunk_files)} chunk files")
    
    # Generate embeddings
    total_embeddings = generate_and_save_embeddings(chunk_files)
    if total_embeddings == 0:
        logger.error("✗ No embeddings generated")
        return False
    
    # Upload
    embedding_files = sorted(DATA_EMBEDDINGS.glob("*_chunks.json"))
    total_uploaded = upload_to_pinecone(embedding_files)
    
    logger.info("\n" + "="*70)
    logger.info("✅ COMPLETE")
    logger.info("="*70)
    logger.info(f"Embeddings: {total_embeddings}")
    logger.info(f"Uploaded to Pinecone: {total_uploaded}")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
