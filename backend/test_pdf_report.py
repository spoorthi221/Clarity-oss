#!/usr/bin/env python3
"""
Test PDF report generation pipeline.
Run from backend: python test_pdf_report.py
Tests: 1) WeasyPrint availability, 2) ReportGenerator with minimal data, 3) Optional full API call.
"""
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

# Run from backend directory
sys.path.insert(0, str(Path(__file__).resolve().parent))
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def minimal_report_data(symbol: str = "RELIANCE"):
    """Minimal report structure that report_generator expects."""
    from datetime import datetime
    return {
        "metadata": {
            "symbol": symbol,
            "generated_at": datetime.now().isoformat(),
            "data_sources": ["Moneycontrol", "Screener.in", "Web Search"],
        },
        "executive_summary": {
            "rating": "HOLD",
            "target_price": "2,800",
            "highlights": ["Test highlight 1", "Test highlight 2"],
            "thesis": "Test thesis for PDF generation.",
        },
        "company_overview": {
            "description": "Test company description.",
            "industry": "Oil & Gas",
            "market_position": "Leader",
            "products": ["Product A", "Product B"],
        },
        "financial_analysis": {
            "revenue_trend": "Stable.",
            "profitability": "Healthy margins.",
            "debt": "Manageable.",
            "cash_flow": "Strong.",
        },
        "valuation_analysis": {
            "current_valuation": {"P/E": "22", "P/B": "1.8"},
            "peer_comparison": "In line with peers.",
            "fair_value": "2,750",
            "assessment": "Fairly valued.",
        },
        "news_sentiment": {
            "developments": ["News 1", "News 2"],
            "themes": ["Theme 1"],
            "sentiment": "neutral",
            "impact": "Neutral impact.",
        },
        "peer_comparison": {
            "competitors": ["BPCL", "IOC"],
            "strengths": ["Strength 1"],
            "weaknesses": ["Weakness 1"],
        },
        "risk_factors": {
            "business_risks": ["Risk 1"],
            "financial_risks": [],
            "regulatory_risks": [],
            "macro_risks": [],
        },
        "investment_thesis": {
            "bull_case": ["Bull 1"],
            "bear_case": ["Bear 1"],
            "base_case": "Base case.",
            "recommendation": "Hold with review in 6 months.",
        },
    }


def test_weasyprint_and_generator():
    """Test WeasyPrint import and ReportGenerator with minimal data."""
    from services.report_generator import ReportGenerator, WEASYPRINT_AVAILABLE, get_report_generator

    print("\n--- 1) WeasyPrint available? ---")
    print(f"WEASYPRINT_AVAILABLE = {WEASYPRINT_AVAILABLE}")
    if not WEASYPRINT_AVAILABLE:
        print("WeasyPrint is not available. Install: pip install weasyprint")
        print("On macOS you may need: brew install pango cairo gdk-pixbuf libffi")
        return False

    print("\n--- 2) Generate PDF from minimal report data ---")
    data = minimal_report_data("TCS")
    gen = get_report_generator()
    try:
        pdf_bytes = gen.generate_stock_research_pdf(data)
        print(f"OK: PDF generated, size = {len(pdf_bytes)} bytes")
        out_path = Path(__file__).parent / "test_output_report.pdf"
        with open(out_path, "wb") as f:
            f.write(pdf_bytes)
        print(f"Saved to: {out_path}")
        return True
    except Exception as e:
        print(f"FAIL: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_research_api():
    """Optionally hit the real research API (requires server running and ANTHROPIC_API_KEY)."""
    import httpx

    base = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
    url = f"{base}/api/research/generate"
    print(f"\n--- 3) Call research API: POST {url} ---")
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Skip: ANTHROPIC_API_KEY not set")
        return
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                url,
                json={
                    "symbol": "RELIANCE",
                    "format": "pdf",
                    "include_technical": True,
                    "include_news": True,
                },
            )
        print(f"Status: {r.status_code}")
        body = r.json()
        if body.get("status") == "error":
            print(f"API error: {body.get('error')}")
        else:
            print(f"OK: status={body.get('status')}, pages={body.get('pages')}, download_url={body.get('download_url', '')[:60]}...")
    except httpx.ConnectError:
        print("Skip: Backend not running at", base)
    except Exception as e:
        print(f"Request failed: {e}")


if __name__ == "__main__":
    ok = test_weasyprint_and_generator()
    if ok:
        asyncio.run(test_research_api())
    sys.exit(0 if ok else 1)
