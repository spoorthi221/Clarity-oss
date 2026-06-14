#!/usr/bin/env python3
"""
Embedder + Pinecone Uploader
Generates embeddings and uploads to Pinecone
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import List, Dict
import uuid

os.environ['OMP_NUM_THREADS'] = '1'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = Path(__file__).parent
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_EMBEDDINGS = PROJECT_ROOT / "data" / "embeddings"

def load_env():
    """Load .env file"""
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
    load_dotenv(PROJECT_ROOT / "backend" / ".env")

def generate_embeddings(chunk_files: List[Path], embedding_model: str = "all-MiniLM-L6-v2") -> Dict[str, List]:
    """Generate embeddings for all chunks"""
    logger.info(f"\n🚀 Generating embeddings using {embedding_model}...")
    
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(embedding_model)
        logger.info(f"✓ Model loaded: {embedding_model}")
    except Exception as e:
        logger.error(f"✗ Failed to load embedding model: {e}")
        return {}
    
    results = {}
    DATA_EMBEDDINGS.mkdir(parents=True, exist_ok=True)
    
    for chunk_file in chunk_files:
        try:
            with open(chunk_file, 'r') as f:
                chunks = json.load(f)
            
            logger.info(f"  Processing: {chunk_file.name} ({len(chunks)} chunks)")
            
            embeddings_data = []
            for chunk in chunks:
                text = chunk['text']
                embedding = model.encode(text)
                
                embeddings_data.append({
                    'id': str(uuid.uuid4()),
                    'text': text,
                    'embedding': embedding.tolist(),
                    'metadata': chunk.get('metadata', {})
                })
            
            # Save embeddings
            output_file = DATA_EMBEDDINGS / chunk_file.name
            with open(output_file, 'w') as f:
                json.dump(embeddings_data, f)
            
            results[chunk_file.stem] = embeddings_data
            logger.info(f"  ✓ Saved {len(embeddings_data)} embeddings to {output_file.name}")
        
        except Exception as e:
            logger.error(f"  ✗ Error processing {chunk_file.name}: {e}")
    
    total = sum(len(v) for v in results.values())
    logger.info(f"\n✅ Total embeddings generated: {total}")
    return results

def upload_to_pinecone(embedding_files: List[Path]) -> int:
    """Upload embeddings to Pinecone"""
    logger.info(f"\n🚀 Uploading to Pinecone...")
    
    # Load env
    load_env()
    api_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX_NAME", "clarity-knowledge-base")
    
    if not api_key or api_key == "your-api-key-here":
        logger.warning("⚠️  PINECONE_API_KEY not set in .env - skipping upload")
        logger.info("Add PINECONE_API_KEY to .env to enable Pinecone upload")
        return 0
    
    try:
        from pinecone import Pinecone, ServerlessSpec
        
        pc = Pinecone(api_key=api_key)
        logger.info(f"✓ Connected to Pinecone")
        
        # Create index if needed
        try:
            indexes = pc.list_indexes()
            index_names = [idx.name for idx in indexes.indexes] if hasattr(indexes, 'indexes') else []
            
            if index_name not in index_names:
                logger.info(f"Creating index: {index_name}")
                pc.create_index(
                    name=index_name,
                    dimension=384,
                    metric="cosine",
                    spec=ServerlessSpec(cloud="aws", region="us-east-1")
                )
                logger.info(f"✓ Index created: {index_name}")
            else:
                logger.info(f"✓ Index exists: {index_name}")
        except Exception as e:
            logger.warning(f"Index check failed: {e}")
        
        # Get index
        index = pc.Index(index_name)
        
        # Upload embeddings
        total_uploaded = 0
        for emb_file in embedding_files:
            try:
                with open(emb_file, 'r') as f:
                    embeddings_data = json.load(f)
                
                logger.info(f"  Uploading {emb_file.name} ({len(embeddings_data)} vectors)...")
                
                # Batch upsert
                vectors_to_upsert = []
                for item in embeddings_data:
                    vectors_to_upsert.append({
                        'id': item['id'],
                        'values': item['embedding'],
                        'metadata': {
                            **item['metadata'],
                            'text_preview': item['text'][:200]
                        }
                    })
                
                # Upsert in batches
                batch_size = 100
                for i in range(0, len(vectors_to_upsert), batch_size):
                    batch = vectors_to_upsert[i:i+batch_size]
                    index.upsert(vectors=batch)
                
                total_uploaded += len(embeddings_data)
                logger.info(f"  ✓ Uploaded {len(embeddings_data)} vectors")
            
            except Exception as e:
                logger.error(f"  ✗ Error uploading {emb_file.name}: {e}")
        
        logger.info(f"\n✅ Total vectors uploaded: {total_uploaded}")
        return total_uploaded
    
    except Exception as e:
        logger.error(f"✗ Pinecone upload failed: {e}")
        return 0

def main():
    logger.info("="*70)
    logger.info("EMBEDDING GENERATION + PINECONE UPLOAD")
    logger.info("="*70)
    
    # Find chunk files
    chunk_files = sorted(DATA_PROCESSED.rglob("*_chunks.json"))
    if not chunk_files:
        logger.error("No chunk files found in data/processed/")
        return False
    
    logger.info(f"Found {len(chunk_files)} chunk files")
    
    # Generate embeddings
    embeddings_dict = generate_embeddings(chunk_files)
    if not embeddings_dict:
        logger.error("No embeddings generated")
        return False
    
    # Upload to Pinecone
    embedding_files = sorted(DATA_EMBEDDINGS.glob("*_chunks.json"))
    total_uploaded = upload_to_pinecone(embedding_files)
    
    logger.info("\n" + "="*70)
    logger.info("✅ PIPELINE COMPLETE")
    logger.info("="*70)
    logger.info(f"Chunks processed: {len(chunk_files)}")
    logger.info(f"Vectors uploaded to Pinecone: {total_uploaded}")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
