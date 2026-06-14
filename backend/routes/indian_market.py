"""
Indian Market Routes
API routes for fundamentals, insiders, shareholding, comparison,
news, watchlist, and historical chart data.
"""

import re
from fastapi import APIRouter, HTTPException, Path, Query
from typing import Optional

router = APIRouter(prefix="/api/market", tags=["Indian Market"])

# NSE symbols: 1-20 uppercase alphanumeric + hyphens + ampersand (e.g., M&M, L&T)
_SYMBOL_RE = re.compile(r"^[A-Z0-9&\-]{1,20}$")


def _validate_symbol(symbol: str) -> str:
    """Sanitize and validate an NSE stock symbol."""
    clean = symbol.upper().strip()
    if not _SYMBOL_RE.match(clean):
        raise HTTPException(status_code=400, detail=f"Invalid stock symbol: '{symbol}'. Expected 1-20 uppercase letters/digits.")
    return clean


# ------------------------------------------------------------------
# Stock Fundamentals
# ------------------------------------------------------------------
@router.get("/stock/{symbol}/fundamentals")
async def get_stock_fundamentals(symbol: str):
    """
    Get detailed fundamental analysis for an NSE stock.
    Includes valuation, profitability, health, and growth metrics.
    """
    from services.indian_market_service import indian_market_service
    return indian_market_service.get_fundamentals(_validate_symbol(symbol))


# ------------------------------------------------------------------
# Insider Trades (from NSE SEBI filings — official regulatory data)
# ------------------------------------------------------------------
@router.get("/stock/{symbol}/insiders")
async def get_insider_trades(
    symbol: str,
    months: int = Query(default=6, description="Months of history (1-24)"),
):
    """
    Get SEBI-filed insider trading disclosures from NSE India.
    This is official regulatory data — same source as Trendlyne/Tickertape.
    """
    from services.nse_insider_service import nse_insider_service
    months = max(1, min(24, months))
    return nse_insider_service.get_insider_trades(_validate_symbol(symbol), months=months)


# ------------------------------------------------------------------
# Shareholding Pattern
# ------------------------------------------------------------------
@router.get("/stock/{symbol}/shareholding")
async def get_shareholding(symbol: str):
    """
    Get shareholding pattern: Promoter, FII, DII, Public %.
    """
    from services.indian_market_service import indian_market_service
    return indian_market_service.get_shareholding(_validate_symbol(symbol))


# ------------------------------------------------------------------
# News & Earnings
# ------------------------------------------------------------------
@router.get("/stock/{symbol}/news")
async def get_stock_news(symbol: str):
    """
    Get latest news and earnings-related articles for a stock.
    """
    from services.indian_market_service import indian_market_service
    return indian_market_service.get_news(_validate_symbol(symbol))


# ------------------------------------------------------------------
# Historical Data (for Charts)
# ------------------------------------------------------------------
@router.get("/stock/{symbol}/history")
async def get_stock_history(
    symbol: str,
    period: str = Query(default="1y", description="1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max"),
    interval: str = Query(default="1d", description="1m, 5m, 15m, 1h, 1d, 1wk, 1mo"),
):
    """
    Get historical OHLCV data for charting.
    """
    from services.indian_market_service import indian_market_service
    return indian_market_service.get_historical(_validate_symbol(symbol), period=period, interval=interval)


# ------------------------------------------------------------------
# Stock Comparison
# ------------------------------------------------------------------
@router.get("/compare")
async def compare_stocks(
    stock1: str = Query(..., description="First stock symbol (e.g. RELIANCE)"),
    stock2: str = Query(..., description="Second stock symbol (e.g. TCS)"),
):
    """
    Side-by-side comparison of two NSE stocks.
    Returns key metrics with winner indicators.
    """
    from services.indian_market_service import indian_market_service
    return indian_market_service.compare_stocks(_validate_symbol(stock1), _validate_symbol(stock2))


@router.get("/compare/v2")
async def compare_stocks_v2(
    stock1: str = Query(..., description="First stock symbol"),
    stock2: str = Query(..., description="Second stock symbol"),
    ai_insights: bool = Query(default=True, description="Include AI-powered insights"),
):
    """
    Enhanced stock comparison with 65+ metrics + AI insights

    Features:
    - Comprehensive data from Screener.in, NSE, BSE
    - 8 comparison categories (Valuation, Growth, Profitability, etc.)
    - Price charts (1Y history)
    - AI-powered insights from Fundamental Specialist
    - Scenario analysis (value vs growth investor)
    - Risk assessment

    New in V2:
    - 5x more data points (12 → 65+)
    - Growth trends (3Y/5Y/10Y CAGR)
    - Ownership patterns (FII/DII/Promoter)
    - Historical returns (1M/3M/6M/1Y/3Y/5Y)
    - AI insights & recommendations
    """
    from services.stock_comparison_v2 import get_comparison_v2_service

    service = get_comparison_v2_service()
    return await service.compare(_validate_symbol(stock1), _validate_symbol(stock2), include_ai_insights=ai_insights)


# ------------------------------------------------------------------
# Watchlist
# ------------------------------------------------------------------
@router.get("/watchlist")
async def get_watchlist(user_id: Optional[str] = Query(default=None)):
    """Get user's watchlist."""
    from services.watchlist_service import watchlist_service
    return watchlist_service.get_watchlist(user_id)


@router.post("/watchlist/add")
async def add_to_watchlist(
    symbol: str = Query(...),
    user_id: Optional[str] = Query(default=None),
):
    """Add a stock to watchlist (max 20)."""
    from services.watchlist_service import watchlist_service
    return watchlist_service.add_stock(symbol, user_id)


@router.delete("/watchlist/remove")
async def remove_from_watchlist(
    symbol: str = Query(...),
    user_id: Optional[str] = Query(default=None),
):
    """Remove a stock from watchlist."""
    from services.watchlist_service import watchlist_service
    return watchlist_service.remove_stock(symbol, user_id)
