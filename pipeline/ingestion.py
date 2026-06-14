"""
Main Ingestion Pipeline Orchestrator
Coordinates all steps: NSE/BSE processing → Embedding → Pinecone upload
"""

import logging
from typing import Dict
from .nse_processor import NSEProcessor
from .bse_processor import BSEProcessor
from .embedder import Embedder
from .pinecone_upserter import PineconeUpserter
from . import config

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class IngestionPipeline:
    """Complete data ingestion pipeline"""
    
    def __init__(self):
        self.nse_processor = NSEProcessor(chunk_size=30)
        self.bse_processor = BSEProcessor(chunk_size=30)
        self.embedder = Embedder(model_name=config.EMBEDDING_MODEL)
        self.upserter = PineconeUpserter()
    
    def run_processing_stage(self) -> Dict[str, int]:
        """
        Stage 1: Process NSE/BSE data into chunks
        
        Returns:
            Dictionary with chunk counts by source
        """
        logger.info("\n" + "="*60)
        logger.info("STAGE 1: DATA PROCESSING")
        logger.info("="*60)
        
        results = {}
        
        # Process NSE
        nse_chunks = self.nse_processor.process_all_files()
        results['nse_chunks'] = nse_chunks
        logger.info(f"NSE: {nse_chunks} chunks created")
        
        # Process BSE
        bse_chunks = self.bse_processor.process_all_files()
        results['bse_chunks'] = bse_chunks
        logger.info(f"BSE: {bse_chunks} chunks created")
        
        logger.info(f"\nTotal chunks: {nse_chunks + bse_chunks}")
        return results
    
    def run_embedding_stage(self) -> Dict[str, int]:
        """
        Stage 2: Generate embeddings for all chunks
        
        Returns:
            Dictionary with embedding counts by source
        """
        logger.info("\n" + "="*60)
        logger.info("STAGE 2: EMBEDDING GENERATION")
        logger.info("="*60)
        
        results = self.embedder.process_all_sources()
        
        total = sum(results.values())
        logger.info(f"\nTotal embeddings: {total}")
        return results
    
    def run_upload_stage(self) -> Dict[str, int]:
        """
        Stage 3: Upload embeddings to Pinecone
        
        Returns:
            Dictionary with upload counts by source
        """
        logger.info("\n" + "="*60)
        logger.info("STAGE 3: PINECONE UPLOAD")
        logger.info("="*60)
        
        results = self.upserter.upload_all_sources()
        
        total = sum(results.values())
        logger.info(f"\nTotal vectors uploaded: {total}")
        return results
    
    def run_full_pipeline(self) -> Dict:
        """
        Run complete ingestion pipeline: Processing → Embedding → Upload
        
        Returns:
            Dictionary with results from all stages
        """
        logger.info("\n" + "🚀"*30)
        logger.info("CLARITY DATA INGESTION PIPELINE")
        logger.info("🚀"*30)
        
        results = {
            'processing': self.run_processing_stage(),
            'embedding': self.run_embedding_stage(),
            'upload': self.run_upload_stage()
        }
        
        logger.info("\n" + "="*60)
        logger.info("PIPELINE COMPLETE ✅")
        logger.info("="*60)
        logger.info(f"Results: {results}")
        
        return results


def main():
    """Run the full pipeline"""
    pipeline = IngestionPipeline()
    pipeline.run_full_pipeline()


if __name__ == "__main__":
    main()
