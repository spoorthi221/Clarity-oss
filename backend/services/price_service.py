"""
Price Service - Yahoo Finance Fallback
Reliable price history for Indian stocks
"""

import yfinance as yf
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import pandas as pd
from services.indian_market_service import _normalize_yf_symbol

logger = logging.getLogger(__name__)


class PriceService:
    """
    Price data service with Yahoo Finance

    Why Yahoo Finance?
    - More reliable than NSE API (no 503 errors)
    - Free and stable
    - Good historical data
    - Works for all Indian stocks (NSE + BSE)
    """

    @staticmethod
    def get_price_history(
        symbol: str,
        period: str = "1y"
    ) -> List[Dict[str, Any]]:
        """
        Get historical price data from Yahoo Finance

        Args:
            symbol: NSE symbol (e.g., "RELIANCE")
            period: "1mo", "3mo", "6mo", "1y", "3y", "5y"

        Returns:
            List of {date, open, high, low, close, volume}
        """
        try:
            # Yahoo Finance uses .NS suffix for NSE stocks
            ticker = _normalize_yf_symbol(symbol)

            logger.info(f"Fetching price history for {symbol} from Yahoo Finance")

            # Fetch data
            stock = yf.Ticker(ticker)
            hist = stock.history(period=period)

            if hist.empty:
                logger.warning(f"No price data found for {symbol}")
                return []

            # Convert to list of dicts
            history = []
            for date, row in hist.iterrows():
                history.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "open": float(row['Open']),
                    "high": float(row['High']),
                    "low": float(row['Low']),
                    "close": float(row['Close']),
                    "volume": int(row['Volume']),
                })

            logger.info(f"✅ Fetched {len(history)} price points for {symbol}")
            return history

        except Exception as e:
            logger.error(f"Error fetching price history for {symbol}: {e}")
            return []

    @staticmethod
    def calculate_returns(
        price_history: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """
        Calculate returns for different periods

        Args:
            price_history: List of price data points

        Returns:
            Dict with 1M, 3M, 6M, 1Y, 3Y, 5Y returns
        """
        if not price_history or len(price_history) < 2:
            return {}

        # Sort by date (newest first)
        sorted_prices = sorted(
            price_history,
            key=lambda x: x['date'],
            reverse=True
        )

        current_price = sorted_prices[0]['close']

        returns = {}

        # Define periods (approximate days)
        periods = {
            "1M": 30,
            "3M": 90,
            "6M": 180,
            "1Y": 365,
            "3Y": 365 * 3,
            "5Y": 365 * 5,
        }

        for period_name, days in periods.items():
            # Find price N days ago (approximately)
            if len(sorted_prices) > days:
                # Use index approximation (daily data)
                old_price = sorted_prices[min(days, len(sorted_prices)-1)]['close']

                if old_price and old_price > 0:
                    returns[period_name] = ((current_price - old_price) / old_price)

        return returns

    @staticmethod
    def get_current_price(symbol: str) -> Optional[float]:
        """
        Get current/latest price

        Args:
            symbol: NSE symbol

        Returns:
            Current price or None
        """
        try:
            ticker = _normalize_yf_symbol(symbol)
            stock = yf.Ticker(ticker)
            info = stock.info

            return info.get('currentPrice') or info.get('regularMarketPrice')

        except Exception as e:
            logger.error(f"Error fetching current price for {symbol}: {e}")
            return None

    @staticmethod
    def get_52week_range(symbol: str) -> Dict[str, Optional[float]]:
        """
        Get 52-week high/low

        Args:
            symbol: NSE symbol

        Returns:
            Dict with high, low, current
        """
        try:
            ticker = _normalize_yf_symbol(symbol)
            stock = yf.Ticker(ticker)
            info = stock.info

            return {
                "high": info.get('fiftyTwoWeekHigh'),
                "low": info.get('fiftyTwoWeekLow'),
                "current": info.get('currentPrice') or info.get('regularMarketPrice'),
            }

        except Exception as e:
            logger.error(f"Error fetching 52-week range for {symbol}: {e}")
            return {"high": None, "low": None, "current": None}


# Singleton
_price_service = None


def get_price_service() -> PriceService:
    """Get singleton price service"""
    global _price_service
    if _price_service is None:
        _price_service = PriceService()
    return _price_service


if __name__ == "__main__":
    # Test
    service = get_price_service()

    print("\n" + "="*80)
    print("PRICE SERVICE TEST (Yahoo Finance)")
    print("="*80 + "\n")

    # Test price history
    history = service.get_price_history("RELIANCE", period="1y")

    if history:
        print(f"✅ Fetched {len(history)} price points for RELIANCE")
        print(f"   Latest: ₹{history[-1]['close']:,.2f} ({history[-1]['date']})")
        print(f"   Oldest: ₹{history[0]['close']:,.2f} ({history[0]['date']})")

        # Calculate returns
        returns = service.calculate_returns(history)
        if returns:
            print("\nReturns:")
            for period, ret in returns.items():
                print(f"   {period}: {ret*100:+.2f}%")
    else:
        print("❌ Failed to fetch price history")

    # Test current price
    current = service.get_current_price("RELIANCE")
    if current:
        print(f"\n✅ Current price: ₹{current:,.2f}")

    # Test 52-week range
    range_data = service.get_52week_range("RELIANCE")
    if range_data['high']:
        print(f"\n✅ 52-Week Range:")
        print(f"   High: ₹{range_data['high']:,.2f}")
        print(f"   Low: ₹{range_data['low']:,.2f}")
        print(f"   Current: ₹{range_data['current']:,.2f}")

    print("\n" + "="*80 + "\n")
