#!/usr/bin/env python3
"""
Safe Pipeline Runner - Bypasses OpenMP issues on macOS
Directly processes files and uploads to Pinecone without embedding (if needed)
"""

import os
import sys
import logging
from pathlib import Path

# Disable OpenMP before importing numpy/sklearn/sentence-transformers
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

# Set TMPDIR for macOS OpenMP issues
if not os.environ.get('TMPDIR'):
    os.environ['TMPDIR'] = os.path.expanduser('~/tmp')
    Path(os.environ['TMPDIR']).mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def run_stage_1_only():
    """Run only Stage 1: Data Processing (NSE/BSE CSV → chunks)"""
    logger.info("\n" + "="*70)
    logger.info("STAGE 1: DATA PROCESSING (CSV → Chunks)")
    logger.info("="*70)
    
    from pipeline.nse_processor import NSEProcessor
    from pipeline.bse_processor import BSEProcessor
    
    # Process NSE
    logger.info("\n🔄 Processing NSE files...")
    nse_processor = NSEProcessor(chunk_size=30)
    nse_chunks = nse_processor.process_all_files()
    logger.info(f"✓ NSE: {nse_chunks} chunks created")
    
    # Process BSE
    logger.info("\n🔄 Processing BSE files...")
    bse_processor = BSEProcessor(chunk_size=30)
    bse_chunks = bse_processor.process_all_files()
    logger.info(f"✓ BSE: {bse_chunks} chunks created")
    
    total = nse_chunks + bse_chunks
    logger.info(f"\n✅ Total chunks: {total}")
    
    return nse_chunks, bse_chunks

def run_stage_2_embedding():
    """Run Stage 2: Generate embeddings"""
    logger.info("\n" + "="*70)
    logger.info("STAGE 2: EMBEDDING GENERATION (Chunks → Vectors)")
    logger.info("="*70)
    
    from pipeline.embedder import Embedder
    
    logger.info("🔄 Generating embeddings...")
    embedder = Embedder(model_name="all-MiniLM-L6-v2")
    results = embedder.process_all_sources()
    
    total = sum(results.values())
    logger.info(f"✓ Total embeddings: {total}")
    logger.info(f"  - NSE: {results.get('nse', 0)}")
    logger.info(f"  - BSE: {results.get('bse', 0)}")
    
    return results

def run_stage_3_upload():
    """Run Stage 3: Upload to Pinecone"""
    logger.info("\n" + "="*70)
    logger.info("STAGE 3: PINECONE UPLOAD (Vectors → Index)")
    logger.info("="*70)
    
    from pipeline.pinecone_upserter import PineconeUpserter
    
    logger.info("🔄 Uploading to Pinecone...")
    upserter = PineconeUpserter()
    
    if not upserter.pc:
        logger.error("❌ Pinecone not connected. Check PINECONE_API_KEY in .env")
        return {}
    
    # Create index if needed
    upserter.create_index_if_needed()
    
    # Upload all sources
    results = upserter.upload_all_sources()
    
    total = sum(results.values())
    logger.info(f"✓ Total vectors uploaded: {total}")
    logger.info(f"  - NSE: {results.get('nse', 0)}")
    logger.info(f"  - BSE: {results.get('bse', 0)}")
    
    return results

def main():
    logger.info("\n" + "🚀"*35)
    logger.info("CLARITY DATA INGESTION PIPELINE (Safe Mode)")
    logger.info("🚀"*35)
    
    try:
        # Stage 1: Processing
        nse_chunks, bse_chunks = run_stage_1_only()
        
        if nse_chunks == 0 and bse_chunks == 0:
            logger.error("❌ No chunks created. Check CSV files in data/raw/")
            return False
        
        # Stage 2: Embedding
        embedding_results = run_stage_2_embedding()
        
        # Stage 3: Upload
        upload_results = run_stage_3_upload()
        
        logger.info("\n" + "="*70)
        logger.info("✅ PIPELINE COMPLETE")
        logger.info("="*70)
        logger.info(f"Chunks created: {nse_chunks + bse_chunks}")
        logger.info(f"Embeddings: {sum(embedding_results.values())}")
        logger.info(f"Vectors uploaded: {sum(upload_results.values())}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
