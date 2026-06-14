"""
Cross-Document Intelligence Service
====================================
Reconciles data across multiple uploaded documents to surface insights
that no single document can provide on its own.

Key capabilities:
- TDS reconciliation: Form 16 vs Form 26AS
- Salary validation: Salary slips vs Form 16
- Income aggregation across all sources for a financial year
- Tax filing gap analysis
- India-specific tax calendar awareness
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, date

from services.document_vault_service import document_vault_service

logger = logging.getLogger(__name__)


# Indian tax calendar: key dates and their deadlines
INDIA_TAX_CALENDAR = [
    {"date": "06-15", "label": "Advance Tax Q1", "description": "Pay at least 15% of estimated tax liability"},
    {"date": "07-31", "label": "ITR Filing Deadline (non-audit)", "description": "Last date for individuals, HUFs, and non-audit cases"},
    {"date": "09-15", "label": "Advance Tax Q2", "description": "Pay at least 45% of estimated tax liability (cumulative)"},
    {"date": "10-31", "label": "ITR Filing Deadline (audit)", "description": "Last date for companies and audit cases"},
    {"date": "12-15", "label": "Advance Tax Q3", "description": "Pay at least 75% of estimated tax liability (cumulative)"},
    {"date": "12-31", "label": "Belated/Revised Return Deadline", "description": "Last date to file belated or revised ITR"},
    {"date": "03-15", "label": "Advance Tax Q4", "description": "Pay 100% of estimated tax liability"},
    {"date": "03-31", "label": "Financial Year End", "description": "Last date for tax-saving investments under Section 80C/80D"},
]

# Section 80C/80D limits (FY 2024-25 onwards)
TAX_DEDUCTION_LIMITS = {
    "80C": 150000,    # PPF, ELSS, EPF, LIC, NSC, tuition fees, home loan principal
    "80CCD_1B": 50000,  # NPS additional
    "80D_self": 25000,  # Health insurance (self/family, <60 years)
    "80D_senior": 50000,  # Health insurance (parents 60+)
    "24b_self_occupied": 200000,  # Home loan interest (self-occupied)
    "24b_let_out": None,  # No limit for let-out property
    "80TTA": 10000,  # Savings account interest
    "80TTB": 50000,  # Interest for senior citizens
    "HRA": None,  # Calculated based on salary structure
}


class CrossDocumentIntelligenceService:
    """Reconciles and aggregates data across multiple uploaded documents."""

    @staticmethod
    def _safe_float(val: Any) -> float:
        if val is None:
            return 0.0
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            cleaned = val.replace("₹", "").replace(",", "").replace(" ", "").replace("Rs.", "").replace("Rs", "").strip()
            try:
                return float(cleaned)
            except ValueError:
                return 0.0
        return 0.0

    def _get_docs_by_type_and_fy(
        self, uid: str, financial_year: Optional[str] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Fetch all completed documents, optionally filtered by financial year."""
        all_docs = document_vault_service.list_documents(uid)
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in all_docs:
            if doc.get("parseStatus") != "completed":
                continue
            if not doc.get("structuredData"):
                continue
            if doc.get("ownershipStatus") == "third_party":
                continue
            if financial_year:
                doc_fy = doc.get("financialYear", "")
                if doc_fy and doc_fy != financial_year:
                    continue
            doc_type = doc.get("documentType", doc.get("structuredData", {}).get("type", "unknown"))
            by_type.setdefault(doc_type, []).append(doc)
        return by_type

    # ------------------------------------------------------------------
    # TDS Reconciliation: Form 16 + Form 16A vs Form 26AS
    # ------------------------------------------------------------------

    def reconcile_tds(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """
        Compare TDS from Form 16 (employer) + Form 16A (non-salary) against Form 26AS (master).
        Returns discrepancies and missing deductors.
        """
        by_type = self._get_docs_by_type_and_fy(uid, financial_year)

        # Gather Form 16 TDS (employer/salary)
        form16_tds = 0.0
        form16_details = []
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            tds = self._safe_float(sd.get("tds", 0))
            form16_tds += tds
            form16_details.append({
                "docId": doc.get("id"),
                "employer": sd.get("employer", "Unknown"),
                "tds": tds,
                "financialYear": doc.get("financialYear", sd.get("financialYear", "")),
            })

        # Gather Form 16A TDS (non-salary: FD interest, dividends, etc.)
        form16a_tds = 0.0
        form16a_details = []
        for doc in by_type.get("form_16a", []):
            sd = doc.get("structuredData", {})
            tds = self._safe_float(sd.get("tds", 0))
            form16a_tds += tds
            form16a_details.append({
                "docId": doc.get("id"),
                "deductor": sd.get("deductorName", "Unknown"),
                "natureOfPayment": sd.get("natureOfPayment", ""),
                "tds": tds,
            })

        # Gather Form 26AS total
        form26as_total_tds = 0.0
        form26as_salary_tds = 0.0
        form26as_non_salary_tds = 0.0
        form26as_deductors = []
        has_form_26as = False

        for doc in by_type.get("form_26as", []):
            has_form_26as = True
            sd = doc.get("structuredData", {})
            form26as_total_tds += self._safe_float(sd.get("totalTds", 0))
            form26as_salary_tds += self._safe_float(sd.get("totalTdsOnSalary", 0))
            form26as_non_salary_tds += self._safe_float(sd.get("totalTdsOnNonSalary", 0))

            deductors = sd.get("tdsByDeductor", [])
            if isinstance(deductors, list):
                form26as_deductors.extend(deductors)

        # Reconciliation results
        total_tds_from_certificates = form16_tds + form16a_tds
        discrepancy = form26as_total_tds - total_tds_from_certificates if has_form_26as else None

        issues = []
        if not has_form_26as:
            issues.append({
                "type": "missing_document",
                "severity": "critical",
                "message": "Form 26AS not uploaded. Cannot verify TDS. Upload it from TRACES/income tax portal.",
            })
        elif discrepancy and abs(discrepancy) > 100:
            if discrepancy > 0:
                issues.append({
                    "type": "tds_gap",
                    "severity": "warning",
                    "message": (
                        f"Form 26AS shows ₹{form26as_total_tds:,.0f} total TDS, but your Form 16 + Form 16A "
                        f"certificates total ₹{total_tds_from_certificates:,.0f}. "
                        f"Gap: ₹{discrepancy:,.0f}. You may be missing TDS certificates from other deductors."
                    ),
                    "gap": discrepancy,
                })
            else:
                issues.append({
                    "type": "tds_overclaim",
                    "severity": "warning",
                    "message": (
                        f"Your TDS certificates total ₹{total_tds_from_certificates:,.0f} but "
                        f"Form 26AS shows only ₹{form26as_total_tds:,.0f}. "
                        f"Verify that all TDS is reflected in Form 26AS before filing ITR."
                    ),
                    "gap": discrepancy,
                })

        if not form16_details and by_type.get("salary_slip"):
            issues.append({
                "type": "missing_document",
                "severity": "warning",
                "message": "You have salary slips but no Form 16. Request Form 16 from your employer for ITR filing.",
            })

        return {
            "financialYear": financial_year,
            "form16Tds": form16_tds,
            "form16Details": form16_details,
            "form16aTds": form16a_tds,
            "form16aDetails": form16a_details,
            "form26asTotalTds": form26as_total_tds,
            "form26asSalaryTds": form26as_salary_tds,
            "form26asNonSalaryTds": form26as_non_salary_tds,
            "form26asDeductors": form26as_deductors,
            "totalTdsFromCertificates": total_tds_from_certificates,
            "discrepancy": discrepancy,
            "hasForm26as": has_form_26as,
            "issues": issues,
        }

    # ------------------------------------------------------------------
    # Total Income Aggregation (across all document types)
    # ------------------------------------------------------------------

    def aggregate_total_income(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """
        Aggregate income from all sources for a given financial year:
        - Salary (Form 16 / salary slips)
        - Interest (bank statements / FD receipts)
        - Capital gains (capital gains statement)
        - Dividends (dividend statements)
        - Rental income (rent receipts — as landlord)
        """
        by_type = self._get_docs_by_type_and_fy(uid, financial_year)

        salary_income = 0.0
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            salary_income += self._safe_float(sd.get("grossSalary", 0))

        # If no Form 16, try summing salary slips
        if salary_income == 0:
            for doc in by_type.get("salary_slip", []):
                sd = doc.get("structuredData", {})
                salary_income += self._safe_float(sd.get("grossSalary", 0))

        capital_gains = 0.0
        stcg = 0.0
        ltcg = 0.0
        for doc in by_type.get("capital_gains_statement", []):
            sd = doc.get("structuredData", {})
            stcg += self._safe_float(sd.get("shortTermGains", 0))
            ltcg += self._safe_float(sd.get("longTermGains", 0))
            capital_gains += self._safe_float(sd.get("totalGains", 0))
        if capital_gains == 0 and (stcg or ltcg):
            capital_gains = stcg + ltcg

        dividend_income = 0.0
        for doc in by_type.get("dividend_statement", []):
            sd = doc.get("structuredData", {})
            dividend_income += self._safe_float(sd.get("totalDividend", 0))

        interest_income = 0.0
        for doc in by_type.get("fd_receipt", []):
            sd = doc.get("structuredData", {})
            # Interest = maturity - deposit (approximation)
            deposit = self._safe_float(sd.get("depositAmount", 0))
            maturity = self._safe_float(sd.get("maturityAmount", 0))
            if maturity > deposit:
                interest_income += maturity - deposit

        total_income = salary_income + capital_gains + dividend_income + interest_income

        sources = []
        if salary_income > 0:
            sources.append({"source": "Salary", "amount": salary_income, "from": "Form 16 / Salary Slips"})
        if capital_gains != 0:
            sources.append({"source": "Capital Gains", "amount": capital_gains, "from": "Capital Gains Statement", "stcg": stcg, "ltcg": ltcg})
        if dividend_income > 0:
            sources.append({"source": "Dividends", "amount": dividend_income, "from": "Dividend Statements"})
        if interest_income > 0:
            sources.append({"source": "Interest Income", "amount": interest_income, "from": "FD Receipts (estimated)"})

        return {
            "financialYear": financial_year,
            "totalIncome": total_income,
            "salaryIncome": salary_income,
            "capitalGains": capital_gains,
            "shortTermGains": stcg,
            "longTermGains": ltcg,
            "dividendIncome": dividend_income,
            "interestIncome": interest_income,
            "sources": sources,
            "note": "Interest income from bank accounts requires Form 26AS or bank interest certificate for accuracy.",
        }

    # ------------------------------------------------------------------
    # Tax Filing Readiness (FY-aware, with Form 26AS support)
    # ------------------------------------------------------------------

    def get_tax_readiness(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """Enhanced tax readiness with FY filtering and cross-document scoring."""
        by_type = self._get_docs_by_type_and_fy(uid, financial_year)

        # All tax-relevant types with their importance weights
        doc_weights = {
            "form_16": 20,
            "form_26as": 20,
            "bank_statement": 10,
            "salary_slip": 5,
            "investment_proof": 10,
            "rent_receipt": 5,
            "capital_gains_statement": 8,
            "home_loan_interest_certificate": 8,
            "form_16a": 5,
            "epf_statement": 3,
            "itr_acknowledgement": 3,
            "challan_280": 3,
        }

        uploaded = set()
        score = 0
        for doc_type, weight in doc_weights.items():
            if doc_type in by_type and len(by_type[doc_type]) > 0:
                uploaded.add(doc_type)
                score += weight

        score = min(100, score)
        missing = [dt for dt in doc_weights if dt not in uploaded]

        # Income + TDS from available sources
        income_data = self.aggregate_total_income(uid, financial_year)
        tds_data = self.reconcile_tds(uid, financial_year)

        # Upcoming deadlines
        upcoming_deadlines = self._get_upcoming_tax_deadlines()

        return {
            "financialYear": financial_year,
            "score": score,
            "uploadedDocTypes": list(uploaded),
            "missingDocTypes": missing,
            "totalIncome": income_data["totalIncome"],
            "totalTds": tds_data["form26asTotalTds"] if tds_data["hasForm26as"] else tds_data["totalTdsFromCertificates"],
            "tdsReconciliation": {
                "hasForm26as": tds_data["hasForm26as"],
                "discrepancy": tds_data["discrepancy"],
                "issues": tds_data["issues"],
            },
            "incomeSources": income_data["sources"],
            "upcomingDeadlines": upcoming_deadlines,
        }

    # ------------------------------------------------------------------
    # Salary Validation: Salary Slips vs Form 16
    # ------------------------------------------------------------------

    def validate_salary(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """Compare monthly salary slips aggregate against Form 16 gross salary."""
        by_type = self._get_docs_by_type_and_fy(uid, financial_year)

        # Sum salary slips
        slip_total = 0.0
        slip_count = 0
        slip_months = []
        for doc in by_type.get("salary_slip", []):
            sd = doc.get("structuredData", {})
            slip_total += self._safe_float(sd.get("grossSalary", 0))
            slip_count += 1
            month = sd.get("month", "")
            year = sd.get("year", "")
            if month or year:
                slip_months.append(f"{month} {year}".strip())

        # Form 16 gross
        form16_gross = 0.0
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            form16_gross += self._safe_float(sd.get("grossSalary", 0))

        issues = []
        if slip_count > 0 and form16_gross > 0:
            diff = abs(form16_gross - slip_total)
            if diff > form16_gross * 0.05:  # >5% discrepancy
                issues.append({
                    "type": "salary_mismatch",
                    "severity": "warning",
                    "message": (
                        f"Sum of {slip_count} salary slips = ₹{slip_total:,.0f}, "
                        f"but Form 16 shows gross salary = ₹{form16_gross:,.0f}. "
                        f"Difference: ₹{diff:,.0f}. Check for missing months or bonuses."
                    ),
                })
            if slip_count < 12:
                issues.append({
                    "type": "missing_slips",
                    "severity": "info",
                    "message": f"Only {slip_count}/12 salary slips uploaded. Upload all months for full verification.",
                })
        elif slip_count == 0 and form16_gross > 0:
            issues.append({
                "type": "no_salary_slips",
                "severity": "info",
                "message": "Form 16 uploaded but no salary slips. Upload salary slips for month-by-month verification.",
            })

        return {
            "financialYear": financial_year,
            "salarySlipTotal": slip_total,
            "salarySlipCount": slip_count,
            "salarySlipMonths": slip_months,
            "form16GrossSalary": form16_gross,
            "issues": issues,
        }

    # ------------------------------------------------------------------
    # Section 80C/80D Deduction Tracker
    # ------------------------------------------------------------------

    def get_deduction_summary(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """Track Section 80C/80D deductions from uploaded investment proofs."""
        by_type = self._get_docs_by_type_and_fy(uid, financial_year)

        section_80c = 0.0
        section_80d = 0.0
        section_24b = 0.0
        deduction_items = []

        # Investment proofs with section mapping
        for doc in by_type.get("investment_proof", []):
            sd = doc.get("structuredData", {})
            amount = self._safe_float(sd.get("amount", 0))
            section = str(sd.get("section", "80C")).upper().replace("SECTION ", "")
            inv_type = sd.get("investmentType", "Unknown")

            if "80C" in section:
                section_80c += amount
            elif "80D" in section:
                section_80d += amount

            deduction_items.append({
                "type": inv_type,
                "section": section,
                "amount": amount,
                "institution": sd.get("institution", "") or sd.get("fundName", "") or sd.get("provider", ""),
                "docId": doc.get("id"),
            })

        # EPF contribution (auto 80C)
        for doc in by_type.get("epf_statement", []):
            sd = doc.get("structuredData", {})
            emp_contribution = self._safe_float(sd.get("employeeContribution", 0))
            if emp_contribution > 0:
                section_80c += emp_contribution
                deduction_items.append({
                    "type": "EPF (Employee Contribution)",
                    "section": "80C",
                    "amount": emp_contribution,
                    "institution": "EPFO",
                    "docId": doc.get("id"),
                })

        # Home loan interest (Section 24b)
        for doc in by_type.get("home_loan_interest_certificate", []):
            sd = doc.get("structuredData", {})
            interest = self._safe_float(sd.get("interestRepaid", 0))
            principal = self._safe_float(sd.get("principalRepaid", 0))
            section_24b += interest
            section_80c += principal  # Principal is under 80C

            deduction_items.append({
                "type": "Home Loan Interest",
                "section": "24(b)",
                "amount": interest,
                "institution": sd.get("lender", ""),
                "docId": doc.get("id"),
            })
            if principal > 0:
                deduction_items.append({
                    "type": "Home Loan Principal",
                    "section": "80C",
                    "amount": principal,
                    "institution": sd.get("lender", ""),
                    "docId": doc.get("id"),
                })

        # Insurance premiums (80C for life, 80D for health)
        for doc in by_type.get("insurance_policy", []):
            sd = doc.get("structuredData", {})
            premium = self._safe_float(sd.get("premiumAmount", 0)) or self._safe_float(sd.get("premium", 0))
            policy_type = str(sd.get("policyType", "")).lower()
            provider = sd.get("insurer", "") or sd.get("provider", "")

            if "health" in policy_type or "medical" in policy_type:
                section_80d += premium
                deduction_items.append({
                    "type": f"Health Insurance Premium ({provider})",
                    "section": "80D",
                    "amount": premium,
                    "institution": provider,
                    "docId": doc.get("id"),
                })
            elif "life" in policy_type or "term" in policy_type or "endowment" in policy_type:
                section_80c += premium
                deduction_items.append({
                    "type": f"Life Insurance Premium ({provider})",
                    "section": "80C",
                    "amount": premium,
                    "institution": provider,
                    "docId": doc.get("id"),
                })

        limit_80c = TAX_DEDUCTION_LIMITS["80C"]
        limit_80d = TAX_DEDUCTION_LIMITS["80D_self"]
        limit_24b = TAX_DEDUCTION_LIMITS["24b_self_occupied"]

        return {
            "financialYear": financial_year,
            "section80C": {
                "total": section_80c,
                "limit": limit_80c,
                "utilized": min(section_80c, limit_80c),
                "remaining": max(0, limit_80c - section_80c),
                "exceeded": section_80c > limit_80c,
            },
            "section80D": {
                "total": section_80d,
                "limit": limit_80d,
                "utilized": min(section_80d, limit_80d),
                "remaining": max(0, limit_80d - section_80d),
            },
            "section24b": {
                "total": section_24b,
                "limit": limit_24b,
                "utilized": min(section_24b, limit_24b),
                "remaining": max(0, limit_24b - section_24b),
            },
            "deductionItems": deduction_items,
        }

    # ------------------------------------------------------------------
    # Upcoming Tax Deadlines
    # ------------------------------------------------------------------

    @staticmethod
    def _get_upcoming_tax_deadlines(days_ahead: int = 90) -> List[Dict[str, str]]:
        """Return tax deadlines within the next N days."""
        today = date.today()
        current_year = today.year
        upcoming = []

        for entry in INDIA_TAX_CALENDAR:
            month, day = entry["date"].split("-")
            # Check for both current and next year
            for year in [current_year, current_year + 1]:
                try:
                    deadline = date(year, int(month), int(day))
                except ValueError:
                    continue
                delta = (deadline - today).days
                if 0 <= delta <= days_ahead:
                    upcoming.append({
                        "date": deadline.isoformat(),
                        "label": entry["label"],
                        "description": entry["description"],
                        "daysAway": delta,
                    })

        upcoming.sort(key=lambda x: x["daysAway"])
        return upcoming

    # ------------------------------------------------------------------
    # Full Cross-Document Report
    # ------------------------------------------------------------------

    def get_full_cross_document_report(self, uid: str, financial_year: Optional[str] = None) -> Dict[str, Any]:
        """Master method: returns all cross-document intelligence in one call."""
        return {
            "financialYear": financial_year,
            "tdsReconciliation": self.reconcile_tds(uid, financial_year),
            "incomeAggregation": self.aggregate_total_income(uid, financial_year),
            "taxReadiness": self.get_tax_readiness(uid, financial_year),
            "salaryValidation": self.validate_salary(uid, financial_year),
            "deductionSummary": self.get_deduction_summary(uid, financial_year),
            "upcomingDeadlines": self._get_upcoming_tax_deadlines(),
        }


cross_document_intelligence_service = CrossDocumentIntelligenceService()
