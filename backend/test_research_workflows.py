"""
Test harness for all 5 research/workbench workflows.

Creates mock completed sessions (no LLM calls) and exports to every
supported format. Verifies the file is a valid OOXML/PDF/MD and dumps
quick stats so we can inspect quality.

Run:  cd backend && python test_research_workflows.py
"""

import asyncio
import io
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from models.workbench import (  # noqa: E402
    OutputFormat,
    SessionStatus,
    SessionStepState,
    WorkflowSession,
)
from services.workbench_service import (  # noqa: E402
    WORKFLOW_DEFINITIONS,
    workbench_service,
    get_download_path,
    _sessions as _workbench_sessions,
)

OUT_DIR = Path("/tmp/clarity_test_outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _mock_response(workflow_id: str, step_id: str, index: int) -> str:
    """Realistic markdown output for a step — mimics what the LLM would produce."""
    # Research report / analysis style content (rich markdown)
    common = f"""## {step_id.replace('_', ' ').title()}

**Summary**
This step synthesised data from NSE/BSE feeds, vault documents, and peer filings.
Key figures have been cross-checked against consensus and SEBI filings.

### Key Findings
- Revenue growth of 14.2% YoY driven by core segment expansion
- EBITDA margin improved 180bps to 24.3% (FY25 vs FY24)
- Free cash flow of ₹12,450 Cr, up 22% YoY
- Net debt/EBITDA at 0.8x — healthy balance sheet

### Financial Highlights
| Metric | FY24 | FY25 | YoY |
|--------|------|------|-----|
| Revenue (₹ Cr) | 45,230 | 51,650 | +14.2% |
| EBITDA (₹ Cr) | 10,180 | 12,555 | +23.3% |
| PAT (₹ Cr) | 6,120 | 7,845 | +28.2% |
| EPS (₹) | 45.2 | 57.9 | +28.1% |

### Risks
1. FII outflow risk if US 10Y yields spike above 5.0%
2. Rupee depreciation impacting import costs
3. Regulatory changes under SEBI (Research Analyst) Regulations

### Recommendation
Maintain **BUY** rating with target of ₹3,450 (14x FY26E EPS of ₹246).
Target implies 18% upside from current price of ₹2,920.
"""
    return common


def _build_completed_session(workflow_id: str) -> WorkflowSession:
    wf = workbench_service.get_workflow(workflow_id)
    assert wf, f"Workflow not found: {workflow_id}"

    step_states = []
    outputs = {}
    for i, step in enumerate(wf.steps):
        response = _mock_response(workflow_id, step.id, i)
        outputs[step.id] = {
            "response": response,
            "step_id": step.id,
            "step_title": step.title,
        }
        step_states.append(
            SessionStepState(
                step_id=step.id,
                status="completed",
                started_at=datetime.utcnow(),
                completed_at=datetime.utcnow(),
                output=outputs[step.id],
            )
        )

    # Workflow-specific inputs
    inputs_by_wf = {
        "research_to_report": {"ticker": "RELIANCE", "report_type": "Earnings Review"},
        "spreadsheet_analysis": {
            "model_type": "DCF",
            "tickers": "RELIANCE, TCS, INFY",
            "wacc_range": "10%–12%",
            "growth_range": "3%–5%",
        },
        "financial_modeling": {
            "ticker": "HDFCBANK",
            "periods": "5 Years",
            "forecast_years": "5 Years",
            "scenarios": ["Bear Case", "Base Case", "Bull Case"],
        },
        "deal_materials": {
            "material_type": "Investor Presentation",
            "company": "TCS",
        },
        "portfolio_to_presentation": {
            "mode": "Investment Idea Memo",
        },
    }

    session = WorkflowSession(
        id=f"test_{workflow_id}_{datetime.utcnow().timestamp():.0f}",
        workflow_id=workflow_id,
        user_id="test_user",
        status=SessionStatus.COMPLETED,
        current_step_index=len(wf.steps),
        step_states=step_states,
        inputs=inputs_by_wf.get(workflow_id, {}),
        outputs=outputs,
    )
    # register so generate_output can find it
    _workbench_sessions[session.id] = session
    return session


def _validate_docx(data: bytes) -> tuple[bool, str]:
    try:
        from docx import Document
        doc = Document(io.BytesIO(data))
        n_para = len(doc.paragraphs)
        n_hdg = sum(1 for p in doc.paragraphs if p.style.name.startswith("Heading"))
        n_tbl = len(doc.tables)
        # quality assertions
        assert n_para > 20, f"too few paragraphs ({n_para})"
        assert n_hdg > 3, f"too few headings ({n_hdg})"
        assert n_tbl > 0, f"no tables rendered — markdown tables not converted"
        # no stray pipe-row markdown left in body text
        body_text = "\n".join(p.text for p in doc.paragraphs)
        stray_pipes = sum(1 for ln in body_text.split("\n") if ln.count("|") >= 3)
        assert stray_pipes == 0, f"{stray_pipes} unparsed `|...|` rows in body"
        # ₹ must be preserved
        assert "\u20b9" in body_text, "rupee symbol \u20b9 missing from body"
        return True, f"docx OK ({len(data):,}B, {n_para}p, {n_hdg}h, {n_tbl}tbl)"
    except AssertionError as e:
        return False, f"docx QUALITY: {e}"
    except Exception as e:
        return False, f"docx INVALID: {e}"


def _validate_xlsx(data: bytes) -> tuple[bool, str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            sheets = [n for n in names if n.startswith("xl/worksheets/")]
            assert sheets, "no worksheets"
            return True, f"xlsx OK ({len(data):,} bytes, {len(sheets)} sheet(s))"
    except Exception as e:
        return False, f"xlsx INVALID: {e}"


def _validate_pptx(data: bytes) -> tuple[bool, str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            slides = [n for n in names if n.startswith("ppt/slides/slide")]
            assert slides, "no slides"
            return True, f"pptx OK ({len(data):,} bytes, {len(slides)} slide(s))"
    except Exception as e:
        return False, f"pptx INVALID: {e}"


def _validate_pdf(data: bytes) -> tuple[bool, str]:
    try:
        assert data[:4] == b"%PDF", f"bad magic: {data[:8]}"
        # extract text with pypdf for quality check
        try:
            from pypdf import PdfReader
        except ImportError:
            return True, f"pdf OK ({len(data):,} bytes, no pypdf for quality check)"
        reader = PdfReader(io.BytesIO(data))
        text = "".join(pg.extract_text() or "" for pg in reader.pages)
        # Quality: content should be meaningful
        assert len(text) > 500, f"too little text ({len(text)} chars)"
        # ₹ must render (not as box / missing-glyph)
        assert "\u20b9" in text, "rupee symbol missing from rendered PDF"
        # No raw markdown leftovers
        stray_md = text.count("##") + text.count("**")
        assert stray_md < 5, f"{stray_md} unparsed markdown markers leftover"
        # Tables: pipe-rows shouldn't appear as plain body
        stray_pipes = sum(1 for ln in text.split("\n") if ln.count("|") >= 3)
        assert stray_pipes == 0, f"{stray_pipes} unparsed `|...|` table rows"
        return True, f"pdf OK ({len(data):,}B, {len(reader.pages)}p, {len(text):,} chars)"
    except AssertionError as e:
        return False, f"pdf QUALITY: {e}"
    except Exception as e:
        return False, f"pdf INVALID: {e}"


def _validate_md(data: bytes) -> tuple[bool, str]:
    try:
        text = data.decode("utf-8")
        n_lines = text.count("\n")
        assert n_lines > 5, "suspiciously short"
        return True, f"md OK ({len(data):,} bytes, {n_lines} lines)"
    except Exception as e:
        return False, f"md INVALID: {e}"


VALIDATORS = {
    OutputFormat.WORD: ("docx", _validate_docx),
    OutputFormat.EXCEL: ("xlsx", _validate_xlsx),
    OutputFormat.POWERPOINT: ("pptx", _validate_pptx),
    OutputFormat.PDF: ("pdf", _validate_pdf),
    OutputFormat.MARKDOWN: ("md", _validate_md),
}


async def main():
    print(f"\nTesting {len(WORKFLOW_DEFINITIONS)} research workflows\n" + "=" * 72)
    results = []

    for wf in WORKFLOW_DEFINITIONS:
        print(f"\n── {wf.id}  ({wf.title}) ──")
        print(f"   formats declared: {[f.value for f in wf.output_formats]}")
        print(f"   steps: {len(wf.steps)}")
        session = _build_completed_session(wf.id)

        for fmt in wf.output_formats:
            ext, validator = VALIDATORS[fmt]
            try:
                resp = await workbench_service.generate_output(session.id, fmt)
                if resp.status != "success":
                    msg = f"[FAIL] {wf.id} / {fmt.value}: {resp.message}"
                    print("   " + msg)
                    results.append((wf.id, fmt.value, False, resp.message))
                    continue

                # resolve the download token -> read the actual file
                token = resp.download_url.rsplit("/", 1)[-1]
                entry = get_download_path(token)
                assert entry, "download token not registered"
                path, _, _ = entry
                data = Path(path).read_bytes()

                # save a copy to our inspection dir
                out_path = OUT_DIR / f"{wf.id}.{ext}"
                out_path.write_bytes(data)

                ok, detail = validator(data)
                print(f"   [{'OK  ' if ok else 'FAIL'}] {fmt.value:10s} → {out_path.name:48s} {detail}")
                results.append((wf.id, fmt.value, ok, detail))
            except Exception as e:
                print(f"   [FAIL] {fmt.value}: {type(e).__name__}: {e}")
                results.append((wf.id, fmt.value, False, str(e)))

    print("\n" + "=" * 72)
    ok_n = sum(1 for _, _, ok, _ in results if ok)
    fail_n = sum(1 for _, _, ok, _ in results if not ok)
    print(f"RESULT: {ok_n}/{len(results)} passed, {fail_n} failed")
    print(f"Files written to: {OUT_DIR}")
    for wf_id, fmt, ok, detail in results:
        if not ok:
            print(f"  FAIL {wf_id} / {fmt}: {detail}")
    return fail_n == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
