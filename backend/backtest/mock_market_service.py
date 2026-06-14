"""
Mock Market Service for Backtesting
===================================
Serves historical data as if it were "live" data.
Used to test Agent performance on past market conditions.
"""

import sys
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import pandas as pd

# Add parent directory to path to import services
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False

logger = logging.getLogger(__name__)

class MockMarketService:
    """
    Simulates a live market service using historical data.
    The 'current' time is set to `reference_date`.
    """
    
    INDEX_TICKERS = {
        "NIFTY 50": "^NSEI",
        "SENSEX": "^BSESN",
        "BANK NIFTY": "^NSEBANK",
    }

    def __init__(self, reference_date: datetime):
        self.reference_date = reference_date
        self._cache = {}
        self._data_cache = {}  # Store full history here
        self._preload_data()

    def _preload_data(self):
        """Fetch 10 years of data for indices once."""
        if not YFINANCE_AVAILABLE:
            return

        logger.info(f"Preloading 10-year history for backtest (Reference: {self.reference_date.date()})...")
        
        tickers = list(self.INDEX_TICKERS.values())
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365 * 12) # 12 years buffer
        
        try:
            # Download all at once
            data = yf.download(
                tickers, 
                start=start_date, 
                end=end_date, 
                group_by='ticker',
                progress=False
            )
            self._data_cache = data
            logger.info("Market data preloaded successfully.")
        except Exception as e:
            logger.error(f"Failed to preload backtest data: {e}")

    def set_date(self, new_date: datetime):
        """Travel to a different date."""
        self.reference_date = new_date
        self._cache = {} # Clear request cache

    def get_index_data(self) -> Dict[str, Any]:
        """
        Return the 'live' index data for the reference date.
        """
        if not YFINANCE_AVAILABLE or self._data_cache.empty:
            return {"indices": [], "error": "No data"}

        indices = []
        # We need the data point exactly on reference_date, or the last trading day before it
        ref_ts = pd.Timestamp(self.reference_date.date())
        
        for name, ticker in self.INDEX_TICKERS.items():
            try:
                # Extract ticker frame
                if isinstance(self._data_cache.columns, pd.MultiIndex):
                     df = self._data_cache[ticker]
                else:
                     # If single ticker (unlikely here but safety)
                     df = self._data_cache
                
                # Filter up to reference date
                history = df.loc[:ref_ts]
                
                if history.empty:
                    continue
                    
                # Get the 'current' candle (last one in history)
                current_candle = history.iloc[-1]
                
                # Get 'yesterday' candle (2nd last)
                if len(history) > 1:
                    prev_candle = history.iloc[-2]
                else:
                    prev_candle = current_candle

                current_price = float(current_candle['Close'])
                prev_close = float(prev_candle['Close'])
                change = current_price - prev_close
                change_pct = (change / prev_close * 100) if prev_close != 0 else 0

                indices.append({
                    "name": name,
                    "value": round(current_price, 2),
                    "change": round(change, 2),
                    "change_percent": round(change_pct, 2)
                })
            except Exception as e:
                logger.warning(f"Error getting mock index data for {name}: {e}")

        return {
            "indices": indices,
            "timestamp": self.reference_date.isoformat(),
            "source": "backtest_mock"
        }

    def get_historical_data(self, symbol: str, interval: str = "1d") -> List[Dict[str, Any]]:
        """
        Return historical data UP TO the reference date.
        """
        # Map symbol -> ticker
        ticker = symbol
        if symbol == "NIFTY": ticker = "^NSEI"
        elif symbol == "BANKNIFTY": ticker = "^NSEBANK"
        # Add .NS if not index
        elif not symbol.startswith("^"): ticker = f"{symbol}.NS"

        # Note: We only preloaded indices. If agent asks for specific stocks, we might need to fetch them.
        # For this MVP, let's assume agent mostly looks at Nifty context.
        # If we need stock specific, we fetch on demand.
        
        try:
            # Check if it's in our preload
            if ticker in self.INDEX_TICKERS.values():
                 if isinstance(self._data_cache.columns, pd.MultiIndex):
                     df = self._data_cache[ticker]
                 else:
                     df = self._data_cache
            else:
                 # Fetch on demand for stocks
                 end_date = self.reference_date
                 # Fetch enough history
                 start_date = end_date - timedelta(days=365)
                 df = yf.download(ticker, start=start_date, end=end_date, progress=False)

            # Filter to hide future
            ref_ts = pd.Timestamp(self.reference_date.date())
            df = df.loc[:ref_ts]
            
            # Limit to last 30 candles for context (unless asked for more)
            df = df.tail(30)

            data = []
            for date, row in df.iterrows():
                data.append({
                    "date": date.isoformat(),
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": int(row["Volume"]) if "Volume" in row else 0
                })
            
            return data

        except Exception as e:
            logger.error(f"Mock history error for {symbol}: {e}")
            return []

    def get_nifty50_stocks(self):
        """Mock Nifty 50 stocks - for now return empty or simple list to avoid huge fetches."""
        return {"stocks": [], "error": "Not supported in backtest MVP"}
    
    # ── Kite Compatibility Layer ───────────────────────────────────
    def is_authenticated(self):
        """Pretend to be a logged-in Kite user."""
        return True

    def get_index_status(self, index: str) -> Dict[str, Any]:
        """
        Kite-compatible index status.
        MarketDataTool expects: {current, change, change_percent, trend}
        """
        # Map input name to our ticker
        idx_map = {
            "NIFTY 50": "^NSEI", "NIFTY50": "^NSEI", "NIFTY": "^NSEI",
            "SENSEX": "^BSESN", "BSE SENSEX": "^BSESN",
            "BANK NIFTY": "^NSEBANK", "BANKNIFTY": "^NSEBANK", "NIFTY BANK": "^NSEBANK"
        }
        
        ticker = idx_map.get(index.upper(), None)
        if not ticker:
             return {"error": "Index not found in mock"}

        data = self._get_cached_point(ticker)
        if not data:
             return {"error": "No data for date"}

        change_pct = data["change_percent"]
        trend = "NEUTRAL"
        if change_pct > 0.5: trend = "BULLISH"
        elif change_pct < -0.5: trend = "BEARISH"

        return {
             "current": data["current"],
             "change": data["change"],
             "change_percent": data["change_percent"],
             "trend": trend,
             "source": "mock_backtest",
             "technicals": data.get("technicals", {}),
             "technical_summary": data.get("technical_summary", "")
        }

    def get_market_snapshot(self) -> Dict[str, Any]:
        """
        Return a snapshot of major indices.
        """
        indices = self.get_index_data()
        return {
            "indices": indices.get("indices", []),
            "timestamp": self.reference_date.isoformat(),
            "market_status": "OPEN",
            "source": "mock_backtest"
        }

    def get_live_quote(self, symbol: str) -> Dict[str, Any]:
        """
        Return a mock quote for a stock.
        """
        # Add .NS if needed
        ticker = f"{symbol}.NS" if not symbol.endswith(".NS") and not symbol.startswith("^") else symbol
        
        # We might NOT have this in cache if we only preloaded indices.
        # But let's try.
        try:
             # Basic usage: If not in cache, fallback to index logic or fetch on demand?
             # For MVP Backtest, let's just return a dummy if not found, or try to fetch.
             # We can use _get_cached_point if we implement it generic.
             data = self._get_cached_point(ticker)
             if data:
                 return {
                     "last_price": data["current"],
                     "change": data["change"],
                     "change_percent": data["change_percent"],
                     "volume": 0, # Mock
                     "high": data["current"] * 1.01, # Mock
                     "low": data["current"] * 0.99,  # Mock
                     "source": "mock_backtest",
                     "technicals": data.get("technicals", {}),
                     "technical_summary": data.get("technical_summary", "")
                 }
             return {"error": "Symbol not found in mock cache"}
        except Exception as e:
            return {"error": str(e)}

    def _get_cached_point(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Helper to get data point for reference date from cached DF."""
        try:
            if self._data_cache.empty:
                 return None
            
            # Extract ticker frame
            if isinstance(self._data_cache.columns, pd.MultiIndex):
                 # Check if ticker is in columns
                 if ticker not in self._data_cache.columns.levels[0]:
                      return None
                 df = self._data_cache[ticker]
            else:
                 df = self._data_cache
            
            ref_ts = pd.Timestamp(self.reference_date.date())
            history = df.loc[:ref_ts]
            
            if history.empty:
                return None
                
            current_candle = history.iloc[-1]
            if len(history) > 1:
                prev_candle = history.iloc[-2]
            else:
                prev_candle = current_candle

            current_price = float(current_candle['Close'])
            prev_close = float(prev_candle['Close'])
            change = current_price - prev_close
            change_pct = (change / prev_close * 100) if prev_close != 0 else 0
            
            # Calculate Technicals on the fly for the history slice
            # We need enough history for calculation (200 days + buffer)
            calc_start = ref_ts - pd.Timedelta(days=400)
            calc_df = df.loc[calc_start:ref_ts].copy()
            
            technicals = self._calculate_technicals(calc_df)
            
            return {
                "current": round(current_price, 2),
                "change": round(change, 2),
                "change_percent": round(change_pct, 2),
                "technicals": technicals,
                "technical_summary": self._generate_technical_summary(technicals, current_price)
            }
        except Exception as e:
            logger.error(f"_get_cached_point error: {e}")
            return None

    def _calculate_technicals(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate RSI and SMAs."""
        if df.empty: return {}
        
        # SMAs
        df['SMA_20'] = df['Close'].rolling(window=20).mean()
        df['SMA_50'] = df['Close'].rolling(window=50).mean()
        df['SMA_200'] = df['Close'].rolling(window=200).mean()
        
        # RSI 14
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        last = df.iloc[-1]
        return {
            "rsi": round(last['RSI'], 2) if not pd.isna(last['RSI']) else 50,
            "sma_20": round(last['SMA_20'], 2) if not pd.isna(last['SMA_20']) else 0,
            "sma_50": round(last['SMA_50'], 2) if not pd.isna(last['SMA_50']) else 0,
            "sma_200": round(last['SMA_200'], 2) if not pd.isna(last['SMA_200']) else 0,
        }

    def _generate_technical_summary(self, tech: Dict[str, float], price: float) -> str:
        """Generate a human-readable summary of technicals."""
        if not tech: return "No technical data."
        
        rsi = tech.get('rsi', 50)
        sma20 = tech.get('sma_20', 0)
        sma50 = tech.get('sma_50', 0)
        sma200 = tech.get('sma_200', 0)
        
        summary = []
        
        # RSI
        if rsi > 70: summary.append(f"RSI Overbought ({rsi}) - Potential Pullback")
        elif rsi < 35: summary.append(f"RSI Oversold ({rsi}) - Potential Bounce")
        else: summary.append(f"RSI Neutral ({rsi})")
        
        # Trend
        if price > sma200: summary.append("Long-term Uptrend (>200 SMA)")
        else: summary.append("Long-term Downtrend (<200 SMA)")
        
        if price > sma20: summary.append("Short-term Bullish (>20 SMA)")
        else: summary.append("Short-term Bearish (<20 SMA)")
        
        # Crosses
        if sma50 > sma200: summary.append("Golden Cross active (50 > 200)")
        elif sma50 < sma200: summary.append("Death Cross active (50 < 200)")
        
        return ", ".join(summary)

    def get_sector_performance(self, sector: str) -> Dict[str, Any]:
        """Mock sector performance using main index data as proxy for MVP."""
        return self.get_index_status("NIFTY 50")

    def get_all_sector_performance(self) -> List[Dict[str, Any]]:
        """Mock all sector performance."""
        # For MVP, just return main indices as sectors
        return [
            self.get_index_status("NIFTY 50"),
            self.get_index_status("BANK NIFTY")
        ]
