"""
Entity Extractor Service
=========================
Extracts meaningful entities from text for memory and context building.

Extracts:
- Stock symbols (TCS, RELIANCE, HDFC BANK, etc.)
- Sectors (IT, Banking, Pharma, etc.)
- Market concepts (FII/DII, VIX, sector rotation, etc.)
- Numbers (prices, percentages, amounts)
"""

import re
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)


class EntityExtractor:
    """
    Extracts entities from text for memory and personalization.
    """

    def __init__(self):
        # Common Indian stock symbols (top 100)
        self.STOCK_SYMBOLS = {
            # Nifty 50
            "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "HINDUNILVR",
            "ITC", "SBIN", "BHARTIARTL", "KOTAKBANK", "LT", "AXISBANK",
            "BAJFINANCE", "ASIANPAINT", "MARUTI", "HCLTECH", "TITAN",
            "SUNPHARMA", "ULTRACEMCO", "NESTLEIND", "WIPRO", "TMPV",
            "NTPC", "POWERGRID", "M&M", "TECHM", "ONGC", "ADANIENT",
            "ADANIPORTS", "COALINDIA", "TATASTEEL", "BAJAJFINSV",
            "HINDALCO", "INDUSINDBK", "DIVISLAB", "JSWSTEEL", "GRASIM",
            "SHREECEM", "CIPLA", "EICHERMOT", "BPCL", "DRREDDY",
            "APOLLOHOSP", "BRITANNIA", "HEROMOTOCO", "UPL", "TATACONSUM",

            # Additional popular stocks
            "ADANIGREEN", "ADANIPOWER", "VEDL", "BANKBARODA", "PNB",
            "CANBK", "ETERNAL", "ZOMATO", "PAYTM", "NYKAA", "POLICYBZR",
            "TATAMOTORS", "TATACHEM", "TATAPOWER", "TATAELXSI", "MARICO", "GODREJCP",
            "DABUR", "BERGEPAINT", "PIDILITIND", "DMART", "JINDALSTEL",
            "SAIL", "NMDC", "HAL", "BEL", "IRCTC", "IRFC",
            "DLF", "PRESTIGE", "OBEROIRLTY", "GODREJPROP",
        }

        # Sectors
        self.SECTORS = {
            "IT", "Banking", "Pharma", "Pharmaceutical", "FMCG",
            "Auto", "Automobile", "Metal", "Metals", "Energy", "Oil & Gas",
            "Realty", "Real Estate", "Infrastructure", "PSU", "Finance",
            "Capital Goods", "Consumer", "Healthcare", "Technology",
            "Telecom", "Media", "Cement", "Power", "Chemicals"
        }

        # Market concepts
        self.MARKET_CONCEPTS = {
            "FII", "DII", "Foreign Institutional Investors",
            "Domestic Institutional Investors", "VIX", "India VIX",
            "Volatility", "Put-Call Ratio", "PCR", "Open Interest",
            "Futures", "Options", "Derivatives", "Nifty", "Sensex",
            "Bank Nifty", "Sector Rotation", "Support", "Resistance",
            "Pivot", "MACD", "RSI", "Moving Average", "Bollinger Bands",
            "Candlestick", "Technical Analysis", "Fundamental Analysis",
            "P/E Ratio", "EPS", "Market Cap", "Book Value",
            "Dividend Yield", "ROE", "ROCE", "Debt-to-Equity",
            "RBI", "Monetary Policy", "Repo Rate", "CRR", "SLR",
            "GDP", "Inflation", "CPI", "WPI", "Fiscal Deficit",
            "Current Account Deficit", "Rupee", "Dollar", "Exchange Rate",
            "GIFT Nifty", "SGX Nifty", "US Futures", "Global Cues"
        }

        # Compile regex patterns
        self._compile_patterns()

    def _compile_patterns(self):
        """Compile regex patterns for efficient matching"""
        # Stock pattern: matches STOCK or STOCK.NS or STOCK.BSE
        stock_pattern = "|".join(self.STOCK_SYMBOLS)
        self.stock_regex = re.compile(
            rf'\b({stock_pattern})(?:\.(?:NS|BSE))?\b',
            re.IGNORECASE
        )

        # Sector pattern
        sector_pattern = "|".join(re.escape(s) for s in self.SECTORS)
        self.sector_regex = re.compile(
            rf'\b({sector_pattern})\b',
            re.IGNORECASE
        )

        # Concept pattern
        concept_pattern = "|".join(re.escape(c) for c in self.MARKET_CONCEPTS)
        self.concept_regex = re.compile(
            rf'\b({concept_pattern})\b',
            re.IGNORECASE
        )

        # Number patterns
        self.number_regex = re.compile(
            r'\b\d+(?:\.\d+)?%?\b'  # Matches 100, 100.5, 100%, etc.
        )

        self.price_regex = re.compile(
            r'₹\s*\d+(?:,\d{3})*(?:\.\d{2})?'  # Matches ₹100, ₹1,000, ₹1,00,000.50
        )

    def extract_entities(self, text: str) -> Dict[str, List[Any]]:
        """
        Extract all entities from text.

        Args:
            text: Input text

        Returns:
            Dictionary with stocks, sectors, concepts, numbers
        """
        if not text:
            return {
                "stocks": [],
                "sectors": [],
                "concepts": [],
                "numbers": []
            }

        try:
            # Normalize text
            normalized_text = self._normalize_text(text)

            # Extract entities
            stocks = self._extract_stocks(normalized_text)
            sectors = self._extract_sectors(normalized_text)
            concepts = self._extract_concepts(normalized_text)
            numbers = self._extract_numbers(normalized_text)

            return {
                "stocks": stocks,
                "sectors": sectors,
                "concepts": concepts,
                "numbers": numbers
            }

        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return {
                "stocks": [],
                "sectors": [],
                "concepts": [],
                "numbers": []
            }

    def _normalize_text(self, text: str) -> str:
        """Normalize text for better matching"""
        # Remove extra spaces
        text = re.sub(r'\s+', ' ', text)
        # Remove special markdown characters
        text = re.sub(r'[*_`#]', '', text)
        return text.strip()

    def _extract_stocks(self, text: str) -> List[str]:
        """Extract stock symbols"""
        matches = self.stock_regex.findall(text)
        # Deduplicate and uppercase
        stocks = list(set(m.upper() for m in matches))
        return sorted(stocks)[:20]  # Max 20 stocks

    def _extract_sectors(self, text: str) -> List[str]:
        """Extract sector names"""
        matches = self.sector_regex.findall(text)
        # Deduplicate and title case
        sectors = list(set(m.title() for m in matches))
        return sorted(sectors)[:10]  # Max 10 sectors

    def _extract_concepts(self, text: str) -> List[str]:
        """Extract market concepts"""
        matches = self.concept_regex.findall(text)
        # Deduplicate
        concepts = list(set(matches))
        # Normalize (use standard forms)
        normalized = []
        for concept in concepts:
            c_lower = concept.lower()
            if "fii" in c_lower or "foreign institutional" in c_lower:
                normalized.append("FII")
            elif "dii" in c_lower or "domestic institutional" in c_lower:
                normalized.append("DII")
            elif "vix" in c_lower or "volatility" in c_lower:
                normalized.append("VIX")
            elif "pcr" in c_lower or "put-call" in c_lower or "put call" in c_lower:
                normalized.append("Put-Call Ratio")
            elif "sector rotation" in c_lower:
                normalized.append("Sector Rotation")
            elif "rbi" in c_lower or "repo rate" in c_lower:
                normalized.append("RBI Policy")
            elif "gift" in c_lower or "sgx" in c_lower:
                normalized.append("GIFT Nifty")
            else:
                normalized.append(concept)

        return list(set(normalized))[:15]  # Max 15 concepts

    def _extract_numbers(self, text: str) -> List[float]:
        """Extract numbers (prices, percentages, etc.)"""
        numbers = []

        # Extract percentages
        percent_matches = re.findall(r'(\d+(?:\.\d+)?)\s*%', text)
        numbers.extend(float(m) for m in percent_matches)

        # Extract prices (₹)
        price_matches = self.price_regex.findall(text)
        for price in price_matches:
            # Remove ₹ and commas, convert to float
            clean_price = price.replace('₹', '').replace(',', '').strip()
            try:
                numbers.append(float(clean_price))
            except ValueError:
                pass

        # Extract standalone numbers (could be prices, levels, etc.)
        number_matches = re.findall(r'\b(\d{3,}(?:\.\d+)?)\b', text)
        numbers.extend(float(m) for m in number_matches)

        # Deduplicate and limit
        return sorted(list(set(numbers)))[:20]

    def detect_user_intent(self, text: str) -> str:
        """
        Detect user's intent from their message.

        Returns:
            Intent category
        """
        text_lower = text.lower()

        # Question patterns
        if any(q in text_lower for q in ["what is", "what are", "explain", "tell me about"]):
            return "seeking_explanation"

        if any(q in text_lower for q in ["how do i", "how to", "how can", "help me"]):
            return "seeking_guidance"

        if any(q in text_lower for q in ["why did", "why is", "what happened", "what caused"]):
            return "seeking_analysis"

        if any(q in text_lower for q in ["portfolio", "holdings", "bought", "sold", "added"]):
            return "portfolio_related"

        if any(q in text_lower for q in ["should i", "is it good", "recommend", "suggest"]):
            return "seeking_advice"  # Note: We should be careful with this

        if "?" in text:
            return "asking_question"

        return "general_statement"

    def detect_sentiment(self, text: str) -> str:
        """
        Detect sentiment of user message.

        Returns:
            Sentiment: positive, negative, neutral, confused
        """
        text_lower = text.lower()

        # Confused indicators
        confused_words = ["confused", "don't understand", "not clear", "unclear", "lost"]
        if any(word in text_lower for word in confused_words):
            return "confused"

        # Positive indicators
        positive_words = ["thanks", "thank you", "great", "helpful", "understood", "clear"]
        if any(word in text_lower for word in positive_words):
            return "positive"

        # Negative indicators
        negative_words = ["frustrated", "annoyed", "wrong", "incorrect", "bad"]
        if any(word in text_lower for word in negative_words):
            return "negative"

        return "neutral"


# Global singleton
entity_extractor = EntityExtractor()
