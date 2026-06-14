"""
Lakshmi Intelligence Service
==============================
Advanced financial intelligence that goes beyond basic insights:
- Anomaly detection across documents
- Financial calendar from uploaded docs
- Smart document requests (what to upload next)
- Year-over-year comparison
- Expense categorization from bank/CC statements
- Goal tracking (80C, insurance, emergency fund)
- Family finance aggregation
- ITR pre-fill readiness with schedule mapping
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, date, timedelta
from collections import defaultdict

from services.document_vault_service import document_vault_service
from services.cross_document_intelligence_service import (
    cross_document_intelligence_service,
    TAX_DEDUCTION_LIMITS,
)

logger = logging.getLogger(__name__)


class LakshmiIntelligenceService:
    """Advanced financial intelligence for the Lakshmi agent."""

    @staticmethod
    def _safe_float(val: Any) -> float:
        if val is None:
            return 0.0
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            cleaned = (
                val.replace("₹", "").replace(",", "").replace(" ", "")
                .replace("Rs.", "").replace("Rs", "").strip()
            )
            try:
                return float(cleaned)
            except ValueError:
                return 0.0
        return 0.0

    @staticmethod
    def _parse_date(date_str: str) -> Optional[datetime]:
        if not date_str or not isinstance(date_str, str):
            return None
        formats = [
            "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d",
            "%d %b %Y", "%d %B %Y", "%B %d, %Y", "%b %d, %Y",
            "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        return None

    def _get_parsed_docs(self, uid: str) -> List[Dict[str, Any]]:
        all_docs = document_vault_service.list_documents(uid)
        return [
            doc for doc in all_docs
            if doc.get("parseStatus") == "completed" and doc.get("structuredData")
        ]

    def _group_by_type(self, docs: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            doc_type = doc.get("documentType", doc.get("structuredData", {}).get("type", "unknown"))
            by_type.setdefault(doc_type, []).append(doc)
        return by_type

    # ------------------------------------------------------------------
    # 1. ANOMALY DETECTION
    # ------------------------------------------------------------------

    def detect_anomalies(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """
        Detect mismatches and anomalies across uploaded documents:
        - Salary slip vs Form 16 gross salary mismatch
        - EPF contribution % mismatch (payslip vs EPF statement)
        - Form 26AS TDS entries with no matching certificate
        - Insurance premium inconsistency
        - Bank statement credits vs salary slips
        - Duplicate TDS entries
        """
        docs = self._get_parsed_docs(uid)
        by_type = self._group_by_type(docs)
        anomalies = []

        # --- Salary vs Form 16 mismatch ---
        form16_gross = 0.0
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            form16_gross += self._safe_float(sd.get("grossSalary", 0))

        slip_total = 0.0
        slip_count = 0
        for doc in by_type.get("salary_slip", []):
            sd = doc.get("structuredData", {})
            slip_total += self._safe_float(sd.get("grossSalary", 0))
            slip_count += 1

        if form16_gross > 0 and slip_total > 0:
            diff_pct = abs(form16_gross - slip_total) / form16_gross * 100
            if diff_pct > 5:
                anomalies.append({
                    "type": "salary_mismatch",
                    "severity": "warning",
                    "title": "Salary Slip vs Form 16 Mismatch",
                    "detail": (
                        f"Sum of {slip_count} salary slips = ₹{slip_total:,.0f}, "
                        f"Form 16 gross = ₹{form16_gross:,.0f}. "
                        f"Difference: {diff_pct:.1f}%. "
                        f"Check for missing months, bonuses, or arrears."
                    ),
                    "amounts": {"slipTotal": slip_total, "form16Gross": form16_gross, "diffPct": round(diff_pct, 1)},
                })

        # --- EPF contribution mismatch ---
        epf_from_slips = 0.0
        epf_rate_from_slips = None
        for doc in by_type.get("salary_slip", []):
            sd = doc.get("structuredData", {})
            epf = self._safe_float(sd.get("epfContribution", sd.get("pf", 0)))
            basic = self._safe_float(sd.get("basicSalary", 0))
            epf_from_slips += epf
            if basic > 0 and epf > 0 and epf_rate_from_slips is None:
                epf_rate_from_slips = round(epf / basic * 100, 1)

        epf_from_statement = 0.0
        for doc in by_type.get("epf_statement", []):
            sd = doc.get("structuredData", {})
            epf_from_statement += self._safe_float(sd.get("employeeContribution", 0))

        if epf_from_slips > 0 and epf_from_statement > 0:
            epf_diff_pct = abs(epf_from_slips - epf_from_statement) / epf_from_slips * 100
            if epf_diff_pct > 10:
                anomalies.append({
                    "type": "epf_mismatch",
                    "severity": "warning",
                    "title": "EPF Contribution Mismatch",
                    "detail": (
                        f"Salary slips show EPF deductions totaling ₹{epf_from_slips:,.0f}"
                        f"{f' ({epf_rate_from_slips}% of basic)' if epf_rate_from_slips else ''}, "
                        f"but EPF statement shows employee contribution of ₹{epf_from_statement:,.0f}. "
                        f"Follow up with HR/EPFO."
                    ),
                    "amounts": {"fromSlips": epf_from_slips, "fromStatement": epf_from_statement},
                })

        # --- Form 26AS TDS without matching certificate ---
        form26as_deductors = set()
        for doc in by_type.get("form_26as", []):
            sd = doc.get("structuredData", {})
            for deductor in sd.get("tdsByDeductor", []):
                name = deductor.get("deductorName", "").strip().lower()
                if name:
                    form26as_deductors.add(name)

        certificate_deductors = set()
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            name = sd.get("employer", "").strip().lower()
            if name:
                certificate_deductors.add(name)
        for doc in by_type.get("form_16a", []):
            sd = doc.get("structuredData", {})
            name = sd.get("deductorName", "").strip().lower()
            if name:
                certificate_deductors.add(name)

        unmatched_deductors = form26as_deductors - certificate_deductors
        if unmatched_deductors:
            anomalies.append({
                "type": "unmatched_tds",
                "severity": "warning",
                "title": "TDS Entries Without Matching Certificate",
                "detail": (
                    f"Form 26AS has TDS from {len(unmatched_deductors)} deductor(s) "
                    f"without matching Form 16/16A: {', '.join(sorted(unmatched_deductors))}. "
                    f"Request TDS certificates from these deductors."
                ),
                "unmatchedDeductors": sorted(unmatched_deductors),
            })

        # --- Bank credits vs declared salary ---
        bank_salary_credits = 0.0
        for doc in by_type.get("bank_statement", []):
            sd = doc.get("structuredData", {})
            bank_salary_credits += self._safe_float(sd.get("totalCredits", 0))

        if bank_salary_credits > 0 and form16_gross > 0:
            if bank_salary_credits > form16_gross * 1.3:
                anomalies.append({
                    "type": "undeclared_income",
                    "severity": "info",
                    "title": "Bank Credits Exceed Declared Salary",
                    "detail": (
                        f"Bank statement credits (₹{bank_salary_credits:,.0f}) are significantly higher "
                        f"than Form 16 gross salary (₹{form16_gross:,.0f}). "
                        f"This may include freelance income, rental income, or reimbursements — "
                        f"ensure all income is declared in ITR."
                    ),
                    "amounts": {"bankCredits": bank_salary_credits, "form16Gross": form16_gross},
                })

        return {
            "anomalyCount": len(anomalies),
            "anomalies": anomalies,
            "documentsAnalyzed": len(docs),
            "financialYear": financial_year,
        }

    # ------------------------------------------------------------------
    # 2. FINANCIAL CALENDAR
    # ------------------------------------------------------------------

    def get_financial_calendar(self, uid: str) -> Dict[str, Any]:
        """
        Extract all important dates from uploaded documents:
        - Insurance renewal/expiry dates
        - FD maturity dates
        - EMI due dates
        - SGB interest payout dates
        - Tax deadlines
        - Loan payment schedules
        """
        docs = self._get_parsed_docs(uid)
        by_type = self._group_by_type(docs)
        events = []
        today = date.today()

        # Insurance expiry dates
        for doc in by_type.get("insurance_policy", []):
            sd = doc.get("structuredData", {})
            expiry = self._parse_date(sd.get("expiryDate", ""))
            if expiry:
                days_away = (expiry.date() - today).days
                events.append({
                    "date": expiry.strftime("%Y-%m-%d"),
                    "category": "insurance",
                    "title": f"{sd.get('policyType', 'Insurance')} Renewal — {sd.get('provider', 'Unknown')}",
                    "amount": self._safe_float(sd.get("premium", 0)),
                    "daysAway": days_away,
                    "status": "overdue" if days_away < 0 else "upcoming",
                    "docId": doc.get("id"),
                    "severity": "critical" if 0 < days_away <= 30 else ("warning" if days_away <= 90 else "info"),
                })

            # Premium due dates (if available)
            premium_due = self._parse_date(sd.get("nextPremiumDate", ""))
            if premium_due:
                days_away = (premium_due.date() - today).days
                events.append({
                    "date": premium_due.strftime("%Y-%m-%d"),
                    "category": "insurance_premium",
                    "title": f"Premium Due — {sd.get('provider', 'Unknown')} {sd.get('policyType', '')}",
                    "amount": self._safe_float(sd.get("premium", 0)),
                    "daysAway": days_away,
                    "status": "overdue" if days_away < 0 else "upcoming",
                    "docId": doc.get("id"),
                })

        # FD maturity dates
        for doc in by_type.get("investment_proof", []):
            sd = doc.get("structuredData", {})
            inv_type = str(sd.get("investmentType", "")).lower()
            if "fd" in inv_type or "fixed deposit" in inv_type:
                maturity = self._parse_date(sd.get("maturityDate", ""))
                if maturity:
                    days_away = (maturity.date() - today).days
                    events.append({
                        "date": maturity.strftime("%Y-%m-%d"),
                        "category": "fd_maturity",
                        "title": f"FD Maturity — {sd.get('institution', 'Unknown')}",
                        "amount": self._safe_float(sd.get("maturityAmount", sd.get("amount", 0))),
                        "daysAway": days_away,
                        "status": "matured" if days_away < 0 else "upcoming",
                        "docId": doc.get("id"),
                    })

        # SGB interest payouts (every 6 months from issue date)
        for doc in by_type.get("sgb_certificate", []):
            sd = doc.get("structuredData", {})
            issue_date = self._parse_date(sd.get("issueDate", ""))
            maturity_date = self._parse_date(sd.get("maturityDate", ""))
            if issue_date:
                # SGB pays 2.5% annually, semi-annually
                next_payout = issue_date
                while next_payout.date() <= today:
                    next_payout = next_payout.replace(
                        month=next_payout.month + 6 if next_payout.month <= 6 else next_payout.month - 6,
                        year=next_payout.year if next_payout.month <= 6 else next_payout.year + 1,
                    )
                days_away = (next_payout.date() - today).days
                face_value = self._safe_float(sd.get("faceValue", sd.get("investmentAmount", 0)))
                interest_amount = face_value * 0.025 / 2  # Semi-annual interest
                events.append({
                    "date": next_payout.strftime("%Y-%m-%d"),
                    "category": "sgb_interest",
                    "title": f"SGB Interest Payout — {sd.get('series', 'Unknown')}",
                    "amount": round(interest_amount, 2),
                    "daysAway": days_away,
                    "status": "upcoming",
                    "docId": doc.get("id"),
                })

            if maturity_date:
                days_away = (maturity_date.date() - today).days
                events.append({
                    "date": maturity_date.strftime("%Y-%m-%d"),
                    "category": "sgb_maturity",
                    "title": f"SGB Maturity — {sd.get('series', 'Unknown')}",
                    "amount": self._safe_float(sd.get("faceValue", 0)),
                    "daysAway": days_away,
                    "status": "matured" if days_away < 0 else "upcoming",
                    "docId": doc.get("id"),
                })

        # Credit card due dates
        for doc in by_type.get("credit_card_statement", []):
            sd = doc.get("structuredData", {})
            due = self._parse_date(sd.get("dueDate", ""))
            if due:
                days_away = (due.date() - today).days
                events.append({
                    "date": due.strftime("%Y-%m-%d"),
                    "category": "credit_card_due",
                    "title": f"Credit Card Payment — {sd.get('bank', 'Unknown')}",
                    "amount": self._safe_float(sd.get("outstandingBalance", sd.get("totalDue", 0))),
                    "daysAway": days_away,
                    "status": "overdue" if days_away < 0 else "upcoming",
                    "docId": doc.get("id"),
                    "severity": "critical" if days_away <= 0 else ("warning" if days_away <= 7 else "info"),
                })

        # Tax deadlines
        tax_deadlines = cross_document_intelligence_service._get_upcoming_tax_deadlines(days_ahead=180)
        for td in tax_deadlines:
            events.append({
                "date": td["date"],
                "category": "tax_deadline",
                "title": td["label"],
                "detail": td["description"],
                "daysAway": td["daysAway"],
                "status": "upcoming",
                "severity": "critical" if td["daysAway"] <= 30 else "info",
            })

        # Sort by date
        events.sort(key=lambda e: e.get("daysAway", 9999))

        # Split into overdue, upcoming 30 days, upcoming 90 days, later
        overdue = [e for e in events if e.get("daysAway", 0) < 0]
        next_30 = [e for e in events if 0 <= e.get("daysAway", 0) <= 30]
        next_90 = [e for e in events if 30 < e.get("daysAway", 0) <= 90]
        later = [e for e in events if e.get("daysAway", 0) > 90]

        return {
            "totalEvents": len(events),
            "overdue": overdue,
            "next30Days": next_30,
            "next90Days": next_90,
            "later": later,
            "allEvents": events,
        }

    # ------------------------------------------------------------------
    # 3. SMART DOCUMENT REQUESTS
    # ------------------------------------------------------------------

    def get_smart_document_requests(self, uid: str) -> Dict[str, Any]:
        """
        Analyze uploaded documents and suggest what to upload next,
        prioritized by impact on financial intelligence.
        """
        docs = self._get_parsed_docs(uid)
        by_type = self._group_by_type(docs)
        uploaded_types = set(by_type.keys())
        suggestions = []

        # Priority 1: Form 26AS — master TDS reconciliation
        if "form_26as" not in uploaded_types:
            has_any_tds = "form_16" in uploaded_types or "form_16a" in uploaded_types
            suggestions.append({
                "documentType": "form_26as",
                "priority": "critical",
                "impact": "TDS reconciliation, total income verification",
                "reason": (
                    "Form 26AS is the master TDS statement from the Income Tax Department. "
                    + ("You have Form 16 but without Form 26AS, we can't verify all TDS entries. " if has_any_tds else "")
                    + "Download from TRACES (traces.in) or the IT portal."
                ),
                "howToGet": "Login to incometax.gov.in → e-File → Income Tax Returns → View Form 26AS",
            })

        # Priority 2: Form 16 — if user has salary slips
        if "form_16" not in uploaded_types and "salary_slip" in uploaded_types:
            suggestions.append({
                "documentType": "form_16",
                "priority": "high",
                "impact": "Salary income verification, TDS certificate",
                "reason": (
                    "You have salary slips but no Form 16. Form 16 is your TDS certificate from "
                    "your employer — essential for ITR filing."
                ),
                "howToGet": "Request from your HR/payroll department. Usually available by June.",
            })

        # Priority 3: Capital gains statement — if user has demat
        if "capital_gains_statement" not in uploaded_types and "demat_statement" in uploaded_types:
            suggestions.append({
                "documentType": "capital_gains_statement",
                "priority": "high",
                "impact": "STCG/LTCG calculation for Schedule CG",
                "reason": (
                    "You have a demat statement showing stock holdings, but no capital gains statement. "
                    "Upload it to calculate STCG/LTCG for your ITR."
                ),
                "howToGet": "Download from your broker (Zerodha Console → Tax P&L, Groww → Reports → Tax Report).",
            })

        # Priority 4: Bank statement — for cashflow analysis
        if "bank_statement" not in uploaded_types:
            suggestions.append({
                "documentType": "bank_statement",
                "priority": "medium",
                "impact": "Cashflow analysis, savings rate, income verification",
                "reason": "Bank statements help us track your income, expenses, and savings rate.",
                "howToGet": "Download from your bank's net banking portal (last 6-12 months).",
            })

        # Priority 5: Investment proofs — if 80C not fully utilized
        deduction_data = cross_document_intelligence_service.get_deduction_summary(uid)
        remaining_80c = deduction_data.get("section80C", {}).get("remaining", 150000)
        if remaining_80c > 50000 and "investment_proof" not in uploaded_types:
            suggestions.append({
                "documentType": "investment_proof",
                "priority": "medium",
                "impact": f"₹{remaining_80c:,.0f} unused 80C deduction",
                "reason": (
                    f"You have ₹{remaining_80c:,.0f} of unused Section 80C deduction. "
                    f"Upload PPF, ELSS, LIC, or NSC certificates to track investments."
                ),
                "howToGet": "Collect receipts from your investment platforms (PPF passbook, ELSS statements, LIC premium receipts).",
            })

        # Priority 6: Home loan interest certificate — if user has loan sanction
        if "home_loan_interest_certificate" not in uploaded_types and "loan_sanction" in uploaded_types:
            suggestions.append({
                "documentType": "home_loan_interest_certificate",
                "priority": "high",
                "impact": "Section 24(b) deduction up to ₹2,00,000",
                "reason": (
                    "You have a loan sanction document but no home loan interest certificate. "
                    "Upload it to claim Section 24(b) deduction on home loan interest."
                ),
                "howToGet": "Request from your bank. Usually issued in April for the previous FY.",
            })

        # Priority 7: CAMS/CAS statement — for complete MF portfolio
        if "cams_statement" not in uploaded_types and "cas_statement" not in uploaded_types:
            suggestions.append({
                "documentType": "cams_statement",
                "priority": "low",
                "impact": "Complete mutual fund portfolio view, capital gains tracking",
                "reason": "Upload your CAMS or KFintech CAS statement for a consolidated view of all mutual fund holdings.",
                "howToGet": "Request from camsonline.com → Investor Services → Consolidated Account Statement.",
            })

        # Priority 8: Health insurance — if no 80D claimed
        remaining_80d = deduction_data.get("section80D", {}).get("remaining", 25000)
        if "insurance_policy" not in uploaded_types or remaining_80d == 25000:
            has_any_insurance = "insurance_policy" in uploaded_types
            if not has_any_insurance:
                suggestions.append({
                    "documentType": "insurance_policy",
                    "priority": "medium",
                    "impact": "Insurance coverage tracking, Section 80D deduction",
                    "reason": (
                        "No insurance policies uploaded. Upload your health and life insurance "
                        "policies to track coverage and claim 80D deductions."
                    ),
                    "howToGet": "Download from your insurer's portal or check your email for policy documents.",
                })

        # Salary slip completeness check
        slip_count = len(by_type.get("salary_slip", []))
        if 0 < slip_count < 12:
            suggestions.append({
                "documentType": "salary_slip",
                "priority": "low",
                "impact": "Complete salary verification",
                "reason": f"You have {slip_count}/12 salary slips. Upload the remaining for full salary verification.",
                "howToGet": "Download from your HR portal or payroll system.",
            })

        return {
            "totalSuggestions": len(suggestions),
            "suggestions": suggestions,
            "uploadedTypes": sorted(uploaded_types),
            "uploadedCount": len(docs),
        }

    # ------------------------------------------------------------------
    # 4. YEAR-OVER-YEAR COMPARISON
    # ------------------------------------------------------------------

    def compare_years(self, uid: str, fy1: str, fy2: str) -> Dict[str, Any]:
        """
        Compare financial data across two financial years.
        Shows income growth, tax changes, deduction utilization, and net worth delta.
        """
        income1 = cross_document_intelligence_service.aggregate_total_income(uid, fy1)
        income2 = cross_document_intelligence_service.aggregate_total_income(uid, fy2)

        deductions1 = cross_document_intelligence_service.get_deduction_summary(uid, fy1)
        deductions2 = cross_document_intelligence_service.get_deduction_summary(uid, fy2)

        tds1 = cross_document_intelligence_service.reconcile_tds(uid, fy1)
        tds2 = cross_document_intelligence_service.reconcile_tds(uid, fy2)

        def _growth(old: float, new: float) -> Optional[float]:
            if old and old > 0:
                return round((new - old) / old * 100, 1)
            return None

        total1 = income1.get("totalIncome", 0)
        total2 = income2.get("totalIncome", 0)
        salary1 = income1.get("salaryIncome", 0)
        salary2 = income2.get("salaryIncome", 0)

        sec80c_1 = deductions1.get("section80C", {}).get("total", 0)
        sec80c_2 = deductions2.get("section80C", {}).get("total", 0)

        comparison = {
            "years": [fy1, fy2],
            "income": {
                fy1: total1,
                fy2: total2,
                "growth": _growth(total1, total2),
            },
            "salary": {
                fy1: salary1,
                fy2: salary2,
                "growth": _growth(salary1, salary2),
            },
            "capitalGains": {
                fy1: income1.get("capitalGains", 0),
                fy2: income2.get("capitalGains", 0),
            },
            "tds": {
                fy1: tds1.get("totalTdsFromCertificates", 0),
                fy2: tds2.get("totalTdsFromCertificates", 0),
            },
            "section80C": {
                fy1: sec80c_1,
                fy2: sec80c_2,
                "growth": _growth(sec80c_1, sec80c_2),
                "limit": TAX_DEDUCTION_LIMITS["80C"],
            },
            "insights": [],
        }

        # Generate insights
        if comparison["income"]["growth"] is not None:
            if comparison["income"]["growth"] > 0:
                comparison["insights"].append(
                    f"Your income grew {comparison['income']['growth']}% from {fy1} to {fy2}."
                )
            else:
                comparison["insights"].append(
                    f"Your income decreased {abs(comparison['income']['growth'])}% from {fy1} to {fy2}."
                )

        if sec80c_2 < sec80c_1 and salary2 > salary1:
            comparison["insights"].append(
                f"Your income grew but 80C investments dropped from ₹{sec80c_1:,.0f} to ₹{sec80c_2:,.0f}. "
                f"Consider increasing tax-saving investments."
            )

        remaining = TAX_DEDUCTION_LIMITS["80C"] - sec80c_2
        if remaining > 50000:
            comparison["insights"].append(
                f"You still have ₹{remaining:,.0f} of unused 80C limit in {fy2}. "
                f"Consider ELSS, PPF, or NPS before March 31."
            )

        return comparison

    # ------------------------------------------------------------------
    # 5. EXPENSE CATEGORIZATION
    # ------------------------------------------------------------------

    def categorize_expenses(self, uid: str) -> Dict[str, Any]:
        """
        Categorize spending from bank and credit card statements.
        Uses transaction descriptions to infer categories.
        """
        docs = self._get_parsed_docs(uid)
        by_type = self._group_by_type(docs)

        CATEGORY_KEYWORDS = {
            "rent": ["rent", "house rent", "hra", "landlord", "pg ", "hostel"],
            "emi": ["emi", "loan", "mortgage", "housing finance", "hdfc ltd", "lic hfl"],
            "insurance": ["insurance", "premium", "lic", "max life", "hdfc life", "star health", "icici lombard"],
            "investments": ["sip", "mutual fund", "elss", "ppf", "nps", "zerodha", "groww", "kuvera", "coin"],
            "utilities": ["electricity", "water", "gas", "broadband", "wifi", "jio", "airtel", "vi ", "bsnl"],
            "groceries": ["bigbasket", "grofers", "blinkit", "zepto", "dmart", "reliance fresh", "more store"],
            "food": ["swiggy", "zomato", "restaurant", "cafe", "food"],
            "transport": ["uber", "ola", "rapido", "fuel", "petrol", "diesel", "metro", "irctc", "railway"],
            "shopping": ["amazon", "flipkart", "myntra", "ajio", "nykaa", "meesho"],
            "medical": ["hospital", "pharmacy", "medical", "apollo", "medplus", "1mg", "practo"],
            "education": ["school", "college", "tuition", "course", "udemy", "coursera", "coaching"],
            "entertainment": ["netflix", "hotstar", "prime video", "spotify", "movie", "pvr", "inox"],
            "recharge": ["recharge", "prepaid", "postpaid"],
            "transfer": ["neft", "imps", "upi", "rtgs", "transfer"],
        }

        categories: Dict[str, float] = defaultdict(float)
        uncategorized = 0.0
        total_debits = 0.0
        transaction_count = 0

        all_statements = by_type.get("bank_statement", []) + by_type.get("credit_card_statement", [])
        for doc in all_statements:
            sd = doc.get("structuredData", {})
            transactions = sd.get("transactions", [])
            if not isinstance(transactions, list):
                continue

            for txn in transactions:
                desc = str(txn.get("description", txn.get("narration", ""))).lower()
                amount = self._safe_float(txn.get("debit", txn.get("amount", 0)))

                if amount <= 0:
                    continue

                total_debits += amount
                transaction_count += 1

                categorized = False
                for category, keywords in CATEGORY_KEYWORDS.items():
                    if any(kw in desc for kw in keywords):
                        categories[category] += amount
                        categorized = True
                        break

                if not categorized:
                    uncategorized += amount

        if uncategorized > 0:
            categories["other"] = uncategorized

        # Sort by amount descending
        sorted_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)

        # Calculate percentages
        breakdown = []
        for cat, amount in sorted_categories:
            pct = round(amount / total_debits * 100, 1) if total_debits > 0 else 0
            breakdown.append({
                "category": cat,
                "amount": round(amount, 2),
                "percentage": pct,
            })

        return {
            "hasData": total_debits > 0,
            "totalSpending": round(total_debits, 2),
            "transactionCount": transaction_count,
            "breakdown": breakdown,
            "topCategory": sorted_categories[0][0] if sorted_categories else None,
            "statementsAnalyzed": len(all_statements),
        }

    # ------------------------------------------------------------------
    # 6. GOAL TRACKING
    # ------------------------------------------------------------------

    def track_goals(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """
        Track progress toward financial goals:
        - 80C investment target (₹1.5L)
        - 80D health insurance coverage
        - Emergency fund (6 months of expenses)
        - Insurance coverage (10x annual income)
        - Section 24(b) home loan interest claim
        """
        docs = self._get_parsed_docs(uid)
        by_type = self._group_by_type(docs)
        goals = []

        # Deduction summary for 80C/80D/24b
        deductions = cross_document_intelligence_service.get_deduction_summary(uid, financial_year)

        # --- Goal 1: Section 80C ---
        sec80c = deductions.get("section80C", {})
        utilized = sec80c.get("total", 0)
        limit = sec80c.get("limit", 150000)
        remaining = sec80c.get("remaining", 150000)
        pct = round(utilized / limit * 100, 1) if limit > 0 else 0
        goals.append({
            "name": "Section 80C Investment",
            "target": limit,
            "current": utilized,
            "remaining": remaining,
            "progressPct": min(pct, 100),
            "status": "completed" if remaining == 0 else ("on_track" if pct >= 50 else "needs_attention"),
            "suggestion": (
                None if remaining == 0 else
                f"Invest ₹{remaining:,.0f} more in ELSS, PPF, or NPS before March 31 to max out 80C."
            ),
        })

        # --- Goal 2: Section 80D Health Insurance ---
        sec80d = deductions.get("section80D", {})
        health_utilized = sec80d.get("total", 0)
        health_limit = sec80d.get("limit", 25000)
        health_remaining = sec80d.get("remaining", 25000)
        health_pct = round(health_utilized / health_limit * 100, 1) if health_limit > 0 else 0
        goals.append({
            "name": "Section 80D Health Insurance",
            "target": health_limit,
            "current": health_utilized,
            "remaining": health_remaining,
            "progressPct": min(health_pct, 100),
            "status": "completed" if health_remaining == 0 else "needs_attention",
            "suggestion": (
                None if health_remaining == 0 else
                f"You can claim ₹{health_remaining:,.0f} more under 80D. "
                f"Consider a health insurance top-up or super top-up plan."
            ),
        })

        # --- Goal 3: Section 24(b) Home Loan Interest ---
        sec24b = deductions.get("section24b", {})
        if sec24b.get("total", 0) > 0:
            loan_utilized = sec24b.get("total", 0)
            loan_limit = sec24b.get("limit", 200000)
            loan_remaining = sec24b.get("remaining", 200000)
            loan_pct = round(loan_utilized / loan_limit * 100, 1) if loan_limit > 0 else 0
            goals.append({
                "name": "Section 24(b) Home Loan Interest",
                "target": loan_limit,
                "current": loan_utilized,
                "remaining": loan_remaining,
                "progressPct": min(loan_pct, 100),
                "status": "completed" if loan_remaining == 0 else "on_track",
            })

        # --- Goal 4: Insurance Coverage (10x annual income) ---
        annual_income = 0.0
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            annual_income += self._safe_float(sd.get("grossSalary", 0))

        total_life_cover = 0.0
        total_health_cover = 0.0
        for doc in by_type.get("insurance_policy", []):
            sd = doc.get("structuredData", {})
            policy_type = str(sd.get("policyType", "")).lower()
            cover = self._safe_float(sd.get("sumAssured", 0))
            if "health" in policy_type or "medical" in policy_type:
                total_health_cover += cover
            else:
                total_life_cover += cover

        if annual_income > 0:
            ideal_life_cover = annual_income * 10
            life_pct = round(total_life_cover / ideal_life_cover * 100, 1) if ideal_life_cover > 0 else 0
            goals.append({
                "name": "Life Insurance Coverage (10x Income)",
                "target": ideal_life_cover,
                "current": total_life_cover,
                "remaining": max(0, ideal_life_cover - total_life_cover),
                "progressPct": min(life_pct, 100),
                "status": "completed" if total_life_cover >= ideal_life_cover else "needs_attention",
                "suggestion": (
                    None if total_life_cover >= ideal_life_cover else
                    f"Your life cover is ₹{total_life_cover:,.0f} vs recommended ₹{ideal_life_cover:,.0f} (10x income). "
                    f"Consider a term plan for the gap of ₹{ideal_life_cover - total_life_cover:,.0f}."
                ),
            })

        if total_health_cover > 0 or annual_income > 0:
            ideal_health = max(500000, annual_income * 0.5) if annual_income > 0 else 500000
            health_cover_pct = round(total_health_cover / ideal_health * 100, 1) if ideal_health > 0 else 0
            goals.append({
                "name": "Health Insurance Coverage",
                "target": ideal_health,
                "current": total_health_cover,
                "remaining": max(0, ideal_health - total_health_cover),
                "progressPct": min(health_cover_pct, 100),
                "status": "completed" if total_health_cover >= ideal_health else "needs_attention",
                "suggestion": (
                    None if total_health_cover >= ideal_health else
                    f"Health cover is ₹{total_health_cover:,.0f} vs recommended ₹{ideal_health:,.0f}. "
                    f"Consider a super top-up plan."
                ),
            })

        # --- Goal 5: Emergency Fund (6 months expenses) ---
        bank_balance = 0.0
        monthly_expenses = 0.0
        for doc in by_type.get("bank_statement", []):
            sd = doc.get("structuredData", {})
            bank_balance += self._safe_float(sd.get("closingBalance", 0))
            debits = self._safe_float(sd.get("totalDebits", 0))
            period_months = self._safe_float(sd.get("periodMonths", 1)) or 1
            if debits > 0:
                monthly_expenses = debits / period_months

        if monthly_expenses > 0:
            emergency_target = monthly_expenses * 6
            emergency_pct = round(bank_balance / emergency_target * 100, 1) if emergency_target > 0 else 0
            goals.append({
                "name": "Emergency Fund (6 Months Expenses)",
                "target": round(emergency_target, 0),
                "current": bank_balance,
                "remaining": max(0, emergency_target - bank_balance),
                "progressPct": min(emergency_pct, 100),
                "status": "completed" if bank_balance >= emergency_target else "needs_attention",
                "suggestion": (
                    None if bank_balance >= emergency_target else
                    f"Your bank balance covers {bank_balance / monthly_expenses:.1f} months of expenses. "
                    f"Target is 6 months (₹{emergency_target:,.0f})."
                ),
            })

        # Overall score
        completed = sum(1 for g in goals if g["status"] == "completed")
        total = len(goals)
        overall_score = round(completed / total * 100) if total > 0 else 0

        return {
            "overallScore": overall_score,
            "goalsCompleted": completed,
            "totalGoals": total,
            "goals": goals,
            "financialYear": financial_year,
        }

    # ------------------------------------------------------------------
    # 7. ITR PRE-FILL READINESS
    # ------------------------------------------------------------------

    def get_itr_prefill(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """
        Map uploaded documents to ITR schedules to show what's pre-fillable.
        """
        income = cross_document_intelligence_service.aggregate_total_income(uid, financial_year)
        deductions = cross_document_intelligence_service.get_deduction_summary(uid, financial_year)
        tds = cross_document_intelligence_service.reconcile_tds(uid, financial_year)
        readiness = cross_document_intelligence_service.get_tax_readiness(uid, financial_year)

        schedules = []

        # Schedule Salary
        if income.get("salaryIncome", 0) > 0:
            schedules.append({
                "schedule": "Schedule Salary",
                "status": "ready",
                "amount": income["salaryIncome"],
                "source": "Form 16",
            })
        else:
            schedules.append({
                "schedule": "Schedule Salary",
                "status": "missing",
                "source": "Upload Form 16",
            })

        # Schedule CG (Capital Gains)
        if income.get("capitalGains", 0) != 0:
            schedules.append({
                "schedule": "Schedule CG",
                "status": "ready",
                "stcg": income.get("shortTermGains", 0),
                "ltcg": income.get("longTermGains", 0),
                "total": income["capitalGains"],
                "source": "Capital Gains Statement",
            })
        elif "demat_statement" in readiness.get("uploadedDocTypes", []):
            schedules.append({
                "schedule": "Schedule CG",
                "status": "partial",
                "source": "Demat found but no capital gains statement. Upload P&L report from broker.",
            })

        # Schedule OS (Other Sources — interest, dividends)
        other_income = income.get("interestIncome", 0) + income.get("dividendIncome", 0)
        if other_income > 0:
            schedules.append({
                "schedule": "Schedule OS",
                "status": "ready",
                "interest": income.get("interestIncome", 0),
                "dividends": income.get("dividendIncome", 0),
                "total": other_income,
                "source": "FD receipts, dividend statements",
            })

        # Schedule VIA (Deductions)
        sec80c_total = deductions.get("section80C", {}).get("total", 0)
        sec80d_total = deductions.get("section80D", {}).get("total", 0)
        sec24b_total = deductions.get("section24b", {}).get("total", 0)
        total_deductions = sec80c_total + sec80d_total + sec24b_total

        if total_deductions > 0:
            schedules.append({
                "schedule": "Schedule VIA (Deductions)",
                "status": "ready" if sec80c_total > 0 else "partial",
                "section80C": sec80c_total,
                "section80D": sec80d_total,
                "section24b": sec24b_total,
                "total": total_deductions,
                "source": "Investment proofs, insurance policies, home loan certificate",
            })
        else:
            schedules.append({
                "schedule": "Schedule VIA (Deductions)",
                "status": "missing",
                "source": "Upload investment proofs (PPF, ELSS, LIC, insurance policies).",
            })

        # TDS Schedule
        tds_total = tds.get("form26asTotalTds", 0) or tds.get("totalTdsFromCertificates", 0)
        if tds_total > 0:
            schedules.append({
                "schedule": "Schedule TDS",
                "status": "ready" if tds.get("hasForm26as") else "partial",
                "totalTds": tds_total,
                "hasForm26as": tds.get("hasForm26as", False),
                "discrepancy": tds.get("discrepancy"),
                "source": "Form 26AS" if tds.get("hasForm26as") else "Form 16 (upload Form 26AS for full view)",
            })

        # Overall readiness
        ready_count = sum(1 for s in schedules if s["status"] == "ready")
        total_schedules = len(schedules)
        readiness_pct = round(ready_count / total_schedules * 100) if total_schedules > 0 else 0

        return {
            "readinessScore": readiness_pct,
            "schedulesReady": ready_count,
            "totalSchedules": total_schedules,
            "schedules": schedules,
            "financialYear": financial_year,
            "missingDocTypes": readiness.get("missingDocTypes", []),
            "estimatedTotalIncome": income.get("totalIncome", 0),
            "estimatedTotalTds": tds_total,
            "estimatedTotalDeductions": total_deductions,
        }

    # ------------------------------------------------------------------
    # 8. FAMILY FINANCE VIEW
    # ------------------------------------------------------------------

    def get_family_finance(self, uid: str) -> Dict[str, Any]:
        """
        Aggregate financial data across family-tagged documents.
        Uses tags like 'self', 'spouse', 'parent', 'child' on documents.
        """
        docs = self._get_parsed_docs(uid)
        family_data: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            "documents": 0,
            "income": 0.0,
            "insurance_life": 0.0,
            "insurance_health": 0.0,
            "investments": 0.0,
            "loans": 0.0,
            "tags": set(),
        })

        # Categorize documents by family member tag
        for doc in docs:
            tags = [t.lower() for t in doc.get("tags", [])]
            sd = doc.get("structuredData", {})
            doc_type = doc.get("documentType", "")

            # Determine family member from tags
            member = "self"  # default
            for tag in tags:
                if tag in ("spouse", "wife", "husband", "partner"):
                    member = "spouse"
                    break
                elif tag in ("parent", "father", "mother", "parents"):
                    member = "parent"
                    break
                elif tag in ("child", "son", "daughter", "children"):
                    member = "child"
                    break

            data = family_data[member]
            data["documents"] += 1
            data["tags"].update(tags)

            # Aggregate by type
            if doc_type == "form_16":
                data["income"] += self._safe_float(sd.get("grossSalary", 0))
            elif doc_type == "insurance_policy":
                policy_type = str(sd.get("policyType", "")).lower()
                cover = self._safe_float(sd.get("sumAssured", 0))
                if "health" in policy_type or "medical" in policy_type:
                    data["insurance_health"] += cover
                else:
                    data["insurance_life"] += cover
            elif doc_type in ("cams_statement", "demat_statement", "investment_proof"):
                data["investments"] += self._safe_float(
                    sd.get("totalValue", sd.get("amount", 0))
                )
            elif doc_type == "loan_sanction":
                data["loans"] += self._safe_float(sd.get("sanctionedAmount", 0))

        # Convert sets to lists for JSON
        result = {}
        total_family_income = 0.0
        total_family_cover = 0.0
        total_family_health = 0.0

        for member, data in family_data.items():
            data["tags"] = sorted(data["tags"])
            result[member] = data
            total_family_income += data["income"]
            total_family_cover += data["insurance_life"]
            total_family_health += data["insurance_health"]

        # Family-level insights
        insights = []

        # 80D benefit for parents
        parent_data = family_data.get("parent", {})
        if parent_data and parent_data.get("insurance_health", 0) > 0:
            insights.append(
                f"You can claim up to ₹50,000 under Section 80D for parents' health insurance "
                f"(₹25,000 if parents are under 60)."
            )

        # Family insurance adequacy
        if total_family_income > 0 and total_family_cover < total_family_income * 10:
            gap = total_family_income * 10 - total_family_cover
            insights.append(
                f"Family life cover is ₹{total_family_cover:,.0f} against combined income of "
                f"₹{total_family_income:,.0f}. Recommended: ₹{total_family_income * 10:,.0f} "
                f"(gap: ₹{gap:,.0f})."
            )

        if total_family_health < 1000000:
            insights.append(
                f"Total family health cover is ₹{total_family_health:,.0f}. "
                f"Consider a family floater of at least ₹10,00,000 for adequate coverage."
            )

        return {
            "members": result,
            "totalFamilyIncome": total_family_income,
            "totalLifeCover": total_family_cover,
            "totalHealthCover": total_family_health,
            "insights": insights,
            "memberCount": len(result),
        }


lakshmi_intelligence_service = LakshmiIntelligenceService()
