import type { VaultCollection } from "../../../lib/api";

export type DocumentDestination = {
  documentType: string;
  label: string;
  collectionName: string;
  folderName: string;
};

const DOCUMENT_DESTINATIONS: Record<string, DocumentDestination> = {
  // ── Tax Documents ──
  form_16: {
    documentType: "form_16",
    label: "Form 16",
    collectionName: "Tax Documents",
    folderName: "Form 16",
  },
  form_16a: {
    documentType: "form_16a",
    label: "Form 16A",
    collectionName: "Tax Documents",
    folderName: "Form 16A",
  },
  form_15g: {
    documentType: "form_15g",
    label: "Form 15G",
    collectionName: "Tax Documents",
    folderName: "TDS Declarations",
  },
  form_15h: {
    documentType: "form_15h",
    label: "Form 15H",
    collectionName: "Tax Documents",
    folderName: "TDS Declarations",
  },
  form_26as: {
    documentType: "form_26as",
    label: "Form 26AS",
    collectionName: "Tax Documents",
    folderName: "Form 26AS",
  },
  tax_return: {
    documentType: "tax_return",
    label: "Tax Return",
    collectionName: "Tax Documents",
    folderName: "ITR Returns",
  },
  itr_acknowledgement: {
    documentType: "itr_acknowledgement",
    label: "ITR Acknowledgement",
    collectionName: "Tax Documents",
    folderName: "ITR Returns",
  },
  challan_280: {
    documentType: "challan_280",
    label: "Challan 280",
    collectionName: "Tax Documents",
    folderName: "Tax Challans",
  },
  capital_gains_statement: {
    documentType: "capital_gains_statement",
    label: "Capital Gains Statement",
    collectionName: "Tax Documents",
    folderName: "Capital Gains",
  },
  investment_proof: {
    documentType: "investment_proof",
    label: "Investment Proof",
    collectionName: "Tax Documents",
    folderName: "Investment Proofs",
  },
  salary_slip: {
    documentType: "salary_slip",
    label: "Salary Slip",
    collectionName: "Tax Documents",
    folderName: "Salary Slips",
  },

  // ── Banking ──
  bank_statement: {
    documentType: "bank_statement",
    label: "Bank Statement",
    collectionName: "Banking",
    folderName: "Bank Statements",
  },
  credit_card_statement: {
    documentType: "credit_card_statement",
    label: "Credit Card Statement",
    collectionName: "Banking",
    folderName: "Credit Card Statements",
  },
  fd_receipt: {
    documentType: "fd_receipt",
    label: "FD Receipt",
    collectionName: "Banking",
    folderName: "Fixed Deposits",
  },
  cancelled_cheque: {
    documentType: "cancelled_cheque",
    label: "Cancelled Cheque",
    collectionName: "Banking",
    folderName: "Cancelled Cheques",
  },

  // ── Investments ──
  cams_statement: {
    documentType: "cams_statement",
    label: "CAMS Statement",
    collectionName: "Investments",
    folderName: "Mutual Funds",
  },
  cas_statement: {
    documentType: "cas_statement",
    label: "CAS Statement",
    collectionName: "Investments",
    folderName: "Mutual Funds",
  },
  demat_statement: {
    documentType: "demat_statement",
    label: "Demat Statement",
    collectionName: "Investments",
    folderName: "Stocks",
  },
  broker_contract_note: {
    documentType: "broker_contract_note",
    label: "Broker Contract Note",
    collectionName: "Investments",
    folderName: "Trade Confirmations",
  },
  epf_statement: {
    documentType: "epf_statement",
    label: "EPF Statement",
    collectionName: "Investments",
    folderName: "EPF / Provident Fund",
  },
  nps_statement: {
    documentType: "nps_statement",
    label: "NPS Statement",
    collectionName: "Investments",
    folderName: "NPS",
  },
  ppf_statement: {
    documentType: "ppf_statement",
    label: "PPF Statement",
    collectionName: "Investments",
    folderName: "PPF",
  },
  sgb_certificate: {
    documentType: "sgb_certificate",
    label: "Sovereign Gold Bond",
    collectionName: "Investments",
    folderName: "Gold Bonds",
  },
  nsc_certificate: {
    documentType: "nsc_certificate",
    label: "NSC Certificate",
    collectionName: "Investments",
    folderName: "NSC",
  },
  sukanya_samriddhi_passbook: {
    documentType: "sukanya_samriddhi_passbook",
    label: "Sukanya Samriddhi",
    collectionName: "Investments",
    folderName: "Sukanya Samriddhi",
  },
  dividend_statement: {
    documentType: "dividend_statement",
    label: "Dividend Statement",
    collectionName: "Investments",
    folderName: "Dividends",
  },
  esop_letter: {
    documentType: "esop_letter",
    label: "ESOP Letter",
    collectionName: "Investments",
    folderName: "ESOPs",
  },

  // ── Insurance ──
  insurance_policy: {
    documentType: "insurance_policy",
    label: "Insurance Policy",
    collectionName: "Insurance",
    folderName: "Insurance Policies",
  },
  health_claim_settlement: {
    documentType: "health_claim_settlement",
    label: "Health Claim Settlement",
    collectionName: "Insurance",
    folderName: "Claim Settlements",
  },

  // ── Loans & EMIs ──
  loan_sanction: {
    documentType: "loan_sanction",
    label: "Loan Sanction Letter",
    collectionName: "Loans & EMIs",
    folderName: "Loan Documents",
  },
  loan_repayment_schedule: {
    documentType: "loan_repayment_schedule",
    label: "Loan Repayment Schedule",
    collectionName: "Loans & EMIs",
    folderName: "Repayment Schedules",
  },
  home_loan_interest_certificate: {
    documentType: "home_loan_interest_certificate",
    label: "Home Loan Interest Certificate",
    collectionName: "Loans & EMIs",
    folderName: "Interest Certificates",
  },

  // ── Identity & KYC ──
  pan_card: {
    documentType: "pan_card",
    label: "PAN Card",
    collectionName: "Identity & KYC",
    folderName: "PAN",
  },
  aadhaar_card: {
    documentType: "aadhaar_card",
    label: "Aadhaar Card",
    collectionName: "Identity & KYC",
    folderName: "Aadhaar",
  },
  passport: {
    documentType: "passport",
    label: "Passport",
    collectionName: "Identity & KYC",
    folderName: "Passport",
  },
  driving_license: {
    documentType: "driving_license",
    label: "Driving License",
    collectionName: "Identity & KYC",
    folderName: "Driving License",
  },
  voter_id: {
    documentType: "voter_id",
    label: "Voter ID",
    collectionName: "Identity & KYC",
    folderName: "Voter ID",
  },

  // ── Property ──
  property_deed: {
    documentType: "property_deed",
    label: "Property Deed",
    collectionName: "Property",
    folderName: "Property Deeds",
  },
  rent_receipt: {
    documentType: "rent_receipt",
    label: "Rent Receipt",
    collectionName: "Property",
    folderName: "Rent Receipts",
  },
  property_tax_receipt: {
    documentType: "property_tax_receipt",
    label: "Property Tax Receipt",
    collectionName: "Property",
    folderName: "Property Tax",
  },

  // ── Receipts & Bills ──
  gst_invoice: {
    documentType: "gst_invoice",
    label: "GST Invoice",
    collectionName: "Receipts & Bills",
    folderName: "GST Invoices",
  },
  receipt: {
    documentType: "receipt",
    label: "Receipt",
    collectionName: "Receipts & Bills",
    folderName: "General Receipts",
  },

  // ── Education ──
  marksheet: {
    documentType: "marksheet",
    label: "Marksheet",
    collectionName: "Education",
    folderName: "Marksheets",
  },
  certificate: {
    documentType: "certificate",
    label: "Certificate",
    collectionName: "Education",
    folderName: "Certificates",
  },

  // ── AIS / TIS (ITR cross-check) ──
  ais_statement: {
    documentType: "ais_statement",
    label: "Annual Information Statement",
    collectionName: "Tax Documents",
    folderName: "AIS / TIS",
  },
  tis_summary: {
    documentType: "tis_summary",
    label: "Taxpayer Information Summary",
    collectionName: "Tax Documents",
    folderName: "AIS / TIS",
  },

  // ── Tax Deduction Proofs ──
  donation_receipt_80g: {
    documentType: "donation_receipt_80g",
    label: "Donation Receipt (80G)",
    collectionName: "Tax Documents",
    folderName: "Donation Receipts",
  },
  tuition_fee_receipt: {
    documentType: "tuition_fee_receipt",
    label: "Tuition Fee Receipt",
    collectionName: "Tax Documents",
    folderName: "Tuition Fees",
  },
  medical_bill: {
    documentType: "medical_bill",
    label: "Medical Bill",
    collectionName: "Tax Documents",
    folderName: "Medical Bills",
  },
  education_loan_certificate: {
    documentType: "education_loan_certificate",
    label: "Education Loan Certificate",
    collectionName: "Tax Documents",
    folderName: "Education Loan",
  },
  hra_rent_agreement: {
    documentType: "hra_rent_agreement",
    label: "HRA Rent Agreement",
    collectionName: "Tax Documents",
    folderName: "HRA Proofs",
  },

  // ── Additional Investment Documents ──
  lic_premium_receipt: {
    documentType: "lic_premium_receipt",
    label: "LIC Premium Receipt",
    collectionName: "Investments",
    folderName: "LIC / Endowment",
  },
  ulip_statement: {
    documentType: "ulip_statement",
    label: "ULIP Statement",
    collectionName: "Investments",
    folderName: "ULIPs",
  },
  pms_statement: {
    documentType: "pms_statement",
    label: "PMS Statement",
    collectionName: "Investments",
    folderName: "Portfolio Management",
  },
  corporate_bond_certificate: {
    documentType: "corporate_bond_certificate",
    label: "Corporate Bond Certificate",
    collectionName: "Investments",
    folderName: "Bonds",
  },
  tax_free_bond_certificate: {
    documentType: "tax_free_bond_certificate",
    label: "Tax-Free Bond Certificate",
    collectionName: "Investments",
    folderName: "Bonds",
  },
  sip_confirmation: {
    documentType: "sip_confirmation",
    label: "SIP Confirmation",
    collectionName: "Investments",
    folderName: "Mutual Funds",
  },
  elss_statement: {
    documentType: "elss_statement",
    label: "ELSS Statement",
    collectionName: "Investments",
    folderName: "ELSS",
  },

  // ── Employment & Retirement ──
  gratuity_statement: {
    documentType: "gratuity_statement",
    label: "Gratuity Statement",
    collectionName: "Financial Statements",
    folderName: "Gratuity",
  },
  pension_payment_order: {
    documentType: "pension_payment_order",
    label: "Pension Payment Order",
    collectionName: "Financial Statements",
    folderName: "Pension",
  },
  leave_encashment_statement: {
    documentType: "leave_encashment_statement",
    label: "Leave Encashment Statement",
    collectionName: "Financial Statements",
    folderName: "Leave Encashment",
  },
  superannuation_statement: {
    documentType: "superannuation_statement",
    label: "Superannuation Statement",
    collectionName: "Investments",
    folderName: "Superannuation",
  },

  // ── Legal / Property ──
  rental_agreement: {
    documentType: "rental_agreement",
    label: "Rental Agreement",
    collectionName: "Property",
    folderName: "Rental Agreements",
  },
  sale_agreement: {
    documentType: "sale_agreement",
    label: "Sale Agreement",
    collectionName: "Property",
    folderName: "Sale Agreements",
  },
  will: {
    documentType: "will",
    label: "Will",
    collectionName: "Other Documents",
    folderName: "Legal Documents",
  },
  power_of_attorney: {
    documentType: "power_of_attorney",
    label: "Power of Attorney",
    collectionName: "Other Documents",
    folderName: "Legal Documents",
  },

  // ── Utility / Address Proof ──
  utility_bill: {
    documentType: "utility_bill",
    label: "Utility Bill",
    collectionName: "Receipts & Bills",
    folderName: "Utility Bills",
  },
};

export function humanizeDocumentType(documentType: string): string {
  const destination = getDestinationForDocumentType(documentType);
  if (destination) return destination.label;
  return documentType.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

export function getDestinationForDocumentType(documentType?: string | null): DocumentDestination | null {
  if (!documentType) return null;
  return DOCUMENT_DESTINATIONS[documentType] || null;
}

export function getDestinationPathLabel(documentType?: string | null): string | null {
  const destination = getDestinationForDocumentType(documentType);
  if (!destination) return null;
  return `${destination.collectionName} / ${destination.folderName}`;
}

export function findCollectionIdByDestination(
  collections: VaultCollection[],
  documentType?: string | null,
): string | null {
  const destination = getDestinationForDocumentType(documentType);
  if (!destination) return null;
  return collections.find((collection) => collection.name === destination.collectionName)?.id || null;
}
