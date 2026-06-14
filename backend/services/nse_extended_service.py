"""
Extended NSE Service
Additional NSE data: price history, shareholding patterns, corporate actions
"""

import requests
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import pandas as pd

logger = logging.getLogger(__name__)


class NSEExtendedService:
    """
    Extended NSE data fetching

    Provides:
    - Historical price data
    - Shareholding patterns (Promoter, FII, DII)
    - Corporate actions (dividends, splits, bonuses)
    - Bulk/block deals
    """

    BASE_URL = "https://www.nseindia.com"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
        })

        # Get cookies by visiting homepage
        try:
            self.session.get(self.BASE_URL, timeout=10)
        except Exception as e:
            logger.debug(f"Failed to initialize NSE session cookies: {e}")

    def get_price_history(
        self,
        symbol: str,
        period: str = "1Y"
    ) -> List[Dict[str, Any]]:
        """
        Get historical price data

        Args:
            symbol: NSE symbol
            period: "1M", "3M", "6M", "1Y", "3Y", "5Y"

        Returns:
            List of {date, open, high, low, close, volume}
        """
        try:
            # Calculate date range
            end_date = datetime.now()
            period_map = {
                "1M": 30,
                "3M": 90,
                "6M": 180,
                "1Y": 365,
                "3Y": 365 * 3,
                "5Y": 365 * 5,
            }
            days = period_map.get(period, 365)
            start_date = end_date - timedelta(days=days)

            # NSE historical data API
            url = f"{self.BASE_URL}/api/historical/cm/equity"
            params = {
                "symbol": symbol,
                "series": '["EQ"]',
                "from": start_date.strftime("%d-%m-%Y"),
                "to": end_date.strftime("%d-%m-%Y"),
            }

            logger.info(f"Fetching price history for {symbol} ({period})")
            response = self.session.get(url, params=params, timeout=10)

            if response.status_code != 200:
                logger.warning(f"NSE price API returned {response.status_code}")
                return []

            data = response.json()

            if "data" not in data:
                return []

            # Parse and format
            history = []
            for item in data["data"]:
                history.append({
                    "date": item.get("CH_TIMESTAMP"),
                    "open": float(item.get("CH_OPENING_PRICE", 0)),
                    "high": float(item.get("CH_TRADE_HIGH_PRICE", 0)),
                    "low": float(item.get("CH_TRADE_LOW_PRICE", 0)),
                    "close": float(item.get("CH_CLOSING_PRICE", 0)),
                    "volume": int(item.get("CH_TOT_TRADED_QTY", 0)),
                })

            logger.info(f"✅ Fetched {len(history)} price points for {symbol}")
            return history

        except Exception as e:
            logger.error(f"Error fetching price history for {symbol}: {e}")
            return []

    def get_shareholding_pattern(self, symbol: str) -> Dict[str, Any]:
        """
        Get shareholding pattern (Promoter, FII, DII, Public)

        Args:
            symbol: NSE symbol

        Returns:
            Dict with shareholding percentages and trends
        """
        try:
            url = f"{self.BASE_URL}/api/corporates-corporateActions?index=equities&symbol={symbol}"

            logger.info(f"Fetching shareholding for {symbol}")
            response = self.session.get(url, timeout=10)

            if response.status_code != 200:
                logger.warning(f"NSE shareholding API returned {response.status_code}")
                return {}

            # Parse shareholding data
            # Note: NSE API structure may vary, adjust as needed
            data = response.json()

            shareholding = {
                "promoter_holding": None,
                "promoter_change_3m": None,  # Change in last 3 months
                "fii_holding": None,
                "fii_change_3m": None,
                "dii_holding": None,
                "dii_change_3m": None,
                "public_holding": None,
                "pledged_shares": None,  # Promoter pledged shares %
                "last_updated": None,
            }

            # TODO: Parse actual NSE shareholding response
            # This is a placeholder structure

            return shareholding

        except Exception as e:
            logger.error(f"Error fetching shareholding for {symbol}: {e}")
            return {}

    def get_corporate_actions(
        self,
        symbol: str,
        days: int = 90
    ) -> List[Dict[str, Any]]:
        """
        Get corporate actions (dividends, splits, bonuses, buybacks)

        Args:
            symbol: NSE symbol
            days: Look back period

        Returns:
            List of corporate actions
        """
        try:
            url = f"{self.BASE_URL}/api/corporate-actions?index=equities&symbol={symbol}"

            logger.info(f"Fetching corporate actions for {symbol}")
            response = self.session.get(url, timeout=10)

            if response.status_code != 200:
                return []

            data = response.json()

            actions = []

            # Parse corporate actions
            # Common types: Dividend, Bonus, Split, Rights, Buyback
            for action in data:
                action_type = action.get("subject", "").lower()

                action_data = {
                    "type": None,
                    "date": action.get("exDate"),
                    "description": action.get("subject"),
                    "details": {},
                }

                if "dividend" in action_type:
                    action_data["type"] = "dividend"
                    action_data["details"] = {
                        "amount": action.get("value"),  # Dividend per share
                    }
                elif "bonus" in action_type:
                    action_data["type"] = "bonus"
                    action_data["details"] = {
                        "ratio": action.get("value"),  # e.g., "1:2"
                    }
                elif "split" in action_type:
                    action_data["type"] = "split"
                    action_data["details"] = {
                        "ratio": action.get("value"),  # e.g., "1:10"
                    }
                elif "buyback" in action_type:
                    action_data["type"] = "buyback"

                actions.append(action_data)

            # Filter by date range
            cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            actions = [a for a in actions if a["date"] and a["date"] >= cutoff_date]

            logger.info(f"✅ Found {len(actions)} corporate actions for {symbol}")
            return actions

        except Exception as e:
            logger.error(f"Error fetching corporate actions for {symbol}: {e}")
            return []

    def calculate_returns(
        self,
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

        # Define periods (in days)
        periods = {
            "1M": 30,
            "3M": 90,
            "6M": 180,
            "1Y": 365,
            "3Y": 365 * 3,
            "5Y": 365 * 5,
        }

        for period_name, days in periods.items():
            # Find price close to N days ago
            target_date = datetime.now() - timedelta(days=days)

            # Find closest price
            closest_price = None
            min_diff = float('inf')

            for price_point in sorted_prices:
                try:
                    price_date = datetime.strptime(price_point['date'], "%d-%b-%Y")
                    diff = abs((price_date - target_date).days)

                    if diff < min_diff:
                        min_diff = diff
                        closest_price = price_point['close']
                except Exception as e:
                    logger.debug(f"Failed to parse price point date: {e}")
                    continue

            if closest_price and closest_price > 0:
                returns[period_name] = ((current_price - closest_price) / closest_price)

        return returns


# Singleton
_nse_extended_service = None


def get_nse_extended_service() -> NSEExtendedService:
    """Get singleton NSE extended service"""
    global _nse_extended_service
    if _nse_extended_service is None:
        _nse_extended_service = NSEExtendedService()
    return _nse_extended_service


if __name__ == "__main__":
    # Test
    service = get_nse_extended_service()

    print("\n" + "="*80)
    print("NSE EXTENDED SERVICE TEST")
    print("="*80 + "\n")

    # Test price history
    history = service.get_price_history("RELIANCE", period="1Y")

    if history:
        print(f"✅ Fetched {len(history)} price points for RELIANCE")
        print(f"   Latest: ₹{history[-1]['close']:,.2f} ({history[-1]['date']})")

        # Calculate returns
        returns = service.calculate_returns(history)
        if returns:
            print("\nReturns:")
            for period, ret in returns.items():
                print(f"   {period}: {ret*100:+.2f}%")
    else:
        print("❌ Failed to fetch price history")

    # Test corporate actions
    actions = service.get_corporate_actions("RELIANCE", days=365)
    if actions:
        print(f"\n✅ Found {len(actions)} corporate actions")
        for action in actions[:3]:
            print(f"   - {action['type']}: {action['date']}")
    else:
        print("\n⚠️  No corporate actions found")

    print("\n" + "="*80 + "\n")
