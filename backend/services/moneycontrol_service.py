"""
Moneycontrol.com Direct Integration
PRIMARY source for Indian stock market data - most reliable and up-to-date

Why Moneycontrol?
- #1 source for Indian market data (prioritized with +10 score)
- Real-time prices, live market updates
- Comprehensive stock fundamentals
- Company news and announcements
- Market indices (NIFTY, SENSEX, etc.)
- No API key required - direct scraping
"""

import requests
import logging
import time
from typing import Dict, Any, Optional, List, Tuple
from bs4 import BeautifulSoup
import re
import json
from datetime import datetime

logger = logging.getLogger(__name__)

# FII/DII pipeline logging (structured for debugging)
FII_DII_LOG = "fii_dii_pipeline"


class MoneycontrolService:
    """
    Direct scraping of Moneycontrol.com - the most reliable Indian market data source

    Features:
    - Stock quotes with live prices
    - Company fundamentals (market cap, P/E, etc.)
    - Latest news and announcements
    - Market indices (NIFTY, SENSEX)
    - Sector/industry data
    """

    BASE_URL = "https://www.moneycontrol.com"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        })

    def get_stock_quote(self, symbol: str) -> Dict[str, Any]:
        """
        Get real-time stock quote from Moneycontrol

        Args:
            symbol: NSE symbol (e.g., "RELIANCE", "TCS", "INFY")

        Returns:
            Dict with current price, change, volume, market cap, P/E, etc.
        """
        try:
            # Moneycontrol uses lowercase symbols in URLs
            search_url = f"{self.BASE_URL}/india/stockpricequote/{symbol.lower()}"

            logger.info(f"Fetching Moneycontrol quote for {symbol}")

            # First, search for the stock to get the proper URL
            stock_url = self._find_stock_url(symbol)
            if not stock_url:
                return {"error": f"Could not find {symbol} on Moneycontrol", "symbol": symbol}

            # Fetch the stock page
            response = self.session.get(stock_url, timeout=10)

            if response.status_code != 200:
                logger.error(f"Moneycontrol returned {response.status_code} for {symbol}")
                return {"error": f"Failed to fetch data for {symbol}", "symbol": symbol}

            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract stock data
            data = {
                "symbol": symbol.upper(),
                "source": "moneycontrol.com",
                "url": stock_url,
                "timestamp": datetime.now().isoformat(),

                # Price data
                **self._extract_price_data(soup),

                # Company info
                **self._extract_company_info(soup),

                # Key metrics
                **self._extract_key_metrics(soup),

                # Market data
                **self._extract_market_data(soup),
            }

            return data

        except requests.Timeout:
            logger.error(f"Timeout fetching Moneycontrol data for {symbol}")
            return {"error": "Request timeout", "symbol": symbol}
        except Exception as e:
            logger.error(f"Error fetching Moneycontrol data for {symbol}: {e}")
            return {"error": str(e), "symbol": symbol}

    def get_stock_news(self, symbol: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get latest news for a stock from Moneycontrol

        Args:
            symbol: NSE symbol
            limit: Max number of news items to return

        Returns:
            List of news articles with title, url, date, summary
        """
        try:
            stock_url = self._find_stock_url(symbol)
            if not stock_url:
                return []

            # Navigate to news tab
            news_url = stock_url.replace('/stockpricequote/', '/stocks/company_info/stock_news/')

            response = self.session.get(news_url, timeout=10)
            if response.status_code != 200:
                return []

            soup = BeautifulSoup(response.text, 'html.parser')
            news_items = self._extract_news_items(soup, limit)

            return news_items

        except Exception as e:
            logger.error(f"Error fetching news for {symbol}: {e}")
            return []

    def get_market_index(self, index_name: str = "nifty") -> Dict[str, Any]:
        """
        Get current market index value (NIFTY, SENSEX, etc.)

        Args:
            index_name: "nifty", "sensex", "banknifty", etc.

        Returns:
            Dict with index value, change, change%, high, low, etc.
        """
        try:
            index_map = {
                "nifty": "https://www.moneycontrol.com/indian-indices/nifty-50-9.html",
                "sensex": "https://www.moneycontrol.com/indian-indices/s-p-bse-sensex-1.html",
                "banknifty": "https://www.moneycontrol.com/indian-indices/nifty-bank-23.html",
                "nifty50": "https://www.moneycontrol.com/indian-indices/nifty-50-9.html",
            }

            url = index_map.get(index_name.lower())
            if not url:
                return {"error": f"Unknown index: {index_name}"}

            response = self.session.get(url, timeout=10)
            if response.status_code != 200:
                return {"error": f"Failed to fetch {index_name}"}

            soup = BeautifulSoup(response.text, 'html.parser')

            data = {
                "index": index_name.upper(),
                "source": "moneycontrol.com",
                "timestamp": datetime.now().isoformat(),
                **self._extract_index_data(soup),
            }

            return data

        except Exception as e:
            logger.error(f"Error fetching index {index_name}: {e}")
            return {"error": str(e), "index": index_name}

    # ========================================================================
    # Morning Brief Specific Scrapers
    # ========================================================================

    # Sanity bounds for FII/DII net in Rs Crores (absolute value)
    FII_DII_NET_CR_MIN = 0
    FII_DII_NET_CR_MAX = 100_000  # 1 lakh Cr single-day extreme

    def get_fii_dii_provisional(self, max_retries: int = 3) -> Dict[str, Any]:
        """
        Scrape exact FII and DII provisional flows (in Rs Crores) from Moneycontrol.
        Retries on failure, validates parsed numbers, and logs pipeline stage for debugging.
        """
        url = f"{self.BASE_URL}/stocks/marketstats/fii_dii_activity/index.php"
        last_error: Optional[str] = None

        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    f"[{FII_DII_LOG}] api_request attempt={attempt} url={url[:60]}...",
                    extra={"stage": "api_request", "attempt": attempt}
                )
                response = self.session.get(url, timeout=15)
                if response.status_code != 200:
                    last_error = f"HTTP {response.status_code}"
                    logger.warning(f"[{FII_DII_LOG}] api_request failed status={response.status_code} attempt={attempt}")
                    if attempt < max_retries:
                        time.sleep(1.0 * attempt)
                    continue

                soup = BeautifulSoup(response.text, "html.parser")
                data: Dict[str, Any] = {
                    "fii_net": None,
                    "dii_net": None,
                    "date": "Month till date",
                    "source": "moneycontrol.com",
                }

                parsed = self._parse_fii_dii_table(soup)
                if parsed:
                    data.update(parsed)
                    valid, msg = self._validate_fii_dii_numbers(data.get("fii_net"), data.get("dii_net"))
                    if valid:
                        logger.info(
                            f"[{FII_DII_LOG}] parser_ok fii_net={data.get('fii_net')} dii_net={data.get('dii_net')} date={data.get('date', '')[:20]}",
                            extra={"stage": "parser", "has_fii": data.get("fii_net") is not None, "has_dii": data.get("dii_net") is not None}
                        )
                        return data
                    logger.warning(f"[{FII_DII_LOG}] validation_failed {msg} attempt={attempt}")
                    last_error = msg
                else:
                    last_error = "Table not found or structure changed"
                    logger.warning(f"[{FII_DII_LOG}] parser_failed no_table_or_structure attempt={attempt}")

                if attempt < max_retries:
                    time.sleep(1.0 * attempt)
            except requests.Timeout:
                last_error = "Request timeout"
                logger.warning(f"[{FII_DII_LOG}] api_request timeout attempt={attempt}")
                if attempt < max_retries:
                    time.sleep(1.5 * attempt)
            except Exception as e:
                last_error = str(e)
                logger.exception(f"[{FII_DII_LOG}] api_request error attempt={attempt} error={e}")

        logger.error(f"[{FII_DII_LOG}] pipeline_failed after {max_retries} attempts last_error={last_error}")
        return {"error": last_error or "FII/DII fetch failed after retries", "source": "moneycontrol.com"}

    def _parse_fii_dii_table(self, soup: BeautifulSoup) -> Optional[Dict[str, Any]]:
        """Extract FII/DII numbers from Moneycontrol table. Returns None if table not found."""
        for t in soup.find_all("table"):
            text = t.text
            if "FII" not in text or "DII" not in text or "Net Purchase / Sales" not in text:
                continue
            rows = t.find_all("tr")
            if len(rows) <= 2:
                continue
            # Try first data row (index 2); sometimes header/date rows vary
            for row_idx in (2, 1, 3):
                if row_idx >= len(rows):
                    continue
                cols = rows[row_idx].find_all("td")
                if len(cols) < 7:
                    continue
                date_str = cols[0].text.strip()
                fii_net = self._parse_number(cols[3].text)
                dii_net = self._parse_number(cols[6].text)
                if fii_net is not None or dii_net is not None:
                    return {
                        "date": date_str or "Latest",
                        "fii_net": fii_net,
                        "dii_net": dii_net,
                        "fii_gross_buy": self._parse_number(cols[1].text),
                        "fii_gross_sell": self._parse_number(cols[2].text),
                        "dii_gross_buy": self._parse_number(cols[4].text),
                        "dii_gross_sell": self._parse_number(cols[5].text),
                    }
        return None

    def _validate_fii_dii_numbers(self, fii_net: Optional[float], dii_net: Optional[float]) -> Tuple[bool, str]:
        """Validate FII/DII net values are in plausible range (Rs Cr)."""
        if fii_net is None and dii_net is None:
            return False, "both fii_net and dii_net are None"
        for name, val in (("FII", fii_net), ("DII", dii_net)):
            if val is None:
                continue
            abs_cr = abs(val)
            if abs_cr > self.FII_DII_NET_CR_MAX:
                return False, f"{name} net out of range: {val} Cr"
            if abs_cr < self.FII_DII_NET_CR_MIN and abs_cr != 0:
                return False, f"{name} net invalid: {val}"
        return True, ""

    def get_gift_nifty_live(self) -> Dict[str, Any]:
        """Scrape real-time GIFT Nifty indications from Moneycontrol."""
        try:
            url = f"{self.BASE_URL}/indian-indices/gift-nifty-58.html"
            response = self.session.get(url, timeout=10)
            if response.status_code != 200:
                return {"error": "Failed to fetch GIFT Nifty page"}
            
            soup = BeautifulSoup(response.text, 'html.parser')
            data = {"value": None, "change": None, "change_percent": None, "source": "moneycontrol.com"}
            
            price_div = soup.find("div", {"class": "inprice1"})
            if price_div:
                val = self._parse_number(price_div.get_text(strip=True))
                # Sanity check: GIFT Nifty is usually between 15000 and 35000.
                if val and val < 40000:
                    data["value"] = val
                else:
                    return {"error": "Invalid GIFT Nifty value (likely Sensex/SME IPO redirect)"}
                
            chg_div = soup.find("div", {"class": "span_price_change"})
            if chg_div:
                chg_text = chg_div.get_text(strip=True)
                match = re.search(r'([+-]?\d+\.?\d*)\s*\(([+-]?\d+\.?\d*)%\)', chg_text)
                if match:
                    data["change"] = float(match.group(1))
                    data["change_percent"] = float(match.group(2))
                    
            return data
        except Exception as e:
            logger.error(f"Error scraping GIFT Nifty: {e}")
            return {"error": str(e)}

    def get_fno_cues(self) -> Dict[str, Any]:
        """Placeholder for F&O cues (PCR, Ban list). Fully scraping this requires Sensibull/NSE."""
        return {
            "pcr": None,
            "fno_ban": [],
            "source": "api_unavailable",
            "note": "F&O scraping from NSE/Sensibull requires headless browser due to heavy bot-protection."
        }

    # ========================================================================
    # Helper methods for data extraction
    # ========================================================================

    def _find_stock_url(self, symbol: str) -> Optional[str]:
        """
        Search Moneycontrol to find the proper URL for a stock symbol

        Returns: Full URL to stock page, or None if not found
        """
        try:
            # Use Moneycontrol search API
            search_url = f"{self.BASE_URL}/mccode/common/autosuggestion_solr.php"
            params = {
                "query": symbol,
                "type": "1",  # Type 1 = stocks
                "format": "json",
            }

            response = self.session.get(search_url, params=params, timeout=5)
            if response.status_code != 200:
                return None

            results = response.json()

            # Find exact symbol match
            if results and len(results) > 0:
                # Try exact match first
                for result in results:
                    if result.get("symbol", "").upper() == symbol.upper():
                        return result.get("link_src")

                # Fallback to first result
                return results[0].get("link_src")

            return None

        except Exception as e:
            logger.error(f"Error searching for {symbol}: {e}")
            return None

    def _extract_price_data(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract current price, change, volume from stock page"""
        data = {}

        try:
            # Current price - try multiple selectors for robustness
            price = None

            # Method 1: div.inprice1 (most common)
            price_elem = soup.find("div", {"class": "inprice1"})
            if price_elem:
                price_text = price_elem.get_text(strip=True)
                price = self._parse_number(price_text)

            # Method 2: span#n_nseprice (alternative NSE price)
            if not price:
                price_elem = soup.find("span", {"id": "n_nseprice"})
                if price_elem:
                    price_text = price_elem.get_text(strip=True)
                    price = self._parse_number(price_text)

            # Method 3: div.nsecp (NSE current price)
            if not price:
                price_elem = soup.find("div", {"class": "nsecp"})
                if price_elem:
                    price_text = price_elem.get_text(strip=True)
                    price = self._parse_number(price_text)

            # Method 4: meta tag with price info
            if not price:
                meta_price = soup.find("meta", {"property": "og:price:amount"})
                if meta_price:
                    price = self._parse_number(meta_price.get("content", ""))

            # Method 5: Look for "Prev. Close" as fallback (better than nothing)
            if not price:
                prev_close_elem = soup.find("td", string=re.compile("Prev.*Close", re.I))
                if prev_close_elem:
                    prev_close_value = prev_close_elem.find_next_sibling("td")
                    if prev_close_value:
                        price = self._parse_number(prev_close_value.get_text(strip=True))
                        if price:
                            data["note"] = "Using previous close price (current price unavailable)"

            if price:
                data["price"] = price

            # Change and change%
            change_elem = soup.find("div", {"class": "span_price_change"})
            if change_elem:
                change_text = change_elem.get_text(strip=True)
                # Format: "+50.25 (+2.5%)" or "-25.10 (-1.2%)"
                match = re.search(r'([+-]?\d+\.?\d*)\s*\(([+-]?\d+\.?\d*)%\)', change_text)
                if match:
                    data["change"] = float(match.group(1))
                    data["change_percent"] = float(match.group(2))

            # Volume
            volume_elem = soup.find("td", string=re.compile("Volume", re.I))
            if volume_elem:
                volume_value = volume_elem.find_next_sibling("td")
                if volume_value:
                    data["volume"] = self._parse_number(volume_value.get_text(strip=True))

        except Exception as e:
            logger.error(f"Error extracting price data: {e}")

        return data

    def _extract_company_info(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract company name, BSE/NSE codes, industry"""
        data = {}

        try:
            # Company name
            name_elem = soup.find("h1", {"class": "pcstname"})
            if name_elem:
                data["company_name"] = name_elem.get_text(strip=True)

            # BSE/NSE codes
            bse_elem = soup.find("div", string=re.compile("BSE", re.I))
            if bse_elem:
                bse_code = re.search(r'BSE:\s*(\d+)', bse_elem.get_text())
                if bse_code:
                    data["bse_code"] = bse_code.group(1)

            nse_elem = soup.find("div", string=re.compile("NSE", re.I))
            if nse_elem:
                nse_code = re.search(r'NSE:\s*(\w+)', nse_elem.get_text())
                if nse_code:
                    data["nse_symbol"] = nse_code.group(1)

            # Industry/Sector
            industry_elem = soup.find("a", href=re.compile("/stocks/marketinfo/"))
            if industry_elem:
                data["industry"] = industry_elem.get_text(strip=True)

        except Exception as e:
            logger.error(f"Error extracting company info: {e}")

        return data

    def _extract_key_metrics(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract market cap, P/E, dividend yield, etc."""
        data = {}

        try:
            # Find the key metrics table
            metrics = {
                "Market Cap": "market_cap",
                "P/E Ratio": "pe_ratio",
                "Book Value": "book_value",
                "Dividend Yield": "dividend_yield",
                "ROCE": "roce",
                "ROE": "roe",
                "Face Value": "face_value",
                "52 Week High": "week_52_high",
                "52 Week Low": "week_52_low",
            }

            for label, key in metrics.items():
                elem = soup.find("td", string=re.compile(label, re.I))
                if elem:
                    value_elem = elem.find_next_sibling("td")
                    if value_elem:
                        value_text = value_elem.get_text(strip=True)
                        data[key] = self._parse_number(value_text)

        except Exception as e:
            logger.error(f"Error extracting key metrics: {e}")

        return data

    def _extract_market_data(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract open, high, low, prev close"""
        data = {}

        try:
            market_fields = {
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Prev. Close": "prev_close",
            }

            for label, key in market_fields.items():
                elem = soup.find("td", string=re.compile(label, re.I))
                if elem:
                    value_elem = elem.find_next_sibling("td")
                    if value_elem:
                        data[key] = self._parse_number(value_elem.get_text(strip=True))

        except Exception as e:
            logger.error(f"Error extracting market data: {e}")

        return data

    def _extract_news_items(self, soup: BeautifulSoup, limit: int) -> List[Dict[str, Any]]:
        """Extract news articles from news page"""
        news_items = []

        try:
            # Find news list
            news_list = soup.find_all("li", {"class": "clearfix"}, limit=limit)

            for item in news_list:
                try:
                    title_elem = item.find("a")
                    if not title_elem:
                        continue

                    title = title_elem.get_text(strip=True)
                    url = title_elem.get("href", "")

                    # Make URL absolute
                    if url and not url.startswith("http"):
                        url = f"{self.BASE_URL}{url}"

                    # Extract date
                    date_elem = item.find("span", {"class": "date"})
                    date = date_elem.get_text(strip=True) if date_elem else ""

                    # Extract summary
                    summary_elem = item.find("p")
                    summary = summary_elem.get_text(strip=True) if summary_elem else ""

                    news_items.append({
                        "title": title,
                        "url": url,
                        "date": date,
                        "summary": summary,
                    })

                except Exception as e:
                    logger.error(f"Error parsing news item: {e}")
                    continue

        except Exception as e:
            logger.error(f"Error extracting news: {e}")

        return news_items

    def _extract_index_data(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract index value, change, high, low"""
        data = {}

        try:
            # Index value
            value_elem = soup.find("div", {"class": "inprice1"})
            if value_elem:
                data["value"] = self._parse_number(value_elem.get_text(strip=True))

            # Change
            change_elem = soup.find("div", {"class": "span_price_change"})
            if change_elem:
                change_text = change_elem.get_text(strip=True)
                match = re.search(r'([+-]?\d+\.?\d*)\s*\(([+-]?\d+\.?\d*)%\)', change_text)
                if match:
                    data["change"] = float(match.group(1))
                    data["change_percent"] = float(match.group(2))

            # High/Low
            high_elem = soup.find("td", string=re.compile("High", re.I))
            if high_elem:
                high_value = high_elem.find_next_sibling("td")
                if high_value:
                    data["high"] = self._parse_number(high_value.get_text(strip=True))

            low_elem = soup.find("td", string=re.compile("Low", re.I))
            if low_elem:
                low_value = low_elem.find_next_sibling("td")
                if low_value:
                    data["low"] = self._parse_number(low_value.get_text(strip=True))

        except Exception as e:
            logger.error(f"Error extracting index data: {e}")

        return data

    def _parse_number(self, text: str) -> Optional[float]:
        """Parse number from text, handling Indian number format (Cr, L, etc.)"""
        try:
            # Remove commas and spaces
            text = text.replace(",", "").replace(" ", "").strip()

            # Handle Indian units (Cr = Crore, L = Lakh)
            if "Cr" in text or "cr" in text:
                text = re.sub(r'(Cr|cr)', '', text, flags=re.I)
                return float(text) * 10000000  # 1 Cr = 10M

            if "L" in text:
                text = re.sub(r'L', '', text, flags=re.I)
                return float(text) * 100000  # 1 L = 100K

            # Remove % sign
            text = text.replace("%", "")

            # Remove ₹ symbol
            text = text.replace("₹", "").replace("Rs", "").replace("rs", "")

            # Try to parse as float
            return float(text)

        except (ValueError, AttributeError):
            return None


# Singleton instance
_moneycontrol_service = None

def get_moneycontrol_service() -> MoneycontrolService:
    """Get singleton MoneycontrolService instance"""
    global _moneycontrol_service
    if _moneycontrol_service is None:
        _moneycontrol_service = MoneycontrolService()
    return _moneycontrol_service
