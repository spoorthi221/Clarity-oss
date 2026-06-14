"""
Seed mock Indian financial documents into Firestore for E2E ITR testing.
Simulates a Bangalore tech employee (FY 2024-25) with:
- Form 16 (employer TDS)
- Form 26AS (master TDS with a deliberate ₹12K mismatch)
- Capital gains statement (Zerodha)
- Home loan interest certificate (HDFC)
- Insurance policy (health - Star Health)
- Investment proof (ELSS - Axis MF)
- EPF statement
"""

import os, sys
from datetime import datetime
from dotenv import load_dotenv
load_dotenv(override=True)

# Firebase admin setup
from firebase_admin_setup import initialize_firebase
initialize_firebase()

import firebase_admin
from firebase_admin import firestore

db = firestore.client()

TEST_UID = "test_user_itr_e2e"
FY = "2024-25"

# Clean up previous test data
existing = db.collection("users").document(TEST_UID).collection("vault_documents").stream()
count = 0
for doc in existing:
    doc.reference.delete()
    count += 1
print(f"Cleaned {count} existing docs for {TEST_UID}")


def seed_doc(doc_id: str, data: dict):
    ref = db.collection("users").document(TEST_UID).collection("vault_documents").document(doc_id)
    ref.set(data)
    print(f"  ✅ Seeded: {data['documentType']} ({doc_id})")


# ── 1. Form 16 — Infosys Ltd ──────────────────────────────────────────────
seed_doc("form16_fy2425", {
    "documentType": "form_16",
    "documentCategory": "Tax",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "Form16_Infosys_FY2425.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "employer": "Infosys Limited",
        "employerPAN": "AAACI1195H",
        "employerTAN": "BLRI04493G",
        "employeePAN": "ABCPD1234E",
        "employeeName": "Virat Kumar",
        "assessmentYear": "2025-26",
        "grossSalary": 1840000,
        "totalDeductions": 262000,
        "taxableIncome": 1490000,
        "tds": 216000,
        "financialYear": FY,
        "basicPay": 900000,
        "hra": 360000,
        "specialAllowance": 420000,
        "standardDeduction": 75000,
        "section80C": 150000,  # employer-reported 80C
        "section80D": 25000,
        "professionalTax": 12000,
    },
    "extractionConfidence": {
        "employer": 1.0, "employeePAN": 1.0, "grossSalary": 0.9,
        "tds": 0.9, "taxableIncome": 0.9, "financialYear": 1.0,
    },
})

# ── 2. Form 26AS — with deliberate TDS mismatch ───────────────────────────
# Form 26AS shows ₹228,000 total TDS but Form 16 says ₹216,000
# The gap (₹12,000) is TDS on FD interest from HDFC Bank (Form 16A territory)
seed_doc("form26as_fy2425", {
    "documentType": "form_26as",
    "documentCategory": "Tax",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "Form26AS_FY2425.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "pan": "ABCPD1234E",
        "assessmentYear": "2025-26",
        "totalTds": 228000,          # ₹12K more than Form 16
        "totalTdsOnSalary": 216000,   # matches Form 16
        "totalTdsOnNonSalary": 12000, # FD interest TDS from HDFC Bank
        "financialYear": FY,
        "tdsByDeductor": [
            {
                "deductorName": "Infosys Limited",
                "deductorTAN": "BLRI04493G",
                "tdsAmount": 216000,
                "nature": "Salary (192)"
            },
            {
                "deductorName": "HDFC Bank Ltd",
                "deductorTAN": "MUMB12345F",
                "tdsAmount": 12000,
                "nature": "Interest other than securities (194A)"
            },
        ],
        "highValueTransactions": [],
        "refundsReceived": [],
    },
    "extractionConfidence": {
        "pan": 1.0, "totalTds": 0.9, "totalTdsOnSalary": 0.9,
        "totalTdsOnNonSalary": 0.9, "financialYear": 1.0,
    },
})

# ── 3. Capital Gains Statement — Zerodha ──────────────────────────────────
seed_doc("capgains_fy2425", {
    "documentType": "capital_gains_statement",
    "documentCategory": "Investment",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "Zerodha_TaxPnL_FY2425.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "brokerName": "Zerodha",
        "shortTermGains": 45000,
        "longTermGains": 82000,
        "totalGains": 127000,
        "financialYear": FY,
        "transactions": [
            {"stock": "TATAMOTORS", "type": "STCG", "profit": 18000},
            {"stock": "HDFCBANK", "type": "STCG", "profit": 27000},
            {"stock": "TCS", "type": "LTCG", "profit": 52000},
            {"stock": "RELIANCE", "type": "LTCG", "profit": 30000},
        ],
    },
    "extractionConfidence": {
        "shortTermGains": 0.9, "longTermGains": 0.9, "totalGains": 0.9,
    },
})

# ── 4. Home Loan Interest Certificate — HDFC ──────────────────────────────
seed_doc("homeloan_fy2425", {
    "documentType": "home_loan_interest_certificate",
    "documentCategory": "Tax",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "HDFC_HomeLoan_InterestCert_FY2425.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "lender": "HDFC Ltd",
        "loanAccountNumber": "HLOAN00123456",
        "principalRepaid": 185000,
        "interestRepaid": 195000,
        "outstandingPrincipal": 3200000,
        "financialYear": FY,
        "preConstructionInterest": 0,
    },
    "extractionConfidence": {
        "principalRepaid": 0.9, "interestRepaid": 0.9, "outstandingPrincipal": 0.9,
    },
})

# ── 5. Health Insurance Policy — Star Health ───────────────────────────────
seed_doc("insurance_health_star", {
    "documentType": "insurance_policy",
    "documentCategory": "Insurance",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "StarHealth_Policy_2025.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "insurer": "Star Health Insurance",
        "policyNumber": "P/151/2024/12345",
        "policyType": "Health",
        "insuredName": "Virat Kumar",
        "sumInsured": 500000,
        "premiumAmount": 18500,
        "premiumFrequency": "Annual",
        "startDate": "2024-04-15",
        "endDate": "2025-04-14",
        "financialYear": FY,
    },
    "extractionConfidence": {
        "premiumAmount": 0.9, "sumInsured": 0.9, "policyType": 1.0,
    },
})

# ── 6. Investment Proof — Axis ELSS Fund ───────────────────────────────────
seed_doc("investment_elss_axis", {
    "documentType": "investment_proof",
    "documentCategory": "Investment",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "Axis_ELSS_Statement_FY2425.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "investmentType": "ELSS",
        "fundName": "Axis Long Term Equity Fund",
        "amount": 100000,
        "section": "80C",
        "financialYear": FY,
        "folioNumber": "12345678/90",
        "investmentDate": "2024-06-15",
    },
    "extractionConfidence": {
        "amount": 0.9, "investmentType": 1.0, "section": 1.0,
    },
})

# ── 7. EPF Statement — EPFO ───────────────────────────────────────────────
seed_doc("epf_fy2425", {
    "documentType": "epf_statement",
    "documentCategory": "Investment",
    "parseStatus": "completed",
    "financialYear": FY,
    "fileName": "EPF_Passbook_FY2425.pdf",
    "uploadedAt": datetime.now(),
    "structuredData": {
        "uan": "101234567890",
        "memberName": "Virat Kumar",
        "employer": "Infosys Limited",
        "employeeContribution": 108000,
        "employerContribution": 108000,
        "totalBalance": 856000,
        "interestEarned": 42000,
        "financialYear": FY,
    },
    "extractionConfidence": {
        "uan": 1.0, "employeeContribution": 0.9, "totalBalance": 0.9,
    },
})

# ── 8. Salary Slip (11 months — deliberate gap for March) ─────────────────
months = ["Apr 2024", "May 2024", "Jun 2024", "Jul 2024", "Aug 2024",
          "Sep 2024", "Oct 2024", "Nov 2024", "Dec 2024", "Jan 2025", "Feb 2025"]
for i, month in enumerate(months):
    seed_doc(f"salary_slip_{i+1}", {
        "documentType": "salary_slip",
        "documentCategory": "Income",
        "parseStatus": "completed",
        "financialYear": FY,
        "fileName": f"Salary_Slip_{month.replace(' ', '_')}.pdf",
        "uploadedAt": datetime.now(),
        "structuredData": {
            "employer": "Infosys Limited",
            "grossSalary": 153333,  # ~18.4L / 12
            "netSalary": 118000,
            "basicPay": 75000,
            "hra": 30000,
            "specialAllowance": 35000,
            "deductions": 35333,
            "pf": 9000,
            "month": month,
            "financialYear": FY,
        },
        "extractionConfidence": {"grossSalary": 0.9, "netSalary": 0.9},
    })

print(f"\n🎯 Seeded {7 + len(months)} documents for user '{TEST_UID}' (FY {FY})")
print("\nScenario:")
print("  • Form 16: ₹2,16,000 TDS from Infosys")
print("  • Form 26AS: ₹2,28,000 total TDS (₹12K gap = FD interest TDS from HDFC Bank)")
print("  • Capital gains: ₹45K STCG + ₹82K LTCG = ₹1,27,000")
print("  • Home loan: ₹1,95,000 interest (Section 24b, limit ₹2L)")
print("  • ELSS: ₹1,00,000 (Section 80C)")
print("  • EPF contribution: ₹1,08,000 (Section 80C)")
print("  • Health insurance: ₹18,500 premium (Section 80D)")
print("  • 11/12 salary slips (March missing)")
print("  • Total 80C: ₹1,00,000 (ELSS) + ₹1,08,000 (EPF) + ₹1,85,000 (HL principal) = ₹3,93,000 → capped at ₹1,50,000")
print("  • Expected TDS mismatch alert: ₹12K gap between Form 16 and Form 26AS")
print("  • Expected missing salary slip alert: March 2025")
