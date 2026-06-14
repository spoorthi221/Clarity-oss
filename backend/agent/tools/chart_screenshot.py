"""
Chart Screenshot Tool
=====================
Takes a server-side screenshot of a live stock/index chart and returns
an accessible URL token so the frontend can display it inline.

Uses TradingView chart pages (reliable, no consent banners, fast rendering).
Falls back to a clickable link if Playwright is unavailable.

Usage by agent:
  capture_chart_screenshot(chart_type="nifty", timeframe="1d")
  capture_chart_screenshot(chart_type="custom", symbol="RELIANCE", timeframe="1w")
"""

import os
import uuid
import time
import logging
import asyncio
import tempfile
from pathlib import Path
from typing import Optional, Type, Dict

from langchain.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# ─── Temp storage for screenshots ───────────────────────────────────────────
SCREENSHOT_DIR = Path(tempfile.gettempdir()) / "clarity_screenshots"  
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOT_TTL_SECONDS = 600  # 10 minutes

# Registry: token → file path (for the API endpoint to serve)
_screenshot_registry: Dict[str, str] = {}


def cleanup_old_screenshots():
    """Remove screenshots older than TTL."""
    now = time.time()
    to_delete = []
    for token, path in _screenshot_registry.items():
        try:
            mtime = os.path.getmtime(path)
            if now - mtime > SCREENSHOT_TTL_SECONDS:
                os.remove(path)
                to_delete.append(token)
        except FileNotFoundError:
            to_delete.append(token)
    for token in to_delete:
        del _screenshot_registry[token]


def get_screenshot_path(token: str) -> Optional[str]:
    """Look up a screenshot file path by its token."""
    return _screenshot_registry.get(token)


# ─── TradingView symbol & URL mapping ────────────────────────────────────────
_TV_SYMBOLS = {
    "nifty": "NSE:NIFTY",
    "banknifty": "NSE:BANKNIFTY",
    "sensex": "BSE:SENSEX",
    "finnifty": "NSE:FINNIFTY",
    "gold": "MCX:GOLD1!",
}

# TradingView interval mapping for URL params
_TV_INTERVALS = {
    "1d": "D",
    "1w": "W",
    "1m": "M",
    "5m": "5",
    "15m": "15",
    "1h": "60",
    "4h": "240",
}


def _get_tv_symbol(chart_type: str, symbol: str = "") -> str:
    """Map chart_type and symbol to a TradingView symbol."""
    ct = chart_type.lower().strip()
    if ct == "custom" and symbol:
        ticker = symbol.upper().strip()
        return f"NSE:{ticker}"
    return _TV_SYMBOLS.get(ct, _TV_SYMBOLS["nifty"])


def _get_chart_url(chart_type: str, symbol: str = "", interval: str = "D") -> str:
    """Get the TradingView chart URL with the correct symbol and interval."""
    tv_sym = _get_tv_symbol(chart_type, symbol)
    return f"https://www.tradingview.com/chart/?symbol={tv_sym}&interval={interval}"


# ─── Playwright screenshot ───────────────────────────────────────────────────

async def _take_screenshot_async(url: str, token: str) -> str:
    """Take an async screenshot of a TradingView chart page. Returns file path."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise RuntimeError("playwright not installed")

    out_path = str(SCREENSHOT_DIR / f"{token}.png")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
        )
        page = await browser.new_page(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/121.0.0.0 Safari/537.36"
            ),
        )
        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            # Wait for chart to fully render
            await asyncio.sleep(6)

            # Dismiss any popups/cookie banners
            for selector in [
                'button:has-text("Accept")',
                'button:has-text("OK")',
                'button:has-text("Got it")',
                ".tv-dialog__close",
                '[data-name="accept-all-cookies"]',
                "#onetrust-accept-btn-handler",
            ]:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=1000):
                        await btn.click()
                        await asyncio.sleep(0.5)
                except Exception:
                    pass

            await asyncio.sleep(2)
            await page.screenshot(
                path=out_path,
                full_page=False,
                clip={"x": 0, "y": 0, "width": 1280, "height": 700},
            )
        finally:
            await browser.close()

    return out_path


def _take_screenshot_sync(url: str, token: str) -> str:
    """Run async screenshot in a new event loop."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, _take_screenshot_async(url, token))
                return future.result(timeout=45)
        else:
            return loop.run_until_complete(_take_screenshot_async(url, token))
    except Exception as e:
        raise RuntimeError(f"Screenshot failed: {e}")


# ─── Tool Schema ─────────────────────────────────────────────────────────────

class ChartScreenshotInput(BaseModel):
    chart_type: str = Field(
        description=(
            "Type of chart to screenshot: "
            "'nifty', 'banknifty', 'sensex', 'finnifty', 'gold', or 'custom' "
            "(for a specific stock — requires symbol param)"
        )
    )
    symbol: str = Field(
        default="",
        description="NSE stock symbol for custom charts (e.g. 'RELIANCE', 'INFY'). Leave blank for indices."
    )
    timeframe: str = Field(
        default="1d",
        description="Chart timeframe: '1d' (today), '1w' (1 week), '1m' (1 month). Default: '1d'."
    )


class ChartScreenshotTool(BaseTool):
    """Take a screenshot of a live stock/index chart and return an inline image URL."""

    name: str = "capture_chart_screenshot"
    description: str = (
        "Take a live screenshot of a stock or index chart and display it inline in the chat. "
        "Use when the user asks to 'show', 'chart', 'graph', 'screenshot' any index or stock. "
        "The screenshot will be automatically displayed as an image in the chat. "
        "chart_type options: 'nifty', 'banknifty', 'sensex', 'finnifty', 'gold', or 'custom' (with symbol)."
    )
    args_schema: Type[BaseModel] = ChartScreenshotInput

    def _run(self, chart_type: str, symbol: str = "", timeframe: str = "1d") -> str:
        cleanup_old_screenshots()

        interval = _TV_INTERVALS.get(timeframe.lower(), "D")
        url = _get_chart_url(chart_type, symbol, interval)
        display_name = symbol.upper() if chart_type.lower() == "custom" and symbol else chart_type.upper()
        token = str(uuid.uuid4())

        try:
            path = _take_screenshot_sync(url, token)
            _screenshot_registry[token] = path

            backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
            image_url = f"{backend_url}/api/screenshot/{token}"

            logger.info(f"Screenshot captured: {display_name} → {path}")
            return (
                f'{{"type":"chart_image","image_url":"{image_url}",'
                f'"caption":"{display_name} Chart — {timeframe.upper()} ⚡","token":"{token}"}}'
            )

        except RuntimeError as e:
            if "playwright not installed" in str(e).lower():
                logger.warning("playwright not installed — returning text fallback")
                return (
                    f'{{"type":"chart_fallback","message":"Chart screenshot requires playwright. '
                    f'Live {display_name} chart: {url}","chart_url":"{url}"}}'
                )
            else:
                logger.error(f"Screenshot error: {e}")
                return (
                    f'{{"type":"chart_fallback","message":"Could not capture chart screenshot right now. '
                    f'View {display_name} live at: {url}","chart_url":"{url}"}}'
                )

    async def _arun(self, chart_type: str, symbol: str = "", timeframe: str = "1d") -> str:
        cleanup_old_screenshots()

        interval = _TV_INTERVALS.get(timeframe.lower(), "D")
        url = _get_chart_url(chart_type, symbol, interval)
        display_name = symbol.upper() if chart_type.lower() == "custom" and symbol else chart_type.upper()
        token = str(uuid.uuid4())

        try:
            path = await _take_screenshot_async(url, token)
            _screenshot_registry[token] = path

            backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
            image_url = f"{backend_url}/api/screenshot/{token}"

            logger.info(f"[async] Screenshot captured: {display_name} → {path}")
            return (
                f'{{"type":"chart_image","image_url":"{image_url}",'
                f'"caption":"{display_name} Chart — {timeframe.upper()} ⚡","token":"{token}"}}'
            )

        except Exception as e:
            err_str = str(e)
            if "playwright" in err_str.lower() and "install" in err_str.lower():
                return (
                    f'{{"type":"chart_fallback","message":"Chart screenshot requires playwright. '
                    f'Live {display_name} chart: {url}","chart_url":"{url}"}}'
                )
            logger.error(f"[async] Screenshot error: {e}")
            return (
                f'{{"type":"chart_fallback","message":"Could not capture chart screenshot right now. '
                f'View {display_name} live at: {url}","chart_url":"{url}"}}'
            )
