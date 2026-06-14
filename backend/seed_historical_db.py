"""
Seed Historical Database — One-time data download + computation
================================================================
Downloads 10+ years of NIFTY 50 and BankNIFTY daily data from yfinance,
computes derived columns (returns, regimes, forward returns, drawdowns),
and saves as parquet files for the HistoricalDB to load.

Usage:
    python seed_historical_db.py              # Full 10yr seed
    python seed_historical_db.py --update     # Update with latest data only
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
import numpy as np

# yfinance for free historical data
try:
    import yfinance as yf
except ImportError:
    print("❌ yfinance not installed. Run: pip install yfinance")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"


# ============================================================================
# DOWNLOAD
# ============================================================================

def download_index_data(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """Download daily OHLCV data from yfinance."""
    logger.info(f"Downloading {symbol} from {start_date} to {end_date}...")

    ticker = yf.Ticker(symbol)
    df = ticker.history(start=start_date, end=end_date, interval="1d")

    if df.empty:
        logger.error(f"No data returned for {symbol}")
        return pd.DataFrame()

    # Clean up
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df.index = pd.to_datetime(df.index).tz_localize(None)  # Remove timezone
    df = df.dropna()

    logger.info(f"  ✓ {symbol}: {len(df)} rows ({df.index.min().date()} to {df.index.max().date()})")
    return df


# ============================================================================
# COMPUTE DERIVED COLUMNS
# ============================================================================

def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add all derived columns to the OHLCV DataFrame."""

    # --- Basic returns ---
    df["daily_return"] = df["Close"].pct_change() * 100  # Percentage
    df["gap_pct"] = (df["Open"] - df["Close"].shift(1)) / df["Close"].shift(1) * 100

    # --- Volume metrics ---
    df["volume_ma20"] = df["Volume"].rolling(20).mean()
    df["volume_ratio"] = df["Volume"] / df["volume_ma20"]

    # --- Moving averages ---
    df["dma_50"] = df["Close"].rolling(50).mean()
    df["dma_200"] = df["Close"].rolling(200).mean()
    df["dma_200_slope"] = df["dma_200"].diff(20)  # 20-day change in 200-DMA

    # --- Drawdown from ATH ---
    df["ath"] = df["Close"].cummax()
    df["dd_from_ath"] = (df["Close"] - df["ath"]) / df["ath"] * 100

    # --- Days since ATH ---
    ath_dates = df["Close"] == df["ath"]
    days_since = []
    last_ath_idx = 0
    for i in range(len(df)):
        if ath_dates.iloc[i]:
            last_ath_idx = i
        days_since.append(i - last_ath_idx)
    df["days_since_ath"] = days_since

    # --- Volatility (20-day rolling std of daily returns) ---
    df["volatility_20d"] = df["daily_return"].rolling(20).std()

    # --- Regime tagging ---
    df["regime"] = "consolidation"  # default

    bull_mask = (df["Close"] > df["dma_200"]) & (df["dma_200_slope"] > 0)
    bear_mask = (df["Close"] < df["dma_200"]) & (df["dma_200_slope"] < 0)
    volatile_mask = df["volatility_20d"] > df["volatility_20d"].rolling(252).quantile(0.8)

    # Apply in order of priority (volatile overrides bull/bear)
    df.loc[bull_mask, "regime"] = "bull"
    df.loc[bear_mask, "regime"] = "bear"
    df.loc[volatile_mask, "regime"] = "volatile"

    # --- Forward returns (what happened AFTER this day) ---
    df["fwd_1d"] = df["Close"].shift(-1) / df["Close"] * 100 - 100
    df["fwd_5d"] = df["Close"].shift(-5) / df["Close"] * 100 - 100
    df["fwd_10d"] = df["Close"].shift(-10) / df["Close"] * 100 - 100
    df["fwd_20d"] = df["Close"].shift(-20) / df["Close"] * 100 - 100

    # --- Intraday range ---
    df["intraday_range"] = (df["High"] - df["Low"]) / df["Low"] * 100

    return df


# ============================================================================
# MAIN
# ============================================================================

def seed(update_only: bool = False):
    """Main seed function."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Date range
    if update_only:
        # Only fetch last 30 days
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
    else:
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = "2015-01-01"  # 10+ years

    # yfinance tickers for Indian indices
    indices = {
        "nifty": "^NSEI",       # NIFTY 50
        "banknifty": "^NSEBANK", # BankNIFTY
    }

    for name, symbol in indices.items():
        output_path = DATA_DIR / f"{name}_history.parquet"

        # Download
        df = download_index_data(symbol, start_date, end_date)
        if df.empty:
            logger.error(f"Skipping {name} — no data")
            continue

        if update_only and output_path.exists():
            # Merge with existing data
            existing = pd.read_parquet(output_path)
            # Remove computed columns from existing before merge
            base_cols = ["Open", "High", "Low", "Close", "Volume"]
            existing = existing[base_cols]
            df = pd.concat([existing, df[base_cols]])
            df = df[~df.index.duplicated(keep="last")]  # Remove duplicates, keep latest
            df = df.sort_index()
            logger.info(f"  Merged: {len(df)} total rows for {name}")

        # Compute all features
        df = compute_features(df)

        # Save
        df.to_parquet(output_path, engine="pyarrow")
        logger.info(f"  ✓ Saved {name} → {output_path} ({len(df)} rows, {output_path.stat().st_size / 1024:.0f} KB)")

        # Print summary
        print(f"\n{'='*60}")
        print(f"  {name.upper()} Summary")
        print(f"{'='*60}")
        print(f"  Rows: {len(df)}")
        print(f"  Date range: {df.index.min().date()} → {df.index.max().date()}")
        print(f"  Regime distribution:")
        regime_counts = df["regime"].value_counts()
        for regime, count in regime_counts.items():
            print(f"    {regime:15s}: {count:5d} days ({count/len(df)*100:.1f}%)")
        print(f"  Big down days (>2%): {(df['daily_return'] < -2).sum()}")
        print(f"  Big up days (>2%): {(df['daily_return'] > 2).sum()}")
        print(f"  Max single-day drop: {df['daily_return'].min():.1f}%")
        print(f"  Max single-day gain: {df['daily_return'].max():.1f}%")
        print(f"  Current regime: {df.iloc[-1]['regime']}")
        print(f"  Drawdown from ATH: {df.iloc[-1]['dd_from_ath']:.1f}%")

    print(f"\n✅ Seed complete! Parquet files saved to {DATA_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Clarity Historical Pattern Database")
    parser.add_argument("--update", action="store_true", help="Update with latest data only (last 60 days)")
    args = parser.parse_args()
    seed(update_only=args.update)
