"""Pro vs Flash extraction bake-off.

Same 5 Indian financial documents, extracted twice (Pro + Flash). Compare
field-by-field accuracy and total cost. Recommend whether moving extraction
from Pro to Flash is safe.

Run: python /tmp/clarity_extraction_bakeoff.py
"""

import asyncio
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, "/Users/spoorthiv/Desktop/Clarity/backend")

from dotenv import load_dotenv
load_dotenv("/Users/spoorthiv/Desktop/Clarity/backend/.env")

from services.llm_client import get_llm_client, extract_text
from config import settings

client = get_llm_client()

# Use the SAME docs as test_llm_e2e for consistency
FORM_16 = """
FORM NO. 16
Certificate under Section 203 of the Income-tax Act, 1961
EMPLOYER: Acme Software Pvt Ltd, TAN: BLRA12345A
EMPLOYEE: Spoorthi Venkatesh, PAN: ABCDE1234F
Assessment Year: 2024-25, Period: 01-Apr-2023 to 31-Mar-2024
Gross Salary: Rs. 18,50,000
Section 80C deduction: Rs. 1,50,000
Total tax deducted: Rs. 2,87,500
"""

CAS = """
CAS — Consolidated Account Statement (CAMS)
PAN: ABCDE1234F  Period: 01-Apr-2023 to 31-Mar-2024
Folio: 12345678 / Investor: Spoorthi V
Scheme: HDFC Top 100 Fund Direct Growth — Units 1234.56, NAV 875.40, Value 10,80,521
Scheme: Mirae Asset Large Cap Fund Direct — Units 567.89, NAV 99.20, Value 56,335
Total Portfolio Value: 11,36,856
"""

CONTRACT_NOTE = """
CONTRACT NOTE — TRADE CONFIRMATION
Broker: Zerodha Securities, Client Code: AB1234
Trade Date: 12-Mar-2024
BUY 100 RELIANCE @ 2,890.50 = 2,89,050
SELL 50 HDFCBANK @ 1,470.20 = 73,510
Brokerage: 40, STT: 250, Total Charges: 312.50
"""

FORM_26AS = """
FORM 26AS — Annual Tax Statement
PAN: ABCDE1234F  Assessment Year: 2024-25
Part A — Tax deducted at source from salary
  Acme Software Pvt Ltd  TAN: BLRA12345A  Total TDS: 2,87,500
Part A1 — TDS from interest (Section 194A)
  HDFC Bank Ltd  TAN: MUMH98765B  TDS: 12,500
Part F — Self-assessment tax  Challan 280  Amount: 25,000
"""

EPF = """
EPF UAN PASSBOOK
UAN: 100123456789
Member: Spoorthi V
Establishment: Acme Software Pvt Ltd, EPF Code: BL/12345/000
Period: 01-Apr-2023 to 31-Mar-2024
Employee Contribution: 90,000
Employer Contribution: 90,000
Interest Credited: 7,200
Closing Balance: 4,87,200
"""

# (doc_id, doc_text, schema_keys, expected — canonical normalized values)
CASES = [
    {
        "id": "form_16",
        "doc": FORM_16,
        "schema": ["employerName", "employerTAN", "employeePAN", "assessmentYear",
                   "grossSalary", "section80C", "totalTDS"],
        "expected": {
            "employerName": "acme software pvt ltd",
            "employerTAN": "blra12345a",
            "employeePAN": "abcde1234f",
            "assessmentYear": "2024-25",
            "grossSalary": "1850000",
            "section80C": "150000",
            "totalTDS": "287500",
        },
    },
    {
        "id": "cas_statement",
        "doc": CAS,
        "schema": ["pan", "totalPortfolioValue", "holdingsCount"],
        "expected": {
            "pan": "abcde1234f",
            "totalPortfolioValue": "1136856",
            "holdingsCount": "2",
        },
    },
    {
        "id": "contract_note",
        "doc": CONTRACT_NOTE,
        "schema": ["broker", "tradeDate", "transactionsCount", "firstSymbol",
                   "secondSymbol", "totalCharges"],
        "expected": {
            "broker": "zerodha securities",
            "tradeDate": "2024-03-12",
            "transactionsCount": "2",
            "firstSymbol": "reliance",
            "secondSymbol": "hdfcbank",
            "totalCharges": "312.5",
        },
    },
    {
        "id": "form_26as",
        "doc": FORM_26AS,
        "schema": ["pan", "assessmentYear", "totalSalaryTDS", "interestTDS",
                   "selfAssessmentTax", "deductorsCount"],
        "expected": {
            "pan": "abcde1234f",
            "assessmentYear": "2024-25",
            "totalSalaryTDS": "287500",
            "interestTDS": "12500",
            "selfAssessmentTax": "25000",
            "deductorsCount": "2",
        },
    },
    {
        "id": "epf_statement",
        "doc": EPF,
        "schema": ["uan", "employeeContribution", "employerContribution",
                   "interestCredited", "closingBalance"],
        "expected": {
            "uan": "100123456789",
            "employeeContribution": "90000",
            "employerContribution": "90000",
            "interestCredited": "7200",
            "closingBalance": "487200",
        },
    },
]

EXTRACTOR_SYSTEM = (
    "You are a data extraction bot. Respond with valid JSON only — no markdown "
    "fences, no prose. Root key must be 'data' (a dictionary)."
)

# Pricing per 1M tokens
PRICES = {
    "deepseek-v4-pro":   (1.74, 3.48),
    "deepseek-v4-flash": (0.14, 0.28),
}


def normalize(value: Any) -> str:
    """Canonicalize for comparison: lowercase, strip whitespace + commas + ₹/Rs symbols."""
    if value is None:
        return ""
    s = str(value).lower().strip()
    s = s.replace("₹", "").replace("rs.", "").replace("rs", "").replace("inr", "")
    s = re.sub(r"[,\s]+", "", s)
    s = s.strip()
    # Date normalization: 12-Mar-2024 → 2024-03-12
    months = {"jan":"01","feb":"02","mar":"03","apr":"04","may":"05","jun":"06",
              "jul":"07","aug":"08","sep":"09","oct":"10","nov":"11","dec":"12"}
    m = re.match(r"^(\d{1,2})-([a-z]{3})-(\d{4})$", s)
    if m:
        d, mon, y = m.groups()
        s = f"{y}-{months[mon]}-{int(d):02d}"
    # Numeric trim trailing zeros after decimal: 312.50 → 312.5
    if re.match(r"^-?\d+\.\d+$", s):
        s = str(float(s))
    return s


async def extract(model: str, case: Dict) -> Tuple[Dict, int, int, float]:
    """Returns (parsed_data_dict, in_tokens, out_tokens, latency_seconds)."""
    schema_str = ", ".join(case["schema"])
    instruction = (
        f"Extract structured data from the document below. Return JSON only.\n"
        f"Root: {{\"data\": {{...}}}} where data has exactly these keys: [{schema_str}].\n"
        f"For *Count keys, return the integer count.\n"
        f"For currency amounts, return integers (no commas, no symbols).\n"
        f"For dates, return ISO YYYY-MM-DD if possible.\n\n"
        f"<DOCUMENT>\n{case['doc']}\n</DOCUMENT>"
    )
    started = time.time()
    resp = await client.messages.create(
        model=model,
        max_tokens=600,
        temperature=0.0,
        system=EXTRACTOR_SYSTEM,
        messages=[{"role": "user", "content": instruction}],
    )
    latency = time.time() - started
    text = extract_text(resp).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE).strip()
    try:
        parsed = json.loads(text)
        data = parsed.get("data", parsed) if isinstance(parsed, dict) else {}
    except Exception:
        data = {"_raw": text[:200]}
    return data, resp.usage.input_tokens, resp.usage.output_tokens, latency


async def run_one(model: str, case: Dict) -> Dict:
    data, ti, to, latency = await extract(model, case)
    expected = case["expected"]
    schema = case["schema"]

    field_results: Dict[str, str] = {}  # 'pass' / 'mismatch:got=X want=Y' / 'missing'
    for k in schema:
        if k not in data:
            field_results[k] = "MISSING"
            continue
        got = normalize(data.get(k))
        want = normalize(expected.get(k))
        if got == want:
            field_results[k] = "PASS"
        else:
            # Loose substring match for names (employer name might come back as
            # "Acme Software Pvt. Ltd." with extra punctuation)
            if want and (want in got or got in want):
                field_results[k] = "PASS"
            else:
                field_results[k] = f"MISMATCH got={got!r} want={want!r}"

    passed = sum(1 for v in field_results.values() if v == "PASS")
    total = len(schema)
    return {
        "doc": case["id"],
        "model": model,
        "passed": passed,
        "total": total,
        "fields": field_results,
        "tokens_in": ti,
        "tokens_out": to,
        "latency": latency,
        "raw": data,
    }


async def main():
    print(f"Extraction bake-off — Pro vs Flash on 5 Indian financial docs")
    print(f"Heavy: {settings.llm_model}, Light: {settings.llm_model_light}\n")

    # Run all cases on both models concurrently
    tasks = []
    for case in CASES:
        tasks.append(run_one(settings.llm_model, case))      # Pro
        tasks.append(run_one(settings.llm_model_light, case)) # Flash
    results = await asyncio.gather(*tasks)

    by_model: Dict[str, List[Dict]] = {settings.llm_model: [], settings.llm_model_light: []}
    for r in results:
        by_model[r["model"]].append(r)

    # Print per-model summary
    for model, rs in by_model.items():
        in_rate, out_rate = PRICES[model]
        total_in = sum(r["tokens_in"] for r in rs)
        total_out = sum(r["tokens_out"] for r in rs)
        cost = (total_in / 1_000_000) * in_rate + (total_out / 1_000_000) * out_rate
        avg_latency = sum(r["latency"] for r in rs) / len(rs)
        passed = sum(r["passed"] for r in rs)
        total = sum(r["total"] for r in rs)

        print(f"\n══════ {model} ══════")
        print(f"  Field accuracy: {passed}/{total}  ({passed/total*100:.0f}%)")
        print(f"  Cost: ${cost:.5f}    avg latency: {avg_latency:.1f}s    "
              f"tokens: in={total_in}, out={total_out}")
        print()
        for r in rs:
            print(f"  ── {r['doc']:<16} {r['passed']}/{r['total']}  ({r['latency']:.1f}s)")
            for k, v in r["fields"].items():
                if v != "PASS":
                    print(f"     ✗ {k}: {v}")

    # Side-by-side per-doc summary
    print("\n══════ Side-by-side per doc ══════")
    print(f"  {'doc':<16}  {'Pro':<10}  {'Flash':<10}  {'Δ latency':<12}  {'Δ cost':<12}")
    pro_rs = {r["doc"]: r for r in by_model[settings.llm_model]}
    fl_rs = {r["doc"]: r for r in by_model[settings.llm_model_light]}
    pro_total_cost = 0.0
    fl_total_cost = 0.0
    for case in CASES:
        d = case["id"]
        p, f = pro_rs[d], fl_rs[d]
        p_cost = (p["tokens_in"]/1e6)*PRICES[settings.llm_model][0] + (p["tokens_out"]/1e6)*PRICES[settings.llm_model][1]
        f_cost = (f["tokens_in"]/1e6)*PRICES[settings.llm_model_light][0] + (f["tokens_out"]/1e6)*PRICES[settings.llm_model_light][1]
        pro_total_cost += p_cost
        fl_total_cost += f_cost
        print(f"  {d:<16}  {p['passed']}/{p['total']:<8}  {f['passed']}/{f['total']:<8}  "
              f"{f['latency']-p['latency']:+.1f}s        ${(f_cost-p_cost):+.5f}")

    pro_acc = sum(r["passed"] for r in by_model[settings.llm_model]) / sum(r["total"] for r in by_model[settings.llm_model])
    fl_acc = sum(r["passed"] for r in by_model[settings.llm_model_light]) / sum(r["total"] for r in by_model[settings.llm_model_light])

    print(f"\n══════ Verdict ══════")
    print(f"  Pro  : {pro_acc*100:.0f}% accuracy, ${pro_total_cost:.5f} for 5 docs")
    print(f"  Flash: {fl_acc*100:.0f}% accuracy, ${fl_total_cost:.5f} for 5 docs ({pro_total_cost/fl_total_cost:.1f}× cheaper)")
    delta_acc = (pro_acc - fl_acc) * 100
    if delta_acc <= 2.5:
        print(f"  → Flash is within {delta_acc:.0f}pp of Pro. RECOMMEND moving extraction to Flash.")
    elif delta_acc <= 7:
        print(f"  → Flash drops {delta_acc:.0f}pp accuracy. Borderline — review the field-level diffs above.")
    else:
        print(f"  → Flash drops {delta_acc:.0f}pp accuracy. RECOMMEND keeping Pro for extraction.")


if __name__ == "__main__":
    asyncio.run(main())
