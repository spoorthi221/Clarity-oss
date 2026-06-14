"""
Stock Comparison V2 - AI-Powered
Comprehensive comparison with 65+ metrics + AI insights
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import asyncio

logger = logging.getLogger(__name__)


class StockComparisonV2:
    """
    Enhanced stock comparison with:
    - 65+ data points (vs 12 currently)
    - AI-powered insights (Claude Opus 4.6)
    - Scenario analysis (value vs growth investor)
    - Risk assessment
    - Peer context
    """

    def __init__(self):
        # Import services
        from services.screener_service import get_screener_service
        from services.price_service import get_price_service
        from services.indian_market_service import indian_market_service

        self.screener = get_screener_service()
        self.price_service = get_price_service()
        self.indian_market = indian_market_service

    async def compare(
        self,
        symbol1: str,
        symbol2: str,
        include_ai_insights: bool = True
    ) -> Dict[str, Any]:
        """
        Comprehensive comparison of two stocks

        Args:
            symbol1: First stock symbol
            symbol2: Second stock symbol
            include_ai_insights: Generate AI insights (takes 5-7s)

        Returns:
            Dict with comparison across 8 categories + AI insights
        """
        logger.info(f"Starting enhanced comparison: {symbol1} vs {symbol2}")

        try:
            # Fetch data from multiple sources in parallel
            symbol1_data = await self._fetch_all_data(symbol1)
            symbol2_data = await self._fetch_all_data(symbol2)

            if symbol1_data.get("error") or symbol2_data.get("error"):
                return {
                    "error": "Could not fetch data for one or both stocks",
                    "symbol1_error": symbol1_data.get("error"),
                    "symbol2_error": symbol2_data.get("error"),
                }

            # Build comparison across categories
            valuation = self._compare_valuation(symbol1, symbol2, symbol1_data, symbol2_data)
            growth = self._compare_growth(symbol1, symbol2, symbol1_data, symbol2_data)
            profitability = self._compare_profitability(symbol1, symbol2, symbol1_data, symbol2_data)
            safety = self._compare_safety(symbol1, symbol2, symbol1_data, symbol2_data)
            returns = self._compare_returns(symbol1, symbol2, symbol1_data, symbol2_data)
            ownership = self._compare_ownership(symbol1, symbol2, symbol1_data, symbol2_data)

            comparison = {
                "symbol1": symbol1,
                "symbol2": symbol2,
                "timestamp": datetime.now().isoformat(),

                # Data source attribution (no mock data)
                "data_sources": [
                    "Screener.in (fundamentals, ratios, shareholding)",
                    "Yahoo Finance (prices, 52-week range, returns)",
                ],

                # Basic info
                "stock1": self._build_stock_summary(symbol1, symbol1_data),
                "stock2": self._build_stock_summary(symbol2, symbol2_data),

                # Comparison by category
                "valuation": valuation,
                "growth": growth,
                "profitability": profitability,
                "safety": safety,
                "returns": returns,
                "ownership": ownership,

                # Aggregate score from category wins (no placeholder)
                "scores": self._calculate_scores_from_categories(
                    symbol1, symbol2,
                    valuation, growth, profitability, safety, returns, ownership,
                ),

                # Price history (for charts)
                "price_history": {
                    symbol1: symbol1_data.get("price_history", [])[:365],  # 1Y
                    symbol2: symbol2_data.get("price_history", [])[:365],
                },
            }

            # AI Insights (optional, adds 5-7s)
            if include_ai_insights:
                comparison["ai_insights"] = await self._generate_ai_insights(
                    symbol1, symbol2, symbol1_data, symbol2_data, comparison
                )

            logger.info(f"✅ Comparison complete: {symbol1} vs {symbol2}")
            return comparison

        except Exception as e:
            logger.error(f"Error in comparison: {e}", exc_info=True)
            return {"error": str(e)}

    async def _fetch_all_data(self, symbol: str) -> Dict[str, Any]:
        """Fetch data from all sources"""
        try:
            # Fetch in parallel
            tasks = [
                asyncio.to_thread(self.screener.get_company_data, symbol),
                asyncio.to_thread(self.price_service.get_price_history, symbol, "1y"),
                asyncio.to_thread(self.indian_market.get_fundamentals, symbol),
            ]

            results = await asyncio.gather(*tasks, return_exceptions=True)

            screener_data = results[0] if not isinstance(results[0], Exception) else {}
            price_history = results[1] if not isinstance(results[1], Exception) else []
            fundamentals = results[2] if not isinstance(results[2], Exception) else {}

            # Calculate returns
            returns = self.price_service.calculate_returns(price_history) if price_history else {}

            # Merge: fundamentals (yfinance) can override screener; prefer screener for ratios
            merged = {
                **fundamentals,
                **screener_data,
                "price_history": price_history,
                "returns": returns,
            }

            # Normalize keys: yfinance uses fifty_two_week_high/low; screener uses week_52_high/low
            if merged.get("week_52_high") is None and merged.get("fifty_two_week_high") is not None:
                merged["week_52_high"] = merged["fifty_two_week_high"]
            if merged.get("week_52_low") is None and merged.get("fifty_two_week_low") is not None:
                merged["week_52_low"] = merged["fifty_two_week_low"]

            # Fill 52-week range from price history if still missing
            if price_history and (merged.get("week_52_high") is None or merged.get("week_52_low") is None):
                highs = [p["high"] for p in price_history if p.get("high") is not None]
                lows = [p["low"] for p in price_history if p.get("low") is not None]
                if merged.get("week_52_high") is None and highs:
                    merged["week_52_high"] = max(highs)
                if merged.get("week_52_low") is None and lows:
                    merged["week_52_low"] = min(lows)

            # Current price: prefer screener/yfinance; fallback to latest close from history
            if merged.get("current_price") is None and price_history:
                sorted_ph = sorted(price_history, key=lambda x: x.get("date", ""), reverse=True)
                if sorted_ph and sorted_ph[0].get("close") is not None:
                    merged["current_price"] = float(sorted_ph[0]["close"])

            return merged

        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")
            return {"error": str(e)}

    def _build_stock_summary(self, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Build stock summary card. Uses normalized week_52_high/low from merge."""
        week_52_high = data.get("week_52_high")
        week_52_low = data.get("week_52_low")
        current_price = data.get("current_price")
        return {
            "symbol": symbol,
            "name": data.get("company_name", symbol),
            "sector": data.get("sector") or "—",
            "current_price": current_price,
            "market_cap": data.get("market_cap"),
            "week_52_high": week_52_high,
            "week_52_low": week_52_low,
            "pct_from_high": self._calculate_pct_from_high(current_price, week_52_high),
        }

    def _compare_valuation(
        self, s1: str, s2: str, d1: Dict, d2: Dict
    ) -> Dict[str, Any]:
        """Compare valuation metrics"""
        metrics = [
            ("pe_ratio", "P/E Ratio", "lower"),
            ("pb_ratio", "P/B Ratio", "lower"),
            ("price_to_sales", "P/S Ratio", "lower"),
            ("peg_ratio", "PEG Ratio", "lower"),
            ("ev_ebitda", "EV/EBITDA", "lower"),
            ("dividend_yield", "Dividend Yield", "higher"),
            ("fcf_yield", "FCF Yield", "higher"),
        ]

        return self._compare_metrics(s1, s2, d1, d2, metrics)

    def _compare_growth(
        self, s1: str, s2: str, d1: Dict, d2: Dict
    ) -> Dict[str, Any]:
        """Compare growth metrics"""
        metrics = [
            ("sales_growth_3y", "Sales Growth (3Y)", "higher"),
            ("sales_growth_5y", "Sales Growth (5Y)", "higher"),
            ("profit_growth_3y", "Profit Growth (3Y)", "higher"),
            ("profit_growth_5y", "Profit Growth (5Y)", "higher"),
            ("eps_growth_10y", "EPS Growth (10Y)", "higher"),
            ("revenue_growth", "Revenue Growth (TTM)", "higher"),
            ("earnings_growth", "Earnings Growth (TTM)", "higher"),
        ]

        return self._compare_metrics(s1, s2, d1, d2, metrics)

    def _compare_profitability(
        self, s1: str, s2: str, d1: Dict, d2: Dict
    ) -> Dict[str, Any]:
        """Compare profitability metrics"""
        metrics = [
            ("roe", "ROE", "higher"),
            ("roce", "ROCE", "higher"),
            ("roic", "ROIC", "higher"),
            ("gross_margin", "Gross Margin", "higher"),
            ("operating_margin", "Operating Margin", "higher"),
            ("net_profit_margin", "Net Margin", "higher"),
            ("ebitda_margin", "EBITDA Margin", "higher"),
            ("asset_turnover", "Asset Turnover", "higher"),
        ]

        return self._compare_metrics(s1, s2, d1, d2, metrics)

    def _compare_safety(
        self, s1: str, s2: str, d1: Dict, d2: Dict
    ) -> Dict[str, Any]:
        """Compare financial safety metrics"""
        metrics = [
            ("debt_to_equity", "Debt/Equity", "lower"),
            ("debt_to_ebitda", "Debt/EBITDA", "lower"),
            ("interest_coverage", "Interest Coverage", "higher"),
            ("current_ratio", "Current Ratio", "higher"),
            ("quick_ratio", "Quick Ratio", "higher"),
            ("cash_and_equivalents", "Cash", "higher"),
            ("working_capital_days", "Working Capital (days)", "lower"),
        ]

        return self._compare_metrics(s1, s2, d1, d2, metrics)

    def _compare_returns(
        self, s1: str, s2: str, d1: Dict, d2: Dict
    ) -> Dict[str, Any]:
        """Compare historical returns"""
        # Get returns from data
        r1 = d1.get("returns", {})
        r2 = d2.get("returns", {})

        metrics = [
            ("1M", "1 Month Return", "higher"),
            ("3M", "3 Month Return", "higher"),
            ("6M", "6 Month Return", "higher"),
            ("1Y", "1 Year Return", "higher"),
            ("3Y", "3 Year Return", "higher"),
            ("5Y", "5 Year Return", "higher"),
        ]

        comparison = []
        scores = {s1: 0, s2: 0}

        for field, label, better in metrics:
            v1 = r1.get(field)
            v2 = r2.get(field)

            winner = None
            if v1 is not None and v2 is not None:
                winner = s1 if v1 > v2 else s2
                scores[winner] += 1

            comparison.append({
                "metric": label,
                "field": field,
                s1: v1,
                s2: v2,
                "winner": winner,
                "better_is": better,
            })

        return {
            "metrics": comparison,
            "score": scores,
            "verdict": f"{s1 if scores[s1] > scores[s2] else s2} has better historical returns",
        }

    def _compare_ownership(
        self, s1: str, s2: str, d1: Dict, d2: Dict
    ) -> Dict[str, Any]:
        """Compare ownership patterns"""
        shareholding1 = d1.get("shareholding", {})
        shareholding2 = d2.get("shareholding", {})

        metrics = [
            ("promoter_holding", "Promoter Holding", "higher"),
            ("fii_holding", "FII Holding", "higher"),
            ("dii_holding", "DII Holding", "higher"),
        ]

        comparison = []
        for field, label, better in metrics:
            v1 = shareholding1.get(field)
            v2 = shareholding2.get(field)

            winner = None
            if v1 is not None and v2 is not None:
                winner = s1 if (v1 > v2 and better == "higher") or (v1 < v2 and better == "lower") else s2

            comparison.append({
                "metric": label,
                s1: v1,
                s2: v2,
                "winner": winner,
            })

        return {"metrics": comparison}

    def _compare_metrics(
        self, s1: str, s2: str, d1: Dict, d2: Dict, metrics: List[tuple]
    ) -> Dict[str, Any]:
        """Generic metric comparison"""
        comparison = []
        scores = {s1: 0, s2: 0}

        for field, label, better in metrics:
            v1 = d1.get(field)
            v2 = d2.get(field)

            winner = None
            if v1 is not None and v2 is not None:
                if better == "higher":
                    winner = s1 if v1 > v2 else s2
                else:
                    winner = s1 if v1 < v2 else s2

                scores[winner] += 1

            comparison.append({
                "metric": label,
                "field": field,
                s1: v1,
                s2: v2,
                "winner": winner,
                "better_is": better,
            })

        return {
            "metrics": comparison,
            "score": scores,
        }

    def _calculate_scores_from_categories(
        self,
        s1: str,
        s2: str,
        valuation: Dict,
        growth: Dict,
        profitability: Dict,
        safety: Dict,
        returns: Dict,
        ownership: Dict,
    ) -> Dict[str, Any]:
        """Derive overall scores from category win counts. No mock data."""
        score1 = 0
        score2 = 0
        for cat in (valuation, growth, profitability, safety, returns):
            sc = cat.get("score") or {}
            score1 += sc.get(s1, 0)
            score2 += sc.get(s2, 0)
        # Ownership has metrics but may not have score dict
        own_metrics = ownership.get("metrics") or []
        for row in own_metrics:
            w = row.get("winner")
            if w == s1:
                score1 += 1
            elif w == s2:
                score2 += 1

        winner = s1 if score1 > score2 else (s2 if score2 > score1 else None)
        if winner:
            verdict = f"{winner} leads on more metrics. Compare categories below for details."
        else:
            verdict = "Close match. Check each category for strengths and weaknesses."
        return {
            s1: score1,
            s2: score2,
            "verdict": verdict,
        }

    async def _generate_ai_insights(
        self, s1: str, s2: str, d1: Dict, d2: Dict, comparison: Dict
    ) -> Dict[str, Any]:
        """Generate AI-powered insights using Indian Market Specialist"""
        try:
            from core import get_specialist_manager
            from core.specialist_manager import SpecialistType

            manager = get_specialist_manager()

            # Build context for specialist
            context = f"""
Compare {s1} vs {s2}:

**{s1}:**
- Sector: {d1.get('sector', 'N/A')}
- Current Price: ₹{d1.get('current_price', 0):,.2f}
- Market Cap: ₹{d1.get('market_cap', 0)/1e7:.0f} Cr
- PE: {d1.get('pe_ratio', 'N/A')}, ROE: {d1.get('roe', 0)*100:.1f}%, ROCE: {d1.get('roce', 0)*100:.1f}%
- Revenue Growth (5Y): {d1.get('sales_growth_5y', 0)*100:.1f}%
- Debt/Equity: {d1.get('debt_to_equity', 'N/A')}

**{s2}:**
- Sector: {d2.get('sector', 'N/A')}
- Current Price: ₹{d2.get('current_price', 0):,.2f}
- Market Cap: ₹{d2.get('market_cap', 0)/1e7:.0f} Cr
- PE: {d2.get('pe_ratio', 'N/A')}, ROE: {d2.get('roe', 0)*100:.1f}%, ROCE: {d2.get('roce', 0)*100:.1f}%
- Revenue Growth (5Y): {d2.get('sales_growth_5y', 0)*100:.1f}%
- Debt/Equity: {d2.get('debt_to_equity', 'N/A')}
"""

            query = f"""
Compare {s1} vs {s2} from an Indian investor's perspective.

Your response MUST have two parts.

**Part 1 - QUICK OVERVIEW** (for a highlighted summary box at the top):
Write exactly 4-6 short bullet points, one per line. Use simple language. Cover:
- Overall trend: which stock is stronger right now and in what way
- Relative strength: who leads on valuation, growth, or quality
- Risk level: which is riskier and why (debt, volatility, sector)
- Major signals: 1-2 standout metrics or red flags
- Important difference: the single biggest thing an investor should know

Start Part 1 with the line "QUICK OVERVIEW:" and then list each bullet on its own line (start each with a hyphen and space).

**Part 2 - FULL ANALYSIS** (detailed):
After a blank line, provide:
1. **Key Takeaway** (2-3 sentences): Which is better and why?
2. **Best for Value Investors**: Which one and why?
3. **Best for Growth Investors**: Which one and why?
4. **Key Strengths** of each (2-3 points)
5. **Key Risks** of each (2-3 points)
6. **Verdict**: 1-2 sentence recommendation

Be specific, use numbers, and be honest about limitations.
"""

            response = await manager.answer(query, SpecialistType.FUNDAMENTAL)

            if not response.get("error"):
                full_text = response.get("text", "")
                quick_summary = self._parse_quick_overview(full_text)
                return {
                    "summary": full_text,
                    "quick_summary": quick_summary,
                    "specialist": "Fundamental Analysis Specialist",
                    "confidence": response.get("confidence", 0.8),
                }
            else:
                return {"error": "Could not generate AI insights"}

        except Exception as e:
            logger.error(f"Error generating AI insights: {e}")
            return {"error": str(e)}

    @staticmethod
    def _parse_quick_overview(full_text: str) -> List[str]:
        """Extract quick overview bullet points from AI response (after 'QUICK OVERVIEW:')."""
        if not full_text or not isinstance(full_text, str):
            return []
        text = full_text.strip()
        marker = "QUICK OVERVIEW:"
        idx = text.find(marker)
        if idx < 0:
            return []
        start = idx + len(marker)
        rest = text[start:].strip()
        bullets = []
        for line in rest.splitlines():
            line = line.strip()
            if not line:
                break
            if line.lower().startswith("part 2") or "full analysis" in line.lower():
                break
            if line.startswith("- ") or line.startswith("• ") or line.startswith("* "):
                line = line[2:].strip()
            elif len(line) > 0 and line[0] in "-•*":
                line = line[1:].strip()
            if line:
                bullets.append(line)
        return bullets[:8]

    @staticmethod
    def _calculate_pct_from_high(current: Optional[float], high: Optional[float]) -> Optional[float]:
        """Calculate % from 52-week high"""
        if current and high and high > 0:
            return ((current - high) / high)
        return None


# Singleton
_comparison_v2_service = None


def get_comparison_v2_service() -> StockComparisonV2:
    """Get singleton comparison service"""
    global _comparison_v2_service
    if _comparison_v2_service is None:
        _comparison_v2_service = StockComparisonV2()
    return _comparison_v2_service


if __name__ == "__main__":
    # Test
    import asyncio

    async def test():
        service = get_comparison_v2_service()

        print("\n" + "="*80)
        print("STOCK COMPARISON V2 TEST")
        print("="*80 + "\n")

        result = await service.compare("RELIANCE", "TCS", include_ai_insights=False)

        if "error" not in result:
            print("✅ Comparison successful")
            print(f"\n{result['symbol1']} vs {result['symbol2']}")
            print(f"\nValuation score: {result['valuation']['score']}")
            print(f"Growth score: {result['growth']['score']}")
            print(f"Profitability score: {result['profitability']['score']}")
        else:
            print(f"❌ Error: {result['error']}")

    asyncio.run(test())
