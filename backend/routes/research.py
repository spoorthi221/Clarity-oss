"""
Research Report API Routes
Handles generation and delivery of stock research reports
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Header
from fastapi.responses import Response
from pydantic import BaseModel, Field
from typing import Optional, Literal

# Document types for company report downloads (full = current comprehensive PDF)
REPORT_TYPES = [
    "full", "financials", "technical", "valuation",
    "news", "shareholding", "trader_brief", "investor_brief",
]
import logging
import asyncio
from datetime import datetime
import os
from pathlib import Path
import tempfile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/research", tags=["research"])


# ============================================================================
# Request/Response Models
# ============================================================================

class GenerateReportRequest(BaseModel):
    """Request to generate research report"""
    symbol: str = Field(..., description="Stock symbol (e.g., RELIANCE, TCS)")
    format: Literal["pdf", "json"] = Field(default="pdf", description="Output format")
    report_type: Literal[
        "full", "financials", "technical", "valuation",
        "news", "shareholding", "trader_brief", "investor_brief",
    ] = Field(
        default="full",
        description="Report depth: full (complete report), or specific pack (financials, technical, valuation, news, shareholding, trader_brief, investor_brief)",
    )
    include_technical: bool = Field(default=True, description="Include technical analysis")
    include_news: bool = Field(default=True, description="Include news & sentiment")
    user_id: Optional[str] = Field(default=None, description="User ID for tracking")


class GenerateReportResponse(BaseModel):
    """Response with report details"""
    symbol: str
    format: str
    status: str  # "completed", "processing", "error"
    report_id: Optional[str] = None
    download_url: Optional[str] = None
    preview: Optional[dict] = None  # Executive summary for preview
    pages: Optional[int] = None
    generated_at: Optional[str] = None
    error: Optional[str] = None


# ============================================================================
# Routes
# ============================================================================

@router.post("/generate", response_model=GenerateReportResponse)
async def generate_research_report(
    request: GenerateReportRequest,
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
):
    """
    Generate comprehensive research report for a stock

    **Process:**
    1. Gather data from multiple sources (Moneycontrol, Screener, web)
    2. Synthesize into structured report using Claude
    3. Generate PDF (if requested)
    4. Upload to storage and return download URL

    **Example:**
    ```json
    {
      "symbol": "RELIANCE",
      "format": "pdf",
      "include_technical": true,
      "include_news": true,
      "user_id": "user123"
    }
    ```

    **Response:**
    ```json
    {
      "symbol": "RELIANCE",
      "format": "pdf",
      "status": "completed",
      "download_url": "https://...",
      "preview": {...},
      "pages": 12,
      "generated_at": "2026-02-23T..."
    }
    ```
    """
    try:
        # Require auth — report generation burns Claude API credits
        if authorization and authorization.startswith("Bearer "):
            try:
                from routes.auth import get_current_user as _verify
                uid = await _verify(authorization)
            except Exception:
                raise HTTPException(status_code=401, detail="Invalid or expired token")
        else:
            # Allow anonymous in dev only
            from config import settings as _settings
            if _settings.app_env.lower() not in ("development", "dev", "local", "test"):
                raise HTTPException(status_code=401, detail="Authentication required")

        symbol = request.symbol.upper().strip()
        report_type = (request.report_type or "full").strip().lower()
        logger.info(f"Generating {request.format.upper()} research report for {symbol} (type={report_type})")

        # Currently only "full" report type is implemented; others fall back to full
        if report_type not in REPORT_TYPES:
            report_type = "full"
        if report_type != "full":
            logger.info(f"Report type '{report_type}' mapped to full report for now")

        # Step 1: Generate research report
        from services.stock_research_service import get_stock_research_service
        research_service = get_stock_research_service()

        report_data = await research_service.generate_research_report(
            symbol=symbol,
            user_id=request.user_id,
            include_technical=request.include_technical,
            include_news=request.include_news,
        )

        # Check for errors in report generation
        if "error" in report_data:
            raise HTTPException(
                status_code=500,
                detail=f"Report generation failed: {report_data['error']}"
            )

        # Step 2: Prepare preview (executive summary)
        preview = {
            "rating": report_data.get("executive_summary", {}).get("rating"),
            "target_price": report_data.get("executive_summary", {}).get("target_price"),
            "highlights": report_data.get("executive_summary", {}).get("highlights", [])[:3],
            "thesis": report_data.get("executive_summary", {}).get("thesis"),
        }

        # Step 3: If JSON format requested, return data directly
        if request.format == "json":
            return GenerateReportResponse(
                symbol=symbol,
                format="json",
                status="completed",
                preview=preview,
                generated_at=report_data["metadata"]["generated_at"],
            )

        # Step 4: Generate PDF
        from services.report_generator import get_report_generator
        generator = get_report_generator()

        pdf_bytes = generator.generate_stock_research_pdf(report_data)

        # Step 5: Upload to Firebase Storage (or return download URL)
        download_url = await _upload_report_to_storage(
            pdf_bytes=pdf_bytes,
            symbol=symbol,
            user_id=request.user_id,
        )

        # Estimate page count (rough estimate: 1 page ≈ 3000 bytes)
        estimated_pages = max(8, len(pdf_bytes) // 3000)

        logger.info(f"✓ Report generated successfully for {symbol}")

        return GenerateReportResponse(
            symbol=symbol,
            format="pdf",
            status="completed",
            download_url=download_url,
            preview=preview,
            pages=estimated_pages,
            generated_at=report_data["metadata"]["generated_at"],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating report for {request.symbol}: {e}")
        import traceback
        traceback.print_exc()

        return GenerateReportResponse(
            symbol=request.symbol.upper(),
            format=request.format,
            status="error",
            error=str(e),
        )


@router.get("/preview/{symbol}")
async def preview_research_report(symbol: str):
    """
    Get quick preview of what a research report would contain
    (without generating full report)

    This is faster than full report generation - useful for showing
    users a preview before they commit to generating the PDF.
    """
    try:
        symbol = symbol.upper().strip()

        # Quick data fetch from Moneycontrol only (fast)
        from services.moneycontrol_service import get_moneycontrol_service
        mc_service = get_moneycontrol_service()

        quote = mc_service.get_stock_quote(symbol)

        if "error" in quote:
            raise HTTPException(
                status_code=404,
                detail=f"Stock not found: {symbol}"
            )

        # Return basic preview
        return {
            "symbol": symbol,
            "current_price": quote.get("price"),
            "change_percent": quote.get("change_percent"),
            "company_name": quote.get("company_name"),
            "industry": quote.get("industry"),
            "market_cap": quote.get("market_cap"),
            "pe_ratio": quote.get("pe_ratio"),
            "report_sections": [
                "Executive Summary",
                "Company Overview",
                "Financial Analysis",
                "Valuation Analysis",
                "News & Sentiment",
                "Peer Comparison",
                "Risk Factors",
                "Investment Thesis",
            ],
            "estimated_pages": "10-12 pages",
            "data_sources": ["Moneycontrol", "Screener.in", "Web Search"],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting preview for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Helper Functions
# ============================================================================

async def _upload_report_to_storage(
    pdf_bytes: bytes,
    symbol: str,
    user_id: Optional[str],
) -> str:
    """
    Upload PDF to Firebase Storage and return download URL

    Args:
        pdf_bytes: PDF file bytes
        symbol: Stock symbol
        user_id: Optional user ID

    Returns:
        Download URL with 24-hour expiry
    """
    try:
        # Import Firebase admin
        import firebase_admin
        from firebase_admin import storage

        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"research_reports/{symbol}_{timestamp}.pdf"

        # Get storage bucket
        bucket = storage.bucket()

        # Upload file
        blob = bucket.blob(filename)
        blob.upload_from_string(
            pdf_bytes,
            content_type="application/pdf"
        )

        # Generate signed URL (24 hour expiry)
        from datetime import timedelta
        download_url = blob.generate_signed_url(
            expiration=timedelta(hours=24),
            method="GET",
        )

        logger.info(f"✓ Report uploaded to Firebase Storage: {filename}")
        return download_url

    except Exception as e:
        logger.error(f"Failed to upload to Firebase Storage: {e}")

        # Fallback: Save to temp directory and return local path
        # (In production, you'd want to handle this differently)
        temp_dir = Path(tempfile.gettempdir()) / "clarity_reports"
        temp_dir.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_file = temp_dir / f"{symbol}_{timestamp}.pdf"

        with open(temp_file, "wb") as f:
            f.write(pdf_bytes)

        logger.warning(f"Report saved locally (Firebase upload failed): {temp_file}")

        # Return local file path as download URL (not ideal for production)
        return f"file://{temp_file}"


@router.get("/download/{report_id}")
async def download_report(report_id: str):
    """
    Download a previously generated report

    This is useful if the user wants to re-download a report
    or share it with others.
    """
    # TODO: Implement report storage/retrieval
    # For now, direct users to generate new reports
    raise HTTPException(
        status_code=501,
        detail="Report storage not yet implemented. Please generate a new report."
    )
