#!/usr/bin/env python3
"""
Direct data processor - bypasses class structure to avoid import hangs
"""

import os
import sys
import json
import pandas as pd
import logging
from pathlib import Path
from datetime import datetime

# Disable OpenMP
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = Path(__file__).parent
DATA_RAW_NSE = PROJECT_ROOT / "data" / "raw" / "nse"
DATA_RAW_BSE = PROJECT_ROOT / "data" / "raw" / "bse"
DATA_PROCESSED_NSE = PROJECT_ROOT / "data" / "processed" / "nse_chunks"
DATA_PROCESSED_BSE = PROJECT_ROOT / "data" / "processed" / "bse_chunks"

def df_to_text(df: pd.DataFrame, ticker: str) -> str:
    """Convert dataframe to readable text"""
    lines = []
    lines.append(f"Market Data for {ticker}")
    lines.append(f"Period: {df['Date'].min()} to {df['Date'].max()}")
    lines.append("")
    lines.append("Summary Statistics:")
    lines.append(f"  Average Close: ₹{df['Close'].mean():.2f}")
    lines.append(f"  High: ₹{df['Close'].max():.2f}")
    lines.append(f"  Low: ₹{df['Close'].min():.2f}")
    if 'Volume' in df.columns:
        lines.append(f"  Total Volume: {df['Volume'].sum():,.0f}")
    return "\n".join(lines)

def process_csv_file(filepath: Path, source: str, output_dir: Path, chunk_size: int = 30) -> int:
    """Process single CSV file and save chunks"""
    try:
        ticker = filepath.stem.upper()
        logger.info(f"Processing {source}: {filepath.name}")
        
        # Load CSV
        df = pd.read_csv(filepath)
        
        # Validate
        if 'Date' not in df.columns or 'Close' not in df.columns:
            logger.warning(f"  ✗ Missing required columns")
            return 0
        
        logger.info(f"  ✓ Loaded {len(df)} rows")
        
        # Sort and parse dates
        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date')
        
        # Create chunks
        chunks = []
        for idx in range(0, len(df), chunk_size):
            chunk_df = df.iloc[idx:idx + chunk_size]
            if len(chunk_df) == 0:
                continue
            
            text = df_to_text(chunk_df, ticker)
            
            metadata = {
                'source': source,
                'ticker': ticker,
                'start_date': chunk_df['Date'].min().strftime('%Y-%m-%d'),
                'end_date': chunk_df['Date'].max().strftime('%Y-%m-%d'),
                'rows': len(chunk_df),
                'avg_close': float(chunk_df['Close'].mean()),
                'data_type': 'market_data'
            }
            
            chunks.append({
                'text': text,
                'metadata': metadata
            })
        
        if not chunks:
            return 0
        
        # Save chunks
        output_file = output_dir / f"{ticker}_chunks.json"
        with open(output_file, 'w') as f:
            json.dump(chunks, f, indent=2)
        
        logger.info(f"  ✓ Created {len(chunks)} chunks → {output_file.name}")
        return len(chunks)
        
    except Exception as e:
        logger.error(f"  ✗ Error: {e}")
        return 0

def main():
    logger.info("="*70)
    logger.info("DIRECT CSV PROCESSOR")
    logger.info("="*70)
    
    total_chunks = 0
    
    # Process NSE
    logger.info(f"\n📊 NSE Files ({DATA_RAW_NSE})")
    if DATA_RAW_NSE.exists():
        nse_files = sorted(DATA_RAW_NSE.glob("*.csv"))
        logger.info(f"Found {len(nse_files)} NSE files")
        
        DATA_PROCESSED_NSE.mkdir(parents=True, exist_ok=True)
        for fp in nse_files:
            chunks = process_csv_file(fp, "NSE", DATA_PROCESSED_NSE)
            total_chunks += chunks
    
    # Process BSE
    logger.info(f"\n📊 BSE Files ({DATA_RAW_BSE})")
    if DATA_RAW_BSE.exists():
        bse_files = sorted(DATA_RAW_BSE.glob("*.csv"))
        logger.info(f"Found {len(bse_files)} BSE files")
        
        DATA_PROCESSED_BSE.mkdir(parents=True, exist_ok=True)
        for fp in bse_files:
            chunks = process_csv_file(fp, "BSE", DATA_PROCESSED_BSE)
            total_chunks += chunks
    
    logger.info("\n" + "="*70)
    logger.info(f"✅ PROCESSING COMPLETE: {total_chunks} chunks created")
    logger.info("="*70)
    
    return total_chunks > 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
