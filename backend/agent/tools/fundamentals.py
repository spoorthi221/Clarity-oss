"""
Fundamentals Tool — Detailed company financials, shareholding, insider trades
=============================================================================
Wraps IndianMarketService to give the agent access to:
- Valuation metrics (P/E, P/B, EV/EBITDA, PEG, dividend yield)
- Profitability (ROE, margins, EBITDA)
- Health (debt/equity, current ratio, FCF)
- Growth (revenue growth, earnings growth, EPS)
- Shareholding pattern (promoter %, FII %, DII %, major institutional holders)
- Insider trades (recent SEBI PIT filings)
- Company news from yfinance

All data sourced from yfinance for NSE-listed stocks.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import logging

logger = logging.getLogger(__name__)


class FundamentalsInput(BaseModel):
    """Input for the fundamentals tool."""
    symbol: str = Field(
        description="NSE stock symbol (e.g., 'TCS', 'RELIANCE', 'HDFCBANK', 'INFY'). Do NOT include '.NS' suffix."
    )
    include_shareholding: bool = Field(
        default=True,
        description="Include shareholding pattern (promoter %, FII %, institutional holders). Default: True."
    )
    include_insider_trades: bool = Field(
        default=True,
        description="Include recent insider transactions. Default: True."
    )
    include_news: bool = Field(
        default=False,
        description="Include recent company news from yfinance. Default: False (use moneycontrol tool for better news)."
    )


class FundamentalsTool(BaseTool):
    """
    Get comprehensive fundamentals for any NSE-listed Indian stock.

    Returns valuation (P/E, P/B, EV/EBITDA), profitability (ROE, margins),
    health (debt/equity, FCF), growth metrics, shareholding pattern, and
    insider trades — all in one call.

    Use this tool FIRST when you need detailed financial data for a stock.

    Examples:
    - Full fundamentals: symbol='TCS'
    - Without insider trades: symbol='RELIANCE', include_insider_trades=False
    """

    name: str = "get_fundamentals"
    description: str = (
        "Get detailed fundamentals for an Indian NSE stock: valuation (P/E, P/B, EV/EBITDA, "
        "dividend yield), profitability (ROE, margins, EBITDA), health (debt/equity, FCF, cash), "
        "growth (revenue growth, EPS growth), shareholding (promoter/FII/DII %), and insider trades. "
        "Use this FIRST for any stock analysis. Input: symbol (e.g., 'TCS', 'RELIANCE')."
    )
    args_schema: Type[BaseModel] = FundamentalsInput

    def _run(
        self,
        symbol: str,
        include_shareholding: bool = True,
        include_insider_trades: bool = True,
        include_news: bool = False,
    ) -> str:
        try:
            from services.indian_market_service import indian_market_service
        except ImportError:
            return json.dumps({"error": "IndianMarketService not available"})

        symbol = symbol.upper().strip().replace(".NS", "")
        result = {}

        # 1. Core fundamentals (always fetched)
        fundamentals = indian_market_service.get_fundamentals(symbol)
        if "error" in fundamentals and not fundamentals.get("company_name"):
            return json.dumps({
                "error": f"Could not fetch fundamentals for {symbol}: {fundamentals.get('error')}",
                "suggestion": "Check symbol spelling. Use NSE symbol (e.g., TCS, not TCS.NS)",
            }, indent=2)

        # Format key metrics for easy consumption
        result["symbol"] = symbol
        result["company_name"] = fundamentals.get("company_name", symbol)
        result["sector"] = fundamentals.get("sector", "N/A")
        result["industry"] = fundamentals.get("industry", "N/A")
        result["description"] = fundamentals.get("description", "")

        # Price snapshot
        result["price"] = {
            "current": fundamentals.get("current_price"),
            "previous_close": fundamentals.get("previous_close"),
            "day_high": fundamentals.get("day_high"),
            "day_low": fundamentals.get("day_low"),
            "52w_high": fundamentals.get("fifty_two_week_high"),
            "52w_low": fundamentals.get("fifty_two_week_low"),
            "volume": fundamentals.get("volume"),
            "avg_volume": fundamentals.get("avg_volume"),
        }

        # Market cap in crores
        mkt_cap_raw = fundamentals.get("market_cap", 0)
        mkt_cap_cr = round(mkt_cap_raw / 1e7, 0) if mkt_cap_raw else None
        result["market_cap_cr"] = mkt_cap_cr
        if mkt_cap_cr:
            if mkt_cap_cr >= 100000:
                result["market_cap_display"] = f"₹{round(mkt_cap_cr/100000, 2)}L Cr"
            else:
                result["market_cap_display"] = f"₹{round(mkt_cap_cr, 0):,.0f} Cr"

        # Valuation
        result["valuation"] = {
            "pe_ttm": _fmt(fundamentals.get("pe_ratio"), "x"),
            "pe_forward": _fmt(fundamentals.get("forward_pe"), "x"),
            "pb": _fmt(fundamentals.get("pb_ratio"), "x"),
            "ev_ebitda": _fmt(fundamentals.get("ev_ebitda"), "x"),
            "dividend_yield": _pct(fundamentals.get("dividend_yield")),
            "peg_ratio": _fmt(fundamentals.get("peg_ratio"), "x"),
        }

        # Profitability
        result["profitability"] = {
            "roe": _pct(fundamentals.get("roe")),
            "net_margin": _pct(fundamentals.get("net_profit_margin")),
            "operating_margin": _pct(fundamentals.get("operating_margin")),
            "gross_margin": _pct(fundamentals.get("gross_margin")),
            "ebitda_cr": _cr(fundamentals.get("ebitda")),
        }

        # Financial health
        result["health"] = {
            "debt_to_equity": _fmt_dte(fundamentals.get("debt_to_equity")),
            "current_ratio": _fmt(fundamentals.get("current_ratio"), "x"),
            "fcf_cr": _cr(fundamentals.get("free_cash_flow")),
            "total_debt_cr": _cr(fundamentals.get("total_debt")),
            "total_cash_cr": _cr(fundamentals.get("total_cash")),
        }

        # Growth
        result["growth"] = {
            "revenue_growth": _pct(fundamentals.get("revenue_growth")),
            "earnings_growth": _pct(fundamentals.get("earnings_growth")),
            "revenue_cr": _cr(fundamentals.get("revenue")),
            "eps": fundamentals.get("earnings_per_share"),
            "book_value": fundamentals.get("book_value"),
        }

        # 2. Shareholding
        if include_shareholding:
            shareholding = indian_market_service.get_shareholding(symbol)
            result["shareholding"] = {
                "major_holders": shareholding.get("major_holders", {}),
                "top_institutional": shareholding.get("institutional_holders", [])[:5],
            }

        # 3. Insider trades
        if include_insider_trades:
            insider = indian_market_service.get_insider_trades(symbol)
            trades = insider.get("trades", [])
            result["insider_trades"] = {
                "count": len(trades),
                "recent": trades[:10],
            }

        # 4. News (optional)
        if include_news:
            news = indian_market_service.get_news(symbol)
            result["news"] = {
                "count": news.get("count", 0),
                "items": news.get("news", [])[:5],
            }

        result["source"] = "yfinance (NSE)"
        result["timestamp"] = fundamentals.get("timestamp", "")

        return json.dumps(result, indent=2, default=str)

    async def _arun(self, *args, **kwargs) -> str:
        return self._run(*args, **kwargs)


def _fmt(val, suffix: str = "") -> Optional[str]:
    """Format a numeric value with suffix."""
    if val is None:
        return None
    try:
        return f"{float(val):.1f}{suffix}"
    except (ValueError, TypeError):
        return str(val)


def _pct(val) -> Optional[str]:
    """Format as percentage (yfinance returns decimals like 0.25 for 25%)."""
    if val is None:
        return None
    try:
        v = float(val)
        if abs(v) < 1:  # yfinance returns 0.25 for 25%
            return f"{v * 100:.1f}%"
        return f"{v:.1f}%"
    except (ValueError, TypeError):
        return str(val)


def _fmt_dte(val) -> Optional[str]:
    """Format debt-to-equity (yfinance returns as percentage e.g., 45.2 for 0.45x)."""
    if val is None:
        return None
    try:
        v = float(val)
        if v > 10:  # yfinance returns as percentage
            return f"{v / 100:.2f}x"
        return f"{v:.2f}x"
    except (ValueError, TypeError):
        return str(val)


def _cr(val) -> Optional[str]:
    """Format value in crores."""
    if val is None or val == 0:
        return None
    try:
        v = float(val) / 1e7  # Convert to crores
        if abs(v) >= 100000:
            return f"₹{v/100000:.2f}L Cr"
        return f"₹{v:,.0f} Cr"
    except (ValueError, TypeError):
        return str(val)
