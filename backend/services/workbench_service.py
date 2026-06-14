"""
Workbench Service
=================
Manages workflow definitions, session lifecycle, step execution,
and output generation for the Workbench feature.

Workflows are the core unit: each defines a multi-step pipeline that
connects upstream data (NSE/BSE, SEBI filings, vault docs) to
downstream deliverables (Excel, PowerPoint, Word). All workflows are
tailored for the Indian equity market.
"""

import io
import logging
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from models.workbench import (
    GenerateOutputResponse,
    OutputFormat,
    SessionStatus,
    SessionStepState,
    StepExecuteResponse,
    WorkflowDefinition,
    WorkflowSession,
    WorkflowStatus,
    WorkflowStep,
)

logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────────────────────────
# Shared markdown → structured blocks parser (used by Word + PDF)
# ────────────────────────────────────────────────────────────────────

_PIPE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
_SEPARATOR_ROW_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?(\s*\|\s*:?-{3,}:?)*\s*\|?\s*$")
_NUMBERED_RE = re.compile(r"^\s*(\d+)[\.\):]\s+(.*)$")


def _split_pipe_row(line: str) -> List[str]:
    """Split a markdown pipe-table row into trimmed cells."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_markdown_blocks(text: str) -> List[Dict[str, Any]]:
    """Parse markdown text into a list of structured blocks.

    Returned block kinds:
      {"kind": "heading", "level": 1|2|3, "text": str}
      {"kind": "paragraph", "text": str}             # may include **bold** inline
      {"kind": "bullet", "items": [str, ...]}
      {"kind": "numbered", "items": [str, ...]}
      {"kind": "table", "header": [str], "rows": [[str, ...]]}
      {"kind": "code_block", "lang": str, "lines": [str, ...]}
      {"kind": "blank"}                              # paragraph break
    """
    if not text:
        return []

    lines = text.split("\n")
    blocks: List[Dict[str, Any]] = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        # Fenced code block — ```lang ... ```
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            code_lines: List[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            # skip closing fence
            if i < len(lines):
                i += 1
            blocks.append({"kind": "code_block", "lang": lang, "lines": code_lines})
            continue

        # Blank line
        if not stripped:
            if blocks and blocks[-1].get("kind") != "blank":
                blocks.append({"kind": "blank"})
            i += 1
            continue

        # Table: pipe-row + separator row ahead
        if (
            _PIPE_ROW_RE.match(raw)
            and i + 1 < len(lines)
            and _SEPARATOR_ROW_RE.match(lines[i + 1])
        ):
            header = _split_pipe_row(raw)
            i += 2  # skip header + separator
            rows = []
            while i < len(lines) and _PIPE_ROW_RE.match(lines[i]):
                cells = _split_pipe_row(lines[i])
                # pad / trim to header width
                if len(cells) < len(header):
                    cells += [""] * (len(header) - len(cells))
                elif len(cells) > len(header):
                    cells = cells[: len(header)]
                rows.append(cells)
                i += 1
            blocks.append({"kind": "table", "header": header, "rows": rows})
            continue

        # Headings
        if stripped.startswith("### "):
            blocks.append({"kind": "heading", "level": 3, "text": stripped[4:].strip()})
            i += 1
            continue
        if stripped.startswith("## "):
            blocks.append({"kind": "heading", "level": 2, "text": stripped[3:].strip()})
            i += 1
            continue
        if stripped.startswith("# "):
            blocks.append({"kind": "heading", "level": 1, "text": stripped[2:].strip()})
            i += 1
            continue

        # Bullet list
        if stripped.startswith(("- ", "* ", "• ")):
            items = []
            while i < len(lines) and lines[i].strip().startswith(("- ", "* ", "• ")):
                items.append(lines[i].strip().lstrip("-*• ").strip())
                i += 1
            blocks.append({"kind": "bullet", "items": items})
            continue

        # Numbered list
        m = _NUMBERED_RE.match(raw)
        if m:
            items = []
            while i < len(lines):
                mm = _NUMBERED_RE.match(lines[i])
                if not mm:
                    break
                items.append(mm.group(2).strip())
                i += 1
            blocks.append({"kind": "numbered", "items": items})
            continue

        # Fallback: paragraph (preserve inline markdown)
        blocks.append({"kind": "paragraph", "text": stripped})
        i += 1

    return blocks


def _iter_bold_runs(text: str):
    """Yield (segment, is_bold) tuples, splitting on **bold** markers."""
    parts = re.split(r"\*\*(.+?)\*\*", text)
    for idx, seg in enumerate(parts):
        if not seg:
            continue
        yield seg, (idx % 2 == 1)


# ────────────────────────────────────────────────────────────────────
# Unicode-safe font resolver for ReportLab (needed for ₹, em-dash, etc.)
# ────────────────────────────────────────────────────────────────────

_UNICODE_FONT_CACHE: Dict[str, Optional[str]] = {"regular": None, "bold": None}
_FONT_REGISTERED: List[bool] = [False]


def _candidate_font_paths() -> List[tuple]:
    """(regular, bold) candidate TTF pairs, in priority order."""
    # matplotlib bundle (most data-science envs have this)
    try:
        import matplotlib  # type: ignore
        mpl_fonts = Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf"
        r = mpl_fonts / "DejaVuSans.ttf"
        b = mpl_fonts / "DejaVuSans-Bold.ttf"
        if r.exists():
            yield (str(r), str(b) if b.exists() else str(r))
    except Exception:
        pass
    # Common Linux paths
    linux_paths = [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/TTF/DejaVuSans.ttf",
         "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        ("/usr/share/fonts/noto/NotoSans-Regular.ttf",
         "/usr/share/fonts/noto/NotoSans-Bold.ttf"),
    ]
    for r, b in linux_paths:
        if Path(r).exists():
            yield (r, b if Path(b).exists() else r)


def get_unicode_pdf_fonts() -> tuple:
    """Return (regular_name, bold_name) registered with reportlab.

    Falls back to Helvetica if no Unicode TTF found. In the fallback case,
    callers should also sanitise ₹ → 'Rs. ' before drawing.
    """
    if _FONT_REGISTERED[0]:
        r = _UNICODE_FONT_CACHE["regular"] or "Helvetica"
        b = _UNICODE_FONT_CACHE["bold"] or "Helvetica-Bold"
        return r, b
    _FONT_REGISTERED[0] = True

    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except ImportError:
        return "Helvetica", "Helvetica-Bold"

    for reg_path, bold_path in _candidate_font_paths():
        try:
            pdfmetrics.registerFont(TTFont("ClarityUni", reg_path))
            pdfmetrics.registerFont(TTFont("ClarityUni-Bold", bold_path))
            # register bold variant in the reportlab font family
            from reportlab.pdfbase.pdfmetrics import registerFontFamily
            registerFontFamily(
                "ClarityUni",
                normal="ClarityUni",
                bold="ClarityUni-Bold",
                italic="ClarityUni",
                boldItalic="ClarityUni-Bold",
            )
            _UNICODE_FONT_CACHE["regular"] = "ClarityUni"
            _UNICODE_FONT_CACHE["bold"] = "ClarityUni-Bold"
            logger.info(f"[Workbench] Registered Unicode PDF font from {reg_path}")
            return "ClarityUni", "ClarityUni-Bold"
        except Exception as e:
            logger.debug(f"[Workbench] Font registration failed for {reg_path}: {e}")
            continue

    logger.warning("[Workbench] No Unicode font available; ₹ will be substituted with 'Rs. '")
    return "Helvetica", "Helvetica-Bold"


def sanitize_for_ascii_font(text: str) -> str:
    """Replace Unicode chars Helvetica can't render with ASCII equivalents."""
    if not text:
        return text
    return (
        text.replace("\u20b9", "Rs. ")   # ₹ rupee sign
            .replace("\u2013", "-")        # – en dash
            .replace("\u2014", "--")       # — em dash
            .replace("\u2018", "'").replace("\u2019", "'")  # curly quotes
            .replace("\u201c", '"').replace("\u201d", '"')
            .replace("\u2022", "*")        # • bullet
            .replace("\u00a0", " ")        # nbsp
    )


# ────────────────────────────────────────────────────────────────────
# Workflow catalogue – single source of truth
# ────────────────────────────────────────────────────────────────────

WORKFLOW_DEFINITIONS: List[WorkflowDefinition] = [
    WorkflowDefinition(
        id="research_to_report",
        title="Research to Report",
        short_description="From NSE/BSE data to publication-ready equity research in one session.",
        long_description=(
            "Pull real-time NSE/BSE data, analyze earnings and fundamentals, "
            "cross-reference with vault documents, and generate publication-ready "
            "equity research reports for Indian stocks — all in a single session. "
            "The workflow walks you through ticker selection (e.g. RELIANCE, TCS), "
            "data gathering, analysis, and final report with proper citations and disclaimers."
        ),
        icon="FileSearch",
        color="#10b981",
        status=WorkflowStatus.AVAILABLE,
        output_formats=[OutputFormat.WORD, OutputFormat.PDF, OutputFormat.MARKDOWN],
        estimated_duration="15–30 min",
        data_sources=["NSE/BSE Data", "BSE/NSE Filings & Annual Reports", "News Feed", "Vault Documents"],
        tags=["equity research", "earnings", "India", "NSE", "BSE"],
        steps=[
            WorkflowStep(
                id="select_ticker",
                title="Select Ticker & Scope",
                description="Choose the company and define the scope of your research (earnings review, initiation, sector update).",
                requires_input=True,
                input_schema={
                    "ticker": {"type": "string", "label": "Ticker Symbol", "placeholder": "e.g. RELIANCE, TCS"},
                    "report_type": {
                        "type": "select",
                        "label": "Report Type",
                        "options": ["Earnings Review", "Initiation of Coverage", "Sector Update", "Thematic Note"],
                    },
                },
            ),
            WorkflowStep(
                id="gather_data",
                title="Gather Data",
                description="Automatically pull financials, price history, peer data, and recent news via MCP providers.",
            ),
            WorkflowStep(
                id="analyze",
                title="AI Analysis",
                description="AI analyzes the gathered data, identifies key themes, compares against consensus, and flags anomalies.",
            ),
            WorkflowStep(
                id="draft_report",
                title="Draft Report",
                description="Generate a structured research report with executive summary, financial analysis, valuation, and risk factors.",
            ),
            WorkflowStep(
                id="review_export",
                title="Review & Export",
                description="Review the draft, make edits, and export as Word, PDF, or Markdown.",
                requires_input=True,
                input_schema={
                    "output_format": {
                        "type": "select",
                        "label": "Export Format",
                        "options": ["Word", "PDF", "Markdown"],
                    },
                },
            ),
        ],
    ),
    WorkflowDefinition(
        id="spreadsheet_analysis",
        title="Spreadsheet Analysis",
        short_description="Build comp tables and DCF models for Indian stocks as live Excel workbooks.",
        long_description=(
            "Build comparable company analyses and DCF models for NSE/BSE listed "
            "companies as fully functional Excel workbooks with live formulas, "
            "sensitivity tables, and standard formatting. Data is pulled from "
            "Indian market feeds and your vault, with blue/black/green color coding."
        ),
        icon="Table2",
        color="#2563eb",
        status=WorkflowStatus.AVAILABLE,
        output_formats=[OutputFormat.EXCEL],
        estimated_duration="20–40 min",
        data_sources=["NSE/BSE Data", "BSE/NSE Annual Reports", "Vault Documents"],
        tags=["comps", "DCF", "valuation", "Excel", "India"],
        steps=[
            WorkflowStep(
                id="select_model_type",
                title="Select Model Type",
                description="Choose the type of analysis: comparable companies, DCF, LBO, or custom model.",
                requires_input=True,
                input_schema={
                    "model_type": {
                        "type": "select",
                        "label": "Model Type",
                        "options": ["Comparable Companies (India)", "DCF", "3-Statement Model", "Custom"],
                    },
                    "tickers": {"type": "string", "label": "Tickers (comma-separated)", "placeholder": "RELIANCE, TCS, INFY"},
                },
            ),
            WorkflowStep(
                id="pull_financials",
                title="Pull Financials",
                description="Retrieve income statements, balance sheets, and cash flow statements for all target companies.",
            ),
            WorkflowStep(
                id="build_model",
                title="Build Model",
                description="AI constructs the spreadsheet with formulas, references, and formatting conventions.",
            ),
            WorkflowStep(
                id="sensitivity_scenarios",
                title="Sensitivity & Scenarios",
                description="Generate sensitivity tables and scenario analysis with adjustable assumptions.",
                requires_input=True,
                input_schema={
                    "wacc_range": {"type": "string", "label": "WACC Range", "placeholder": "8%–12%"},
                    "growth_range": {"type": "string", "label": "Terminal Growth Range", "placeholder": "2%–4%"},
                },
            ),
            WorkflowStep(
                id="export_excel",
                title="Export Excel",
                description="Download the completed workbook with all tabs, formulas, and formatting intact.",
            ),
        ],
    ),
    WorkflowDefinition(
        id="financial_modeling",
        title="Financial Modeling",
        short_description="3-statement models from BSE/NSE annual reports with automated cross-checks.",
        long_description=(
            "Populate 3-statement models from BSE/NSE annual reports and SEBI filings, "
            "cross-check assumptions against Indian peer data, and stress-test scenarios "
            "— with blue/black/green color coding. The AI reads Indian company filings, "
            "extracts line items, links the three statements, and validates the model balances."
        ),
        icon="Calculator",
        color="#7c3aed",
        status=WorkflowStatus.AVAILABLE,
        output_formats=[OutputFormat.EXCEL],
        estimated_duration="30–60 min",
        data_sources=["BSE/NSE Annual Reports", "NSE/BSE Data", "Vault Documents"],
        tags=["3-statement", "financial model", "India", "SEBI", "stress test"],
        steps=[
            WorkflowStep(
                id="select_company",
                title="Select Company & Period",
                description="Choose the company and the fiscal periods to model.",
                requires_input=True,
                input_schema={
                    "ticker": {"type": "string", "label": "Ticker Symbol", "placeholder": "e.g. HDFCBANK"},
                    "periods": {
                        "type": "select",
                        "label": "Historical Periods",
                        "options": ["3 Years", "5 Years", "10 Years"],
                    },
                    "forecast_years": {
                        "type": "select",
                        "label": "Forecast Years",
                        "options": ["3 Years", "5 Years"],
                    },
                },
            ),
            WorkflowStep(
                id="ingest_filings",
                title="Ingest Filings",
                description="Parse BSE/NSE annual reports and SEBI filings; extract P&L, balance sheet, and cash flow.",
            ),
            WorkflowStep(
                id="link_statements",
                title="Link 3 Statements",
                description="Build the integrated model with proper linkages between IS, BS, and CF.",
            ),
            WorkflowStep(
                id="assumption_check",
                title="Assumption Cross-Check",
                description="Validate assumptions against peer medians and flag outliers.",
            ),
            WorkflowStep(
                id="stress_test",
                title="Stress Test",
                description="Run bear/base/bull scenarios and generate output tables.",
                requires_input=True,
                input_schema={
                    "scenarios": {
                        "type": "multiselect",
                        "label": "Scenarios",
                        "options": ["Bear Case", "Base Case", "Bull Case", "Custom"],
                    },
                },
            ),
            WorkflowStep(
                id="export_model",
                title="Export Model",
                description="Download the completed 3-statement model as an Excel workbook.",
            ),
        ],
    ),
    WorkflowDefinition(
        id="deal_materials",
        title="Deal Materials",
        short_description="Draft investor presentations and pitch decks for Indian companies.",
        long_description=(
            "Draft investor presentations, teasers, and pitch decks using NSE/BSE "
            "company data. The AI pulls financials and growth drivers for Indian "
            "listed companies, structures the narrative, and produces formatted "
            "slides or documents ready for client or internal review."
        ),
        icon="Presentation",
        color="#db2777",
        status=WorkflowStatus.BETA,
        output_formats=[OutputFormat.POWERPOINT, OutputFormat.WORD, OutputFormat.PDF],
        estimated_duration="30–60 min",
        data_sources=["NSE/BSE Data", "Vault Documents", "BSE/NSE Company Filings"],
        tags=["pitch deck", "investor presentation", "India", "M&A"],
        steps=[
            WorkflowStep(
                id="select_material",
                title="Select Material Type",
                description="Choose the type of deal material to create.",
                requires_input=True,
                input_schema={
                    "material_type": {
                        "type": "select",
                        "label": "Material Type",
                        "options": ["Investor Presentation", "Company Teaser", "Pitch Deck", "One-Pager", "Quarterly Summary"],
                    },
                    "company": {"type": "string", "label": "Company (NSE/BSE)", "placeholder": "e.g. RELIANCE, TCS, HDFCBANK"},
                },
            ),
            WorkflowStep(
                id="gather_company_data",
                title="Gather Company Data",
                description="Pull financials, market position, competitive landscape, and growth drivers.",
            ),
            WorkflowStep(
                id="structure_narrative",
                title="Structure Narrative",
                description="AI builds the document outline with key investment highlights, financial summary, and market context.",
            ),
            WorkflowStep(
                id="generate_document",
                title="Generate Document",
                description="Produce the formatted document with charts, tables, and branded styling.",
            ),
            WorkflowStep(
                id="review_export_deal",
                title="Review & Export",
                description="Review the generated material and export in your preferred format.",
                requires_input=True,
                input_schema={
                    "output_format": {
                        "type": "select",
                        "label": "Export Format",
                        "options": ["PowerPoint", "Word", "PDF"],
                    },
                },
            ),
        ],
    ),
    WorkflowDefinition(
        id="portfolio_to_presentation",
        title="Portfolio to Presentation",
        short_description="Screen NSE/BSE stocks, track portfolio P&L, and build investment memos — India-focused.",
        long_description=(
            "Built for the Indian market: screen NSE/BSE stocks by sector or fundamentals, "
            "track your portfolio P&L and holdings, draft investment idea memos, or compare "
            "your watchlist. Connects vault data with live NSE/BSE data to produce reports "
            "and summaries you can export to Excel, Word, or PowerPoint."
        ),
        icon="PieChart",
        color="#f59e0b",
        status=WorkflowStatus.BETA,
        output_formats=[OutputFormat.POWERPOINT, OutputFormat.WORD, OutputFormat.EXCEL],
        estimated_duration="20–45 min",
        data_sources=["Vault Documents", "NSE/BSE Live Data", "Portfolio Holdings"],
        tags=["India", "NSE", "BSE", "screener", "portfolio", "P&L", "investment memo"],
        steps=[
            WorkflowStep(
                id="select_workflow_mode",
                title="Select Mode",
                description="Choose what you want to build — all options use Indian market (NSE/BSE) data.",
                requires_input=True,
                input_schema={
                    "mode": {
                        "type": "select",
                        "label": "What do you want to create?",
                        "options": [
                            "Stock Screener (NSE/BSE)",
                            "Portfolio P&L & Health",
                            "Investment Idea Memo",
                            "Watchlist Comparison Report",
                            "Sector / Theme Summary",
                        ],
                    },
                },
            ),
            WorkflowStep(
                id="load_portfolio_data",
                title="Load Data",
                description="Pull NSE/BSE data, your vault documents, and (if relevant) portfolio holdings.",
            ),
            WorkflowStep(
                id="run_analysis",
                title="Run Analysis",
                description="AI runs the selected analysis using Indian market data — screening, P&L, or memo outline.",
            ),
            WorkflowStep(
                id="build_output",
                title="Build Output",
                description="Generate the deliverable: screener table, P&L summary, memo, or comparison report.",
            ),
            WorkflowStep(
                id="export_presentation",
                title="Export",
                description="Export as PowerPoint, Word, or Excel.",
                requires_input=True,
                input_schema={
                    "output_format": {
                        "type": "select",
                        "label": "Export Format",
                        "options": ["PowerPoint", "Word", "Excel"],
                    },
                },
            ),
        ],
    ),
]

_WORKFLOWS_BY_ID: Dict[str, WorkflowDefinition] = {w.id: w for w in WORKFLOW_DEFINITIONS}


# ────────────────────────────────────────────────────────────────────
# India-specific context injected into every workflow step prompt
# ────────────────────────────────────────────────────────────────────

_INDIA_GLOBAL_CONTEXT = """\
## Indian Market Context (Apply to All Steps)
- **Fiscal Year**: April 1 – March 31. FY25 = Apr 2024–Mar 2025. Q1=Apr-Jun, Q2=Jul-Sep, Q3=Oct-Dec, Q4=Jan-Mar.
- **Currency**: INR. Indian notation — Crores (Cr), Lakhs (L). ₹1 Cr = ₹10 M. Always prefix amounts with ₹ and state "in Crores".
- **Accounting Standard**: Ind AS (converged IFRS, mandatory for listed cos from FY17). Listed companies file BOTH Standalone AND Consolidated results.
- **Exchanges**: NSE (National Stock Exchange, primary for F&O); BSE (Bombay Stock Exchange, broader listing). Tickers same but BSE also uses 6-digit scrip codes.
- **Regulators**: SEBI (markets/research), RBI (banks/NBFCs/FX), IRDAI (insurance), PFRDA (pensions/NPS), CCI (M&A approvals).
- **Market Hours**: 9:15 AM – 3:30 PM IST, Monday–Friday (pre-open 9:00–9:08 AM).
- **Benchmark Indices**: NIFTY50 (50 stocks), NIFTY100, NIFTY500; sector: NIFTY Bank, NIFTY IT, NIFTY FMCG, NIFTY Pharma, NIFTY Auto, NIFTY Metal, NIFTY Realty, NIFTY Midcap 150.
- **Corporate Tax**: 25.17% effective (22% base + 10% surcharge + 4% cess, Sec 115BAA); 17.01% for new manufacturing (Sec 115BAB); MAT @ 15% if applicable.
- **WACC Parameters**: Risk-free rate = India 10Y G-Sec (~7.0–7.2%); Equity Risk Premium = 5.5–6.0%; Beta vs NIFTY50. Typical Indian listed co WACC = 11–13%.
- **Capital Market Context**: India is an Emerging Market (EM). FII flows drive short-term price action. MSCI EM weight of India ~18% (2025). Domestic investors (DII = MFs + insurance) now major counterbalance to FII outflows.
"""

# Per-workflow, per-step India guidance
_INDIA_WORKFLOW_STEP_CONTEXT: Dict[str, Any] = {
    "research_to_report": {
        "gather_data": """\
TOOL EXECUTION PLAN — Call these tools in order:

1. **get_fundamentals** (REQUIRED, call FIRST):
   Call with symbol='{ticker}'. Returns: P/E, P/B, EV/EBITDA, ROE, margins, debt/equity,
   EPS, revenue, EBITDA, FCF, market cap, 52W range, shareholding %, insider trades.
   This single call gets ~80% of what you need.

2. **peer_comparison** (REQUIRED):
   Identify 3-4 sector peers and call with comma-separated symbols.
   Example for IT: 'TCS,INFY,WIPRO,HCLTECH'. For Banking: 'HDFCBANK,ICICIBANK,KOTAKBANK,SBIN'.

3. **moneycontrol** (REQUIRED):
   Call with query_type='quote', symbol='{ticker}' for real-time price and volume.
   Then call with query_type='news', symbol='{ticker}' for latest company news.

4. **rag** (RECOMMENDED):
   Search for historical context: '{ticker} corporate announcements', '{ticker} FII DII flows',
   '{ticker} quarterly results'. Use context_type='fundamental' or 'news'.

Present ALL gathered data clearly. Note any data gaps (e.g., 'quarterly P&L breakdown not available from yfinance, using annual figures').
Convert all values to ₹ Crores. Cite which tool provided each data point.""",

        "analyze": """\
Using the data gathered in the previous step, perform Indian equity analysis:

**Valuation Assessment** (use real numbers from get_fundamentals output):
- Compare P/E (TTM and forward), P/B, EV/EBITDA against peer comparison table values
- Note if trading at premium/discount to peer median and to its own 5-year average
- Dividend yield vs sector and vs risk-free rate (10Y G-Sec ~7%)

**Profitability Analysis** (use real margins/ROE from fundamentals):
- ROE vs cost of equity (~12-14% for Indian large-cap)
- Margin trends: operating margin, net margin — improving or compressing?
- EBITDA quality: one-time items, other income dependence

**Financial Health** (use real debt/equity, FCF from fundamentals):
- Leverage: debt/equity ratio, interest coverage, net debt/EBITDA
- Cash generation: FCF yield, FCF-to-PAT conversion
- Working capital efficiency trends

**Growth Assessment** (use real revenue/earnings growth from fundamentals):
- Revenue growth vs sector peers and vs India GDP (~6.5-7%)
- Earnings growth sustainability — driven by topline or margin expansion?
- Capex plans, order pipeline, new product/segment potential

**India Macro Overlay**:
- Tailwinds: Capex supercycle (₹11.1L Cr NIP), PLI, Digital India
- Risks: SEBI/RBI regulatory, FII outflow, INR depreciation, crude oil, monsoon

**IMPORTANT**: Use only REAL numbers from the prior step's tool outputs. Do not fabricate any figures.
If a metric was unavailable, say so explicitly — don't guess.""",

        "draft_report": """\
Structure per SEBI Research Analyst Regulations (RA Regulations 2014).

CRITICAL: You MUST output a JSON block at the END of your response wrapped in ```json ... ``` fences.
This JSON is machine-parsed to generate the final PDF/Word report. Follow this schema EXACTLY:

```json
{
  "rating": "BUY" | "ADD" | "HOLD" | "REDUCE" | "SELL",
  "target_price": "4200",
  "cmp": "3850",
  "upside_pct": "9.1",
  "company_name": "Tata Consultancy Services Ltd",
  "industry": "IT Services",
  "market_cap": "₹14.1L Cr",
  "key_metrics": {
    "pe_ttm": "28.3x",
    "pe_forward": "25.1x",
    "ev_ebitda": "19.2x",
    "pb": "12.1x",
    "roe": "48.2%",
    "roce": "62.1%",
    "dividend_yield": "1.4%",
    "debt_to_equity": "0.0x",
    "promoter_holding": "72.3%",
    "fii_holding": "12.8%",
    "dii_holding": "8.5%",
    "52w_high": "4592",
    "52w_low": "3311"
  },
  "executive_summary": {
    "thesis": "2-3 sentence rating rationale",
    "highlights": ["positive point 1", "positive point 2", "positive point 3"],
    "key_risks": ["risk 1", "risk 2", "risk 3"]
  },
  "company_overview": {
    "description": "2-3 paragraph business description",
    "market_position": "market leadership and competitive position",
    "products": ["segment 1 with revenue %", "segment 2 with revenue %"]
  },
  "financial_analysis": {
    "revenue_trend": "revenue growth analysis paragraph",
    "profitability": "margin analysis paragraph",
    "debt": "leverage and debt analysis paragraph",
    "cash_flow": "FCF and cash conversion paragraph"
  },
  "financial_table": {
    "headers": ["Metric", "FY23A", "FY24A", "FY25E", "FY26E"],
    "rows": [
      ["Revenue (₹ Cr)", "59,162", "61,237", "65,800", "72,000"],
      ["Revenue Growth %", "17.6%", "3.5%", "7.4%", "9.4%"],
      ["EBITDA (₹ Cr)", "15,920", "16,440", "17,800", "19,700"],
      ["EBITDA Margin %", "26.9%", "26.8%", "27.1%", "27.4%"],
      ["PAT (₹ Cr)", "11,058", "11,735", "12,600", "14,000"],
      ["EPS (₹)", "120.5", "128.0", "137.6", "152.8"],
      ["P/E (x)", "28.3", "30.1", "28.0", "25.2"],
      ["ROE %", "48.2%", "46.5%", "47.0%", "48.5%"],
      ["ROCE %", "62.1%", "59.8%", "60.5%", "62.0%"]
    ]
  },
  "valuation_analysis": {
    "current_valuation": {
      "pe_ttm": "28.3x", "pe_forward": "25.1x", "ev_ebitda": "19.2x",
      "pb": "12.1x", "dividend_yield": "1.4%"
    },
    "peer_comparison": "how valuation compares to peers paragraph",
    "fair_value": "4200",
    "assessment": "valuation assessment paragraph"
  },
  "peer_table": {
    "headers": ["Company", "CMP (₹)", "Mkt Cap (₹ Cr)", "P/E (x)", "EV/EBITDA", "ROE %"],
    "rows": [
      ["TCS", "3850", "14,10,000", "28.3", "19.2", "48.2%"],
      ["Infosys", "1520", "6,31,000", "24.1", "16.8", "32.5%"],
      ["Wipro", "480", "2,50,000", "22.5", "14.2", "16.8%"],
      ["HCL Tech", "1380", "3,74,000", "26.2", "18.1", "24.6%"]
    ]
  },
  "news_sentiment": {
    "sentiment": "Positive" | "Neutral" | "Negative",
    "developments": ["recent event 1", "recent event 2", "recent event 3"],
    "themes": ["theme 1", "theme 2"],
    "impact": "impact assessment paragraph"
  },
  "risk_factors": {
    "business_risks": ["risk 1", "risk 2"],
    "financial_risks": ["risk 1", "risk 2"],
    "regulatory_risks": ["SEBI/RBI related risk 1"],
    "macro_risks": ["FII outflow risk", "INR depreciation risk"]
  },
  "investment_thesis": {
    "bull_case": ["bull point 1", "bull point 2", "bull point 3"],
    "bear_case": ["bear point 1", "bear point 2", "bear point 3"],
    "base_case": "base case scenario paragraph",
    "recommendation": "final recommendation paragraph"
  }
}
```

Fill ALL fields with actual data from the prior steps. Use real numbers from gather_data and analyze outputs.
Do NOT use placeholder values. If a metric is unavailable, use "N/A".
Write analysis paragraphs as complete, professional prose (2-4 sentences each).
Express all financials in ₹ Crores. Use Indian FY notation (FY25 = Apr 2024-Mar 2025).""",
    },

    "spreadsheet_analysis": {
        "select_model_type": """\
This is a user input step. Capture the selected model type and tickers.
Pass the model_type and tickers from user input to subsequent steps as session context.""",

        "pull_financials": """\
TOOL EXECUTION PLAN:
1. get_financial_statements(symbol, statement_type='all') — get multi-year P&L, Balance Sheet, Cash Flow
2. get_fundamentals(symbol) — get valuation, profitability, health metrics
3. For comp models: call get_financial_statements for EACH ticker provided

Extract Ind AS financials in ₹ Crores:
- **P&L**: Revenue from Operations | Other Income | Total Revenue | Raw Material / COGS | Employee Benefit Expense | Other OpEx | **EBITDA** | D&A (per Sch. II) | **EBIT** | Finance Cost | PBT | Tax Expense @ 25.17% | **PAT** | Minority Interest | PAT post-MI | **EPS (₹)**
- **Balance Sheet**: Gross Block | Accumulated Dep | **Net Block** | Capital WIP | Goodwill & Intangibles | Long-term Investments | Inventories | Debtors | Cash & Equivalents | **Total Assets** | Paid-up Equity (face value ₹X) | Reserves & Surplus | **Shareholders' Equity** | Long-term Borrowings | Short-term Borrowings | **Net Debt** | Deferred Tax Liability | Total Liabilities
- **Cash Flow**: **CFO** (PAT + D&A ± NWC changes) | Capex | **FCF = CFO − Capex** | CFI | CFF (net borrowings, dividends paid)
- **Ratios**: ROCE = EBIT/Capital Employed | ROE = PAT/Avg Equity | Debt/Equity | Interest Coverage | Debtor Days | Creditor Days | Inventory Days | Asset Turnover""",

        "build_model": """\
Build Excel model with Indian investment banking conventions:
- **Color coding**: Blue = hardcoded inputs (user assumptions); Black text on white = formula cells; Green highlight = key output metrics (Goldman/Morgan Stanley standard)
- **Column headers**: FY21A | FY22A | FY23A | FY24A | FY25E | FY26E | FY27E (April–March fiscal years; 'A' = Actual, 'E' = Estimate)
- **Currency**: ₹ Crores throughout; thousands separator using Indian comma system (1,00,000 = 1 Lakh; 1,00,00,000 = 1 Crore)
- **WACC inputs**: Rf = 7.0% (G-Sec 10Y), Beta vs NIFTY50, ERP = 5.5%, Cost of Debt (pre-tax) = ~8.5–10%, Tax shield = 25.17%
- **Terminal growth**: 5–6% for large-cap Indian cos (below India long-run nominal GDP of 10–12%)
- **Sensitivity table**: WACC axis (9%–13%) × Terminal Growth axis (3%–7%) → Implied EV per share (₹); highlight base case cell in green
- **Indian sector peers tab**: P/E, EV/EBITDA, P/B, Div Yield, ROCE comparisons for NSE/BSE listed peers

CRITICAL: Output a JSON block at the END of your response wrapped in ```json ... ``` fences.
This JSON will be used to populate the Excel workbook. Schema:
{
  "model_type": "Comparable Companies" | "DCF" | "3-Statement Model" | "Custom",
  "tickers": ["TCS", "INFY", "WIPRO"],
  "comp_table": {
    "headers": ["Metric", "TCS", "INFY", "WIPRO", "Sector Median"],
    "rows": [["Market Cap (₹ Cr)", "14,10,000", ...], ...]
  },
  "dcf_assumptions": {
    "wacc": "11.0%",
    "terminal_growth": "5.5%",
    "projection_years": 5,
    "base_fcf_cr": 12500
  }
}""",

        "sensitivity_scenarios": """\
India-specific sensitivity axes:
- **WACC**: 9%–13% (India EM premium; higher than US/EU due to country risk)
- **Terminal growth**: 3%–7% (below India long-run nominal GDP; terminal growth must < WACC)
- **Revenue growth bear/base/bull**: Align with India GDP — Bear 5%, Base 6.5–7%, Bull >8% + market share gain
- **EBITDA margin**: RM cost sensitivity (crude/metals for Industrials/Autos; agri for FMCG); operating leverage for IT/Pharma
- **FX sensitivity** (for export-heavy sectors): INR/USD at ₹83, ₹87, ₹91 — quantify revenue and margin impact for IT, Pharma, Auto Ancillaries, Chemicals
- **PLI scheme benefit modelling**: Applicable for Electronics/Mobile, Pharma APIs, Auto Components, Textiles, White Goods — model incentive as % of incremental revenue""",

        "export_excel": """\
Compile all model outputs into a downloadable Excel workbook. Use the structured JSON from the build_model step to populate sheets.
Apply blue/black/green color coding per Indian IB conventions. All amounts in ₹ Crores with Indian comma notation.""",
    },

    "financial_modeling": {
        "select_company": """\
This is a user input step. Capture the selected ticker, historical periods, and forecast years.
Pass these inputs to subsequent steps as session context.""",

        "ingest_filings": """\
TOOL EXECUTION PLAN:
1. get_financial_statements(symbol, statement_type='all') — get multi-year Income Statement, Balance Sheet, Cash Flow
2. get_fundamentals(symbol) — company overview, sector, description
3. rag — search for '{symbol} annual report', '{symbol} Ind AS notes', '{symbol} segment reporting'

Parse BSE/NSE annual report in Ind AS format:
- **Fixed Assets Schedule**: Gross Block by asset class | Additions | Disposals | Closing Block | Accumulated Depreciation per Companies Act 2013 Schedule II useful lives (Building: 30Y, Plant & Machinery: 15Y, Computer: 3Y, Vehicles: 8Y)
- **Notes to Accounts**: Ind AS 115 (Revenue recognition policies, contract liabilities) | Ind AS 116 (Leases → Right-of-Use assets and lease liability on BS from FY20) | Ind AS 109 (Financial instruments, ECL provisions for receivables)
- **Segment Reporting** (Ind AS 108): Product/business segments AND geographic (India Domestic vs Export)
- **Related Party Transactions**: Common in Indian promoter-led companies; flag if RPT > 10% of segment revenue; SEBI LODR requires audit committee approval
- **Contingent Liabilities**: GST demands (post-Jul 2017 implementation), Income Tax disputes at CIT(A)/ITAT level, SEBI enforcement orders, labour law disputes
- **Standalone vs Consolidated**: Note key differences — inter-company sales elimination, treasury income, subsidiary losses; use Consolidated for valuation""",

        "link_statements": """\
Indian 3-statement linkages (Ind AS):
- **PAT → Equity**: PAT minus Final Dividend (Board recommends; AGM approves; post-FY21 DDT abolished — dividends taxable in shareholder's hands at marginal rate)
- **D&A**: Companies Act 2013 Schedule II method (SLM or WDV per asset class); for tax purposes WDV common → creates DTL when book dep < tax dep
- **Deferred Tax** (Ind AS 12): DTL on timing differences (book dep < tax dep initially); DTA on carry-forward losses; net DTA/DTL on balance sheet
- **Working Capital (India March effect)**: Q4FY (Jan–Mar) is typically highest revenue quarter in India — spike in receivables at March 31 year-end
- **Ind AS 116 impact**: Lease liability adds to debt for leverage analysis; EBITDA increases (rent reclassified to D&A + finance cost); note pre/post IND AS 116 EBITDA for comparability
- **Dividend flow**: Final dividend from prior year paid in Q1 of current year post-AGM; interim dividend mid-year if declared

CRITICAL: Output a JSON block at the END of your response with the linked 3-statement model data:
```json
{
  "income_statement": {"headers": ["Line Item", "FY22A", "FY23A", "FY24A", "FY25E", "FY26E"], "rows": [...]},
  "balance_sheet": {"headers": [...], "rows": [...]},
  "cash_flow": {"headers": [...], "rows": [...]},
  "key_ratios": {"headers": [...], "rows": [...]},
  "linkage_notes": ["PAT flows to retained earnings", "D&A per Schedule II", ...]
}
```""",

        "assumption_check": """\
Cross-check vs Indian sector benchmarks (use these as guard rails):
- **Banks/NBFCs**: NIM 3.0–4.5%, GNPA 1.5–4.0%, Net NPA 0.5–1.5%, PCR 65–75%, CAR >15% (Basel III), CASA 40–50%, ROA 1–2%, ROE 14–18%, Credit Cost 0.5–1.5%
- **IT Services**: EBITDA margin 20–28%, Revenue per employee ₹35–55L/yr, Utilisation 80–85%, Attrition 15–25% (flagged if >20%), EBIT margin 18–25%
- **FMCG**: EBITDA margin 15–22%, Volume growth 5–8% (rural tends to lag urban), Negative NWC typical (paid before suppliers), Dividend yield 1.5–3%
- **Auto OEM**: EBITDA 8–14%, Inventory 30–45 days (track monthly retail sales data — SIAM, FADA), highly cyclical, EV transition risk
- **Pharma**: EBITDA 18–28%, R&D 8–12% of revenue, US generics under price pressure, ANDA pipeline, US FDA import alert risk (key risk)
- **Cement**: EBITDA ₹800–1,400/tonne (volume × realisation-driven), Power & fuel = 25–30% of cost, Capacity utilization 65–80%
- **Capital Goods/Infra**: Orderbook/Revenue 2.5–4x (visibility), EBITDA 8–12%, Working capital: high receivable days from government projects
- **Telecom**: EBITDA 40–50% (post-IUC revision), Debt/EBITDA 3–5x, ARPU ₹170–220/subscriber, Spectrum cost amortization""",

        "stress_test": """\
India-specific macro stress scenarios:
- **Bear Case**: GDP growth <5% (sub-trend), RBI hikes repo rate >7% (credit tightening), Crude oil >$100/bbl (CAD widening, INR pressure), INR depreciates 12–15% vs USD, FII net sellers (₹50,000+ Cr outflow), global risk-off
- **Base Case**: GDP 6.5–7%, Repo rate stable/easing at 6.0–6.5%, Crude $75–85/bbl, INR 83–87/$, FII flows balanced, capex cycle continues
- **Bull Case**: GDP >8% (infrastructure-led + consumption revival), RBI cuts repo 50–75bps, Crude $60–70/bbl, INR stable/appreciating, strong FII inflows, PLI scheme drives manufacturing capex
- **Sector-specific stress**: IT = US/EU demand slowdown + H1B visa restrictions; Banks = credit cycle downturn (GNPA spike to 5–6%); Auto = EV disruption (faster than expected transition) + PLI withdrawal risk; Pharma = US FDA import alert (entire plant shutdown) + US price erosion -10–15%; Cement/Steel = commodity super-cycle reversal; Telecom = ARPU stagnation if Jio/Airtel price war resumes""",

        "export_model": """\
Compile the 3-statement model into a downloadable Excel workbook. Use the structured JSON from the link_statements step.
Apply blue/black/green color coding; FY headers as April–March fiscal years. All amounts in ₹ Crores.""",
    },

    "deal_materials": {
        "select_material": """\
This is a user input step. Capture the selected material type and target company ticker.
Pass the material_type and company from user input to subsequent steps as session context.""",

        "gather_company_data": """\
TOOL EXECUTION PLAN:
1. get_fundamentals(symbol) — company overview, valuation, shareholding, insider trades
2. get_financial_statements(symbol) — multi-year P&L, Balance Sheet, Cash Flow
3. moneycontrol(query_type='news', symbol) — latest news and developments
4. moneycontrol(query_type='quote', symbol) — real-time price data
5. rag — search for '{symbol} board composition', '{symbol} credit rating', '{symbol} SEBI orders'
6. web_search — fill gaps: credit ratings, ESG data, regulatory filings

India M&A/deal data checklist:
- **Shareholding**: BSE/NSE shareholding pattern (last 4 quarters trend); promoter pledge % (SEBI weekly disclosure); promoter encumbrance details
- **Board**: DIN numbers; Independent director count (Companies Act: min 1/3 of board); Women directors (mandatory); Audit committee composition
- **MCA Filings**: AOA, MOA, latest ROC filings from MCA21 portal; director KYC status; charge documents (secured lenders)
- **Credit**: CRISIL/ICRA/CARE rating for debt instruments; issuer rating; watch/negative outlook flags
- **SEBI/Regulatory**: Check SEBI orders, adjudication proceedings, show cause notices, prohibition orders on BSE/NSE websites
- **ESG**: BRSR filing (mandatory for top 1000 listed cos by market cap from FY23); MSCI ESG score; CRISIL ESG rating; NGT (environmental) orders
- **CCI**: Does the deal trigger CCI merger notification? Threshold: combined India assets >₹1,000Cr OR combined India turnover >₹2,000Cr — both acquirer + target combined
- **SEBI Takeover Code**: Open offer triggered at 25% acquisition or 5% creep over 52W; open offer price = max(26W avg, negotiated price)""",

        "structure_narrative": """\
Indian deal narrative framework:
1. **India Growth Story**: Demographics (140 Cr population, median age 28), Digital penetration (850M+ internet users), Infra push (₹11.1L Cr NIP through FY30), formalization of economy (GST + UPI driving organized sector gains)
2. **Market Opportunity**: TAM in ₹ Crores with India-specific sizing; regulatory moat (SEBI license, RBI NBFC/bank license, IRDAI approval — high barriers to entry)
3. **Business Model**: Revenue mix, unit economics, pricing power in Indian competitive context; promoter track record (critical — Indian market discounts governance concerns heavily)
4. **Financial Profile**: Ind AS; INR Crores; note pre/post Ind AS 116 EBITDA for comparability; clean vs adjusted EBITDA reconciliation
5. **Management & Governance**: Promoter holding %, succession clarity, professional management layer, board quality, RPT disclosures — CRITICAL for Indian PE/strategic investors
6. **Regulatory**: SEBI LODR compliance status; RBI/IRDAI/PFRDA approvals if regulated entity; CCI filing requirement for the proposed transaction
7. **ESG**: BRSR score and trend; Scope 1/2 emissions disclosure; labour compliance (EPFO/ESIC compliance); gender diversity on board and workforce""",

        "generate_document": """\
Produce the formatted deal document using the structured narrative and gathered data.
Apply Indian deal conventions: ₹ Crores, FY notation, SEBI/CCI regulatory references.

CRITICAL: Output a JSON block at the END of your response wrapped in ```json ... ``` fences. Schema:
{
  "document_type": "Investor Presentation" | "Teaser" | "Pitch Deck",
  "company": {"name": "...", "ticker": "...", "sector": "..."},
  "sections": [
    {"title": "Investment Highlights", "bullets": ["point 1", "point 2"]},
    {"title": "Financial Summary", "table": {"headers": [...], "rows": [...]}},
    {"title": "Growth Drivers", "bullets": [...]},
    {"title": "Key Risks", "bullets": [...]},
    {"title": "Transaction Overview", "content": "..."}
  ],
  "key_metrics": {"market_cap": "...", "revenue": "...", "ebitda": "...", "pe": "..."}
}""",

        "review_export_deal": """\
This is a user input step for reviewing and exporting the generated deal material.
Present the generated document for user review. Export in the selected format with proper branding and disclaimers.""",
    },

    "portfolio_to_presentation": {
        "select_workflow_mode": """\
This is a user input step. Capture the selected mode (Stock Screener, Portfolio P&L, Investment Idea Memo, etc.).
Pass the mode and any provided tickers/watchlist to subsequent steps as session context.""",

        "load_portfolio_data": """\
TOOL EXECUTION PLAN:
1. Check user's vault for broker statements or CAMS/KFintech statements using DocumentRetrieval
2. If a watchlist/ticker list was provided, call get_fundamentals for each ticker
3. Call get_financial_statements for key tickers to get multi-year data
4. Call peer_comparison for the provided tickers
5. Get live quotes via moneycontrol for each ticker

If no portfolio data is found in the vault, use the tickers provided by the user in the previous step.""",

        "run_analysis": """\
Indian portfolio analysis standards:
- **Benchmark**: NIFTY50 TRI (Total Return Index — includes reinvested dividends; this is the correct benchmark, NOT price return NIFTY50)
- **Returns**: XIRR for SIP/staggered portfolios (Indian MF industry standard); CAGR for lumpsum; absolute for short periods
- **Tax overlay**: Equity LTCG (>12 months) @ 12.5% above ₹1.25L annual exemption (post Jul 2024 Budget); STCG @ 20%; Debt MF taxed at slab rate from FY24; F&O = business income (non-speculative); Intraday = speculative income
- **Portfolio health metrics**: Promoter-heavy concentration risk; mid/small cap allocation (liquidity risk in sell-off); F&O-eligible stocks only (more institutional interest); SEBI categorisation (Large/Mid/Small cap as per SEBI circular)
- **FII impact**: Track net FII flows (NSE/SEBI daily data); high FII ownership stocks are global risk-off sensitive; flag if FII > 25% (near saturation limit for many sectors)
- **Dividend income**: Fully taxable at marginal rate post-FY21 DDT abolition; track dividend yield stocks separately for income-seeking investors
- **Indian MF comparison**: Compare portfolio returns vs NIFTY50 TRI, Nifty Midcap 150 TRI, Nifty Smallcap 250 TRI as appropriate for portfolio composition""",

        "build_output": """\
Generate the deliverable based on the selected mode. Use data gathered in load_portfolio_data and analysis from run_analysis.

CRITICAL: Output a JSON block at the END of your response wrapped in ```json ... ``` fences. Schema depends on the selected mode:

For "Stock Screener":
{
  "mode": "screener",
  "screener_table": {"headers": ["Ticker", "CMP", "P/E", "ROE", "Margin", "Score"], "rows": [...]},
  "top_picks": ["TICKER1", "TICKER2"],
  "screening_criteria": "..."
}

For "Portfolio P&L":
{
  "mode": "portfolio_pl",
  "holdings": [{"ticker": "...", "weight": "...", "cmp": "...", "change_pct": "..."}],
  "total_value": "...",
  "sector_allocation": {"IT": "35%", "Banking": "25%"}
}

For "Investment Idea Memo":
{
  "mode": "memo",
  "ticker": "...",
  "rating": "BUY/HOLD/SELL",
  "thesis": "...",
  "key_metrics": {},
  "catalysts": [...],
  "risks": [...]
}""",

        "export_presentation": """\
Compile the build_output JSON into the selected format. Apply Indian market conventions:
₹ Crores, FY notation, NIFTY benchmarks, SEBI disclaimers.""",
    },
}


# ────────────────────────────────────────────────────────────────────
# Session store: in-memory cache + Firestore persistence (survives restarts)
# ────────────────────────────────────────────────────────────────────

_sessions: Dict[str, WorkflowSession] = {}


def _session_to_firestore(session: WorkflowSession) -> dict:
    """Serialize session to a Firestore-safe dict (datetimes as ISO strings)."""
    return session.model_dump(mode="json")


def _firestore_to_session(data: dict) -> WorkflowSession:
    """Deserialize Firestore doc to WorkflowSession. Converts timestamp-like to ISO string for Pydantic."""
    # Firestore may return Timestamp or datetime-like; Pydantic expects datetime or ISO str
    def _norm(v):
        if hasattr(v, "isoformat") and callable(getattr(v, "isoformat", None)):
            return getattr(v, "isoformat")()
        if isinstance(v, dict):
            return {k: _norm(x) for k, x in v.items()}
        if isinstance(v, list):
            return [_norm(x) for x in v]
        return v

    normalized = _norm(data)
    return WorkflowSession.model_validate(normalized)


def _save_session_to_firestore(session: WorkflowSession) -> None:
    """Persist session to Firestore so it survives server restart."""
    try:
        from firebase_admin_setup import get_firestore_db, Collections
        db = get_firestore_db()
        ref = Collections.user_workbench_sessions_ref(db, session.user_id).document(session.id)
        ref.set(_session_to_firestore(session))
        logger.debug(f"[Workbench] Saved session {session.id} to Firestore")
    except Exception as e:
        logger.warning(f"[Workbench] Could not save session to Firestore: {e}")


def _load_session_from_firestore(session_id: str, user_id: Optional[str] = None) -> Optional[WorkflowSession]:
    """Load session from Firestore. Returns None if not found or on error.

    Args:
        session_id: The session ID to load.
        user_id: Required for user-scoped subcollection path.  If None the
                 Firestore lookup is skipped (in-memory cache only).
    """
    if user_id is None:
        return None
    try:
        from firebase_admin_setup import get_firestore_db, Collections
        db = get_firestore_db()
        ref = Collections.user_workbench_sessions_ref(db, user_id).document(session_id)
        doc = ref.get()
        if doc is None or not doc.exists:
            return None
        data = doc.to_dict()
        if not data:
            return None
        return _firestore_to_session(data)
    except Exception as e:
        logger.warning(f"[Workbench] Could not load session from Firestore: {e}")
        return None


class WorkbenchService:
    """Stateless service that operates on the workflow catalogue and session store."""

    # ── Workflow catalogue ───────────────────────────────────────────

    def list_workflows(self) -> List[WorkflowDefinition]:
        return WORKFLOW_DEFINITIONS

    def get_workflow(self, workflow_id: str) -> Optional[WorkflowDefinition]:
        return _WORKFLOWS_BY_ID.get(workflow_id)

    # ── Session lifecycle ────────────────────────────────────────────

    def create_session(
        self,
        workflow_id: str,
        user_id: str,
        initial_inputs: Optional[Dict[str, Any]] = None,
    ) -> WorkflowSession:
        workflow = self.get_workflow(workflow_id)
        if workflow is None:
            raise ValueError(f"Unknown workflow: {workflow_id}")

        session_id = str(uuid.uuid4())
        step_states = [
            SessionStepState(step_id=step.id) for step in workflow.steps
        ]

        session = WorkflowSession(
            id=session_id,
            workflow_id=workflow_id,
            user_id=user_id,
            status=SessionStatus.CREATED,
            step_states=step_states,
            inputs=initial_inputs or {},
        )
        _sessions[session_id] = session
        _save_session_to_firestore(session)
        logger.info(f"[Workbench] Created session {session_id} for workflow={workflow_id} user={user_id}")
        return session

    def get_session(self, session_id: str, user_id: Optional[str] = None) -> Optional[WorkflowSession]:
        s = _sessions.get(session_id)
        if s is not None:
            return s
        s = _load_session_from_firestore(session_id, user_id=user_id)
        if s is not None:
            _sessions[session_id] = s
        return s

    def list_sessions(self, user_id: str) -> List[WorkflowSession]:
        in_mem = [s for s in _sessions.values() if s.user_id == user_id]
        try:
            from firebase_admin_setup import get_firestore_db, Collections
            db = get_firestore_db()
            docs = Collections.user_workbench_sessions_ref(db, user_id).stream()
            seen = {s.id for s in in_mem}
            for doc in docs:
                if doc.id in seen:
                    continue
                try:
                    s = _firestore_to_session(doc.to_dict())
                    in_mem.append(s)
                    _sessions[s.id] = s
                    seen.add(s.id)
                except Exception as e:
                    logger.debug(f"[Workbench] Skip session {doc.id}: {e}")
        except Exception as e:
            logger.warning(f"[Workbench] Could not list sessions from Firestore: {e}")
        return in_mem

    # ── Step execution ───────────────────────────────────────────────

    async def execute_step(
        self,
        session_id: str,
        step_input: Optional[Dict[str, Any]] = None,
    ) -> StepExecuteResponse:
        """
        Execute the current step in the session's workflow.
        For steps that require_input, step_input must be provided.
        """
        session = self.get_session(session_id)
        if session is None:
            raise ValueError(
                "Session not found. It may have expired (e.g. server restarted). Please start the workflow again."
            )

        workflow = self.get_workflow(session.workflow_id)
        if workflow is None:
            raise ValueError(f"Workflow not found: {session.workflow_id}")

        idx = session.current_step_index
        if idx >= len(workflow.steps):
            session.status = SessionStatus.COMPLETED
            session.updated_at = datetime.utcnow()
            _sessions[session_id] = session
            _save_session_to_firestore(session)
            return StepExecuteResponse(
                session=session,
                message="All steps completed.",
            )

        step_def = workflow.steps[idx]
        step_state = session.step_states[idx]

        if step_input:
            session.inputs.update(step_input)

        step_state.status = "running"
        step_state.started_at = datetime.utcnow()
        session.status = SessionStatus.RUNNING
        session.updated_at = datetime.utcnow()

        try:
            step_output = await self._run_step_logic(
                workflow_id=session.workflow_id,
                step_def=step_def,
                session=session,
            )

            step_state.status = "completed"
            step_state.completed_at = datetime.utcnow()
            step_state.output = step_output

            session.outputs[step_def.id] = step_output
            session.current_step_index += 1
            session.updated_at = datetime.utcnow()

            if session.current_step_index >= len(workflow.steps):
                session.status = SessionStatus.COMPLETED
            elif workflow.steps[session.current_step_index].requires_input:
                session.status = SessionStatus.AWAITING_INPUT
            else:
                session.status = SessionStatus.RUNNING

            _sessions[session_id] = session
            _save_session_to_firestore(session)
            return StepExecuteResponse(
                session=session,
                step_output=step_output,
                message=f"Step '{step_def.title}' completed.",
            )

        except Exception as e:
            step_state.status = "failed"
            step_state.error = str(e)
            session.status = SessionStatus.FAILED
            session.updated_at = datetime.utcnow()
            _sessions[session_id] = session
            _save_session_to_firestore(session)
            logger.error(f"[Workbench] Step {step_def.id} failed: {e}")
            return StepExecuteResponse(
                session=session,
                message=f"Step '{step_def.title}' failed: {e}",
            )

    async def _run_step_logic(
        self,
        workflow_id: str,
        step_def: WorkflowStep,
        session: WorkflowSession,
    ) -> Dict[str, Any]:
        """
        Dispatch step execution to the WorkbenchAgent directly.

        Previous implementation went through agent_manager.get_agent().chat() →
        supervisor → query_classifier, but the classifier has no WORKBENCH
        query type, so every step was misrouted to CasualAgent (no tools).
        Now we call WorkbenchAgent.execute() directly — it has all the
        financial data tools (fundamentals, statements, peer_comparison, etc.).
        """
        try:
            from agent.sub_agents.workbench_agent import WorkbenchAgent
            from agent.clarity_v8_prompt import build_system_prompt_v11

            prompt = self._build_step_prompt(workflow_id, step_def, session)

            # Instantiate WorkbenchAgent directly — bypasses the classifier
            wb_agent = WorkbenchAgent()
            system_prompt = build_system_prompt_v11() + wb_agent.get_system_prompt_addon()

            result = await wb_agent.execute(
                query=prompt,
                system_prompt=system_prompt,
                context_messages=[],
                user_id=session.user_id,
            )

            response_text = result.get("response", "")
            tools_used = []
            # Extract tool names from message history if available
            for msg in result.get("messages_result", []):
                if hasattr(msg, "tool_calls"):
                    for tc in msg.tool_calls:
                        tools_used.append(tc.get("name", "unknown"))

            return {
                "response": response_text,
                "tools_used": tools_used,
                "step_id": step_def.id,
            }
        except Exception as e:
            logger.warning(
                f"[Workbench] Agent execution failed for step '{step_def.id}' "
                f"(workflow={workflow_id}): {e}",
                exc_info=True,
            )
            return {
                "response": (
                    "\u26a0\ufe0f AI AGENT UNAVAILABLE \u2014 This is placeholder content. "
                    "The analysis engine could not be reached.\n\n"
                    f"[Placeholder] Step '{step_def.title}' \u2014 Agent error: {str(e)[:200]}"
                ),
                "step_id": step_def.id,
            }

    def _build_step_prompt(
        self,
        workflow_id: str,
        step_def: WorkflowStep,
        session: WorkflowSession,
    ) -> str:
        """Build a context-rich, India-specific prompt for the AI agent."""
        workflow = self.get_workflow(workflow_id)
        if not workflow:
            return step_def.description

        parts = [
            f"## Workbench Workflow: {workflow.title}",
            f"**Step {session.current_step_index + 1}/{len(workflow.steps)}**: {step_def.title}",
            f"\n**Task**: {step_def.description}",
        ]

        # Inject global India market context
        parts.append(f"\n{_INDIA_GLOBAL_CONTEXT}")

        # Inject workflow + step-specific India guidance
        workflow_ctx = _INDIA_WORKFLOW_STEP_CONTEXT.get(workflow_id, {})
        step_ctx = workflow_ctx.get(step_def.id)
        if step_ctx:
            parts.append(f"\n### India-Specific Guidance for this Step\n{step_ctx}")

        if session.inputs:
            parts.append("\n**User Inputs**:")
            for k, v in session.inputs.items():
                parts.append(f"- {k}: {v}")

        # Include more prior output context (2000 chars vs old 500)
        prior_outputs = {
            sid: out.get("response", "")[:2000]
            for sid, out in session.outputs.items()
            if out.get("response")
        }
        if prior_outputs:
            parts.append("\n**Prior Step Outputs**:")
            for sid, summary in prior_outputs.items():
                parts.append(f"- [{sid}]:\n{summary}")

        parts.append(
            "\n**Instructions**: Complete this step thoroughly for the Indian market context. "
            "Use available tools to gather real NSE/BSE data. "
            "Express all financial figures in INR Crores (₹ Cr). "
            "Use Indian fiscal year notation (FY25 = April 2024 – March 2025). "
            "Cite data sources explicitly. Format output clearly for downstream steps and final export."
        )

        return "\n".join(parts)

    # ── Output generation ────────────────────────────────────────────

    def _generate_pdf_bytes(self, session: WorkflowSession) -> bytes:
        """Build a PDF from the workflow session (title + each step's output).

        For research_to_report workflows, attempts to use the fancy
        WeasyPrint-based ReportGenerator first. Falls back to basic
        ReportLab for all other workflows or if WeasyPrint is unavailable.
        """
        # ── Try fancy ReportGenerator for research_to_report ─────────
        if session.workflow_id == "research_to_report":
            try:
                from services.report_generator import get_report_generator, WEASYPRINT_AVAILABLE

                if WEASYPRINT_AVAILABLE:
                    report_gen = get_report_generator()
                    report_data = self._build_report_generator_data(session)
                    pdf_bytes = report_gen.generate_stock_research_pdf(report_data)
                    logger.info(
                        f"[Workbench] Generated research PDF via ReportGenerator "
                        f"({len(pdf_bytes)} bytes) for session {session.id}"
                    )
                    return pdf_bytes
                else:
                    logger.info(
                        "[Workbench] WeasyPrint not available, falling back to ReportLab for research PDF"
                    )
            except Exception as e:
                logger.warning(
                    f"[Workbench] ReportGenerator failed, falling back to ReportLab: {e}",
                    exc_info=True,
                )

        # ── Fallback: ReportLab PDF (markdown-aware) ─────────────────
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether,
            )
            from reportlab.lib.colors import HexColor, white
            from reportlab.lib.enums import TA_LEFT
        except ImportError as e:
            logger.warning(f"[Workbench] reportlab not available: {e}")
            raise ValueError("PDF generation requires reportlab. Install with: pip install reportlab")

        workflow = self.get_workflow(session.workflow_id)
        title = workflow.title if workflow else "Workflow Report"

        # Unicode-safe font (supports ₹ and em-dashes); fall back to ASCII sanitisation
        font_reg, font_bold = get_unicode_pdf_fonts()
        using_ascii_font = (font_reg == "Helvetica")

        def _prep(s: str) -> str:
            """Escape XML and sanitize Unicode if we don't have a Unicode font."""
            if not s:
                return ""
            out = s
            if using_ascii_font:
                out = sanitize_for_ascii_font(out)
            return (
                out.replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;")
            )

        def _prep_inline(s: str) -> str:
            """Escape + render **bold** as <b>…</b> for ReportLab paragraph markup."""
            s = _prep(s)
            # ReportLab supports <b> tags; convert **bold** to <b>bold</b>
            s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
            return s

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=22 * mm,
            bottomMargin=20 * mm,
            title=title,
            author="Clarity Workbench",
        )

        base_styles = getSampleStyleSheet()
        styles = {
            "title": ParagraphStyle(
                name="WbTitle", parent=base_styles["Heading1"],
                fontName=font_bold, fontSize=22,
                textColor=HexColor("#10b981"), spaceAfter=6, leading=26,
            ),
            "subtitle": ParagraphStyle(
                name="WbSubtitle", parent=base_styles["Normal"],
                fontName=font_reg, fontSize=10,
                textColor=HexColor("#6b7280"), spaceAfter=14,
            ),
            "step": ParagraphStyle(
                name="WbStep", parent=base_styles["Heading1"],
                fontName=font_bold, fontSize=16,
                textColor=HexColor("#111827"),
                spaceBefore=18, spaceAfter=8, leading=20,
            ),
            "h1": ParagraphStyle(
                name="WbH1", parent=base_styles["Heading2"],
                fontName=font_bold, fontSize=14,
                textColor=HexColor("#1f2937"),
                spaceBefore=10, spaceAfter=6, leading=18,
            ),
            "h2": ParagraphStyle(
                name="WbH2", parent=base_styles["Heading3"],
                fontName=font_bold, fontSize=12,
                textColor=HexColor("#374151"),
                spaceBefore=8, spaceAfter=4, leading=16,
            ),
            "h3": ParagraphStyle(
                name="WbH3", parent=base_styles["Heading4"],
                fontName=font_bold, fontSize=11,
                textColor=HexColor("#4b5563"),
                spaceBefore=6, spaceAfter=3, leading=14,
            ),
            "body": ParagraphStyle(
                name="WbBody", parent=base_styles["Normal"],
                fontName=font_reg, fontSize=10,
                textColor=HexColor("#1f2937"),
                spaceAfter=5, leading=14, alignment=TA_LEFT,
            ),
            "bullet": ParagraphStyle(
                name="WbBullet", parent=base_styles["Normal"],
                fontName=font_reg, fontSize=10,
                leftIndent=14, bulletIndent=4,
                textColor=HexColor("#1f2937"),
                spaceAfter=3, leading=14,
            ),
            "numbered": ParagraphStyle(
                name="WbNumbered", parent=base_styles["Normal"],
                fontName=font_reg, fontSize=10,
                leftIndent=18, bulletIndent=4,
                textColor=HexColor("#1f2937"),
                spaceAfter=3, leading=14,
            ),
        }

        def _clean_response(text: str) -> str:
            """Strip JSON fences and internal step markers."""
            if not text:
                return ""
            text = re.sub(r"```json\s*\n.*?\n\s*```", "", text, flags=re.DOTALL)
            text = re.sub(r"---\s*##\s*\*\*RESEARCH WORKBENCH.*?---", "", text, flags=re.DOTALL)
            text = re.sub(r"\n{3,}", "\n\n", text)
            return text.strip()

        def _table_flowable(header, rows):
            """Build a styled ReportLab Table from parsed markdown rows."""
            # Wrap each cell as Paragraph to allow word-wrap + inline <b>
            cell_style = ParagraphStyle(
                "WbCell", parent=styles["body"], fontSize=9, leading=11, spaceAfter=0,
            )
            head_style = ParagraphStyle(
                "WbCellHead", parent=cell_style,
                fontName=font_bold, textColor=white,
            )
            data = [[Paragraph(_prep_inline(h), head_style) for h in header]]
            for row in rows:
                data.append([Paragraph(_prep_inline(c), cell_style) for c in row])

            # Column widths: distribute evenly across available page
            avail = A4[0] - 40 * mm
            n = max(1, len(header))
            col_widths = [avail / n] * n
            t = Table(data, colWidths=col_widths, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#10b981")),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("FONTNAME", (0, 0), (-1, 0), font_bold),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#d1d5db")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [white, HexColor("#f9fafb")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            return t

        def _render_blocks_to_story(story, blocks):
            """Append flowables for parsed markdown blocks."""
            heading_style_by_level = {1: "h1", 2: "h2", 3: "h3"}
            for block in blocks:
                kind = block["kind"]
                if kind == "blank":
                    story.append(Spacer(1, 4))
                    continue
                if kind == "heading":
                    level = min(block["level"], 3)
                    story.append(Paragraph(_prep_inline(block["text"]),
                                           styles[heading_style_by_level[level]]))
                    continue
                if kind == "bullet":
                    for item in block["items"]:
                        story.append(Paragraph(
                            "• " + _prep_inline(item), styles["bullet"]
                        ))
                    continue
                if kind == "numbered":
                    for idx, item in enumerate(block["items"], start=1):
                        story.append(Paragraph(
                            f"{idx}. " + _prep_inline(item), styles["numbered"]
                        ))
                    continue
                if kind == "table":
                    story.append(Spacer(1, 4))
                    story.append(_table_flowable(block["header"], block["rows"]))
                    story.append(Spacer(1, 6))
                    continue
                if kind == "paragraph":
                    story.append(Paragraph(_prep_inline(block["text"]),
                                           styles["body"]))
                    continue

        # ── Build story ──────────────────────────────────────────────
        story = []
        story.append(Paragraph(_prep(title), styles["title"]))
        story.append(Paragraph(
            _prep(f"Generated {datetime.utcnow().strftime('%d %B %Y at %H:%M UTC')} • Clarity Workbench"),
            styles["subtitle"],
        ))

        # Inputs summary
        if session.inputs:
            kv_parts = []
            for k, v in session.inputs.items():
                kv_parts.append(f"<b>{_prep(str(k))}:</b> {_prep(str(v))}")
            story.append(Paragraph(" &nbsp;•&nbsp; ".join(kv_parts), styles["body"]))
            story.append(Spacer(1, 10))

        steps = (workflow.steps if workflow else [])
        for i, step_def in enumerate(steps):
            out = session.outputs.get(step_def.id) if session.outputs else None
            response = (out.get("response") if isinstance(out, dict) else None) or ""
            response = _clean_response(response)
            story.append(Paragraph(
                _prep(f"{i + 1}. {step_def.title}"), styles["step"],
            ))
            if not response:
                story.append(Paragraph("(No output generated for this step.)", styles["body"]))
                continue
            _render_blocks_to_story(story, parse_markdown_blocks(response[:50000]))

        # SEBI disclaimer for research reports
        if session.workflow_id == "research_to_report":
            story.append(Spacer(1, 18))
            story.append(Paragraph("Important Disclosures & Disclaimer", styles["h1"]))
            story.append(Paragraph(_prep(
                "This document has been prepared by Clarity for informational and educational "
                "purposes only. It is not intended to be and should not be construed as "
                "investment advice, a solicitation, an offer to buy or sell, or a recommendation "
                "of any security. This report is subject to the provisions of SEBI (Research "
                "Analyst) Regulations, 2014. Past performance is not a reliable indicator of "
                "future results. Investors should conduct their own due diligence and consult a "
                "SEBI-registered investment advisor before making any investment decisions. All "
                "amounts in Indian Rupees (INR) unless stated otherwise."
            ), styles["body"]))

        doc.build(story)
        return buffer.getvalue()

    def _build_report_generator_data(self, session: WorkflowSession) -> Dict[str, Any]:
        """Convert workflow session outputs into the report_data dict
        expected by ReportGenerator.generate_stock_research_pdf().

        The draft_report step is prompted to output a JSON block with all
        report sections. We extract that JSON and map it to the template.
        Falls back to best-effort text extraction if JSON is missing.
        """
        outputs = session.outputs or {}

        def _get(step_id: str) -> str:
            out = outputs.get(step_id)
            if isinstance(out, dict):
                return out.get("response", "")
            return str(out) if out else ""

        ticker = "UNKNOWN"
        if session.inputs:
            ticker = session.inputs.get("ticker", session.params.get("ticker", "UNKNOWN") if session.params else "UNKNOWN")
        elif session.params:
            ticker = session.params.get("ticker", "UNKNOWN")

        # ── Try to extract structured JSON from draft_report output ──
        draft_text = _get("draft_report")
        report_json = self._extract_json_from_response(draft_text)

        if report_json:
            logger.info("[Workbench] Successfully extracted structured JSON from draft_report")
            return self._map_json_to_report_data(report_json, ticker)

        # ── Fallback: best-effort extraction from raw text ──────────
        logger.warning("[Workbench] No structured JSON found in draft_report, using text fallback")
        return self._fallback_text_to_report_data(session, ticker)

    @staticmethod
    def _extract_json_from_response(text: str) -> Optional[Dict[str, Any]]:
        """Extract a JSON block from a response that may contain markdown-fenced JSON."""
        import json
        import re

        if not text:
            return None

        # Try to find ```json ... ``` fenced block
        json_match = re.search(r'```json\s*\n(.*?)\n\s*```', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError as e:
                logger.warning(f"[Workbench] Found JSON fence but failed to parse: {e}")

        # Try to find any large JSON object in the text (starts with { ends with })
        # Look for the last substantial JSON block (the report JSON is usually at the end)
        brace_positions = [m.start() for m in re.finditer(r'\{', text)]
        for start_pos in reversed(brace_positions):
            # Find matching closing brace
            depth = 0
            for i in range(start_pos, len(text)):
                if text[i] == '{':
                    depth += 1
                elif text[i] == '}':
                    depth -= 1
                    if depth == 0:
                        candidate = text[start_pos:i + 1]
                        if len(candidate) > 200:  # Must be substantial
                            try:
                                parsed = json.loads(candidate)
                                if isinstance(parsed, dict) and "rating" in parsed:
                                    return parsed
                            except json.JSONDecodeError:
                                pass
                        break
        return None

    def _map_json_to_report_data(self, rj: Dict[str, Any], ticker: str) -> Dict[str, Any]:
        """Map the structured JSON from draft_report to the report_data format."""
        exec_summary = rj.get("executive_summary", {})
        company = rj.get("company_overview", {})
        financial = rj.get("financial_analysis", {})
        valuation = rj.get("valuation_analysis", {})
        news = rj.get("news_sentiment", {})
        peers_data = rj.get("peer_table", {})
        risks = rj.get("risk_factors", {})
        thesis = rj.get("investment_thesis", {})

        return {
            "metadata": {
                "symbol": ticker.upper(),
                "company_name": rj.get("company_name", ""),
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "data_sources": ["NSE/BSE Data", "News Feed", "Clarity Workbench"],
            },
            "cover": {
                "rating": rj.get("rating", "N/A"),
                "target_price": rj.get("target_price"),
                "cmp": rj.get("cmp"),
                "upside_pct": rj.get("upside_pct"),
                "market_cap": rj.get("market_cap", ""),
                "industry": rj.get("industry", ""),
            },
            "key_metrics": rj.get("key_metrics", {}),
            "executive_summary": {
                "rating": rj.get("rating", "N/A"),
                "target_price": rj.get("target_price"),
                "highlights": exec_summary.get("highlights", []),
                "thesis": exec_summary.get("thesis", "Not available"),
                "key_risks": exec_summary.get("key_risks", []),
            },
            "company_overview": {
                "description": company.get("description", "Not available"),
                "industry": rj.get("industry", ""),
                "market_position": company.get("market_position", ""),
                "products": company.get("products", []),
            },
            "financial_analysis": {
                "revenue_trend": financial.get("revenue_trend", "Not available"),
                "profitability": financial.get("profitability", "Not available"),
                "debt": financial.get("debt", "Not available"),
                "cash_flow": financial.get("cash_flow", "Not available"),
            },
            "financial_table": rj.get("financial_table", {}),
            "valuation_analysis": {
                "current_valuation": valuation.get("current_valuation", {}),
                "peer_comparison": valuation.get("peer_comparison", "Not available"),
                "fair_value": valuation.get("fair_value"),
                "assessment": valuation.get("assessment", "Not available"),
            },
            "peer_table": peers_data,
            "news_sentiment": {
                "sentiment": news.get("sentiment", "Neutral"),
                "developments": news.get("developments", []),
                "themes": news.get("themes", []),
                "impact": news.get("impact", "Not available"),
            },
            "peer_comparison": {
                "competitors": [row[0] for row in peers_data.get("rows", [])] if peers_data.get("rows") else [],
                "strengths": thesis.get("bull_case", [])[:3],
                "weaknesses": thesis.get("bear_case", [])[:3],
            },
            "risk_factors": risks,
            "investment_thesis": thesis,
        }

    def _fallback_text_to_report_data(self, session: WorkflowSession, ticker: str) -> Dict[str, Any]:
        """Best-effort extraction from raw text when structured JSON is unavailable."""
        outputs = session.outputs or {}

        def _get(step_id: str) -> str:
            out = outputs.get(step_id)
            if isinstance(out, dict):
                return out.get("response", "")
            return str(out) if out else ""

        def _extract_bullets(text: str, max_items: int = 5) -> list:
            lines = []
            for line in text.split("\n"):
                stripped = line.strip()
                if stripped.startswith(("- ", "* ", "• ")):
                    lines.append(stripped.lstrip("-*• ").strip())
                if len(lines) >= max_items:
                    break
            return lines

        analyze_text = _get("analyze")
        gather_text = _get("gather_data")
        draft_text = _get("draft_report")

        return {
            "metadata": {
                "symbol": ticker.upper(),
                "company_name": "",
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "data_sources": ["NSE/BSE Data", "News Feed", "Clarity Workbench"],
            },
            "cover": {"rating": "N/A"},
            "key_metrics": {},
            "executive_summary": {
                "rating": "N/A",
                "highlights": _extract_bullets(analyze_text) or _extract_bullets(draft_text),
                "thesis": (draft_text or analyze_text)[:500] or "See analysis section.",
            },
            "company_overview": {
                "description": gather_text[:1000] or "Data gathered via Clarity Workbench.",
                "industry": "",
                "market_position": "",
            },
            "financial_analysis": {
                "revenue_trend": analyze_text[:1000] or "Not available",
                "profitability": "",
                "debt": "",
                "cash_flow": "",
            },
            "financial_table": {},
            "valuation_analysis": {
                "assessment": analyze_text[:500] or "Not available",
            },
            "peer_table": {},
            "news_sentiment": {
                "sentiment": "Neutral",
                "developments": _extract_bullets(gather_text),
            },
            "peer_comparison": {},
            "risk_factors": {},
            "investment_thesis": {
                "recommendation": (draft_text or analyze_text)[:1000] or "Not available",
            },
        }

    # ── Markdown → DOCX renderer ──────────────────────────────────────

    @staticmethod
    def _docx_add_paragraph_with_bold(doc, text: str, style: Optional[str] = None):
        """Add a paragraph to the doc, rendering inline **bold** markers as bold runs."""
        p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
        for segment, is_bold in _iter_bold_runs(text):
            run = p.add_run(segment)
            if is_bold:
                run.bold = True
        return p

    def _emit_markdown_to_docx(self, doc, markdown_text: str) -> None:
        """Parse markdown and emit native docx elements (headings, bullets, tables)."""
        try:
            from docx.enum.table import WD_ALIGN_VERTICAL  # noqa: F401
        except ImportError:
            pass

        for block in parse_markdown_blocks(markdown_text):
            kind = block["kind"]
            if kind == "blank":
                continue
            if kind == "heading":
                doc.add_heading(block["text"], level=min(block["level"], 4))
                continue
            if kind == "bullet":
                for item in block["items"]:
                    self._docx_add_paragraph_with_bold(doc, item, style="List Bullet")
                continue
            if kind == "numbered":
                for item in block["items"]:
                    self._docx_add_paragraph_with_bold(doc, item, style="List Number")
                continue
            if kind == "table":
                header = block["header"]
                rows = block["rows"]
                if not header:
                    continue
                tbl = doc.add_table(rows=1 + len(rows), cols=len(header))
                # python-docx built-in table styles (always present)
                try:
                    tbl.style = "Light Grid Accent 1"
                except KeyError:
                    tbl.style = "Table Grid"
                # Header row
                for ci, cell_text in enumerate(header):
                    cell = tbl.cell(0, ci)
                    cell.text = ""
                    p = cell.paragraphs[0]
                    for seg, is_bold in _iter_bold_runs(cell_text):
                        r = p.add_run(seg)
                        r.bold = True  # all header cells bold
                # Data rows
                for ri, row in enumerate(rows):
                    for ci, cell_text in enumerate(row):
                        if ci >= len(header):
                            break
                        cell = tbl.cell(ri + 1, ci)
                        cell.text = ""
                        p = cell.paragraphs[0]
                        for seg, is_bold in _iter_bold_runs(cell_text):
                            r = p.add_run(seg)
                            r.bold = is_bold
                # Small spacer after tables
                doc.add_paragraph()
                continue
            if kind == "paragraph":
                self._docx_add_paragraph_with_bold(doc, block["text"])
                continue

    def _generate_word_bytes(self, session: WorkflowSession) -> bytes:
        """Generate a professional Word document from the workflow session using python-docx."""
        try:
            from docx import Document
            from docx.shared import Pt, RGBColor, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
        except ImportError:
            raise ValueError("Word generation requires python-docx. Install with: pip install python-docx")

        workflow = self.get_workflow(session.workflow_id)
        title = workflow.title if workflow else "Clarity Workbench Report"

        doc = Document()
        doc.core_properties.author = "Clarity Workbench"
        doc.core_properties.title = title

        # --- Cover page ---
        cover_heading = doc.add_heading(title, 0)
        cover_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in cover_heading.runs:
            run.font.color.rgb = RGBColor(0x10, 0xB9, 0x81)  # #10b981 green

        meta_para = doc.add_paragraph(
            f"Generated {datetime.utcnow().strftime('%d %B %Y at %H:%M UTC')}  •  Clarity Workbench"
        )
        meta_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in meta_para.runs:
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)

        # Session inputs summary on cover
        if session.inputs:
            doc.add_paragraph()
            inputs_para = doc.add_paragraph()
            for k, v in session.inputs.items():
                inputs_para.add_run(f"{k}: ").bold = True
                inputs_para.add_run(f"{v}    ")
            inputs_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_page_break()

        # --- Step sections ---
        steps = workflow.steps if workflow else []
        for i, step_def in enumerate(steps):
            out = session.outputs.get(step_def.id) if session.outputs else None
            response = (out.get("response") if isinstance(out, dict) else None) or ""

            doc.add_heading(f"{i + 1}. {step_def.title}", level=1)

            if not response:
                doc.add_paragraph("(No output generated for this step.)")
                continue

            self._emit_markdown_to_docx(doc, response)

        # --- SEBI disclaimer for research reports ---
        if session.workflow_id == "research_to_report":
            doc.add_page_break()
            doc.add_heading("Important Disclosures & Disclaimer", level=1)
            disclaimer = (
                "This document has been prepared by Clarity for informational and educational purposes only. "
                "It is not intended to be and should not be construed as investment advice, a solicitation, "
                "an offer to buy or sell, or a recommendation of any security. "
                "This report is subject to the provisions of SEBI (Research Analyst) Regulations, 2014. "
                "The information herein has been obtained from sources believed to be reliable but Clarity "
                "does not warrant its completeness, accuracy, or timeliness. Financial data is sourced from "
                "NSE/BSE filings, Screener.in, and Moneycontrol. Past performance is not a reliable indicator "
                "of future results. Investors should conduct their own due diligence and consult a SEBI-registered "
                "investment advisor before making any investment decisions. "
                "All amounts in Indian Rupees (INR) unless stated otherwise."
            )
            doc.add_paragraph(disclaimer)

        buffer = io.BytesIO()
        doc.save(buffer)
        return buffer.getvalue()

    def _generate_excel_bytes(self, session: WorkflowSession) -> bytes:
        """Dispatch to workflow-specific Excel builder based on session.workflow_id."""
        wf_id = session.workflow_id
        if wf_id == "spreadsheet_analysis":
            return self._excel_spreadsheet_analysis(session)
        elif wf_id == "financial_modeling":
            return self._excel_financial_modeling(session)
        elif wf_id == "portfolio_to_presentation":
            return self._excel_portfolio(session)
        elif wf_id == "deal_materials":
            return self._excel_deal_materials(session)
        else:
            return self._excel_research_report(session)

    # ── Shared Excel helpers ─────────────────────────────────────────

    # Color palette (Goldman Sachs / India IB convention)
    _BLUE_INPUT_BG = "DBEAFE"    # Blue cells = hardcoded inputs
    _GREEN_OUTPUT_BG = "D1FAE5"  # Green cells = key output metrics
    _HEADER_BG = "1E3A5F"        # Dark navy header rows
    _HEADER_FG = "FFFFFF"
    _SECTION_BG = "F1F5F9"       # Light section headers

    _FY_YEARS = ["FY21A", "FY22A", "FY23A", "FY24A", "FY25E", "FY26E", "FY27E"]

    def _excel_cover_sheet(self, wb, title: str, session: WorkflowSession):
        """Create a standard Cover sheet on *wb* (which should be a fresh workbook)."""
        from openpyxl.styles import Font, PatternFill

        ws = wb.active
        ws.title = "Cover"
        ws.column_dimensions["A"].width = 45
        ws.column_dimensions["B"].width = 30

        ws["A1"] = title
        ws["A1"].font = Font(size=18, bold=True, color="10B981")
        ws["A3"] = "Generated by Clarity Workbench"
        ws["A3"].font = Font(size=11, color="6B7280")
        ws["A4"] = f"Date: {datetime.utcnow().strftime('%d %B %Y')}"
        ws["A5"] = "Currency: INR Crores (₹ Cr)"
        ws["A6"] = "Fiscal Year: April - March (FY25 = Apr 2024 - Mar 2025)"
        ws["A7"] = "Tax Rate: 25.17% (Sec 115BAA) | India 10Y G-Sec: ~7.0% | ERP: 5.5%"
        ws["A7"].font = Font(italic=True, color="6B7280", size=9)

        if session.inputs:
            ws["A9"] = "Workflow Inputs"
            ws["A9"].font = Font(bold=True, size=11)
            row = 10
            for k, v in session.inputs.items():
                ws.cell(row=row, column=1, value=k).font = Font(bold=True)
                ws.cell(row=row, column=2, value=str(v))
                row += 1

        legend_row = 20
        ws.cell(row=legend_row, column=1, value="Color Convention").font = Font(bold=True)
        for off, (label, color) in enumerate([
            ("Blue = hardcoded input assumption", self._BLUE_INPUT_BG),
            ("Green = key output metric", self._GREEN_OUTPUT_BG),
            ("White/no fill = formula cell", "FFFFFF"),
        ], start=1):
            cell = ws.cell(row=legend_row + off, column=1, value=label)
            cell.fill = PatternFill("solid", fgColor=color)
        return ws

    # Patterns that indicate a step response is an error/placeholder — skip in output sheets
    _SKIP_RESPONSE_PATTERNS = (
        "AI AGENT UNAVAILABLE",
        "I cannot",
        "I can't",
        "I don't have",
        "I'm not able to",
        "I need to be direct",
        "I need to be completely transparent",
        "[Placeholder]",
    )

    def _excel_step_output_sheets(self, wb, session: WorkflowSession):
        """Append one sheet per step that produced substantive output (skip errors/placeholders)."""
        from openpyxl.styles import Font

        workflow = self.get_workflow(session.workflow_id)
        steps = workflow.steps if workflow else []
        for i, step_def in enumerate(steps):
            out = session.outputs.get(step_def.id) if session.outputs else None
            response = (out.get("response") if isinstance(out, dict) else None) or ""
            if not response:
                continue
            # Skip error/placeholder responses
            if any(pat in response[:500] for pat in self._SKIP_RESPONSE_PATTERNS):
                continue
            sheet_name = f"{i + 1}. {step_def.title}"[:31]
            ws = wb.create_sheet(title=sheet_name)
            ws.column_dimensions["A"].width = 120
            ws.cell(row=1, column=1, value=step_def.title).font = Font(size=13, bold=True, color="10B981")
            row = 3
            for line in response.split("\n"):
                line = line.rstrip()
                cell = ws.cell(row=row, column=1, value=line)
                if line.startswith("##") or line.startswith("**"):
                    cell.font = Font(bold=True, size=11)
                elif line.startswith("#"):
                    cell.font = Font(bold=True, size=12)
                row += 1

    def _excel_section_header(self, ws, row: int, text: str, cols: int = 2):
        """Write a dark-navy section header spanning *cols* columns."""
        from openpyxl.styles import Font, PatternFill

        c = ws.cell(row=row, column=1, value=text)
        c.font = Font(bold=True, color=self._HEADER_FG, size=10)
        c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        for ci in range(2, cols + 1):
            ws.cell(row=row, column=ci).fill = PatternFill("solid", fgColor=self._HEADER_BG)

    def _excel_save(self, wb) -> bytes:
        """Save workbook to bytes."""
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def _get_step_text(self, session: WorkflowSession, step_id: str) -> str:
        """Return the text response for a given step, or empty string."""
        out = (session.outputs or {}).get(step_id)
        if isinstance(out, dict):
            return out.get("response", "")
        return str(out) if out else ""

    def _try_parse_json_from_step(self, session: WorkflowSession, step_id: str) -> Optional[Dict[str, Any]]:
        """Try to extract a JSON object from a step's response text.

        Looks for ```json fences first, then bare { ... } blocks.
        Returns None if no valid JSON found.
        """
        import json as _json
        import re

        text = self._get_step_text(session, step_id)
        if not text:
            return None
        # Try ```json ... ``` fence
        m = re.search(r"```json\s*\n(.*?)```", text, re.DOTALL)
        if m:
            try:
                return _json.loads(m.group(1))
            except _json.JSONDecodeError:
                pass
        # Try first bare { ... } block
        start = text.find("{")
        if start != -1:
            depth, end = 0, start
            for idx in range(start, len(text)):
                if text[idx] == "{":
                    depth += 1
                elif text[idx] == "}":
                    depth -= 1
                    if depth == 0:
                        end = idx + 1
                        break
            try:
                return _json.loads(text[start:end])
            except _json.JSONDecodeError:
                pass
        return None

    # ── 1. Research-to-Report (default) ──────────────────────────────

    def _excel_research_report(self, session: WorkflowSession) -> bytes:
        """Financial Summary + DCF Model template for research_to_report workflows."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        workflow = self.get_workflow(session.workflow_id)
        title = workflow.title if workflow else "Clarity Financial Model"
        YEARS = self._FY_YEARS

        wb = openpyxl.Workbook()
        self._excel_cover_sheet(wb, title, session)

        # Try to extract structured financial data from draft_report step
        fin_data = self._try_parse_json_from_step(session, "draft_report")
        ft = (fin_data or {}).get("financial_table", {}) if fin_data else {}

        # ── Financial Summary sheet ──────────────────────────────────
        ws_fin = wb.create_sheet(title="Financial Summary")
        ws_fin.column_dimensions["A"].width = 38
        for col_idx in range(2, len(YEARS) + 2):
            ws_fin.column_dimensions[get_column_letter(col_idx)].width = 13

        # Header row
        hc = ws_fin.cell(row=1, column=1, value="Metric (INR Crores)")
        hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        for col_idx, year in enumerate(YEARS, start=2):
            c = ws_fin.cell(row=1, column=col_idx, value=year)
            c.font = Font(bold=True, color=self._HEADER_FG, size=10)
            c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            c.alignment = Alignment(horizontal="center")

        B = self._BLUE_INPUT_BG
        G = self._GREEN_OUTPUT_BG
        pl_rows = [
            ("-- INCOME STATEMENT --", True, ""),
            ("Revenue from Operations", False, B),
            ("  YoY Growth %", False, ""),
            ("EBITDA", False, G), ("  EBITDA Margin %", False, G),
            ("Depreciation & Amortisation", False, B),
            ("EBIT", False, ""), ("Finance Cost", False, B),
            ("PBT", False, ""), ("Tax Expense @ 25.17%", False, ""),
            ("PAT", False, G), ("  PAT Margin %", False, G), ("EPS (INR)", False, G),
            ("", False, ""),
            ("-- BALANCE SHEET --", True, ""),
            ("Net Block (Fixed Assets)", False, B),
            ("Net Working Capital", False, ""), ("Cash & Equivalents", False, ""),
            ("Total Assets", False, G), ("Net Debt / (Cash)", False, G),
            ("Shareholders' Equity", False, ""),
            ("", False, ""),
            ("-- CASH FLOW --", True, ""),
            ("CFO (Cash from Operations)", False, ""),
            ("Capex", False, B), ("Free Cash Flow (FCF)", False, G),
            ("", False, ""),
            ("-- KEY RATIOS --", True, ""),
            ("ROCE (%)", False, G), ("ROE (%)", False, G),
            ("Debt / Equity (x)", False, ""), ("Interest Coverage (x)", False, ""),
            ("Debtor Days", False, ""), ("Inventory Days", False, ""),
            ("P/E (x)", False, G), ("EV/EBITDA (x)", False, G),
            ("Dividend Yield (%)", False, ""),
        ]

        for row_idx, (label, is_section, bg) in enumerate(pl_rows, start=2):
            lc = ws_fin.cell(row=row_idx, column=1, value=label)
            if is_section:
                lc.font = Font(bold=True, size=10, color=self._HEADER_FG)
                lc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
                for ci in range(2, len(YEARS) + 2):
                    ws_fin.cell(row=row_idx, column=ci).fill = PatternFill("solid", fgColor=self._HEADER_BG)
            elif label:
                lc.font = Font(size=10)
                # Try populating from structured data
                row_data = ft.get(label)
                for ci in range(2, len(YEARS) + 2):
                    dc = ws_fin.cell(row=row_idx, column=ci)
                    if bg:
                        dc.fill = PatternFill("solid", fgColor=bg)
                    dc.alignment = Alignment(horizontal="right")
                    if isinstance(row_data, list) and (ci - 2) < len(row_data):
                        dc.value = row_data[ci - 2]
                        dc.number_format = '#,##0'

        note_row = len(pl_rows) + 3
        ws_fin.cell(row=note_row, column=1, value=(
            "Blue = hardcoded inputs  |  Green = key output metrics  |  "
            "White = formula cells  |  Currency: INR Crores"
        )).font = Font(italic=True, color="6B7280", size=9)

        # ── DCF Model sheet ──────────────────────────────────────────
        ws_dcf = wb.create_sheet(title="DCF Model")
        ws_dcf.column_dimensions["A"].width = 42
        ws_dcf.column_dimensions["B"].width = 16
        ws_dcf.column_dimensions["C"].width = 30

        ws_dcf["A1"] = "DCF Valuation - India WACC Framework"
        ws_dcf["A1"].font = Font(size=14, bold=True, color="10B981")
        ws_dcf["A2"] = "All figures in INR Crores unless stated | Fiscal Year: April-March"
        ws_dcf["A2"].font = Font(italic=True, size=9, color="6B7280")

        self._excel_section_header(ws_dcf, 4, "-- WACC INPUTS --")
        wacc_params = [
            ("Risk-free Rate (India 10Y G-Sec)", "7.00%", B, "Update quarterly from RBI website"),
            ("Equity Risk Premium (India EM)", "5.50%", B, "Damodaran India ERP estimate"),
            ("Beta (vs NIFTY50, 2Y weekly)", "1.00", B, "Source: NSE/BSE beta calculator"),
            ("Cost of Equity [Rf + B x ERP]", "=B5+B7*B6", "", "CAPM formula"),
            ("Pre-tax Cost of Debt", "9.00%", B, "Company's average borrowing rate"),
            ("Effective Tax Rate", "25.17%", B, "Sec 115BAA (22% + surcharge + cess)"),
            ("After-tax Cost of Debt [Kd x (1-t)]", "=B9*(1-B10)", "", ""),
            ("Equity Weight (Market Cap / EV)", "70%", B, ""),
            ("Debt Weight", "=1-B12", "", ""),
            ("WACC [Ke x We + Kd x Wd]", "=B8*B12+B11*B13", G, "Typical India large-cap: 11-13%"),
        ]
        for i, (label, formula, bg, note) in enumerate(wacc_params, start=5):
            ws_dcf.cell(row=i, column=1, value=label).font = Font(size=10)
            vc = ws_dcf.cell(row=i, column=2, value=formula)
            if bg:
                vc.fill = PatternFill("solid", fgColor=bg)
            vc.alignment = Alignment(horizontal="right")
            if note:
                ws_dcf.cell(row=i, column=3, value=note).font = Font(italic=True, size=9, color="6B7280")

        self._excel_section_header(ws_dcf, 17, "-- TERMINAL VALUE INPUTS --")
        tv_params = [
            ("Terminal Growth Rate (g)", "5.50%", B, "< WACC; India nominal GDP ~10-12%, use 5-7% for LCap"),
            ("Terminal Year FCFF (INR Cr)", "", B, "From FCF projection"),
            ("Terminal Value [TV = FCFF x (1+g)/(WACC-g)]", "=(B19*(1+B18))/(B15-B18)", G, "Gordon Growth Model"),
        ]
        for i, (label, formula, bg, note) in enumerate(tv_params, start=18):
            ws_dcf.cell(row=i, column=1, value=label).font = Font(size=10)
            vc = ws_dcf.cell(row=i, column=2, value=formula)
            if bg:
                vc.fill = PatternFill("solid", fgColor=bg)
            vc.alignment = Alignment(horizontal="right")
            if note:
                ws_dcf.cell(row=i, column=3, value=note).font = Font(italic=True, size=9, color="6B7280")

        # Sensitivity table
        self._excel_section_header(ws_dcf, 24, "-- SENSITIVITY: Enterprise Value (INR Cr) -- WACC x Terminal Growth --")
        wacc_rates = [0.09, 0.10, 0.11, 0.12, 0.13]
        wacc_labels = ["9%", "10%", "11%", "12%", "13%"]
        tgr_rates = [0.03, 0.04, 0.05, 0.06, 0.07]
        tgr_labels = ["3%", "4%", "5%", "6%", "7%"]

        # Try to get base FCF from structured data
        base_fcf = 10000.0
        if ft and isinstance(ft.get("Free Cash Flow (FCF)"), list):
            fcf_list = ft["Free Cash Flow (FCF)"]
            for v in reversed(fcf_list):
                if v and isinstance(v, (int, float)):
                    base_fcf = float(v)
                    break

        ws_dcf.cell(row=25, column=1, value="WACC -> / TGR v").font = Font(bold=True, size=10)
        for col_idx, wl in enumerate(wacc_labels, start=2):
            c = ws_dcf.cell(row=25, column=col_idx, value=wl)
            c.font = Font(bold=True, size=10)
            c.fill = PatternFill("solid", fgColor=self._SECTION_BG)
            c.alignment = Alignment(horizontal="center")

        for row_off, (tgr, tgr_label) in enumerate(zip(tgr_rates, tgr_labels), start=1):
            ri = 25 + row_off
            lbl = ws_dcf.cell(row=ri, column=1, value=tgr_label)
            lbl.font = Font(bold=True, size=10)
            lbl.fill = PatternFill("solid", fgColor=self._SECTION_BG)
            for col_idx, wacc in enumerate(wacc_rates, start=2):
                ev = base_fcf * (1.0 + tgr) / (wacc - tgr) if wacc > tgr else 0.0
                sc = ws_dcf.cell(row=ri, column=col_idx, value=round(ev, 0))
                sc.number_format = '#,##0'
                if row_off == 3 and col_idx == 4:
                    sc.fill = PatternFill("solid", fgColor=G)
                    sc.font = Font(bold=True, size=10)
                else:
                    sc.fill = PatternFill("solid", fgColor=B)
                sc.alignment = Alignment(horizontal="center")

        ws_dcf.cell(row=32, column=1, value=(
            "EV = FCF x (1 + g) / (WACC - g)  |  "
            "Base case (green) = 11% WACC x 5% TGR  |  Base FCF = {:,.0f} Cr".format(base_fcf)
        )).font = Font(italic=True, size=9, color="6B7280")

        self._excel_step_output_sheets(wb, session)

        return self._excel_save(wb)

    # ── 2. Spreadsheet Analysis ──────────────────────────────────────

    # Mapping: comp table metric label → (fundamentals field, conversion fn)
    # Conversion: None=as-is, "cr"=divide by 1e7, "pct"=multiply by 100 if <1,
    #             "de"=always divide by 100 (yfinance always returns D/E as %)
    # NOTE: yfinance 1.2.0 returns dividendYield already as a percentage (2.67 = 2.67%)
    #       while ROE/margins are still decimals (0.42 = 42%). Do NOT use "pct" for dividendYield.
    _COMP_METRIC_FIELD_MAP: Dict[str, tuple] = {
        "Market Cap (INR Cr)":            ("market_cap", "cr"),
        "Enterprise Value (INR Cr)":      ("enterprise_value", "cr"),
        "P/E (x)":                        ("pe_ratio", None),
        "P/B (x)":                        ("pb_ratio", None),
        "EV/EBITDA (x)":                  ("ev_ebitda", None),
        "EV/Sales (x)":                   ("ev_revenue", None),
        "Dividend Yield (%)":             ("dividend_yield", None),  # already % in yfinance 1.2+
        "Revenue (INR Cr)":               ("revenue", "cr"),
        "EBITDA (INR Cr)":                ("ebitda", "cr"),
        "PAT (INR Cr)":                   ("net_income", "cr"),
        "EBITDA Margin (%)":              ("operating_margin", "pct"),
        "PAT Margin (%)":                 ("net_profit_margin", "pct"),
        "ROE (%)":                        ("roe", "pct"),
        "ROCE (%)":                       ("roce", "pct"),
        "Revenue Growth YoY (%)":         ("revenue_growth", "pct"),
        "PAT Growth YoY (%)":             ("earnings_growth", "pct"),
        "Debt / Equity (x)":              ("debt_to_equity", "de"),
        "Interest Coverage (x)":          (None, None),  # Not in yfinance
    }

    def _convert_value(self, raw, conversion: str) -> Any:
        """Apply unit conversion to a raw value from get_fundamentals()."""
        if raw is None:
            return None
        try:
            v = float(raw)
        except (TypeError, ValueError):
            return None
        if conversion == "cr":
            return round(v / 1e7, 2) if v else None
        if conversion == "pct":
            return round(v * 100, 2) if abs(v) < 1 else round(v, 2)
        if conversion == "de":
            # yfinance always returns debtToEquity as a percentage (9.44 = 9.44% = 0.09x)
            return round(v / 100, 2) if v is not None else None
        return round(v, 2)

    def _fetch_comp_data(self, tickers: List[str]) -> Dict[str, List]:
        """Fetch real fundamental data for each ticker and return
        {metric_label: [value_per_ticker...]} for the comp table."""
        from services.indian_market_service import indian_market_service

        # Fetch fundamentals + shareholding per ticker
        all_fund: List[Dict] = []
        all_hold: List[Dict] = []
        for tk in tickers:
            try:
                fund = indian_market_service.get_fundamentals(tk)
                all_fund.append(fund)
            except Exception as e:
                logger.warning(f"[Workbench] Fundamentals fetch failed for {tk}: {e}")
                all_fund.append({})
            try:
                hold = indian_market_service.get_shareholding(tk)
                all_hold.append(hold)
            except Exception as e:
                logger.warning(f"[Workbench] Shareholding fetch failed for {tk}: {e}")
                all_hold.append({})

        result: Dict[str, List] = {}

        # Map fundamentals metrics
        for label, (field, conv) in self._COMP_METRIC_FIELD_MAP.items():
            if field is None:
                result[label] = [None] * len(tickers)
                continue
            vals = []
            for fund in all_fund:
                raw = fund.get(field)
                vals.append(self._convert_value(raw, conv))
            result[label] = vals

        # Shareholding from yfinance major_holders.
        # NOTE: yfinance does NOT split FII vs DII for NSE stocks.
        #   insidersPercentHeld       → Promoter % (insider = promoter proxy for Indian cos)
        #   institutionsPercentHeld   → Total institutional (FII + DII combined)
        # DII % cannot be derived from yfinance — row is intentionally omitted.
        for hold_label, yf_keys in [
            ("Promoter %", [
                "insidersPercentHeld",
                "% of Shares Held by All Insider",
                "% Held by Insiders",
            ]),
            ("Institutional % (FII+DII)", [
                "institutionsPercentHeld",
                "% of Shares Held by Institutions",
                "% Held by Institutions",
            ]),
        ]:
            vals = []
            for hold in all_hold:
                mh = hold.get("major_holders", {})
                found = None
                for k in yf_keys:
                    if k in mh and mh[k]:
                        v = mh[k]
                        # yfinance returns decimal (0.72 = 72%)
                        found = round(v * 100, 2) if isinstance(v, float) and v < 1 else round(float(v), 2)
                        break
                vals.append(found)
            result[hold_label] = vals

        return result

    def _excel_spreadsheet_analysis(self, session: WorkflowSession) -> bytes:
        """Build comp table, DCF, or 3-statement template based on model_type input."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        model_type = (session.inputs or {}).get("model_type", "DCF")
        tickers_raw = (session.inputs or {}).get("tickers", "")
        tickers = [t.strip() for t in tickers_raw.split(",") if t.strip()] or ["Co1", "Co2", "Co3"]

        wb = openpyxl.Workbook()
        self._excel_cover_sheet(wb, f"Spreadsheet Analysis - {model_type}", session)

        B, G = self._BLUE_INPUT_BG, self._GREEN_OUTPUT_BG
        step_data = self._try_parse_json_from_step(session, "build_model") or {}

        if "Comparable Companies" in model_type:
            # ── Fetch real data directly from market services ────────
            comp_data: Dict[str, List] = {}
            try:
                comp_data = self._fetch_comp_data(tickers)
                logger.info(f"[Workbench] Fetched comp data for {tickers}: {len(comp_data)} metrics")
            except Exception as e:
                logger.error(f"[Workbench] Direct comp data fetch failed: {e}")

            # ── Comp table ───────────────────────────────────────────
            ws = wb.create_sheet(title="Comp Table")
            ws.column_dimensions["A"].width = 28
            metrics = [
                ("-- VALUATION --", True),
                ("Market Cap (INR Cr)", False), ("Enterprise Value (INR Cr)", False),
                ("P/E (x)", False), ("P/B (x)", False), ("EV/EBITDA (x)", False),
                ("EV/Sales (x)", False), ("Dividend Yield (%)", False),
                ("", False),
                ("-- PROFITABILITY --", True),
                ("Revenue (INR Cr)", False), ("EBITDA (INR Cr)", False),
                ("PAT (INR Cr)", False), ("EBITDA Margin (%)", False),
                ("PAT Margin (%)", False), ("ROE (%)", False), ("ROCE (%)", False),
                ("", False),
                ("-- GROWTH & LEVERAGE --", True),
                ("Revenue Growth YoY (%)", False), ("PAT Growth YoY (%)", False),
                ("Debt / Equity (x)", False), ("Interest Coverage (x)", False),
                ("", False),
                ("-- SHAREHOLDING --", True),
                ("Promoter %", False), ("Institutional % (FII+DII)", False),
            ]

            # Header row with ticker names
            hc = ws.cell(row=1, column=1, value="Metric")
            hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
            hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            for ci, tk in enumerate(tickers, start=2):
                ws.column_dimensions[get_column_letter(ci)].width = 16
                c = ws.cell(row=1, column=ci, value=tk.upper())
                c.font = Font(bold=True, color=self._HEADER_FG, size=10)
                c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
                c.alignment = Alignment(horizontal="center")
            # Median column
            med_col = len(tickers) + 2
            ws.column_dimensions[get_column_letter(med_col)].width = 14
            mc = ws.cell(row=1, column=med_col, value="Median")
            mc.font = Font(bold=True, color=self._HEADER_FG, size=10)
            mc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            mc.alignment = Alignment(horizontal="center")

            import statistics
            for ri, (label, is_sect) in enumerate(metrics, start=2):
                lc = ws.cell(row=ri, column=1, value=label)
                if is_sect:
                    self._excel_section_header(ws, ri, label, cols=med_col)
                elif label:
                    lc.font = Font(size=10)
                    bg = G if any(k in label for k in ("ROE", "ROCE", "P/E", "EV/EBITDA", "Market Cap")) else B

                    # Get values: prefer direct-fetched data, fall back to agent JSON
                    values = comp_data.get(label, [])
                    if not values:
                        agent_row = step_data.get(label)
                        if isinstance(agent_row, list):
                            values = agent_row

                    # Write ticker columns
                    for ci in range(2, 2 + len(tickers)):
                        dc = ws.cell(row=ri, column=ci)
                        dc.fill = PatternFill("solid", fgColor=bg)
                        dc.alignment = Alignment(horizontal="right")
                        tk_idx = ci - 2
                        if tk_idx < len(values) and values[tk_idx] is not None:
                            dc.value = values[tk_idx]
                            dc.number_format = '#,##0.00'

                    # Compute and write median
                    numeric_vals = [v for v in values if isinstance(v, (int, float))]
                    median_val = None
                    if numeric_vals:
                        try:
                            median_val = statistics.median(numeric_vals)
                        except Exception:
                            median_val = sorted(numeric_vals)[len(numeric_vals) // 2]

                    mdc = ws.cell(row=ri, column=med_col)
                    mdc.fill = PatternFill("solid", fgColor=G)
                    mdc.alignment = Alignment(horizontal="right")
                    if median_val is not None:
                        mdc.value = round(median_val, 2)
                        mdc.number_format = '#,##0.00'

            note_r = len(metrics) + 3
            src_note = ws.cell(row=note_r, column=1, value=(
                "Source: NSE/BSE filings via yfinance | Currency: INR Crores | "
                f"Data fetched: {datetime.utcnow().strftime('%d-%b-%Y %H:%M UTC')}"
            ))
            src_note.font = Font(italic=True, color="6B7280", size=9)

        elif "3-Statement" in model_type:
            self._build_three_statement_sheets(wb, session, step_data)
        else:
            # Default: DCF template — reuse research report logic
            return self._excel_research_report(session)

        self._excel_step_output_sheets(wb, session)
        return self._excel_save(wb)

    # ── 3. Financial Modeling (3-Statement) ──────────────────────────

    def _excel_financial_modeling(self, session: WorkflowSession) -> bytes:
        """3-statement model: Income Statement, Balance Sheet, Cash Flow sheets."""
        import openpyxl

        workflow = self.get_workflow(session.workflow_id)
        title = workflow.title if workflow else "Financial Modeling"
        ticker = (session.inputs or {}).get("ticker", "COMPANY")

        wb = openpyxl.Workbook()
        self._excel_cover_sheet(wb, f"{title} - {ticker.upper()}", session)

        step_data = self._try_parse_json_from_step(session, "link_statements") or {}
        self._build_three_statement_sheets(wb, session, step_data)
        self._excel_step_output_sheets(wb, session)
        return self._excel_save(wb)

    def _build_three_statement_sheets(self, wb, session: WorkflowSession, step_data: Dict[str, Any]):
        """Add Income Statement, Balance Sheet, Cash Flow sheets to *wb*."""
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        YEARS = self._FY_YEARS
        B, G = self._BLUE_INPUT_BG, self._GREEN_OUTPUT_BG

        sheets_spec = {
            "Income Statement": [
                ("-- REVENUE --", True),
                ("Revenue from Operations", False, B),
                ("Other Income", False, B),
                ("Total Revenue", False, G),
                ("  YoY Growth %", False, ""),
                ("", False, ""),
                ("-- EXPENSES --", True),
                ("Cost of Materials", False, B),
                ("Employee Benefit Expense", False, B),
                ("Other Expenses", False, B),
                ("Total Expenses", False, ""),
                ("", False, ""),
                ("-- PROFITABILITY --", True),
                ("EBITDA", False, G), ("  EBITDA Margin %", False, G),
                ("Depreciation & Amortisation", False, B),
                ("EBIT", False, ""), ("Finance Cost", False, B),
                ("PBT", False, ""), ("Tax Expense @ 25.17%", False, ""),
                ("PAT", False, G), ("  PAT Margin %", False, G),
                ("EPS (INR)", False, G),
            ],
            "Balance Sheet": [
                ("-- EQUITY & LIABILITIES --", True),
                ("Share Capital", False, B),
                ("Reserves & Surplus", False, ""),
                ("Total Shareholders' Equity", False, G),
                ("Long-term Borrowings", False, B),
                ("Short-term Borrowings", False, B),
                ("Total Debt", False, G),
                ("Other Non-current Liabilities", False, ""),
                ("Trade Payables", False, ""),
                ("Other Current Liabilities", False, ""),
                ("Total Liabilities", False, G),
                ("", False, ""),
                ("-- ASSETS --", True),
                ("Net Block (Fixed Assets)", False, B),
                ("CWIP", False, B),
                ("Goodwill & Intangibles", False, ""),
                ("Investments", False, ""),
                ("Inventories", False, ""),
                ("Trade Receivables", False, ""),
                ("Cash & Equivalents", False, G),
                ("Other Current Assets", False, ""),
                ("Total Assets", False, G),
                ("", False, ""),
                ("-- BALANCE CHECK --", True),
                ("Assets - Liabilities", False, G),
            ],
            "Cash Flow": [
                ("-- CFO --", True),
                ("PAT", False, ""),
                ("Depreciation (add back)", False, ""),
                ("Working Capital Changes", False, B),
                ("Tax Paid", False, ""),
                ("Cash from Operations", False, G),
                ("", False, ""),
                ("-- CFI --", True),
                ("Capex", False, B),
                ("Acquisitions / Investments", False, B),
                ("Sale of Assets / Investments", False, B),
                ("Cash from Investing", False, G),
                ("", False, ""),
                ("-- CFF --", True),
                ("Borrowings (net)", False, B),
                ("Equity Raised / (Buyback)", False, B),
                ("Dividends Paid", False, B),
                ("Cash from Financing", False, G),
                ("", False, ""),
                ("-- SUMMARY --", True),
                ("Net Change in Cash", False, G),
                ("Opening Cash", False, ""),
                ("Closing Cash", False, G),
                ("Free Cash Flow (CFO - Capex)", False, G),
            ],
        }

        for sheet_title, rows in sheets_spec.items():
            ws = wb.create_sheet(title=sheet_title)
            ws.column_dimensions["A"].width = 36
            for ci in range(2, len(YEARS) + 2):
                ws.column_dimensions[get_column_letter(ci)].width = 13

            # Header
            hc = ws.cell(row=1, column=1, value=f"{sheet_title} (INR Crores)")
            hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
            hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            for ci, yr in enumerate(YEARS, start=2):
                c = ws.cell(row=1, column=ci, value=yr)
                c.font = Font(bold=True, color=self._HEADER_FG, size=10)
                c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
                c.alignment = Alignment(horizontal="center")

            for ri, row_spec in enumerate(rows, start=2):
                label = row_spec[0]
                is_sect = row_spec[1]
                bg = row_spec[2] if len(row_spec) > 2 else ""
                lc = ws.cell(row=ri, column=1, value=label)
                if is_sect:
                    self._excel_section_header(ws, ri, label, cols=len(YEARS) + 1)
                elif label:
                    lc.font = Font(size=10)
                    row_data = step_data.get(label) if step_data else None
                    for ci in range(2, len(YEARS) + 2):
                        dc = ws.cell(row=ri, column=ci)
                        if bg:
                            dc.fill = PatternFill("solid", fgColor=bg)
                        dc.alignment = Alignment(horizontal="right")
                        if isinstance(row_data, list) and (ci - 2) < len(row_data):
                            dc.value = row_data[ci - 2]
                            dc.number_format = '#,##0'

    # ── 4. Portfolio to Presentation ─────────────────────────────────

    def _excel_portfolio(self, session: WorkflowSession) -> bytes:
        """Portfolio Summary: Holdings Overview, Performance Summary, Sector Allocation."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        self._excel_cover_sheet(wb, "Portfolio Summary", session)

        B, G = self._BLUE_INPUT_BG, self._GREEN_OUTPUT_BG
        step_data = self._try_parse_json_from_step(session, "build_output") or \
                    self._try_parse_json_from_step(session, "run_analysis") or {}
        holdings = step_data.get("holdings", [])

        # ── Holdings Overview ────────────────────────────────────────
        ws = wb.create_sheet(title="Holdings Overview")
        cols = ["Ticker", "Company Name", "Qty", "Avg Cost (INR)", "CMP (INR)",
                "Value (INR Cr)", "P&L (INR)", "P&L %", "Weight %", "Sector"]
        for ci, hdr in enumerate(cols, start=1):
            ws.column_dimensions[get_column_letter(ci)].width = 16
            c = ws.cell(row=1, column=ci, value=hdr)
            c.font = Font(bold=True, color=self._HEADER_FG, size=10)
            c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            c.alignment = Alignment(horizontal="center")

        for ri, h in enumerate(holdings, start=2):
            for ci, key in enumerate(["ticker", "company", "qty", "avg_cost", "cmp",
                                       "value", "pnl", "pnl_pct", "weight", "sector"], start=1):
                dc = ws.cell(row=ri, column=ci, value=h.get(key, ""))
                dc.alignment = Alignment(horizontal="right" if ci >= 3 else "left")
                if key in ("pnl", "pnl_pct", "value"):
                    dc.fill = PatternFill("solid", fgColor=G)

        # Placeholder rows if no data
        if not holdings:
            for ri in range(2, 12):
                for ci in range(1, len(cols) + 1):
                    dc = ws.cell(row=ri, column=ci)
                    dc.fill = PatternFill("solid", fgColor=B if ci <= 5 else G)
                    dc.alignment = Alignment(horizontal="right")

        # ── Performance Summary ──────────────────────────────────────
        ws2 = wb.create_sheet(title="Performance Summary")
        ws2.column_dimensions["A"].width = 32
        ws2.column_dimensions["B"].width = 20
        perf_metrics = [
            ("Total Portfolio Value (INR Cr)", G),
            ("Total Invested (INR Cr)", B),
            ("Unrealised P&L (INR)", G),
            ("Unrealised P&L %", G),
            ("XIRR / Annualised Return %", G),
            ("Benchmark (NIFTY50) Return %", B),
            ("Alpha vs NIFTY50 %", G),
            ("No. of Holdings", ""),
            ("Top Gainer", G),
            ("Top Loser", ""),
            ("Largest Holding (by weight)", ""),
        ]
        hc = ws2.cell(row=1, column=1, value="Performance Metric")
        hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        vc = ws2.cell(row=1, column=2, value="Value")
        vc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        vc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        for ri, (label, bg) in enumerate(perf_metrics, start=2):
            ws2.cell(row=ri, column=1, value=label).font = Font(size=10)
            dc = ws2.cell(row=ri, column=2)
            dc.alignment = Alignment(horizontal="right")
            if bg:
                dc.fill = PatternFill("solid", fgColor=bg)
            pval = step_data.get(label)
            if pval is not None:
                dc.value = pval

        # ── Sector Allocation ────────────────────────────────────────
        ws3 = wb.create_sheet(title="Sector Allocation")
        ws3.column_dimensions["A"].width = 28
        ws3.column_dimensions["B"].width = 16
        ws3.column_dimensions["C"].width = 16
        for ci, hdr in enumerate(["Sector", "Value (INR Cr)", "Weight %"], start=1):
            c = ws3.cell(row=1, column=ci, value=hdr)
            c.font = Font(bold=True, color=self._HEADER_FG, size=10)
            c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            c.alignment = Alignment(horizontal="center")

        sectors = step_data.get("sectors", [])
        for ri, s in enumerate(sectors, start=2):
            ws3.cell(row=ri, column=1, value=s.get("sector", ""))
            dc = ws3.cell(row=ri, column=2, value=s.get("value", ""))
            dc.number_format = '#,##0'
            ws3.cell(row=ri, column=3, value=s.get("weight", ""))
        if not sectors:
            placeholder_sectors = [
                "Banking & Finance", "IT / Technology", "FMCG",
                "Pharma / Healthcare", "Auto", "Energy / Oil & Gas",
                "Metals & Mining", "Infra / Capital Goods", "Others",
            ]
            for ri, sec in enumerate(placeholder_sectors, start=2):
                ws3.cell(row=ri, column=1, value=sec)
                ws3.cell(row=ri, column=2).fill = PatternFill("solid", fgColor=B)
                ws3.cell(row=ri, column=3).fill = PatternFill("solid", fgColor=G)

        self._excel_step_output_sheets(wb, session)
        return self._excel_save(wb)

    # ── 5. Deal Materials ────────────────────────────────────────────

    def _excel_deal_materials(self, session: WorkflowSession) -> bytes:
        """Deal Summary: Company Profile, Financial Summary, Shareholding, Transaction."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        company = (session.inputs or {}).get("company", "COMPANY")
        wb = openpyxl.Workbook()
        self._excel_cover_sheet(wb, f"Deal Materials - {company.upper()}", session)

        B, G = self._BLUE_INPUT_BG, self._GREEN_OUTPUT_BG
        step_data = self._try_parse_json_from_step(session, "generate_document") or \
                    self._try_parse_json_from_step(session, "structure_narrative") or {}

        # ── Company Profile ──────────────────────────────────────────
        ws = wb.create_sheet(title="Company Profile")
        ws.column_dimensions["A"].width = 32
        ws.column_dimensions["B"].width = 36
        profile_rows = [
            "Company Name", "NSE / BSE Ticker", "Sector", "Sub-sector",
            "Market Cap (INR Cr)", "Enterprise Value (INR Cr)",
            "CMP (INR)", "52-Week High / Low",
            "Promoter Holding %", "Year of Incorporation",
            "Headquarters", "Key Management",
            "Credit Rating", "Index Membership",
        ]
        hc = ws.cell(row=1, column=1, value="Company Profile")
        hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        ws.cell(row=1, column=2).fill = PatternFill("solid", fgColor=self._HEADER_BG)
        profile_data = step_data.get("profile", {})
        for ri, label in enumerate(profile_rows, start=2):
            ws.cell(row=ri, column=1, value=label).font = Font(bold=True, size=10)
            dc = ws.cell(row=ri, column=2, value=profile_data.get(label, ""))
            dc.fill = PatternFill("solid", fgColor=B)

        # ── Financial Summary ────────────────────────────────────────
        YEARS = self._FY_YEARS[-5:]  # last 5 years
        ws2 = wb.create_sheet(title="Financial Summary")
        ws2.column_dimensions["A"].width = 32
        for ci in range(2, len(YEARS) + 2):
            ws2.column_dimensions[get_column_letter(ci)].width = 14

        hc = ws2.cell(row=1, column=1, value="Financials (INR Cr)")
        hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        for ci, yr in enumerate(YEARS, start=2):
            c = ws2.cell(row=1, column=ci, value=yr)
            c.font = Font(bold=True, color=self._HEADER_FG, size=10)
            c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            c.alignment = Alignment(horizontal="center")

        fin_rows = [
            ("Revenue", B), ("Revenue Growth %", ""), ("EBITDA", G),
            ("EBITDA Margin %", G), ("PAT", G), ("PAT Margin %", G),
            ("EPS (INR)", G), ("", ""),
            ("Total Debt", B), ("Cash & Equivalents", ""),
            ("Net Debt", G), ("Debt / Equity (x)", ""),
            ("", ""),
            ("ROE (%)", G), ("ROCE (%)", G),
            ("P/E (x)", G), ("EV/EBITDA (x)", G),
        ]
        financials = step_data.get("financials", {})
        for ri, (label, bg) in enumerate(fin_rows, start=2):
            ws2.cell(row=ri, column=1, value=label).font = Font(size=10)
            row_data = financials.get(label) if financials else None
            for ci in range(2, len(YEARS) + 2):
                dc = ws2.cell(row=ri, column=ci)
                if bg:
                    dc.fill = PatternFill("solid", fgColor=bg)
                dc.alignment = Alignment(horizontal="right")
                if isinstance(row_data, list) and (ci - 2) < len(row_data):
                    dc.value = row_data[ci - 2]
                    dc.number_format = '#,##0'

        # ── Shareholding Pattern ─────────────────────────────────────
        ws3 = wb.create_sheet(title="Shareholding Pattern")
        ws3.column_dimensions["A"].width = 28
        quarters = ["Dec-24", "Sep-24", "Jun-24", "Mar-24"]
        for ci in range(2, len(quarters) + 2):
            ws3.column_dimensions[get_column_letter(ci)].width = 14

        hc = ws3.cell(row=1, column=1, value="Category")
        hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        for ci, q in enumerate(quarters, start=2):
            c = ws3.cell(row=1, column=ci, value=q)
            c.font = Font(bold=True, color=self._HEADER_FG, size=10)
            c.fill = PatternFill("solid", fgColor=self._HEADER_BG)
            c.alignment = Alignment(horizontal="center")

        sh_rows = [
            "Promoter & Promoter Group", "FII / FPI", "DII (MF + Insurance)",
            "Retail / HNI / Others", "Total",
        ]
        sh_data = step_data.get("shareholding", {})
        for ri, label in enumerate(sh_rows, start=2):
            ws3.cell(row=ri, column=1, value=label).font = Font(size=10)
            row_d = sh_data.get(label) if sh_data else None
            for ci in range(2, len(quarters) + 2):
                dc = ws3.cell(row=ri, column=ci)
                dc.fill = PatternFill("solid", fgColor=G if label == "Total" else B)
                dc.alignment = Alignment(horizontal="right")
                if isinstance(row_d, list) and (ci - 2) < len(row_d):
                    dc.value = row_d[ci - 2]

        # ── Transaction Summary ──────────────────────────────────────
        ws4 = wb.create_sheet(title="Transaction Summary")
        ws4.column_dimensions["A"].width = 32
        ws4.column_dimensions["B"].width = 36
        txn_rows = [
            "Transaction Type", "Target Company", "Acquirer / Investor",
            "Stake % Involved", "Transaction Value (INR Cr)",
            "Valuation Implied (EV/EBITDA)", "Valuation Implied (P/E)",
            "Date / Expected Timeline", "Regulatory Approvals Required",
            "SEBI / CCI Status", "Key Conditions",
        ]
        hc = ws4.cell(row=1, column=1, value="Transaction Summary")
        hc.font = Font(bold=True, color=self._HEADER_FG, size=10)
        hc.fill = PatternFill("solid", fgColor=self._HEADER_BG)
        ws4.cell(row=1, column=2).fill = PatternFill("solid", fgColor=self._HEADER_BG)
        txn_data = step_data.get("transaction", {})
        for ri, label in enumerate(txn_rows, start=2):
            ws4.cell(row=ri, column=1, value=label).font = Font(bold=True, size=10)
            dc = ws4.cell(row=ri, column=2, value=txn_data.get(label, ""))
            dc.fill = PatternFill("solid", fgColor=B)

        self._excel_step_output_sheets(wb, session)
        return self._excel_save(wb)


    def _generate_pptx_bytes(self, session: WorkflowSession) -> bytes:
        """Generate a professional PowerPoint presentation from the workflow session."""
        # Try structured approach for deal materials / portfolio presentations
        if session.workflow_id in ("deal_materials", "portfolio_to_presentation"):
            try:
                return self._pptx_structured(session)
            except Exception as e:
                logger.warning(f"Structured PPTX failed, falling back: {e}")
        return self._pptx_generic(session)

    # ── Shared PPTX helpers ──────────────────────────────────────────

    @staticmethod
    def _pptx_imports():
        """Import python-pptx (raises ValueError when missing)."""
        try:
            from pptx import Presentation
            from pptx.util import Inches, Pt, Emu
            from pptx.dml.color import RGBColor
            from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
        except ImportError:
            raise ValueError(
                "PowerPoint generation requires python-pptx. "
                "Install with: pip install python-pptx"
            )
        return Presentation, Inches, Pt, Emu, RGBColor, PP_ALIGN, MSO_ANCHOR

    @staticmethod
    def _pptx_colors(RGBColor):
        BRAND_GREEN = RGBColor(0x10, 0xB9, 0x81)
        DARK_NAVY = RGBColor(0x1E, 0x3A, 0x5F)
        WHITE = RGBColor(0xFF, 0xFF, 0xFF)
        LIGHT_TEXT = RGBColor(0xA0, 0xAE, 0xC0)
        BODY_TEXT = RGBColor(0x37, 0x41, 0x51)
        return BRAND_GREEN, DARK_NAVY, WHITE, LIGHT_TEXT, BODY_TEXT

    def _pptx_new_presentation(self, Presentation, Inches):
        """Create a blank widescreen presentation."""
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)
        return prs

    def _pptx_add_title_slide(
        self, prs, session, Inches, Pt, RGBColor, PP_ALIGN,
        *, title_override=None, subtitle_override=None,
    ):
        """Add a dark-navy title slide with optional inputs."""
        BRAND_GREEN, DARK_NAVY, WHITE, LIGHT_TEXT, _ = self._pptx_colors(RGBColor)
        workflow = self.get_workflow(session.workflow_id)
        title = title_override or (workflow.title if workflow else "Clarity Workbench Presentation")

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = DARK_NAVY

        txBox = slide.shapes.add_textbox(Inches(1), Inches(2.2), Inches(11.333), Inches(1.5))
        tf = txBox.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(40)
        p.font.bold = True
        p.font.color.rgb = WHITE
        p.alignment = PP_ALIGN.CENTER

        subtitle = subtitle_override or (
            f"Generated {datetime.utcnow().strftime('%d %B %Y')}  |  Clarity Workbench"
        )
        txBox2 = slide.shapes.add_textbox(Inches(1), Inches(3.8), Inches(11.333), Inches(0.8))
        tf2 = txBox2.text_frame
        tf2.word_wrap = True
        p2 = tf2.paragraphs[0]
        p2.text = subtitle
        p2.font.size = Pt(16)
        p2.font.color.rgb = LIGHT_TEXT
        p2.alignment = PP_ALIGN.CENTER

        if session.inputs:
            txBox3 = slide.shapes.add_textbox(Inches(2), Inches(4.8), Inches(9.333), Inches(1.5))
            tf3 = txBox3.text_frame
            tf3.word_wrap = True
            for k, v in session.inputs.items():
                p3 = tf3.add_paragraph()
                run_key = p3.add_run()
                run_key.text = f"{k}: "
                run_key.font.bold = True
                run_key.font.size = Pt(14)
                run_key.font.color.rgb = BRAND_GREEN
                run_val = p3.add_run()
                run_val.text = str(v)
                run_val.font.size = Pt(14)
                run_val.font.color.rgb = WHITE
                p3.alignment = PP_ALIGN.CENTER

        return slide

    def _pptx_add_accent_bar(self, slide, prs, Inches, RGBColor):
        """Add a thin green accent bar at the top of a slide."""
        BRAND_GREEN = RGBColor(0x10, 0xB9, 0x81)
        shape = slide.shapes.add_shape(
            1, Inches(0), Inches(0), prs.slide_width, Inches(0.08),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = BRAND_GREEN
        shape.line.fill.background()

    def _pptx_add_disclaimer_slide(self, prs, Inches, Pt, RGBColor, PP_ALIGN):
        """Add a SEBI disclaimer slide (dark-navy background)."""
        _, DARK_NAVY, WHITE, LIGHT_TEXT, _ = self._pptx_colors(RGBColor)
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = DARK_NAVY

        txD = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(11.333), Inches(1))
        tfD = txD.text_frame
        pD = tfD.paragraphs[0]
        pD.text = "Important Disclosures & Disclaimer"
        pD.font.size = Pt(24)
        pD.font.bold = True
        pD.font.color.rgb = WHITE
        pD.alignment = PP_ALIGN.CENTER

        disclaimer = (
            "This presentation has been prepared by Clarity for informational and educational purposes only. "
            "It is not intended to be and should not be construed as investment advice, a solicitation, "
            "an offer to buy or sell, or a recommendation of any security. "
            "This report is subject to the provisions of SEBI (Research Analyst) Regulations, 2014. "
            "Financial data is sourced from NSE/BSE filings, Screener.in, and Moneycontrol. "
            "Past performance is not a reliable indicator of future results. "
            "All amounts in Indian Rupees (INR) unless stated otherwise."
        )
        txDisc = slide.shapes.add_textbox(Inches(1.5), Inches(2.5), Inches(10.333), Inches(4))
        tfDisc = txDisc.text_frame
        tfDisc.word_wrap = True
        pDisc = tfDisc.paragraphs[0]
        pDisc.text = disclaimer
        pDisc.font.size = Pt(12)
        pDisc.font.color.rgb = LIGHT_TEXT
        pDisc.alignment = PP_ALIGN.LEFT

    @staticmethod
    def _pptx_extract_json(text: str) -> Optional[dict]:
        """Try to extract a JSON object from agent output text.

        Looks for ```json fenced blocks first, then bare { ... }.
        Returns the parsed dict or None.
        """
        # Fenced code-block
        m = re.search(r'```json\s*\n(.*?)\n\s*```', text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except (json.JSONDecodeError, ValueError):
                pass
        # Bare JSON object
        m = re.search(r'\{[\s\S]{20,}\}', text)
        if m:
            try:
                return json.loads(m.group(0))
            except (json.JSONDecodeError, ValueError):
                pass
        return None

    @staticmethod
    def _pptx_clean_text(text: str) -> str:
        """Strip JSON fenced blocks and internal STEP headers from display text."""
        cleaned = re.sub(r'```json\s*\n.*?\n\s*```', '', text, flags=re.DOTALL)
        cleaned = re.sub(r'^(?:STEP\s*\d+[:\s].*|={3,}|-{3,})$', '', cleaned, flags=re.MULTILINE)
        # Collapse multiple blank lines
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        return cleaned.strip()

    # ── Structured PPTX (deal_materials / portfolio_to_presentation) ─

    def _pptx_structured(self, session: WorkflowSession) -> bytes:
        """Build a structured presentation from JSON sections in step output."""
        Presentation, Inches, Pt, Emu, RGBColor, PP_ALIGN, MSO_ANCHOR = self._pptx_imports()
        BRAND_GREEN, DARK_NAVY, WHITE, LIGHT_TEXT, BODY_TEXT = self._pptx_colors(RGBColor)

        # Find the primary content step output containing JSON
        workflow = self.get_workflow(session.workflow_id)
        content_step_ids = {
            "deal_materials": "generate_document",
            "portfolio_to_presentation": "build_output",
        }
        target_step = content_step_ids.get(session.workflow_id)

        data = None
        # Try the target step first, then fall back to any step with JSON
        step_ids_to_try = []
        if target_step:
            step_ids_to_try.append(target_step)
        if workflow:
            step_ids_to_try.extend(
                s.id for s in reversed(workflow.steps) if s.id != target_step
            )

        raw_text = ""
        for sid in step_ids_to_try:
            out = (session.outputs or {}).get(sid)
            resp = (out.get("response") if isinstance(out, dict) else None) or ""
            if not resp:
                continue
            raw_text = resp
            data = self._pptx_extract_json(resp)
            if data and isinstance(data.get("sections"), list):
                break
            data = None

        if not data or not isinstance(data.get("sections"), list):
            raise ValueError("No structured JSON with 'sections' found in step outputs")

        sections = data["sections"]

        # Derive company/ticker from inputs or JSON
        company = (
            data.get("company")
            or data.get("title")
            or (session.inputs or {}).get("company", "")
            or ""
        )
        ticker = (session.inputs or {}).get("ticker", "")
        material_type = (session.inputs or {}).get("material_type", "Investor Presentation")
        pres_title = f"{company} — {material_type}" if company else material_type

        prs = self._pptx_new_presentation(Presentation, Inches)

        # ── Title slide ──────────────────────────────────────────
        subtitle = f"{ticker}  |  {datetime.utcnow().strftime('%d %B %Y')}  |  Clarity Workbench"
        self._pptx_add_title_slide(
            prs, session, Inches, Pt, RGBColor, PP_ALIGN,
            title_override=pres_title,
            subtitle_override=subtitle,
        )

        # ── Key Metrics slide (if data provides metrics) ─────────
        metrics = data.get("metrics") or data.get("key_metrics")
        if isinstance(metrics, dict) and metrics:
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            self._pptx_add_accent_bar(slide, prs, Inches, RGBColor)

            txTitle = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.733), Inches(0.7))
            pT = txTitle.text_frame.paragraphs[0]
            pT.text = "Key Metrics"
            pT.font.size = Pt(28)
            pT.font.bold = True
            pT.font.color.rgb = DARK_NAVY

            items = list(metrics.items())[:8]  # max 8 metric boxes
            cols = min(len(items), 4)
            rows = (len(items) + cols - 1) // cols
            box_w = 2.6
            box_h = 1.4
            gap_x = 0.3
            gap_y = 0.3
            start_x = (13.333 - (cols * box_w + (cols - 1) * gap_x)) / 2
            start_y = 1.5

            for idx, (label, value) in enumerate(items):
                r, c = divmod(idx, cols)
                x = start_x + c * (box_w + gap_x)
                y = start_y + r * (box_h + gap_y)

                box = slide.shapes.add_shape(
                    1, Inches(x), Inches(y), Inches(box_w), Inches(box_h),
                )
                box.fill.solid()
                box.fill.fore_color.rgb = RGBColor(0xF0, 0xFD, 0xF4)
                box.line.color.rgb = BRAND_GREEN
                box.line.width = Pt(1)

                # Value
                txV = slide.shapes.add_textbox(
                    Inches(x + 0.15), Inches(y + 0.15),
                    Inches(box_w - 0.3), Inches(0.7),
                )
                pV = txV.text_frame.paragraphs[0]
                pV.text = str(value)
                pV.font.size = Pt(22)
                pV.font.bold = True
                pV.font.color.rgb = DARK_NAVY
                pV.alignment = PP_ALIGN.CENTER

                # Label
                txL = slide.shapes.add_textbox(
                    Inches(x + 0.15), Inches(y + 0.8),
                    Inches(box_w - 0.3), Inches(0.45),
                )
                pL = txL.text_frame.paragraphs[0]
                pL.text = str(label)
                pL.font.size = Pt(11)
                pL.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
                pL.alignment = PP_ALIGN.CENTER

        # ── Per-section slides ───────────────────────────────────
        for section in sections:
            sec_title = section.get("title") or section.get("heading") or "Section"
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            self._pptx_add_accent_bar(slide, prs, Inches, RGBColor)

            txTitle = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.733), Inches(0.7))
            pT = txTitle.text_frame.paragraphs[0]
            pT.text = sec_title
            pT.font.size = Pt(28)
            pT.font.bold = True
            pT.font.color.rgb = DARK_NAVY

            # ─ Bullets ─
            bullets = section.get("bullets")
            if isinstance(bullets, list) and bullets:
                txBody = slide.shapes.add_textbox(
                    Inches(1.0), Inches(1.4), Inches(11.333), Inches(5.5),
                )
                tfBody = txBody.text_frame
                tfBody.word_wrap = True
                for bi, bullet in enumerate(bullets):
                    p = tfBody.paragraphs[0] if bi == 0 else tfBody.add_paragraph()
                    p.text = f"\u2022  {bullet}"
                    p.font.size = Pt(14)
                    p.font.color.rgb = BODY_TEXT
                    p.space_before = Pt(6)
                continue

            # ─ Table ─
            table_data = section.get("table")
            if isinstance(table_data, list) and len(table_data) >= 2:
                rows_count = min(len(table_data), 15)
                cols_count = len(table_data[0]) if isinstance(table_data[0], list) else 1
                tbl_shape = slide.shapes.add_table(
                    rows_count, cols_count,
                    Inches(0.8), Inches(1.4),
                    Inches(11.733), Inches(min(rows_count * 0.45, 5.5)),
                )
                tbl = tbl_shape.table
                for ri, row_data in enumerate(table_data[:rows_count]):
                    cells = row_data if isinstance(row_data, list) else [row_data]
                    for ci, cell_val in enumerate(cells[:cols_count]):
                        cell = tbl.cell(ri, ci)
                        cell.text = str(cell_val)
                        for paragraph in cell.text_frame.paragraphs:
                            paragraph.font.size = Pt(10)
                            paragraph.font.color.rgb = BODY_TEXT
                            if ri == 0:
                                paragraph.font.bold = True
                                paragraph.font.color.rgb = DARK_NAVY
                continue

            # ─ Content (plain text) ─
            content = section.get("content") or ""
            if content:
                txBody = slide.shapes.add_textbox(
                    Inches(1.0), Inches(1.4), Inches(11.333), Inches(5.5),
                )
                tfBody = txBody.text_frame
                tfBody.word_wrap = True
                lines = str(content).split("\n")
                for li, line in enumerate(lines[:20]):
                    p = tfBody.paragraphs[0] if li == 0 else tfBody.add_paragraph()
                    line_stripped = line.strip()
                    if line_stripped.startswith(("- ", "* ", "\u2022 ")):
                        cleaned = line_stripped.lstrip('-*\u2022 ').strip()
                        p.text = f"\u2022  {cleaned}"
                    else:
                        p.text = line_stripped
                    p.font.size = Pt(12)
                    p.font.color.rgb = BODY_TEXT

        # ── Disclaimer slide ─────────────────────────────────────
        self._pptx_add_disclaimer_slide(prs, Inches, Pt, RGBColor, PP_ALIGN)

        buffer = io.BytesIO()
        prs.save(buffer)
        return buffer.getvalue()

    # ── Generic PPTX (all other workflows) ───────────────────────

    def _pptx_generic(self, session: WorkflowSession) -> bytes:
        """Generate a text-based PPTX with cleaned-up content (generic fallback)."""
        Presentation, Inches, Pt, Emu, RGBColor, PP_ALIGN, MSO_ANCHOR = self._pptx_imports()
        BRAND_GREEN, DARK_NAVY, WHITE, LIGHT_TEXT, BODY_TEXT = self._pptx_colors(RGBColor)

        workflow = self.get_workflow(session.workflow_id)
        prs = self._pptx_new_presentation(Presentation, Inches)

        # ── Title slide ──────────────────────────────────────────
        self._pptx_add_title_slide(prs, session, Inches, Pt, RGBColor, PP_ALIGN)

        # ── Content slides (one per step) ────────────────────────
        MAX_LINES_PER_SLIDE = 20
        steps = workflow.steps if workflow else []
        for i, step_def in enumerate(steps):
            out = session.outputs.get(step_def.id) if session.outputs else None
            response = (out.get("response") if isinstance(out, dict) else None) or ""
            if not response:
                continue

            # Clean the text: strip JSON blocks and STEP headers
            response = self._pptx_clean_text(response)
            if not response:
                continue

            content_lines = [ln for ln in response.split("\n") if ln.strip()]
            chunks = [
                content_lines[j:j + MAX_LINES_PER_SLIDE]
                for j in range(0, len(content_lines), MAX_LINES_PER_SLIDE)
            ]

            for chunk_idx, chunk in enumerate(chunks):
                slide = prs.slides.add_slide(prs.slide_layouts[6])
                self._pptx_add_accent_bar(slide, prs, Inches, RGBColor)

                # Step title
                suffix = " (cont.)" if chunk_idx > 0 else ""
                txTitle = slide.shapes.add_textbox(
                    Inches(0.8), Inches(0.4), Inches(11.733), Inches(0.7),
                )
                pTitle = txTitle.text_frame.paragraphs[0]
                pTitle.text = f"{i + 1}. {step_def.title}{suffix}"
                pTitle.font.size = Pt(24)
                pTitle.font.bold = True
                pTitle.font.color.rgb = DARK_NAVY

                txContent = slide.shapes.add_textbox(
                    Inches(0.8), Inches(1.3), Inches(11.733), Inches(5.8),
                )
                tfContent = txContent.text_frame
                tfContent.word_wrap = True

                for line_idx, line in enumerate(chunk):
                    line_stripped = line.strip()
                    if line_idx == 0:
                        p = tfContent.paragraphs[0]
                    else:
                        p = tfContent.add_paragraph()

                    if line_stripped.startswith(("### ", "## ", "# ")):
                        clean = line_stripped.lstrip("# ").strip()
                        p.text = clean
                        p.font.size = Pt(14)
                        p.font.bold = True
                        p.font.color.rgb = DARK_NAVY
                        p.space_before = Pt(8)
                    elif line_stripped.startswith(("- ", "* ", "\u2022 ")):
                        text = line_stripped.lstrip("-*\u2022 ").strip()
                        p.text = f"  \u2022  {text}"
                        p.font.size = Pt(11)
                        p.font.color.rgb = BODY_TEXT
                    elif line_stripped.startswith("**") and line_stripped.endswith("**"):
                        p.text = line_stripped.strip("*")
                        p.font.size = Pt(12)
                        p.font.bold = True
                        p.font.color.rgb = BODY_TEXT
                    elif line_stripped:
                        p.text = line_stripped
                        p.font.size = Pt(11)
                        p.font.color.rgb = BODY_TEXT

        # ── Disclaimer slide for research reports ────────────────
        if session.workflow_id in ("research_to_report", "deal_materials", "portfolio_to_presentation"):
            self._pptx_add_disclaimer_slide(prs, Inches, Pt, RGBColor, PP_ALIGN)

        buffer = io.BytesIO()
        prs.save(buffer)
        return buffer.getvalue()


    def _generate_markdown_bytes(self, session: WorkflowSession) -> bytes:
        """Generate a Markdown document from the workflow session."""
        workflow = self.get_workflow(session.workflow_id)
        title = workflow.title if workflow else "Workflow Report"

        lines: List[str] = []
        lines.append(f"# {title}")
        lines.append("")
        lines.append(f"*Generated {datetime.utcnow().strftime('%d %B %Y at %H:%M UTC')} | Clarity Workbench*")
        lines.append("")

        if session.inputs:
            lines.append("## Workflow Inputs")
            lines.append("")
            for k, v in session.inputs.items():
                lines.append(f"- **{k}**: {v}")
            lines.append("")
            lines.append("---")
            lines.append("")

        steps = workflow.steps if workflow else []
        for i, step_def in enumerate(steps):
            out = session.outputs.get(step_def.id) if session.outputs else None
            response = (out.get("response") if isinstance(out, dict) else None) or ""

            lines.append(f"## {i + 1}. {step_def.title}")
            lines.append("")
            if response:
                lines.append(response)
            else:
                lines.append("*(No output generated for this step.)*")
            lines.append("")
            lines.append("---")
            lines.append("")

        # Fallback if no workflow steps but outputs exist
        if not steps and session.outputs:
            for step_id, out in session.outputs.items():
                response = (out.get("response") if isinstance(out, dict) else None) or ""
                lines.append(f"## {step_id}")
                lines.append("")
                lines.append(response or "*(No output)*")
                lines.append("")
                lines.append("---")
                lines.append("")

        if session.workflow_id == "research_to_report":
            lines.append("## Important Disclosures & Disclaimer")
            lines.append("")
            lines.append(
                "This document has been prepared by Clarity for informational and educational purposes only. "
                "It is not intended to be and should not be construed as investment advice, a solicitation, "
                "an offer to buy or sell, or a recommendation of any security. "
                "This report is subject to the provisions of SEBI (Research Analyst) Regulations, 2014. "
                "Financial data is sourced from NSE/BSE filings, Screener.in, and Moneycontrol. "
                "Past performance is not a reliable indicator of future results. "
                "All amounts in Indian Rupees (INR) unless stated otherwise."
            )
            lines.append("")

        return "\n".join(lines).encode("utf-8")

    async def generate_output(
        self,
        session_id: str,
        output_format: OutputFormat,
    ) -> GenerateOutputResponse:
        """
        Generate a downloadable file from a completed session.
        Supports PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), and Markdown (.md).
        """
        session = self.get_session(session_id)
        if session is None:
            return GenerateOutputResponse(
                status="error",
                message="Session not found. It may have expired. Please start the workflow again.",
            )

        if session.status != SessionStatus.COMPLETED:
            return GenerateOutputResponse(
                status="error",
                message=f"Session is not completed (status={session.status.value}). Complete all steps first.",
            )

        logger.info(f"[Workbench] Generating {output_format.value} for session {session_id}")

        if output_format == OutputFormat.PDF:
            try:
                pdf_bytes = self._generate_pdf_bytes(session)
                download_token = _register_download_file(pdf_bytes, "pdf", session_id)
                return GenerateOutputResponse(
                    status="success",
                    download_url=f"/workbench/download/{download_token}",
                    message="PDF generated. Use the download link to save the file.",
                )
            except Exception as e:
                logger.exception(f"[Workbench] PDF generation failed: {e}")
                return GenerateOutputResponse(status="error", message=f"PDF generation failed: {e}")

        if output_format == OutputFormat.WORD:
            try:
                word_bytes = self._generate_word_bytes(session)
                download_token = _register_download_file(word_bytes, "word", session_id)
                workflow = self.get_workflow(session.workflow_id)
                wf_name = (workflow.title if workflow else "Report").replace(" ", "_")
                return GenerateOutputResponse(
                    status="success",
                    download_url=f"/workbench/download/{download_token}",
                    message=f"Word document generated: {wf_name}.docx. Use the download link to save.",
                )
            except Exception as e:
                logger.exception(f"[Workbench] Word generation failed: {e}")
                return GenerateOutputResponse(status="error", message=f"Word generation failed: {e}")

        if output_format == OutputFormat.EXCEL:
            try:
                excel_bytes = self._generate_excel_bytes(session)
                download_token = _register_download_file(excel_bytes, "excel", session_id)
                workflow = self.get_workflow(session.workflow_id)
                wf_name = (workflow.title if workflow else "Model").replace(" ", "_")
                return GenerateOutputResponse(
                    status="success",
                    download_url=f"/workbench/download/{download_token}",
                    message=(
                        f"Excel workbook generated: {wf_name}.xlsx. "
                        "Contains Financial Summary, DCF Model with India WACC, sensitivity table, and step outputs."
                    ),
                )
            except Exception as e:
                logger.exception(f"[Workbench] Excel generation failed: {e}")
                return GenerateOutputResponse(status="error", message=f"Excel generation failed: {e}")

        if output_format == OutputFormat.POWERPOINT:
            try:
                pptx_bytes = self._generate_pptx_bytes(session)
                download_token = _register_download_file(pptx_bytes, "powerpoint", session_id)
                workflow = self.get_workflow(session.workflow_id)
                wf_name = (workflow.title if workflow else "Presentation").replace(" ", "_")
                return GenerateOutputResponse(
                    status="success",
                    download_url=f"/workbench/download/{download_token}",
                    message=f"PowerPoint presentation generated: {wf_name}.pptx. Use the download link to save.",
                )
            except Exception as e:
                logger.exception(f"[Workbench] PowerPoint generation failed: {e}")
                return GenerateOutputResponse(status="error", message=f"PowerPoint generation failed: {e}")

        if output_format == OutputFormat.MARKDOWN:
            try:
                md_bytes = self._generate_markdown_bytes(session)
                download_token = _register_download_file(md_bytes, "markdown", session_id)
                workflow = self.get_workflow(session.workflow_id)
                wf_name = (workflow.title if workflow else "Report").replace(" ", "_")
                return GenerateOutputResponse(
                    status="success",
                    download_url=f"/workbench/download/{download_token}",
                    message=f"Markdown document generated: {wf_name}.md. Use the download link to save.",
                )
            except Exception as e:
                logger.exception(f"[Workbench] Markdown generation failed: {e}")
                return GenerateOutputResponse(status="error", message=f"Markdown generation failed: {e}")

        return GenerateOutputResponse(
            status="error",
            message=f"Output format '{output_format.value}' is not supported. Use PDF, Word, Excel, PowerPoint, or Markdown.",
        )


# ─── Download token store (temp files for PDF/download) ─────────────────────

_DOWNLOAD_DIR = Path("/tmp/clarity_workbench_downloads")
_DOWNLOAD_REGISTRY: Dict[str, tuple] = {}  # token -> (path, content_type, filename)


def _register_download_file(content: bytes, fmt: str, session_id: str) -> str:
    """Write content to a temp file, register token, return token."""
    _DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    token = str(uuid.uuid4())
    ext = {"pdf": "pdf", "word": "docx", "excel": "xlsx", "powerpoint": "pptx", "markdown": "md"}.get(fmt, "bin")
    path = _DOWNLOAD_DIR / f"{token}.{ext}"
    path.write_bytes(content)
    filename = f"Clarity_Workflow_{session_id[:8]}.{ext}"
    content_type = {
        "pdf": "application/pdf",
        "word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "powerpoint": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "markdown": "text/markdown",
    }.get(fmt, "application/octet-stream")
    _DOWNLOAD_REGISTRY[token] = (str(path), content_type, filename)
    return token


def get_download_path(token: str) -> Optional[tuple]:
    """Return (path, content_type, filename) for token, or None. Caller may delete file after send."""
    return _DOWNLOAD_REGISTRY.get(token)


def cleanup_old_downloads():
    """Remove expired entries and delete their files (e.g. older than 10 min)."""
    import time
    now = time.time()
    for t, (path, _, _) in list(_DOWNLOAD_REGISTRY.items()):
        try:
            p = Path(path)
            if p.exists() and (now - p.stat().st_mtime) > 600:
                p.unlink(missing_ok=True)
                del _DOWNLOAD_REGISTRY[t]
        except Exception:
            pass


workbench_service = WorkbenchService()
