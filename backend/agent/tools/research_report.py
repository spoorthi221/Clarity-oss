"""
Research Report Tool - Generate comprehensive stock research reports
Integrated with Clarity's AI chat agent
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import logging
import asyncio

logger = logging.getLogger(__name__)


class ResearchReportInput(BaseModel):
    """Input for research report generation"""
    symbol: str = Field(
        description="Stock symbol (e.g., 'RELIANCE', 'TCS', 'INFY')"
    )
    format: str = Field(
        default="preview",
        description="Output format: 'preview' (quick summary), 'json' (full data), or 'pdf' (downloadable report)"
    )


class ResearchReportTool(BaseTool):
    """
    Generate comprehensive AI-powered stock research reports.

    **When to use:**
    - User asks to "research" a stock
    - User wants "detailed analysis" or "full report"
    - User asks for "comprehensive analysis"
    - User wants "investment thesis" or "should I buy/sell"

    **What it provides:**
    - Executive summary with rating (BUY/HOLD/SELL)
    - 12-month target price
    - Financial analysis (10Y trends)
    - Valuation vs peers
    - News & sentiment analysis
    - Risk factors
    - Bull/Bear case

    **Output formats:**
    - 'preview': Quick summary (fast, no PDF)
    - 'json': Full structured data (for chat display)
    - 'pdf': Professional 10-12 page PDF (downloadable)

    **Examples:**
    - "Research RELIANCE for me" → preview first, ask if user wants PDF
    - "Full analysis of TCS" → generate PDF
    - "Should I invest in INFY?" → preview + recommendation
    """

    name: str = "generate_research_report"
    description: str = (
        "Full AI equity research report with BUY/HOLD/SELL rating, target price, "
        "valuation, risks, and thesis. Use when user wants a research report "
        "or detailed analysis of a specific stock."
    )
    args_schema: Type[BaseModel] = ResearchReportInput

    def _run(
        self,
        symbol: str,
        format: str = "preview",
    ) -> str:
        """Execute research report generation (sync wrapper for async)"""
        try:
            # Run async function in event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If loop is already running, create a new task
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, self._async_run(symbol, format))
                    return future.result()
            else:
                return loop.run_until_complete(self._async_run(symbol, format))

        except Exception as e:
            logger.error(f"Error in research report tool: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
                "suggestion": "Try a different stock or check if the symbol is correct",
            })

    async def _async_run(self, symbol: str, format: str) -> str:
        """Async implementation of research report generation"""
        symbol = symbol.upper().strip()
        format = format.lower().strip()

        logger.info(f"Generating {format} research report for {symbol}")

        # Format: preview (quick summary, no PDF)
        if format == "preview":
            return await self._generate_preview(symbol)

        # Format: json (full data, no PDF)
        elif format == "json":
            return await self._generate_json_report(symbol)

        # Format: pdf (full PDF report)
        elif format == "pdf":
            return await self._generate_pdf_report(symbol)

        else:
            return json.dumps({
                "error": f"Unknown format: {format}",
                "valid_formats": ["preview", "json", "pdf"],
            })

    async def _generate_preview(self, symbol: str) -> str:
        """
        Generate quick preview without full report

        Fast option - just fetches basic data and provides summary
        """
        try:
            from services.moneycontrol_service import get_moneycontrol_service
            mc_service = get_moneycontrol_service()

            # Fetch quote
            quote = mc_service.get_stock_quote(symbol)

            if "error" in quote:
                return json.dumps({
                    "error": f"Stock not found: {symbol}",
                    "suggestion": "Check if the symbol is correct (e.g., 'TCS', 'RELIANCE', 'INFY')",
                })

            # Quick preview response
            preview = {
                "symbol": symbol,
                "format": "preview",
                "company_name": quote.get("company_name", "N/A"),
                "industry": quote.get("industry", "N/A"),
                "current_price": quote.get("price"),
                "change_percent": quote.get("change_percent"),
                "market_cap": quote.get("market_cap"),
                "pe_ratio": quote.get("pe_ratio"),
                "dividend_yield": quote.get("dividend_yield"),
                "week_52_high": quote.get("week_52_high"),
                "week_52_low": quote.get("week_52_low"),
                "message": (
                    f"I can generate a comprehensive research report on {symbol}. "
                    f"This will include:\n\n"
                    f"✓ Executive Summary with Investment Rating (BUY/HOLD/SELL)\n"
                    f"✓ 12-month Target Price\n"
                    f"✓ Financial Analysis (10-year trends, margins, ratios)\n"
                    f"✓ Valuation Analysis (P/E, P/B, peer comparison)\n"
                    f"✓ Latest News & Sentiment\n"
                    f"✓ Risk Factors\n"
                    f"✓ Investment Thesis (Bull/Bear case)\n\n"
                    f"Report: 10-12 pages, professional PDF\n\n"
                    f"Generating the full report now..."
                ),
                "available_reports": ["json", "pdf"],
            }

            return json.dumps(preview, indent=2)

        except Exception as e:
            logger.error(f"Error generating preview for {symbol}: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
            })

    async def _generate_json_report(self, symbol: str) -> str:
        """
        Generate full report in JSON format (no PDF)

        Useful for displaying in chat without generating PDF
        """
        try:
            from services.stock_research_service import get_stock_research_service
            research_service = get_stock_research_service()

            report_data = await research_service.generate_research_report(
                symbol=symbol,
                include_technical=True,
                include_news=True,
            )

            if "error" in report_data:
                return json.dumps({
                    "error": report_data["error"],
                    "symbol": symbol,
                })

            # Extract key sections for chat display
            exec_summary = report_data.get("executive_summary", {})
            company = report_data.get("company_overview", {})
            thesis = report_data.get("investment_thesis", {})

            # Format for chat display
            chat_response = {
                "symbol": symbol,
                "format": "json",
                "rating": exec_summary.get("rating", "N/A"),
                "target_price": exec_summary.get("target_price"),
                "company_name": company.get("description", "").split(".")[0] if company.get("description") else "N/A",
                "industry": company.get("industry", "N/A"),
                "highlights": exec_summary.get("highlights", []),
                "thesis": exec_summary.get("thesis", ""),
                "bull_case": thesis.get("bull_case", []),
                "bear_case": thesis.get("bear_case", []),
                "recommendation": thesis.get("recommendation", ""),
                "data_sources": report_data.get("metadata", {}).get("data_sources", []),
                "generated_at": report_data.get("metadata", {}).get("generated_at"),
                "full_report_available": "Use format='pdf' to generate downloadable PDF report",
            }

            return json.dumps(chat_response, indent=2)

        except Exception as e:
            logger.error(f"Error generating JSON report for {symbol}: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
            })

    async def _generate_pdf_report(self, symbol: str) -> str:
        """
        Generate full PDF report

        This takes longer (~30-60 seconds) but provides downloadable PDF.
        Calls the research API (same server by default); use BACKEND_URL env if different.
        """
        import os
        import httpx

        base_url = (os.getenv("BACKEND_URL") or "http://localhost:8000").rstrip("/")
        api_url = f"{base_url}/api/research/generate"

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    api_url,
                    json={
                        "symbol": symbol,
                        "format": "pdf",
                        "include_technical": True,
                        "include_news": True,
                    },
                )

                if response.status_code != 200:
                    body = response.text
                    try:
                        err_json = response.json()
                        body = err_json.get("detail", body)
                        if isinstance(body, list):
                            body = body[0].get("msg", str(body)) if body else str(body)
                    except Exception:
                        pass
                    return json.dumps({
                        "error": f"Report API returned {response.status_code}: {body}",
                        "symbol": symbol,
                        "suggestion": "Try format='preview' or 'json' for a quicker summary.",
                    })

                result = response.json()

                # API returns 200 with status="error" when PDF generation fails
                if result.get("status") == "error":
                    err_msg = result.get("error", "Unknown error during report generation")
                    logger.error(f"PDF report failed for {symbol}: {err_msg}")
                    return json.dumps({
                        "error": err_msg,
                        "symbol": symbol,
                        "status": "error",
                        "suggestion": "Try format='preview' or 'json', or check server logs for details.",
                    })

                # Format response for chat
                chat_response = {
                    "symbol": symbol,
                    "format": "pdf",
                    "status": result.get("status"),
                    "download_url": result.get("download_url"),
                    "preview": result.get("preview"),
                    "pages": result.get("pages"),
                    "generated_at": result.get("generated_at"),
                    "message": (
                        f"✅ Research Report Ready!\n\n"
                        f"📄 {symbol}_Research_Report.pdf ({result.get('pages', 10)} pages)\n\n"
                        f"**Quick Summary:**\n"
                        f"Rating: {result.get('preview', {}).get('rating', 'N/A')}\n"
                        f"Target: ₹{result.get('preview', {}).get('target_price', 'N/A')}\n\n"
                        f"Download: {result.get('download_url', 'URL not available')}"
                    ),
                }

                return json.dumps(chat_response, indent=2)

        except httpx.ConnectError as e:
            logger.error(f"Cannot reach report API at {api_url}: {e}")
            return json.dumps({
                "error": f"Cannot reach report service at {api_url}. Is the backend running?",
                "symbol": symbol,
                "suggestion": "Try format='preview' or 'json' for an in-chat summary.",
            })
        except Exception as e:
            logger.error(f"Error generating PDF report for {symbol}: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
                "suggestion": "Try using format='preview' or 'json' instead",
            })

    async def _arun(self, *args, **kwargs) -> str:
        """Async version — supports both positional and keyword args from agent."""
        if kwargs:
            symbol = kwargs.get("symbol", "")
            format_val = kwargs.get("format", "preview")
        elif args and isinstance(args[0], dict):
            symbol = args[0].get("symbol", "")
            format_val = args[0].get("format", "preview")
        else:
            symbol = args[0] if args else ""
            format_val = args[1] if len(args) > 1 else "preview"
        return await self._async_run(symbol, format_val)
