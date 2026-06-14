import logging
from typing import Dict, List, Any
from datetime import datetime

from services.document_vault_service import document_vault_service
from models.vault import (
    NetWorthBreakdown, InsuranceSummary, TaxReadiness,
    MonthlyCashflow, VaultInsightsResponse,
    PortfolioValuation, AssetCategory, LiabilityItem,
    InsuranceTotals, InsurancePolicyLite,
)

logger = logging.getLogger(__name__)


class VaultInsightsService:
    """Aggregates extracted structured data across vault documents to produce insights."""

    def _get_parsed_documents(self, uid: str) -> List[Dict[str, Any]]:
        """Fetch all completed documents with structuredData, excluding third-party."""
        all_docs = document_vault_service.list_documents(uid)
        return [
            doc for doc in all_docs
            if doc.get("parseStatus") == "completed"
            and doc.get("structuredData")
            and doc.get("ownershipStatus") != "third_party"
        ]

    def get_full_insights(self, uid: str) -> Dict[str, Any]:
        """Master aggregation — returns all insight categories at once."""
        docs = self._get_parsed_documents(uid)

        # Build a type -> docs mapping
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            doc_type = doc.get("structuredData", {}).get("type", doc.get("documentType", "unknown"))
            by_type.setdefault(doc_type, []).append(doc)

        net_worth = self._compute_net_worth(by_type)
        insurance = self._compute_insurance(by_type)
        tax = self._compute_tax_readiness(by_type)
        cashflow = self._compute_cashflow(by_type)
        breakdown = {k: len(v) for k, v in by_type.items()}

        response = VaultInsightsResponse(
            netWorth=net_worth,
            insurance=insurance,
            taxReadiness=tax,
            cashflow=cashflow,
            documentBreakdown=breakdown,
            totalDocuments=len(docs)
        )
        return response.model_dump()

    def get_net_worth(self, uid: str) -> Dict[str, Any]:
        docs = self._get_parsed_documents(uid)
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            doc_type = doc.get("structuredData", {}).get("type", "unknown")
            by_type.setdefault(doc_type, []).append(doc)
        return self._compute_net_worth(by_type).model_dump()

    def get_insurance_summary(self, uid: str) -> Dict[str, Any]:
        docs = self._get_parsed_documents(uid)
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            doc_type = doc.get("structuredData", {}).get("type", "unknown")
            by_type.setdefault(doc_type, []).append(doc)
        return self._compute_insurance(by_type).model_dump()

    def get_tax_readiness(self, uid: str) -> Dict[str, Any]:
        docs = self._get_parsed_documents(uid)
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            doc_type = doc.get("structuredData", {}).get("type", "unknown")
            by_type.setdefault(doc_type, []).append(doc)
        return self._compute_tax_readiness(by_type).model_dump()

    def get_monthly_cashflow(self, uid: str) -> Dict[str, Any]:
        docs = self._get_parsed_documents(uid)
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            doc_type = doc.get("structuredData", {}).get("type", "unknown")
            by_type.setdefault(doc_type, []).append(doc)
        return self._compute_cashflow(by_type).model_dump()

    def get_portfolio_valuation(self, uid: str) -> Dict[str, Any]:
        """Simplified portfolio valuation for the 'View Detailed Report' screen.
        Returns net worth + per-category asset breakdown + individual liability
        items + insurance totals — nothing else. No cashflow, no tax readiness.
        """
        docs = self._get_parsed_documents(uid)
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in docs:
            # Prefer documentType (set by the classifier, uses canonical vault
            # keys like "cams_statement") and fall back to structuredData.type
            # only when it's missing. Doing it in the opposite order loses
            # docs whose extractor wrote a non-canonical type string.
            doc_type = (
                doc.get("documentType")
                or doc.get("structuredData", {}).get("type")
                or "unknown"
            )
            by_type.setdefault(doc_type, []).append(doc)

        # Diagnostic log so we can see why an empty vault stays empty — prints
        # the document-type histogram to the backend logs on every call.
        type_histogram = {k: len(v) for k, v in by_type.items()}
        logger.info(
            f"[portfolio_valuation] uid={uid} total_docs={len(docs)} "
            f"type_histogram={type_histogram}"
        )

        return self._compute_portfolio_valuation(by_type, len(docs)).model_dump()

    # --- Internal Computation Methods ---

    def _compute_net_worth(self, by_type: Dict[str, List]) -> NetWorthBreakdown:
        """Sum asset values from CAMS, demat, bank statements, FDs; subtract known loans."""
        mutual_funds = 0.0
        stocks = 0.0
        bank_balances = 0.0
        fixed_deposits = 0.0
        other_assets = 0.0
        total_liabilities = 0.0

        # CAMS statements → mutual funds
        for doc in by_type.get("cams_statement", []):
            sd = doc.get("structuredData", {})
            mutual_funds += self._safe_float(sd.get("totalValue", 0))

        # Demat statements → stocks
        for doc in by_type.get("demat_statement", []):
            sd = doc.get("structuredData", {})
            stocks += self._safe_float(sd.get("totalValue", 0))

        # Bank statements → closing balance
        for doc in by_type.get("bank_statement", []):
            sd = doc.get("structuredData", {})
            bank_balances += self._safe_float(sd.get("closingBalance", 0))

        # Investment proofs (FD, PPF, etc.)
        for doc in by_type.get("investment_proof", []):
            sd = doc.get("structuredData", {})
            inv_type = str(sd.get("investmentType", "")).lower()
            amount = self._safe_float(sd.get("amount", 0))
            if "fd" in inv_type or "fixed deposit" in inv_type:
                fixed_deposits += amount
            else:
                other_assets += amount

        # Loans → liabilities
        for doc in by_type.get("loan_sanction", []):
            sd = doc.get("structuredData", {})
            total_liabilities += self._safe_float(sd.get("sanctionedAmount", 0))

        # Credit card outstanding → liabilities
        for doc in by_type.get("credit_card_statement", []):
            sd = doc.get("structuredData", {})
            total_liabilities += self._safe_float(sd.get("outstandingBalance", 0))

        total_assets = mutual_funds + stocks + bank_balances + fixed_deposits + other_assets
        net_worth = total_assets - total_liabilities

        return NetWorthBreakdown(
            mutualFunds=mutual_funds,
            stocks=stocks,
            bankBalances=bank_balances,
            fixedDeposits=fixed_deposits,
            otherAssets=other_assets,
            totalAssets=total_assets,
            totalLiabilities=total_liabilities,
            netWorth=net_worth
        )

    def _compute_insurance(self, by_type: Dict[str, List]) -> InsuranceSummary:
        """Aggregate insurance policies."""
        policies = by_type.get("insurance_policy", [])
        total_life = 0.0
        total_health = 0.0
        annual_premium = 0.0
        policy_details = []

        for doc in policies:
            sd = doc.get("structuredData", {})
            policy_type = str(sd.get("policyType", "")).lower()
            sum_assured = self._safe_float(sd.get("sumAssured", 0))
            premium = self._safe_float(sd.get("premium", 0))

            # Annualize premium
            freq = str(sd.get("premiumFrequency", "annual")).lower()
            if "month" in freq:
                annual_premium += premium * 12
            elif "quarter" in freq:
                annual_premium += premium * 4
            elif "half" in freq or "semi" in freq:
                annual_premium += premium * 2
            else:
                annual_premium += premium

            if "life" in policy_type or "term" in policy_type:
                total_life += sum_assured
            elif "health" in policy_type or "medical" in policy_type:
                total_health += sum_assured
            else:
                total_life += sum_assured  # Default to life if ambiguous

            policy_details.append({
                "provider": sd.get("provider", "Unknown"),
                "policyType": sd.get("policyType", "Unknown"),
                "sumAssured": sum_assured,
                "premium": premium,
                "premiumFrequency": sd.get("premiumFrequency", "annual"),
                "policyNumber": sd.get("policyNumber", ""),
                "expiryDate": sd.get("expiryDate", ""),
                "docId": doc.get("id", ""),
                "fileName": doc.get("fileName", ""),
            })

        return InsuranceSummary(
            totalLifeCover=total_life,
            totalHealthCover=total_health,
            annualPremium=annual_premium,
            policyCount=len(policies),
            policies=policy_details
        )

    def _compute_tax_readiness(self, by_type: Dict[str, List]) -> TaxReadiness:
        """Score how ready the user is for tax filing based on uploaded documents."""
        # Tax-relevant document types with weights
        TAX_RELEVANT = {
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
            "cams_statement": 3,
            "demat_statement": 3,
        }

        uploaded = set()
        score = 0
        for doc_type, weight in TAX_RELEVANT.items():
            if doc_type in by_type and len(by_type[doc_type]) > 0:
                uploaded.add(doc_type)
                score += weight

        score = min(100, score)
        missing = [dt for dt in TAX_RELEVANT if dt not in uploaded]

        # Extract income/TDS — prefer Form 26AS total, fall back to Form 16
        total_income = 0.0
        total_tds = 0.0

        # Form 26AS is the master TDS source
        for doc in by_type.get("form_26as", []):
            sd = doc.get("structuredData", {})
            total_tds += self._safe_float(sd.get("totalTds", 0))

        # If no Form 26AS, fall back to Form 16
        if total_tds == 0:
            for doc in by_type.get("form_16", []):
                sd = doc.get("structuredData", {})
                total_tds += self._safe_float(sd.get("tds", 0))

        # Income from Form 16
        for doc in by_type.get("form_16", []):
            sd = doc.get("structuredData", {})
            total_income += self._safe_float(sd.get("grossSalary", 0))

        # Add capital gains income
        for doc in by_type.get("capital_gains_statement", []):
            sd = doc.get("structuredData", {})
            total_income += self._safe_float(sd.get("totalGains", 0))

        return TaxReadiness(
            score=score,
            uploadedDocTypes=list(uploaded),
            missingDocTypes=missing,
            totalIncome=total_income,
            totalTds=total_tds
        )

    def _compute_cashflow(self, by_type: Dict[str, List]) -> MonthlyCashflow:
        """Compute cash flow from bank statements."""
        bank_docs = by_type.get("bank_statement", [])
        if not bank_docs:
            return MonthlyCashflow(hasData=False)

        total_credits = 0.0
        total_debits = 0.0
        period = ""

        for doc in bank_docs:
            sd = doc.get("structuredData", {})
            total_credits += self._safe_float(sd.get("totalCredits", 0))
            total_debits += self._safe_float(sd.get("totalDebits", 0))
            
            # Use the most recent period
            doc_period = sd.get("period", "")
            if doc_period:
                period = doc_period

        # Fallback: if totalCredits/totalDebits not available, use opening/closing
        if total_credits == 0 and total_debits == 0:
            for doc in bank_docs:
                sd = doc.get("structuredData", {})
                opening = self._safe_float(sd.get("openingBalance", 0))
                closing = self._safe_float(sd.get("closingBalance", 0))
                if closing > opening:
                    total_credits += closing - opening
                else:
                    total_debits += opening - closing

        savings_rate = 0.0
        if total_credits > 0:
            savings_rate = round(((total_credits - total_debits) / total_credits) * 100, 1)

        return MonthlyCashflow(
            hasData=True,
            totalCredits=total_credits,
            totalDebits=total_debits,
            savingsRate=savings_rate,
            period=period
        )

    def _compute_portfolio_valuation(
        self, by_type: Dict[str, List], total_docs: int
    ) -> PortfolioValuation:
        """Aggregate assets (with source metadata), individual liabilities, and
        insurance totals into a single response tailored for the detail screen."""

        # --- Assets ---

        # Mutual Funds (CAMS)
        mf_docs = by_type.get("cams_statement", [])
        mutual_funds = sum(
            self._safe_float(d.get("structuredData", {}).get("totalValue", 0))
            for d in mf_docs
        )

        # Stocks (Demat)
        demat_docs = by_type.get("demat_statement", [])
        stocks = sum(
            self._safe_float(d.get("structuredData", {}).get("totalValue", 0))
            for d in demat_docs
        )

        # Bank balances
        bank_docs = by_type.get("bank_statement", [])
        bank_balances = sum(
            self._safe_float(d.get("structuredData", {}).get("closingBalance", 0))
            for d in bank_docs
        )

        # Fixed deposits vs other investment proofs
        inv_docs = by_type.get("investment_proof", [])
        fixed_deposits = 0.0
        other_inv = 0.0
        fd_doc_count = 0
        other_inv_doc_count = 0
        for d in inv_docs:
            sd = d.get("structuredData", {})
            inv_type = str(sd.get("investmentType", "")).lower()
            amount = self._safe_float(sd.get("amount", 0))
            if "fd" in inv_type or "fixed deposit" in inv_type:
                fixed_deposits += amount
                fd_doc_count += 1
            else:
                other_inv += amount
                other_inv_doc_count += 1

        # EPF + NPS + PPF (retirement bucket)
        epf_docs = by_type.get("epf_statement", [])
        nps_docs = by_type.get("nps_statement", [])
        ppf_docs = by_type.get("ppf_statement", [])
        epf_nps_value = 0.0
        for d in epf_docs:
            epf_nps_value += self._safe_float(d.get("structuredData", {}).get("totalBalance", 0))
        for d in nps_docs:
            epf_nps_value += self._safe_float(d.get("structuredData", {}).get("totalBalance", 0))
        for d in ppf_docs:
            epf_nps_value += self._safe_float(d.get("structuredData", {}).get("balance", 0))
        epf_nps_doc_count = len(epf_docs) + len(nps_docs) + len(ppf_docs)

        # "Other" bucket — non-FD investment proofs + misc asset types
        other_assets = other_inv

        # Build category list — always include ALL 6 buckets even when zero
        # so the UI can render a consistent grid regardless of how many
        # documents the user has uploaded.
        def _label(n: int, singular: str, plural: str, empty: str) -> str:
            if n == 0:
                return empty
            return f"from {n} {singular if n == 1 else plural}"

        categories: List[AssetCategory] = [
            AssetCategory(
                key="mutual_funds", label="Mutual Funds",
                value=mutual_funds, docCount=len(mf_docs),
                sourceLabel=_label(len(mf_docs), "CAMS stmt", "CAMS stmts", "Upload CAMS statement"),
            ),
            AssetCategory(
                key="stocks", label="Stocks",
                value=stocks, docCount=len(demat_docs),
                sourceLabel=_label(len(demat_docs), "Demat stmt", "Demat stmts", "Upload Demat statement"),
            ),
            AssetCategory(
                key="bank_balances", label="Bank Balances",
                value=bank_balances, docCount=len(bank_docs),
                sourceLabel=_label(len(bank_docs), "bank stmt", "bank stmts", "Upload bank statement"),
            ),
            AssetCategory(
                key="fixed_deposits", label="Fixed Deposits",
                value=fixed_deposits, docCount=fd_doc_count,
                sourceLabel=_label(fd_doc_count, "FD doc", "FD docs", "Upload FD receipt"),
            ),
            AssetCategory(
                key="epf_nps", label="EPF / NPS",
                value=epf_nps_value, docCount=epf_nps_doc_count,
                sourceLabel=(
                    "from retirement passbooks" if epf_nps_doc_count > 0
                    else "Upload EPF / NPS passbook"
                ),
            ),
            AssetCategory(
                key="other", label="Other",
                value=other_assets, docCount=other_inv_doc_count,
                sourceLabel=(
                    "from other investment proofs" if other_inv_doc_count > 0
                    else "SGB, Crypto, etc."
                ),
            ),
        ]

        total_assets = (
            mutual_funds + stocks + bank_balances
            + fixed_deposits + epf_nps_value + other_assets
        )

        # --- Liabilities (individual items, not totals) ---

        liabilities: List[LiabilityItem] = []

        for d in by_type.get("loan_sanction", []):
            sd = d.get("structuredData", {})
            amount = self._safe_float(sd.get("sanctionedAmount", 0))
            if amount <= 0:
                continue
            loan_type = str(sd.get("loanType", "")).strip() or "Loan"
            label_lower = loan_type.lower()
            if "home" in label_lower:
                key, label = "home_loan", "Home Loan"
            elif "personal" in label_lower:
                key, label = "personal_loan", "Personal Loan"
            elif "auto" in label_lower or "car" in label_lower or "vehicle" in label_lower:
                key, label = "auto_loan", "Auto Loan"
            elif "education" in label_lower:
                key, label = "education_loan", "Education Loan"
            else:
                key, label = "loan", loan_type.title()
            liabilities.append(LiabilityItem(
                key=key,
                label=label,
                value=amount,
                provider=sd.get("lender"),
                sourceLabel="from sanction letter",
                docId=d.get("id"),
            ))

        for d in by_type.get("credit_card_statement", []):
            sd = d.get("structuredData", {})
            amount = self._safe_float(sd.get("outstandingBalance", 0))
            if amount <= 0:
                continue
            liabilities.append(LiabilityItem(
                key="credit_card",
                label="Credit Card",
                value=amount,
                provider=sd.get("bank"),
                sourceLabel="from CC statement",
                docId=d.get("id"),
            ))

        total_liabilities = sum(l.value for l in liabilities)

        # --- Insurance totals + per-policy details with expiry status ---

        policy_docs = by_type.get("insurance_policy", [])
        life_cover = 0.0
        health_cover = 0.0
        policy_details: List[InsurancePolicyLite] = []

        for d in policy_docs:
            sd = d.get("structuredData", {})
            policy_type_raw = str(sd.get("policyType", "")).lower()
            sum_assured = self._safe_float(sd.get("sumAssured", 0))
            expiry_date_raw = sd.get("expiryDate") or ""

            if "health" in policy_type_raw or "medical" in policy_type_raw:
                ptype, label = "health", "Health Cover"
                health_cover += sum_assured
            else:
                ptype, label = "life", "Life Cover"
                life_cover += sum_assured

            policy_details.append(InsurancePolicyLite(
                type=ptype,
                label=label,
                provider=sd.get("provider"),
                sumAssured=sum_assured,
                expiryDate=expiry_date_raw or None,
                status=self._derive_policy_status(expiry_date_raw),
                docId=d.get("id"),
            ))

        insurance = InsuranceTotals(
            lifeCover=life_cover,
            healthCover=health_cover,
            policyCount=len(policy_docs),
            policies=policy_details,
        )

        return PortfolioValuation(
            netWorth=total_assets - total_liabilities,
            totalAssets=total_assets,
            totalLiabilities=total_liabilities,
            assetCategories=categories,
            liabilities=liabilities,
            insurance=insurance,
            totalDocuments=total_docs,
        )

    @staticmethod
    def _derive_policy_status(expiry_date_raw: Any) -> str:
        """Classify a policy as active / expiring_soon / expired / unknown
        based on expiryDate. Non-fatal — returns 'unknown' on parse failure.

        Handles a wide range of Indian insurance doc formats because extractors
        are inconsistent:
          - ISO:      2026-03-31, 2026/03/31
          - Dashed:   31-Mar-2026, 31-March-2026, 31-03-2026
          - Slashed:  31/03/2026
          - Spaced:   31 March 2026, 31 Mar 2026
          - Comma:    March 31, 2026 / June 8, 2024 / Mar 31 2026
        """
        if not expiry_date_raw:
            return "unknown"
        expiry_str = str(expiry_date_raw).strip()
        if not expiry_str:
            return "unknown"

        # Normalise: collapse multi-spaces, strip a trailing comma if any
        expiry_str = " ".join(expiry_str.split()).rstrip(",")

        parsed = None
        fmts = (
            # ISO-style
            "%Y-%m-%d", "%Y/%m/%d",
            # DD-MMM-YYYY variants
            "%d-%b-%Y", "%d-%B-%Y",
            # DD/MM/YYYY and DD-MM-YYYY (Indian conventional order)
            "%d/%m/%Y", "%d-%m-%Y",
            # DD MMM YYYY / DD MMMM YYYY  (e.g. "31 March 2026")
            "%d %b %Y", "%d %B %Y",
            # MMM DD, YYYY / MMMM DD, YYYY  (e.g. "June 8, 2024")
            "%b %d, %Y", "%B %d, %Y",
            # MMM DD YYYY / MMMM DD YYYY  (comma-less variant)
            "%b %d %Y", "%B %d %Y",
        )
        for fmt in fmts:
            try:
                parsed = datetime.strptime(expiry_str, fmt).date()
                break
            except ValueError:
                continue
        if parsed is None:
            return "unknown"

        today = datetime.utcnow().date()
        days_to_expiry = (parsed - today).days
        if days_to_expiry < 0:
            return "expired"
        if days_to_expiry <= 90:
            return "expiring_soon"
        return "active"

    @staticmethod
    def _safe_float(val: Any) -> float:
        """Safely convert a value to float, handling strings with commas/currency symbols."""
        if val is None:
            return 0.0
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            # Remove currency symbols, commas, spaces
            cleaned = val.replace("₹", "").replace(",", "").replace(" ", "").replace("Rs.", "").replace("Rs", "").strip()
            try:
                return float(cleaned)
            except ValueError:
                return 0.0
        return 0.0


vault_insights_service = VaultInsightsService()
