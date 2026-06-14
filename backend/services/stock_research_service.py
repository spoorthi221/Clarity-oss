"""
Stock Research Service - Comprehensive Multi-Source Analysis
Generates professional research reports by aggregating data from:
  - Moneycontrol (price, fundamentals)
  - Screener.in (10Y financials)
  - Web search (news, sentiment)
  - Technical analysis (if available)
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import anthropic
import os
import json

logger = logging.getLogger(__name__)


class StockResearchService:
    """
    Orchestrates comprehensive stock research from multiple data sources
    """

    def __init__(self):
        # Routed via services.llm_client — defaults to DeepSeek V4 Pro for research.
        from services.llm_client import get_sync_llm_client
        if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("ANTHROPIC_API_KEY")):
            raise ValueError(
                "No LLM API key configured. Set DEEPSEEK_API_KEY (default) or ANTHROPIC_API_KEY."
            )
        self.anthropic_client = get_sync_llm_client()

    async def generate_research_report(
        self,
        symbol: str,
        user_id: Optional[str] = None,
        include_technical: bool = True,
        include_news: bool = True,
    ) -> Dict[str, Any]:
        """
        Generate comprehensive research report for a stock

        Args:
            symbol: Stock symbol (e.g., "RELIANCE", "TCS")
            user_id: User ID for tracking (optional)
            include_technical: Include technical analysis section
            include_news: Include news & sentiment section

        Returns:
            Dict with structured report data ready for PDF generation
        """
        logger.info(f"Starting research for {symbol}")

        try:
            # Step 1: Gather data from all sources
            data = await self._gather_data(symbol, include_technical, include_news)

            # Step 2: Synthesize into structured report using Claude
            report = await self._synthesize_report(symbol, data)

            # Step 3: Add metadata
            report["metadata"] = {
                "symbol": symbol.upper(),
                "generated_at": datetime.now().isoformat(),
                "user_id": user_id,
                "data_sources": data.get("sources", []),
                "version": "1.0",
            }

            logger.info(f"Research completed for {symbol}")
            return report

        except Exception as e:
            logger.error(f"Error generating research for {symbol}: {e}")
            raise

    async def _gather_data(
        self,
        symbol: str,
        include_technical: bool,
        include_news: bool,
    ) -> Dict[str, Any]:
        """
        Gather data from all available sources

        Returns:
            Dict with data from each source
        """
        data = {
            "sources": [],
            "errors": [],
        }

        # Source 1: Moneycontrol (real-time price, basic fundamentals)
        try:
            from services.moneycontrol_service import get_moneycontrol_service
            mc_service = get_moneycontrol_service()

            mc_quote = mc_service.get_stock_quote(symbol)
            if "error" not in mc_quote:
                data["moneycontrol_quote"] = mc_quote
                data["sources"].append("Moneycontrol (Quote)")
                logger.info(f"✓ Moneycontrol quote fetched for {symbol}")
            else:
                data["errors"].append(f"Moneycontrol quote: {mc_quote['error']}")

            # Get news if requested
            if include_news:
                mc_news = mc_service.get_stock_news(symbol, limit=10)
                if mc_news:
                    data["moneycontrol_news"] = mc_news
                    data["sources"].append("Moneycontrol (News)")
                    logger.info(f"✓ Moneycontrol news fetched: {len(mc_news)} articles")

        except Exception as e:
            logger.error(f"Moneycontrol fetch error: {e}")
            data["errors"].append(f"Moneycontrol: {str(e)}")

        # Source 2: Screener.in (comprehensive fundamentals, 10Y data)
        try:
            from services.screener_service import ScreenerService
            screener = ScreenerService()

            screener_data = screener.get_company_data(symbol)
            if "error" not in screener_data:
                data["screener"] = screener_data
                data["sources"].append("Screener.in (Fundamentals)")
                logger.info(f"✓ Screener.in data fetched for {symbol}")
            else:
                data["errors"].append(f"Screener: {screener_data['error']}")

        except Exception as e:
            logger.error(f"Screener fetch error: {e}")
            data["errors"].append(f"Screener: {str(e)}")

        # Source 3: Web Search (additional context, recent news)
        if include_news:
            try:
                from agent.tools.web_search import WebSearchTool
                searcher = WebSearchTool()

                # Search for recent analysis and news
                search_query = f"{symbol} stock analysis latest news India"
                search_result = searcher._run(search_query, search_type="news")

                search_data = json.loads(search_result)
                if "error" not in search_data:
                    data["web_search"] = search_data
                    data["sources"].append("Web Search (News)")
                    logger.info(f"✓ Web search completed for {symbol}")

            except Exception as e:
                logger.error(f"Web search error: {e}")
                data["errors"].append(f"Web search: {str(e)}")

        # Source 4: Technical Analysis (if requested)
        if include_technical:
            # TODO: Add technical analysis when available
            # For now, we'll use basic price data from Moneycontrol
            pass

        return data

    async def _synthesize_report(self, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Use Claude to synthesize gathered data into structured report

        Returns:
            Dict with all report sections
        """
        logger.info(f"Synthesizing report for {symbol} using Claude")

        # Prepare context for Claude
        context = self._prepare_context(symbol, data)

        # Generate report using Claude with structured output
        prompt = f"""You are a SEBI-registered equity research analyst at an Indian institutional brokerage. \
Generate a comprehensive research report for {symbol.upper()} listed on NSE/BSE.

## Indian Market Context (Apply Throughout)
- **Fiscal Year**: April 1 – March 31. FY25 = Apr 2024–Mar 2025.
- **Currency**: INR. All amounts in ₹ Crores (Cr) unless it's a per-share figure (₹/share).
- **Accounting**: Ind AS (converged IFRS). Use Consolidated P&L for valuation.
- **WACC Framework**: Risk-free = India 10Y G-Sec (~7.0–7.2%); ERP = 5.5–6.0% (India EM premium); Beta vs NIFTY50. Typical large-cap WACC = 11–13%.
- **Terminal Growth**: India nominal GDP ~10–12%; use 5–7% terminal growth (must be < WACC).
- **Corporate Tax**: 25.17% effective (Sec 115BAA) OR 17.01% for new manufacturing cos (Sec 115BAB).
- **Peer Universe**: NSE/BSE-listed Indian peers in the same NIFTY sector index ONLY.
- **Rating Scale**: BUY (>15% upside), ADD (8–15%), HOLD (0–8%), REDUCE (-5–0%), SELL (<-5%).

**Available Data:**
{json.dumps(context, indent=2, default=str)}

**Generate a structured Indian equity research report with these sections:**

1. EXECUTIVE_SUMMARY
   - Rating: BUY/ADD/HOLD/REDUCE/SELL with upside % to 12-month target
   - Target price in ₹/share (12-month, based on methodology below)
   - Key positives (3 bullets specific to Indian market/regulatory context)
   - Key risks (3 bullets including India-specific: SEBI/RBI, FII flows, GST, crude)
   - One-paragraph investment thesis

2. COMPANY_OVERVIEW
   - Business description, revenue segment mix (% breakdown), promoter group context
   - India market position and competitive moat (licensing barriers, brand, distribution)
   - Geographic split: India domestic vs export (%)
   - NSE sector classification and NIFTY index membership

3. FINANCIAL_ANALYSIS (Ind AS, ₹ Crores, FY23A–FY25E)
   - Revenue growth (YoY % for last 3 years; vs India sector median)
   - Profitability: EBITDA margin %, PAT margin %, ROCE, ROE (vs sector benchmarks)
   - Balance sheet: Net Debt/(Cash) in ₹ Cr, Debt/Equity, Interest Coverage
   - Cash flow health: CFO, Capex, FCF yield
   - Working capital: Debtor days, Inventory days, Creditor days

4. VALUATION_ANALYSIS
   - Current multiples: P/E (trailing and 1Y forward), P/B, EV/EBITDA, Dividend Yield
   - Target price derivation: Primary method = DCF (India WACC basis) OR sector-standard multiple (PE/EV/EBITDA)
   - For DCF: State WACC used (Rf ~7% + ERP 5.5% + beta × ERP), terminal growth %, implied EV
   - Indian peer comps: 3–4 listed NSE/BSE peers with P/E and EV/EBITDA
   - Historical valuation band (1Y, 3Y average P/E or EV/EBITDA)

5. NEWS_SENTIMENT
   - Recent developments (last 30 days): corporate actions, results, management commentary
   - Regulatory news: SEBI orders, RBI circulars, government policy (PLI, budget impact)
   - Overall sentiment: Positive/Neutral/Negative with rationale
   - FII/DII positioning if data available

6. PEER_COMPARISON (Indian listed peers only)
   - 3–4 NSE/BSE listed competitors in same NIFTY sector
   - Compare: Revenue (₹ Cr), EBITDA margin %, P/E (x), EV/EBITDA (x), ROCE (%), Div Yield (%)
   - Relative positioning: premium/discount to peer median, justification

7. RISK_FACTORS (India-specific)
   - Regulatory: SEBI enforcement, RBI policy, sector-specific (IRDAI/PFRDA/CCI)
   - Macro: RBI rate cycle, INR depreciation, crude oil (India imports ~85%), monsoon
   - Market: FII outflow risk (check FII % holding), MSCI rebalancing impact
   - Company-specific: Promoter pledge, related-party transactions, succession risk
   - Sectoral: GST rate change risk, PLI eligibility, competition from imports/China

8. INVESTMENT_THESIS
   - Bull case (3–4 points): India macro tailwinds, market share gain, margin expansion, PLI
   - Bear case (3–4 points): Demand slowdown, regulatory headwind, input cost inflation, FII sell-off
   - Base case: GDP 6.5–7%, stable rates, company delivers on guidance
   - 12-month recommendation with conviction level (High/Medium/Low)

**CRITICAL REQUIREMENTS:**
1. Use ONLY data provided above — do NOT hallucinate financial numbers
2. If data is missing, state "Data not available from sources" — do NOT estimate
3. Express all amounts in ₹ Crores (Cr) for company-level; ₹/share for per-share metrics
4. Use Indian fiscal year notation: FY25 = April 2024 – March 2025
5. Cite data sources (Moneycontrol, Screener.in, NSE/BSE filings) for each key figure
6. Target price must be derived from stated methodology — do NOT assign arbitrary price targets
7. Maintain SEBI Research Analyst Regulations compliant tone — no guaranteed return statements

Return ONLY valid JSON (no markdown fences) with this exact structure:
{{
  "executive_summary": {{"rating": "BUY/ADD/HOLD/REDUCE/SELL", "target_price": null, "upside_percent": null, "highlights": [], "risks": [], "thesis": ""}},
  "company_overview": {{"description": "", "segments": [], "promoter_context": "", "india_market_position": "", "nse_sector": "", "nifty_index": ""}},
  "financial_analysis": {{"revenue_trend": "", "profitability": "", "balance_sheet": "", "cash_flow": "", "working_capital": ""}},
  "valuation_analysis": {{"current_multiples": {{}}, "target_price_method": "", "wacc_used": null, "terminal_growth": null, "peer_comps": [], "historical_band": ""}},
  "news_sentiment": {{"developments": [], "regulatory_news": [], "sentiment": "", "fii_dii_positioning": ""}},
  "peer_comparison": {{"peers": [], "relative_positioning": ""}},
  "risk_factors": {{"regulatory": [], "macro": [], "market": [], "company_specific": [], "sectoral": []}},
  "investment_thesis": {{"bull_case": [], "bear_case": [], "base_case": "", "recommendation": "", "conviction": "High/Medium/Low"}}
}}"""

        # Call Claude with structured output
        try:
            from config import settings as _s
            # 4000 tokens is enough for a structured equity research report (bull/bear cases,
            # SWOT, recommendation, conviction). Was 8000 — cap reduced to bound worst-case cost.
            response = self.anthropic_client.messages.create(
                model=_s.llm_model,  # deepseek-v4-pro by default
                max_tokens=4000,
                temperature=0.3,  # Lower temperature for factual analysis
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )

            # Extract JSON from response
            response_text = response.content[0].text

            # Try to extract JSON from the response
            # Claude might wrap it in ```json ... ``` or return it directly
            if "```json" in response_text:
                json_start = response_text.find("```json") + 7
                json_end = response_text.find("```", json_start)
                json_text = response_text[json_start:json_end].strip()
            elif "```" in response_text:
                json_start = response_text.find("```") + 3
                json_end = response_text.find("```", json_start)
                json_text = response_text[json_start:json_end].strip()
            else:
                json_text = response_text.strip()

            report = json.loads(json_text)

            logger.info(f"✓ Report synthesized successfully for {symbol}")
            return report

        except Exception as e:
            logger.error(f"Error synthesizing report: {e}")
            # Return a minimal report structure if synthesis fails
            return {
                "error": f"Failed to synthesize report: {str(e)}",
                "executive_summary": {
                    "rating": "N/A",
                    "highlights": ["Report generation failed"],
                    "thesis": f"Unable to generate analysis due to error: {str(e)}"
                }
            }

    def _prepare_context(self, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare clean context from gathered data for Claude

        Returns:
            Dict with organized data
        """
        context = {
            "symbol": symbol.upper(),
            "data_sources": data.get("sources", []),
            "current_price": None,
            "fundamentals": {},
            "news": [],
            "errors": data.get("errors", []),
        }

        # Extract Moneycontrol quote data
        if "moneycontrol_quote" in data:
            mc = data["moneycontrol_quote"]
            context["current_price"] = {
                "price": mc.get("price"),
                "change": mc.get("change"),
                "change_percent": mc.get("change_percent"),
                "volume": mc.get("volume"),
                "market_cap": mc.get("market_cap"),
                "pe_ratio": mc.get("pe_ratio"),
                "book_value": mc.get("book_value"),
                "dividend_yield": mc.get("dividend_yield"),
                "week_52_high": mc.get("week_52_high"),
                "week_52_low": mc.get("week_52_low"),
                "source": "Moneycontrol",
            }

        # Extract Screener data
        if "screener" in data:
            screener = data["screener"]
            context["fundamentals"] = {
                "financial_ratios": screener.get("ratios", {}),
                "growth_metrics": screener.get("growth", {}),
                "quarterly_results": screener.get("quarterly_results", []),
                "profit_loss": screener.get("profit_loss", {}),
                "balance_sheet": screener.get("balance_sheet", {}),
                "source": "Screener.in",
            }

        # Extract news
        if "moneycontrol_news" in data:
            context["news"].extend([
                {
                    "title": item.get("title"),
                    "date": item.get("date"),
                    "summary": item.get("summary"),
                    "source": "Moneycontrol"
                }
                for item in data["moneycontrol_news"][:5]  # Top 5 news
            ])

        # Extract web search results
        if "web_search" in data:
            web = data["web_search"]
            if "results" in web:
                context["web_results"] = web["results"][:5]  # Top 5 web results

        return context


# Singleton instance
_stock_research_service = None

def get_stock_research_service() -> StockResearchService:
    """Get singleton StockResearchService instance"""
    global _stock_research_service
    if _stock_research_service is None:
        _stock_research_service = StockResearchService()
    return _stock_research_service
