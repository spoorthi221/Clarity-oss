"""
Screener.in Integration
Best source for Indian stock fundamentals - 10Y historical data, calculated ratios
"""

import requests
import logging
from typing import Dict, Any, Optional, List
from bs4 import BeautifulSoup
import re
import time

logger = logging.getLogger(__name__)


class ScreenerService:
    """
    Scrapes Screener.in for comprehensive Indian stock data

    Why Screener.in?
    - Most reliable fundamentals for Indian stocks
    - 10Y historical data
    - Calculated ratios (ROCE, ROIC, etc.)
    - Quarterly results with trends
    - Peer comparison data
    """

    BASE_URL = "https://www.screener.in"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })

    def get_company_data(self, symbol: str) -> Dict[str, Any]:
        """
        Get comprehensive company data from Screener.in

        Args:
            symbol: NSE symbol (e.g., "RELIANCE", "TCS")

        Returns:
            Dict with fundamentals, ratios, growth metrics, etc.
        """
        try:
            # Screener.in URL format
            url = f"{self.BASE_URL}/company/{symbol}/"

            logger.info(f"Fetching Screener.in data for {symbol}")
            response = self.session.get(url, timeout=10)

            if response.status_code != 200:
                logger.error(f"Screener.in returned {response.status_code} for {symbol}")
                return {"error": f"Could not fetch data for {symbol}"}

            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract data
            data = {
                "symbol": symbol,
                "source": "screener.in",

                # Basic info
                **self._extract_basic_info(soup),

                # Financial ratios
                **self._extract_ratios(soup),

                # Growth metrics
                **self._extract_growth_metrics(soup),

                # Quarterly results
                "quarterly_results": self._extract_quarterly_results(soup),

                # Profit & Loss
                "profit_loss": self._extract_profit_loss(soup),

                # Balance sheet
                "balance_sheet": self._extract_balance_sheet(soup),

                # Cash flow
                "cash_flow": self._extract_cash_flow(soup),

                # Shareholding
                "shareholding": self._extract_shareholding(soup),

                # Peers
                "peers": self._extract_peers(soup),
            }

            logger.info(f"✅ Successfully fetched Screener.in data for {symbol}")
            return data

        except Exception as e:
            logger.error(f"Error fetching Screener.in data for {symbol}: {e}")
            return {"error": str(e)}

    def _extract_basic_info(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract basic company info"""
        info = {}

        try:
            # Company name
            name_elem = soup.find('h1', class_='h2')
            if name_elem:
                info['company_name'] = name_elem.text.strip()

            # Current price
            price_elem = soup.find('span', class_='number')
            if price_elem:
                info['current_price'] = self._parse_number(price_elem.text)

            # Market cap
            for li in soup.find_all('li', class_='flex flex-space-between'):
                spans = li.find_all('span')
                if len(spans) == 2:
                    label = spans[0].text.strip().lower()
                    value_text = spans[1].text.strip()

                    if 'market cap' in label:
                        info['market_cap'] = self._parse_number(value_text)
                    elif 'current price' in label:
                        info['current_price'] = self._parse_number(value_text)
                    elif 'high / low' in label:
                        # Parse 52-week high/low
                        match = re.search(r'([\d,]+)\s*/\s*([\d,]+)', value_text)
                        if match:
                            info['week_52_high'] = self._parse_number(match.group(1))
                            info['week_52_low'] = self._parse_number(match.group(2))
                    elif 'stock p/e' in label:
                        info['pe_ratio'] = self._parse_number(value_text)
                    elif 'book value' in label:
                        info['book_value'] = self._parse_number(value_text)
                    elif 'dividend yield' in label:
                        info['dividend_yield'] = self._parse_number(value_text.replace('%', '')) / 100
                    elif 'roce' in label:
                        info['roce'] = self._parse_number(value_text.replace('%', '')) / 100
                    elif 'roe' in label:
                        info['roe'] = self._parse_number(value_text.replace('%', '')) / 100
                    elif 'face value' in label:
                        info['face_value'] = self._parse_number(value_text)

        except Exception as e:
            logger.warning(f"Error extracting basic info: {e}")

        return info

    def _extract_ratios(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract financial ratios"""
        ratios = {}

        try:
            # Find ratio section
            ratio_section = soup.find('section', {'id': 'ratios'})
            if not ratio_section:
                return ratios

            # Parse ratios table
            for row in ratio_section.find_all('li', class_='flex flex-space-between'):
                spans = row.find_all('span')
                if len(spans) >= 2:
                    label = spans[0].text.strip().lower()
                    value_text = spans[1].text.strip()

                    # Map to our standard fields
                    if 'debtor days' in label:
                        ratios['debtor_days'] = self._parse_number(value_text)
                    elif 'inventory days' in label:
                        ratios['inventory_days'] = self._parse_number(value_text)
                    elif 'days payable' in label:
                        ratios['days_payable'] = self._parse_number(value_text)
                    elif 'cash conversion' in label:
                        ratios['cash_conversion_cycle'] = self._parse_number(value_text)
                    elif 'working capital' in label:
                        ratios['working_capital_days'] = self._parse_number(value_text)
                    elif 'roic' in label:
                        ratios['roic'] = self._parse_number(value_text.replace('%', '')) / 100

        except Exception as e:
            logger.warning(f"Error extracting ratios: {e}")

        return ratios

    def _extract_growth_metrics(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract growth compounders"""
        growth = {}

        try:
            # Look for compounded growth section
            for section in soup.find_all('section'):
                h2 = section.find('h2')
                if h2 and 'compounded' in h2.text.lower():
                    # Parse growth table
                    table = section.find('table')
                    if table:
                        rows = table.find_all('tr')
                        for row in rows:
                            cells = row.find_all('td')
                            if len(cells) >= 4:
                                metric = cells[0].text.strip().lower()

                                # Get 3Y, 5Y, 10Y growth
                                if 'sales' in metric:
                                    growth['sales_growth_3y'] = self._parse_number(cells[1].text.replace('%', '')) / 100
                                    growth['sales_growth_5y'] = self._parse_number(cells[2].text.replace('%', '')) / 100
                                    growth['sales_growth_10y'] = self._parse_number(cells[3].text.replace('%', '')) / 100
                                elif 'profit' in metric:
                                    growth['profit_growth_3y'] = self._parse_number(cells[1].text.replace('%', '')) / 100
                                    growth['profit_growth_5y'] = self._parse_number(cells[2].text.replace('%', '')) / 100
                                    growth['profit_growth_10y'] = self._parse_number(cells[3].text.replace('%', '')) / 100
                                elif 'eps' in metric:
                                    growth['eps_growth_10y'] = self._parse_number(cells[3].text.replace('%', '')) / 100

        except Exception as e:
            logger.warning(f"Error extracting growth metrics: {e}")

        return growth

    def _extract_quarterly_results(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract quarterly results"""
        quarterly = []

        try:
            # Find quarterly results table
            for section in soup.find_all('section'):
                h2 = section.find('h2')
                if h2 and 'quarterly' in h2.text.lower():
                    table = section.find('table')
                    if table:
                        headers = [th.text.strip() for th in table.find_all('th')]

                        for row in table.find_all('tr')[1:]:  # Skip header
                            cells = row.find_all('td')
                            if len(cells) > 0:
                                quarter_data = {
                                    'period': cells[0].text.strip() if len(cells) > 0 else None,
                                    'sales': self._parse_number(cells[1].text) if len(cells) > 1 else None,
                                    'expenses': self._parse_number(cells[2].text) if len(cells) > 2 else None,
                                    'operating_profit': self._parse_number(cells[3].text) if len(cells) > 3 else None,
                                    'net_profit': self._parse_number(cells[5].text) if len(cells) > 5 else None,
                                    'eps': self._parse_number(cells[6].text) if len(cells) > 6 else None,
                                }
                                quarterly.append(quarter_data)

                        # Keep only last 12 quarters
                        return quarterly[:12]

        except Exception as e:
            logger.warning(f"Error extracting quarterly results: {e}")

        return quarterly

    def _extract_profit_loss(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract P&L statement"""
        # TODO: Implement detailed P&L extraction
        return {}

    def _extract_balance_sheet(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract balance sheet"""
        # TODO: Implement detailed balance sheet extraction
        return {}

    def _extract_cash_flow(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract cash flow statement"""
        # TODO: Implement detailed cash flow extraction
        return {}

    def _extract_shareholding(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract shareholding pattern"""
        shareholding = {}

        try:
            # Find shareholding section
            for section in soup.find_all('section'):
                h2 = section.find('h2')
                if h2 and 'shareholding' in h2.text.lower():
                    # Parse shareholding table
                    for row in section.find_all('li', class_='flex flex-space-between'):
                        spans = row.find_all('span')
                        if len(spans) >= 2:
                            label = spans[0].text.strip().lower()
                            value_text = spans[1].text.strip()

                            if 'promoters' in label:
                                shareholding['promoter_holding'] = self._parse_number(value_text.replace('%', '')) / 100
                            elif 'fii' in label:
                                shareholding['fii_holding'] = self._parse_number(value_text.replace('%', '')) / 100
                            elif 'dii' in label:
                                shareholding['dii_holding'] = self._parse_number(value_text.replace('%', '')) / 100
                            elif 'public' in label:
                                shareholding['public_holding'] = self._parse_number(value_text.replace('%', '')) / 100

        except Exception as e:
            logger.warning(f"Error extracting shareholding: {e}")

        return shareholding

    def _extract_peers(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract peer companies"""
        peers = []

        try:
            # Find peers section
            for section in soup.find_all('section'):
                h2 = section.find('h2')
                if h2 and 'peer' in h2.text.lower():
                    table = section.find('table')
                    if table:
                        for row in table.find_all('tr')[1:]:  # Skip header
                            cells = row.find_all('td')
                            if len(cells) >= 3:
                                peer = {
                                    'name': cells[0].text.strip(),
                                    'market_cap': self._parse_number(cells[1].text),
                                    'pe_ratio': self._parse_number(cells[2].text) if len(cells) > 2 else None,
                                }
                                peers.append(peer)

                        # Keep only top 5 peers
                        return peers[:5]

        except Exception as e:
            logger.warning(f"Error extracting peers: {e}")

        return peers

    @staticmethod
    def _parse_number(text: str) -> Optional[float]:
        """Parse number from text (handles Cr, L, K, %, etc.)"""
        if not text or text.strip() in ['', '-', 'N/A']:
            return None

        try:
            # Remove commas and spaces
            text = text.replace(',', '').replace(' ', '').strip()

            # Handle percentage
            if '%' in text:
                return float(text.replace('%', ''))

            # Handle Indian numbering (Cr, L, K)
            multiplier = 1
            if 'Cr' in text or 'cr' in text:
                multiplier = 1e7  # 1 Crore = 10 million
                text = text.replace('Cr', '').replace('cr', '')
            elif 'L' in text or 'lac' in text.lower():
                multiplier = 1e5  # 1 Lakh = 100,000
                text = text.replace('L', '').replace('lac', '').replace('Lac', '')
            elif 'K' in text or 'k' in text:
                multiplier = 1e3
                text = text.replace('K', '').replace('k', '')
            elif 'B' in text:
                multiplier = 1e9
                text = text.replace('B', '')
            elif 'T' in text:
                multiplier = 1e12
                text = text.replace('T', '')

            # Parse the number
            num = float(text.strip())
            return num * multiplier

        except (ValueError, AttributeError):
            return None


# Singleton instance
_screener_service = None


def get_screener_service() -> ScreenerService:
    """Get singleton Screener service"""
    global _screener_service
    if _screener_service is None:
        _screener_service = ScreenerService()
    return _screener_service


if __name__ == "__main__":
    # Test the scraper
    import json

    service = get_screener_service()

    print("\n" + "="*80)
    print("SCREENER.IN SERVICE TEST")
    print("="*80 + "\n")

    # Test with RELIANCE
    data = service.get_company_data("RELIANCE")

    if "error" not in data:
        print("✅ Successfully fetched data for RELIANCE")
        print(f"\nCompany: {data.get('company_name')}")
        print(f"Current Price: ₹{data.get('current_price'):,.2f}")
        print(f"Market Cap: ₹{data.get('market_cap', 0)/1e7:,.0f} Cr")
        print(f"PE Ratio: {data.get('pe_ratio', 0):.2f}")
        print(f"ROE: {data.get('roe', 0)*100:.1f}%")
        print(f"ROCE: {data.get('roce', 0)*100:.1f}%")

        if data.get('quarterly_results'):
            print(f"\nQuarterly Results: {len(data['quarterly_results'])} quarters")

        if data.get('peers'):
            print(f"\nPeers: {len(data['peers'])} companies")
            for peer in data['peers'][:3]:
                print(f"  - {peer['name']}")
    else:
        print(f"❌ Error: {data['error']}")

    print("\n" + "="*80 + "\n")
