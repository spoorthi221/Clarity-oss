import logging
from typing import Dict, List, Any
from datetime import datetime, timedelta

from services.document_vault_service import document_vault_service
from models.vault import VaultAlertSchema

logger = logging.getLogger(__name__)


class VaultAlertsService:
    """Scans vault documents for actionable alerts: expiries, deadlines, missing docs, stale data."""

    # Tax filing deadlines for India (approximate)
    TAX_DEADLINES = {
        "itr_filing": {"month": 7, "day": 31, "label": "ITR Filing Deadline"},
        "advance_tax_q1": {"month": 6, "day": 15, "label": "Advance Tax Q1"},
        "advance_tax_q2": {"month": 9, "day": 15, "label": "Advance Tax Q2"},
        "advance_tax_q3": {"month": 12, "day": 15, "label": "Advance Tax Q3"},
        "advance_tax_q4": {"month": 3, "day": 15, "label": "Advance Tax Q4"},
    }

    def get_alerts(self, uid: str) -> List[Dict[str, Any]]:
        """Generate all alerts for a user based on their vault documents."""
        all_docs = document_vault_service.list_documents(uid)
        parsed_docs = [
            doc for doc in all_docs
            if doc.get("parseStatus") == "completed" and doc.get("structuredData")
        ]
        parsed_docs = [d for d in parsed_docs if d.get("ownershipStatus") != "third_party"]

        alerts = []

        # Build type mapping
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for doc in parsed_docs:
            doc_type = doc.get("structuredData", {}).get("type", doc.get("documentType", "unknown"))
            by_type.setdefault(doc_type, []).append(doc)

        # 1. Insurance expiry alerts
        alerts.extend(self._check_insurance_expiry(by_type))

        # 2. Tax deadline alerts
        alerts.extend(self._check_tax_deadlines(by_type))

        # 3. Missing document alerts
        alerts.extend(self._check_missing_documents(by_type))

        # 4. Stale data alerts
        alerts.extend(self._check_stale_data(parsed_docs))

        # 5. Loan EMI alerts
        alerts.extend(self._check_loan_emi(by_type))

        # 6. Credit card due date alerts
        alerts.extend(self._check_credit_card_due(by_type))

        return [alert.model_dump() for alert in alerts]

    def _check_insurance_expiry(self, by_type: Dict[str, List]) -> List[VaultAlertSchema]:
        """Check if any insurance policy expires within 90 days."""
        alerts = []
        now = datetime.utcnow()

        for doc in by_type.get("insurance_policy", []):
            sd = doc.get("structuredData", {})
            expiry_str = sd.get("expiryDate", "")
            if not expiry_str:
                continue

            expiry_date = self._parse_date(expiry_str)
            if not expiry_date:
                continue

            days_until = (expiry_date - now).days

            if days_until < 0:
                alerts.append(VaultAlertSchema(
                    type="insurance_expiry",
                    severity="critical",
                    title="Insurance Policy Expired",
                    message=f"Your {sd.get('policyType', 'insurance')} policy with {sd.get('provider', 'Unknown')} expired {abs(days_until)} days ago. Renew immediately.",
                    relatedDocId=doc.get("id"),
                    actionLabel="Review Policy"
                ))
            elif days_until <= 30:
                alerts.append(VaultAlertSchema(
                    type="insurance_expiry",
                    severity="critical",
                    title="Insurance Expiring Soon",
                    message=f"Your {sd.get('policyType', 'insurance')} policy with {sd.get('provider', 'Unknown')} expires in {days_until} days. Renew soon.",
                    relatedDocId=doc.get("id"),
                    actionLabel="Renew Now"
                ))
            elif days_until <= 90:
                alerts.append(VaultAlertSchema(
                    type="insurance_expiry",
                    severity="warning",
                    title="Insurance Renewal Coming Up",
                    message=f"Your {sd.get('policyType', 'insurance')} policy with {sd.get('provider', 'Unknown')} expires in {days_until} days.",
                    relatedDocId=doc.get("id"),
                    actionLabel="Set Reminder"
                ))

        return alerts

    def _check_tax_deadlines(self, by_type: Dict[str, List]) -> List[VaultAlertSchema]:
        """Check proximity to tax deadlines and whether user has the required docs."""
        alerts = []
        now = datetime.utcnow()

        for key, deadline in self.TAX_DEADLINES.items():
            # Build this year's deadline date
            deadline_date = datetime(now.year, deadline["month"], deadline["day"])
            # If deadline already passed this year, check next year
            if deadline_date < now:
                deadline_date = datetime(now.year + 1, deadline["month"], deadline["day"])

            days_until = (deadline_date - now).days

            if days_until <= 60 and key == "itr_filing":
                has_form16 = len(by_type.get("form_16", [])) > 0
                has_itr = len(by_type.get("tax_return", [])) > 0

                if not has_form16:
                    alerts.append(VaultAlertSchema(
                        type="tax_deadline",
                        severity="warning" if days_until > 30 else "critical",
                        title=f"{deadline['label']} in {days_until} Days",
                        message="You haven't uploaded Form 16 yet. Upload it to track your tax readiness.",
                        actionLabel="Upload Form 16"
                    ))
                elif not has_itr:
                    alerts.append(VaultAlertSchema(
                        type="tax_deadline",
                        severity="info",
                        title=f"{deadline['label']} in {days_until} Days",
                        message="You have Form 16 but no ITR filed yet. Ensure you file before the deadline.",
                        actionLabel="Check Tax Readiness"
                    ))

        return alerts

    def _check_missing_documents(self, by_type: Dict[str, List]) -> List[VaultAlertSchema]:
        """Cross-reference documents to suggest what's missing."""
        alerts = []

        # If user has insurance but no nominees listed
        for doc in by_type.get("insurance_policy", []):
            sd = doc.get("structuredData", {})
            nominees = sd.get("nominees")
            if not nominees or (isinstance(nominees, list) and len(nominees) == 0):
                alerts.append(VaultAlertSchema(
                    type="missing_document",
                    severity="info",
                    title="Nominee Details Missing",
                    message=f"Your {sd.get('policyType', 'insurance')} policy with {sd.get('provider', 'Unknown')} has no nominee listed. This is important for claims.",
                    relatedDocId=doc.get("id"),
                    actionLabel="Update Nominees"
                ))

        # If user has salary slips but no Form 16
        has_salary = len(by_type.get("salary_slip", [])) > 0
        has_form16 = len(by_type.get("form_16", [])) > 0
        if has_salary and not has_form16:
            alerts.append(VaultAlertSchema(
                type="missing_document",
                severity="info",
                title="Form 16 Not Uploaded",
                message="You have salary slips but no Form 16. Upload Form 16 from your employer for a complete tax picture.",
                actionLabel="Upload Form 16"
            ))

        # If user has investments but no CAMS statement
        has_investments = len(by_type.get("investment_proof", [])) > 0
        has_cams = len(by_type.get("cams_statement", [])) > 0
        if has_investments and not has_cams:
            alerts.append(VaultAlertSchema(
                type="missing_document",
                severity="info",
                title="CAMS Statement Missing",
                message="You have investment documents but no consolidated CAMS statement. Upload one to see your complete mutual fund portfolio.",
                actionLabel="Upload CAMS Statement"
            ))

        return alerts

    def _check_stale_data(self, docs: List[Dict[str, Any]]) -> List[VaultAlertSchema]:
        """Alert if key document types haven't been updated recently."""
        alerts = []
        now = datetime.utcnow()

        STALE_THRESHOLD_DAYS = 90  # 3 months

        # Group by type and find the most recent upload
        latest_by_type: Dict[str, datetime] = {}
        for doc in docs:
            doc_type = doc.get("structuredData", {}).get("type", doc.get("documentType", "unknown"))
            created = doc.get("createdAt")

            if isinstance(created, str):
                created = self._parse_date(created)
            elif hasattr(created, 'timestamp'):
                # Firestore DatetimeWithNanoseconds
                created = datetime.fromtimestamp(created.timestamp()) if hasattr(created, 'timestamp') else None

            if created and (doc_type not in latest_by_type or created > latest_by_type[doc_type]):
                latest_by_type[doc_type] = created

        # Check staleness for key types
        TRACKABLE = {"bank_statement": "Bank Statement", "salary_slip": "Salary Slip"}
        for doc_type, label in TRACKABLE.items():
            if doc_type in latest_by_type:
                days_old = (now - latest_by_type[doc_type]).days
                if days_old > STALE_THRESHOLD_DAYS:
                    alerts.append(VaultAlertSchema(
                        type="stale_data",
                        severity="info",
                        title=f"{label} is {days_old} Days Old",
                        message=f"Your most recent {label} was uploaded {days_old} days ago. Upload a newer one for accurate insights.",
                        actionLabel=f"Upload Latest {label}"
                    ))

        return alerts

    def _check_loan_emi(self, by_type: Dict[str, List]) -> List[VaultAlertSchema]:
        """Alert about upcoming EMI payments from loan documents."""
        alerts = []
        now = datetime.utcnow()

        for doc in by_type.get("loan_sanction", []):
            sd = doc.get("structuredData", {})
            emi = sd.get("emi")
            emi_start = sd.get("emiStartDate", "")
            lender = sd.get("lender", "Unknown")
            loan_type = sd.get("loanType", "loan")

            if emi and emi_start:
                alerts.append(VaultAlertSchema(
                    type="loan_emi_due",
                    severity="info",
                    title=f"{loan_type.title()} EMI Active",
                    message=f"You have an active {loan_type} with {lender}. Monthly EMI: ₹{emi}.",
                    relatedDocId=doc.get("id"),
                    actionLabel="View Loan Details"
                ))

        return alerts

    def _check_credit_card_due(self, by_type: Dict[str, List]) -> List[VaultAlertSchema]:
        """Alert about upcoming credit card payment due dates."""
        alerts = []
        now = datetime.utcnow()

        for doc in by_type.get("credit_card_statement", []):
            sd = doc.get("structuredData", {})
            due_str = sd.get("dueDate", "")
            bank = sd.get("bank", "Unknown")
            outstanding = sd.get("outstandingBalance", 0)

            if not due_str:
                continue

            due_date = self._parse_date(due_str)
            if not due_date:
                continue

            days_until = (due_date - now).days

            if days_until < 0:
                alerts.append(VaultAlertSchema(
                    type="loan_emi_due",
                    severity="critical",
                    title="Credit Card Payment Overdue",
                    message=f"Your {bank} credit card payment of ₹{outstanding} was due {abs(days_until)} days ago.",
                    relatedDocId=doc.get("id"),
                    actionLabel="Pay Now"
                ))
            elif days_until <= 7:
                alerts.append(VaultAlertSchema(
                    type="loan_emi_due",
                    severity="warning",
                    title="Credit Card Payment Due Soon",
                    message=f"Your {bank} credit card payment of ₹{outstanding} is due in {days_until} days.",
                    relatedDocId=doc.get("id"),
                    actionLabel="Pay Now"
                ))

        return alerts

    @staticmethod
    def _parse_date(date_str: str):
        """Try multiple date formats to parse a date string."""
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


vault_alerts_service = VaultAlertsService()
