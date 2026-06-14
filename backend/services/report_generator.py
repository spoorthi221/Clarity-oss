"""
PDF Report Generator - Creates professional equity research reports
Uses WeasyPrint to convert HTML templates to PDF
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# Try to import WeasyPrint, fall back gracefully
try:
    from weasyprint import HTML, CSS
    from weasyprint.text.fonts import FontConfiguration
    WEASYPRINT_AVAILABLE = True
except (ImportError, OSError) as e:
    WEASYPRINT_AVAILABLE = False
    logger.warning(f"WeasyPrint not installed or missing dependencies: {e}. PDF generation will not work.")


class ReportGenerator:
    """Generates professional PDF equity research reports from structured data."""

    def __init__(self):
        self.templates_dir = Path(__file__).parent.parent / "templates" / "reports"
        self.templates_dir.mkdir(parents=True, exist_ok=True)

    def generate_stock_research_pdf(
        self,
        report_data: Dict[str, Any],
        output_path: Optional[str] = None,
    ) -> bytes:
        if not WEASYPRINT_AVAILABLE:
            raise ImportError("WeasyPrint not installed. Install with: pip install weasyprint")

        metadata = report_data.get("metadata") or {}
        symbol = metadata.get("symbol", "UNKNOWN")
        logger.info(f"Generating PDF for {symbol}")

        try:
            html_content = self._render_stock_research_template(report_data)
            css_content = self._get_stock_research_css()
            font_config = FontConfiguration()
            html = HTML(string=html_content)
            css = CSS(string=css_content, font_config=font_config)
            pdf_bytes = html.write_pdf(stylesheets=[css], font_config=font_config)

            if output_path:
                with open(output_path, "wb") as f:
                    f.write(pdf_bytes)
                logger.info(f"PDF saved to {output_path}")

            logger.info(f"PDF generated ({len(pdf_bytes)} bytes)")
            return pdf_bytes
        except Exception as e:
            logger.error(f"Error generating PDF: {e}")
            raise

    def _render_stock_research_template(self, data: Dict[str, Any]) -> str:
        metadata = data.get("metadata", {})
        symbol = metadata.get("symbol", "N/A")
        company_name = metadata.get("company_name", "")
        generated_at = metadata.get("generated_at", datetime.now().isoformat())
        sources = metadata.get("data_sources", [])

        try:
            dt = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
            formatted_date = dt.strftime("%B %d, %Y at %I:%M %p IST")
        except Exception:
            formatted_date = generated_at

        # Extract sections
        cover = data.get("cover", {})
        key_metrics = data.get("key_metrics", {})
        exec_summary = data.get("executive_summary", {})
        company = data.get("company_overview", {})
        financial = data.get("financial_analysis", {})
        financial_table = data.get("financial_table", {})
        valuation = data.get("valuation_analysis", {})
        peer_table = data.get("peer_table", {})
        news = data.get("news_sentiment", {})
        peers = data.get("peer_comparison", {})
        risks = data.get("risk_factors", {})
        thesis = data.get("investment_thesis", {})

        rating = cover.get("rating") or exec_summary.get("rating", "N/A")
        target_price = cover.get("target_price") or exec_summary.get("target_price")
        cmp = cover.get("cmp")
        upside = cover.get("upside_pct")

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{symbol} Research Report - Clarity</title>
</head>
<body>
    <!-- Cover Page -->
    <div class="cover-page">
        <div class="cover-header">
            <h1>CLARITY</h1>
            <p class="tagline">AI-Powered Market Intelligence</p>
        </div>
        <div class="cover-title">
            <h2>EQUITY RESEARCH REPORT</h2>
            <h1 class="symbol">{symbol}</h1>
            <p class="company-name">{company_name or company.get('description', '').split('.')[0] if company.get('description') else ''}</p>
            <p class="cover-industry">{cover.get('industry') or company.get('industry', '')}</p>
        </div>
        <div class="cover-rating">
            <div class="rating-box {rating.lower() if rating != 'N/A' else 'hold'}">
                <span class="rating-label">RATING</span>
                <span class="rating-value">{rating}</span>
            </div>
            {f'''<div class="target-box">
                <span class="target-label">12M Target</span>
                <span class="target-value">&#8377;{target_price}</span>
            </div>''' if target_price and target_price != 'N/A' else ''}
            {f'''<div class="cmp-box">
                <span class="target-label">CMP</span>
                <span class="target-value">&#8377;{cmp}</span>
            </div>''' if cmp and cmp != 'N/A' else ''}
            {f'''<div class="upside-box {'positive' if upside and not upside.startswith('-') else 'negative'}">
                <span class="target-label">Upside</span>
                <span class="target-value">{upside}%</span>
            </div>''' if upside and upside != 'N/A' else ''}
        </div>
        <div class="cover-footer">
            <p>Generated: {formatted_date}</p>
            <p>Data Sources: {', '.join(sources) if sources else 'Multiple Sources'}</p>
            <p class="cover-disclaimer">AI-generated report. Not SEBI-registered investment advice.</p>
        </div>
    </div>

    <div class="page-break"></div>

    <!-- Key Metrics Snapshot -->
    <div class="section">
        <h2 class="section-title">KEY METRICS SNAPSHOT</h2>
        {self._render_key_metrics_grid(key_metrics, cover)}

        <h3>Investment Summary</h3>
        <p class="thesis">{exec_summary.get('thesis', 'Not available')}</p>

        <div class="two-col-box">
            <div class="positives-box">
                <h4>Key Positives</h4>
                <ul class="highlights">
                    {self._render_list(exec_summary.get('highlights', []))}
                </ul>
            </div>
            <div class="risks-box">
                <h4>Key Risks</h4>
                <ul class="risks-mini">
                    {self._render_list(exec_summary.get('key_risks', []))}
                </ul>
            </div>
        </div>
    </div>

    <div class="page-break"></div>

    <!-- Company Overview -->
    <div class="section">
        <h2 class="section-title">1. COMPANY OVERVIEW</h2>
        <p><strong>Industry:</strong> {company.get('industry') or cover.get('industry', 'N/A')}</p>
        <p><strong>Market Position:</strong> {company.get('market_position', 'N/A')}</p>
        <h3>Business Description</h3>
        <p>{company.get('description', 'Not available')}</p>
        {f"<h3>Key Segments</h3><ul>{self._render_list(company.get('products', []))}</ul>" if company.get('products') else ''}
    </div>

    <div class="page-break"></div>

    <!-- Financial Analysis -->
    <div class="section">
        <h2 class="section-title">2. FINANCIAL ANALYSIS</h2>

        {self._render_financial_table(financial_table)}

        <h3>Revenue Trends</h3>
        <p>{financial.get('revenue_trend', 'Not available')}</p>
        <h3>Profitability</h3>
        <p>{financial.get('profitability', 'Not available')}</p>
        <h3>Debt Analysis</h3>
        <p>{financial.get('debt', 'Not available')}</p>
        <h3>Cash Flow Health</h3>
        <p>{financial.get('cash_flow', 'Not available')}</p>
    </div>

    <div class="page-break"></div>

    <!-- Valuation Analysis -->
    <div class="section">
        <h2 class="section-title">3. VALUATION ANALYSIS</h2>
        {self._render_valuation_table(valuation.get('current_valuation', {}))}
        {f"<h3>Fair Value Estimate</h3><p class='fair-value'>&#8377;{valuation.get('fair_value', 'N/A')}</p>" if valuation.get('fair_value') else ''}
        <h3>Peer Comparison</h3>
        <p>{valuation.get('peer_comparison', 'Not available')}</p>
        {self._render_peer_table(peer_table)}
        <h3>Assessment</h3>
        <p>{valuation.get('assessment', 'Not available')}</p>
    </div>

    <div class="page-break"></div>

    <!-- News & Sentiment -->
    <div class="section">
        <h2 class="section-title">4. NEWS &amp; SENTIMENT</h2>
        <div class="sentiment-box {news.get('sentiment', 'neutral').lower()}">
            <span class="sentiment-label">Overall Sentiment:</span>
            <span class="sentiment-value">{news.get('sentiment', 'Neutral').upper()}</span>
        </div>
        <h3>Recent Developments</h3>
        <ul>{self._render_list(news.get('developments', []))}</ul>
        {f"<h3>Key Themes</h3><ul>{self._render_list(news.get('themes', []))}</ul>" if news.get('themes') else ''}
        <h3>Impact Assessment</h3>
        <p>{news.get('impact', 'Not available')}</p>
    </div>

    <div class="page-break"></div>

    <!-- Risk Factors -->
    <div class="section">
        <h2 class="section-title">5. RISK FACTORS</h2>
        {f"<h3>Business Risks</h3><ul class='risks'>{self._render_list(risks.get('business_risks', []))}</ul>" if risks.get('business_risks') else ''}
        {f"<h3>Financial Risks</h3><ul class='risks'>{self._render_list(risks.get('financial_risks', []))}</ul>" if risks.get('financial_risks') else ''}
        {f"<h3>Regulatory &amp; Compliance Risks</h3><ul class='risks'>{self._render_list(risks.get('regulatory_risks', []))}</ul>" if risks.get('regulatory_risks') else ''}
        {f"<h3>Macro Risks</h3><ul class='risks'>{self._render_list(risks.get('macro_risks', []))}</ul>" if risks.get('macro_risks') else ''}
    </div>

    <div class="page-break"></div>

    <!-- Investment Thesis -->
    <div class="section">
        <h2 class="section-title">6. INVESTMENT THESIS</h2>
        <div class="thesis-columns">
            <div class="bull-case">
                <h3>Bull Case</h3>
                <ul>{self._render_list(thesis.get('bull_case', []))}</ul>
            </div>
            <div class="bear-case">
                <h3>Bear Case</h3>
                <ul>{self._render_list(thesis.get('bear_case', []))}</ul>
            </div>
        </div>
        <h3>Base Case Scenario</h3>
        <p>{thesis.get('base_case', 'Not available')}</p>
        <h3>Final Recommendation</h3>
        <div class="recommendation-box">
            <p>{thesis.get('recommendation', 'Not available')}</p>
        </div>
    </div>

    <!-- Disclaimer -->
    <div class="page-break"></div>
    <div class="disclaimer">
        <h3>DISCLAIMER</h3>
        <p>This research report is generated by Clarity AI using data from multiple sources
        including NSE/BSE filings, Moneycontrol, Screener.in, and public web sources. The analysis
        and recommendations are produced by artificial intelligence and should not be considered
        as investment advice or a substitute for professional financial counsel.</p>
        <p><strong>Important Notes:</strong></p>
        <ul>
            <li>This report is for informational purposes only and does not constitute a recommendation to buy, sell, or hold any security.</li>
            <li>Past performance is not indicative of future results. All investments carry risk, including the potential loss of principal.</li>
            <li>Data accuracy depends on source reliability. Verify critical information independently.</li>
            <li>Clarity and its operators are not SEBI-registered investment advisors (SEBI RA Regulations 2014).</li>
            <li>Please consult with a qualified, SEBI-registered financial advisor before making investment decisions.</li>
        </ul>
        <p class="disclaimer-footer">Generated by Clarity AI &bull; {formatted_date}</p>
    </div>
</body>
</html>
"""
        return html

    def _render_key_metrics_grid(self, metrics: Dict[str, Any], cover: Dict[str, Any]) -> str:
        """Render the key metrics snapshot as a styled grid."""
        if not metrics and not cover:
            return "<p>Key metrics not available</p>"

        items = []
        # Build metric display items: (label, value)
        metric_map = [
            ("Market Cap", cover.get("market_cap")),
            ("P/E (TTM)", metrics.get("pe_ttm")),
            ("P/E (FY Fwd)", metrics.get("pe_forward")),
            ("EV/EBITDA", metrics.get("ev_ebitda")),
            ("P/B", metrics.get("pb")),
            ("ROE", metrics.get("roe")),
            ("ROCE", metrics.get("roce")),
            ("Dividend Yield", metrics.get("dividend_yield")),
            ("Debt/Equity", metrics.get("debt_to_equity")),
            ("Promoter %", metrics.get("promoter_holding")),
            ("FII %", metrics.get("fii_holding")),
            ("DII %", metrics.get("dii_holding")),
            ("52W High", f"&#8377;{metrics['52w_high']}" if metrics.get("52w_high") else None),
            ("52W Low", f"&#8377;{metrics['52w_low']}" if metrics.get("52w_low") else None),
        ]

        for label, value in metric_map:
            if value and str(value) != "N/A":
                items.append(f"""
                <div class="metric-card">
                    <span class="metric-label">{label}</span>
                    <span class="metric-value">{value}</span>
                </div>""")

        if not items:
            return "<p>Key metrics not available</p>"

        return f'<div class="metrics-grid">{"".join(items)}</div>'

    def _render_financial_table(self, table_data: Dict[str, Any]) -> str:
        """Render the financial summary table."""
        if not table_data or not table_data.get("headers") or not table_data.get("rows"):
            return ""

        headers = table_data["headers"]
        rows = table_data["rows"]

        header_html = "".join(f"<th>{h}</th>" for h in headers)
        rows_html = ""
        for row in rows:
            cells = "".join(
                f"<td class='{'metric-name' if i == 0 else 'metric-num'}'>{cell}</td>"
                for i, cell in enumerate(row)
            )
            rows_html += f"<tr>{cells}</tr>\n"

        return f"""
        <h3>Financial Summary</h3>
        <table class="financial-table">
            <thead><tr>{header_html}</tr></thead>
            <tbody>{rows_html}</tbody>
        </table>
        """

    def _render_peer_table(self, table_data: Dict[str, Any]) -> str:
        """Render the peer comparison table."""
        if not table_data or not table_data.get("headers") or not table_data.get("rows"):
            return ""

        headers = table_data["headers"]
        rows = table_data["rows"]

        header_html = "".join(f"<th>{h}</th>" for h in headers)
        rows_html = ""
        for row in rows:
            cells = "".join(
                f"<td class='{'metric-name' if i == 0 else 'metric-num'}'>{cell}</td>"
                for i, cell in enumerate(row)
            )
            rows_html += f"<tr>{cells}</tr>\n"

        return f"""
        <h3>Peer Comparison Table</h3>
        <table class="peer-table">
            <thead><tr>{header_html}</tr></thead>
            <tbody>{rows_html}</tbody>
        </table>
        """

    def _render_list(self, items: list) -> str:
        if not items:
            return "<li>Not available</li>"
        return "\n".join([f"<li>{item}</li>" for item in items])

    def _render_valuation_table(self, valuation: dict) -> str:
        if not valuation:
            return ""

        rows = ""
        for key, value in valuation.items():
            formatted_key = key.replace("_", " ").title()
            rows += f"<tr><td>{formatted_key}</td><td>{value}</td></tr>\n"

        return f"""
        <h3>Current Valuation Multiples</h3>
        <table class="valuation-table">
            <thead><tr><th>Metric</th><th>Value</th></tr></thead>
            <tbody>{rows}</tbody>
        </table>
        """

    def _get_stock_research_css(self) -> str:
        return """
        @page {
            size: A4;
            margin: 2cm;
        }

        body {
            font-family: 'Helvetica Neue', 'Arial', 'Helvetica', sans-serif;
            font-size: 10.5pt;
            line-height: 1.6;
            color: #2d3748;
        }

        /* Cover Page */
        .cover-page {
            height: 100vh;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            text-align: center;
            background: linear-gradient(135deg, #1a365d 0%, #2d3748 50%, #1a365d 100%);
            color: white;
            padding: 3cm;
            margin: -2cm;
        }

        .cover-header h1 {
            font-size: 36pt;
            font-weight: 800;
            margin: 0;
            letter-spacing: 10px;
            color: #63b3ed;
        }

        .cover-header .tagline {
            font-size: 11pt;
            margin-top: 8px;
            opacity: 0.7;
            letter-spacing: 3px;
            text-transform: uppercase;
        }

        .cover-title {
            flex: 1;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }

        .cover-title h2 {
            font-size: 13pt;
            font-weight: 400;
            margin-bottom: 15px;
            opacity: 0.7;
            letter-spacing: 4px;
            text-transform: uppercase;
        }

        .cover-title .symbol {
            font-size: 64pt;
            font-weight: 800;
            margin: 15px 0;
            letter-spacing: 4px;
        }

        .cover-title .company-name {
            font-size: 16pt;
            opacity: 0.85;
            font-weight: 300;
        }

        .cover-industry {
            font-size: 12pt;
            opacity: 0.6;
            margin-top: 5px;
        }

        .cover-rating {
            display: flex;
            justify-content: center;
            gap: 20px;
            margin: 30px 0;
            flex-wrap: wrap;
        }

        .rating-box, .target-box, .cmp-box, .upside-box {
            padding: 15px 30px;
            border-radius: 8px;
            border: 1px solid rgba(255,255,255,0.2);
        }

        .rating-box.buy, .rating-box.add {
            background: rgba(72, 187, 120, 0.25);
            border-color: rgba(72, 187, 120, 0.5);
        }

        .rating-box.sell, .rating-box.reduce {
            background: rgba(245, 101, 101, 0.25);
            border-color: rgba(245, 101, 101, 0.5);
        }

        .rating-box.hold {
            background: rgba(236, 201, 75, 0.25);
            border-color: rgba(236, 201, 75, 0.5);
        }

        .upside-box.positive {
            background: rgba(72, 187, 120, 0.15);
        }

        .upside-box.negative {
            background: rgba(245, 101, 101, 0.15);
        }

        .rating-label, .target-label {
            display: block;
            font-size: 8pt;
            opacity: 0.7;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 4px;
        }

        .rating-value, .target-value {
            display: block;
            font-size: 24pt;
            font-weight: 700;
        }

        .cover-footer {
            font-size: 9pt;
            opacity: 0.6;
        }

        .cover-footer .cover-disclaimer {
            margin-top: 8px;
            font-style: italic;
            font-size: 8pt;
        }

        /* Key Metrics Grid */
        .metrics-grid {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin: 20px 0;
        }

        .metric-card {
            flex: 0 0 calc(25% - 10px);
            background: #f7fafc;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            padding: 12px;
            text-align: center;
        }

        .metric-label {
            display: block;
            font-size: 8pt;
            color: #718096;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .metric-value {
            display: block;
            font-size: 14pt;
            font-weight: 700;
            color: #1a365d;
        }

        /* Two Column Box (Highlights + Risks) */
        .two-col-box {
            display: flex;
            gap: 20px;
            margin: 20px 0;
        }

        .positives-box, .risks-box {
            flex: 1;
            padding: 15px;
            border-radius: 6px;
        }

        .positives-box {
            background: #f0fff4;
            border-left: 3px solid #48bb78;
        }

        .risks-box {
            background: #fff5f5;
            border-left: 3px solid #fc8181;
        }

        .positives-box h4, .risks-box h4 {
            margin: 0 0 8px 0;
            font-size: 10pt;
            color: #2d3748;
        }

        .risks-mini li {
            color: #c53030;
        }

        /* Sections */
        .section {
            margin-bottom: 20px;
        }

        .section-title {
            font-size: 16pt;
            color: #1a365d;
            margin-bottom: 15px;
            padding-bottom: 8px;
            border-bottom: 2px solid #63b3ed;
            letter-spacing: 1px;
        }

        h3 {
            font-size: 11pt;
            color: #4a5568;
            margin-top: 18px;
            margin-bottom: 8px;
        }

        p {
            margin-bottom: 8px;
        }

        /* Financial Table */
        .financial-table, .peer-table {
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
            font-size: 9.5pt;
        }

        .financial-table th, .peer-table th {
            background: #1a365d;
            color: white;
            padding: 8px 10px;
            text-align: right;
            font-weight: 600;
            font-size: 9pt;
        }

        .financial-table th:first-child, .peer-table th:first-child {
            text-align: left;
        }

        .financial-table td, .peer-table td {
            padding: 7px 10px;
            border-bottom: 1px solid #e2e8f0;
        }

        .financial-table tr:nth-child(even), .peer-table tr:nth-child(even) {
            background: #f7fafc;
        }

        .financial-table tr:hover, .peer-table tr:hover {
            background: #edf2f7;
        }

        td.metric-name {
            font-weight: 600;
            color: #2d3748;
            text-align: left;
        }

        td.metric-num {
            text-align: right;
            font-family: 'Courier New', monospace;
            font-size: 9pt;
        }

        /* Valuation Table */
        .valuation-table {
            width: 60%;
            border-collapse: collapse;
            margin: 15px 0;
        }

        .valuation-table th {
            background: #1a365d;
            color: white;
            padding: 8px 12px;
            text-align: left;
            font-size: 9pt;
        }

        .valuation-table td {
            padding: 8px 12px;
            border-bottom: 1px solid #e2e8f0;
        }

        .valuation-table tr:nth-child(even) {
            background: #f7fafc;
        }

        .fair-value {
            font-size: 20pt;
            font-weight: 700;
            color: #48bb78;
            margin: 10px 0;
        }

        /* Summary Box */
        .summary-box {
            background: #f7fafc;
            padding: 15px;
            border-radius: 6px;
            margin: 15px 0;
        }

        .summary-item {
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #e2e8f0;
        }

        .summary-item:last-child { border-bottom: none; }

        .summary-item .label { font-weight: 600; color: #4a5568; }
        .summary-item .value { font-weight: 700; font-size: 11pt; }

        .rating-buy, .rating-add { color: #48bb78; }
        .rating-sell, .rating-reduce { color: #f56565; }
        .rating-hold { color: #ecc94b; }

        /* Sentiment Box */
        .sentiment-box {
            background: #f7fafc;
            padding: 12px 20px;
            border-radius: 6px;
            text-align: center;
            margin: 15px 0;
            display: inline-block;
        }

        .sentiment-box.positive { background: #f0fff4; border: 2px solid #48bb78; }
        .sentiment-box.negative { background: #fff5f5; border: 2px solid #f56565; }
        .sentiment-box.neutral { background: #fffff0; border: 2px solid #ecc94b; }

        .sentiment-label { font-weight: 600; margin-right: 8px; }
        .sentiment-value { font-size: 12pt; font-weight: 700; }

        /* Lists */
        ul { padding-left: 20px; }

        ul.highlights { list-style: none; padding: 0; }
        ul.highlights li:before { content: "\\2713  "; color: #48bb78; font-weight: bold; }

        ul.risks li:before { content: "\\26A0  "; color: #ecc94b; }
        ul.risks { list-style: none; padding: 0; }

        ul.strengths li:before { content: "+ "; color: #48bb78; font-weight: bold; }
        ul.weaknesses li:before { content: "- "; color: #f56565; font-weight: bold; }

        /* Thesis Columns */
        .thesis-columns {
            display: flex;
            gap: 20px;
            margin: 15px 0;
        }

        .bull-case, .bear-case {
            flex: 1;
            padding: 15px;
            border-radius: 6px;
        }

        .bull-case {
            background: #f0fff4;
            border-left: 4px solid #48bb78;
        }

        .bear-case {
            background: #fff5f5;
            border-left: 4px solid #f56565;
        }

        .bull-case h3 { color: #276749; margin-top: 0; }
        .bear-case h3 { color: #9b2c2c; margin-top: 0; }

        /* Recommendation Box */
        .recommendation-box {
            background: #ebf8ff;
            border: 2px solid #63b3ed;
            padding: 15px;
            border-radius: 6px;
            margin: 15px 0;
            font-size: 11pt;
        }

        /* Thesis text */
        .thesis {
            font-size: 11pt;
            line-height: 1.7;
            color: #2d3748;
            font-style: italic;
            border-left: 3px solid #63b3ed;
            padding-left: 15px;
            margin: 15px 0;
        }

        /* Disclaimer */
        .disclaimer {
            font-size: 8.5pt;
            color: #718096;
            background: #f7fafc;
            padding: 20px;
            border-radius: 6px;
        }

        .disclaimer h3 { color: #4a5568; margin-top: 0; font-size: 10pt; }

        .disclaimer-footer {
            text-align: center;
            margin-top: 15px;
            padding-top: 10px;
            border-top: 1px solid #e2e8f0;
            font-style: italic;
        }

        /* Page Breaks */
        .page-break { page-break-after: always; }

        @media print {
            .page-break { page-break-after: always; }
        }
        """


# Singleton instance
_report_generator = None

def get_report_generator() -> ReportGenerator:
    global _report_generator
    if _report_generator is None:
        _report_generator = ReportGenerator()
    return _report_generator
