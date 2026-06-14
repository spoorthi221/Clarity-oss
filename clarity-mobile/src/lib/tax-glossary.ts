/**
 * Indian-tax-jargon glossary — short explanations surfaced via HelpIcon
 * popovers across the tax intelligence flow. Audit (H3) flagged that
 * first-time filers cannot make sense of "Section 80CCD: NPS can unlock
 * extra tax benefit beyond standard deductions" without context. Keep
 * entries terse (1–2 sentences) since they render inside a small Modal.
 *
 * Add a new entry by inserting a (key → entry) pair below; HelpIcon will
 * pick it up automatically. Keys should match the on-screen label exactly
 * (case-sensitive) so consumers don't have to remap.
 */
export type GlossaryEntry = {
  /** Display name shown as the popover title. */
  term: string;
  /** Optional spelled-out form (e.g., "Tax Deducted at Source"). */
  expansion?: string;
  /** 1–2 sentence plain-language explanation. */
  description: string;
};

export const TAX_GLOSSARY: Record<string, GlossaryEntry> = {
  TDS: {
    term: "TDS",
    expansion: "Tax Deducted at Source",
    description:
      "Tax your employer or bank withholds and pays to the IT department on your behalf. The amount appears on Form 16 (salary) or Form 16A (other income) and is cross-checked against Form 26AS.",
  },
  HRA: {
    term: "HRA",
    expansion: "House Rent Allowance",
    description:
      "Salary component that's exempt from tax if you live in a rented home. Requires monthly rent receipts and your landlord's PAN if rent exceeds ₹1 lakh per year.",
  },
  "Section 80C": {
    term: "Section 80C",
    description:
      "Old-regime deduction up to ₹1.5 lakh covering investments like PPF, ELSS, EPF, LIC premiums, principal on home loan, and tuition fees for up to two children.",
  },
  "Section 80D": {
    term: "Section 80D",
    description:
      "Old-regime deduction for health insurance premiums — ₹25,000 for self/family below 60, plus an additional ₹25,000 (₹50,000 for senior parents) when paying for parents' cover.",
  },
  "Section 24(b)": {
    term: "Section 24(b)",
    description:
      "Old-regime deduction up to ₹2 lakh per year on home-loan interest for a self-occupied property. Requires the home loan interest certificate from your lender.",
  },
  "Section 80CCD": {
    term: "Section 80CCD",
    description:
      "NPS-related deductions. 80CCD(1B) gives an extra ₹50,000 above the 80C limit; 80CCD(2) covers employer NPS contributions, capped at 10% of salary (14% for central govt employees).",
  },
  "Form 16": {
    term: "Form 16",
    description:
      "Annual TDS certificate issued by your employer summarising your salary, deductions claimed under Chapter VI-A, and tax deducted. Required for salaried filers.",
  },
  "Form 26AS": {
    term: "Form 26AS",
    description:
      "Consolidated tax statement from the IT department listing all TDS reported on your PAN — by employers, banks, and any other deductors. Cross-check against Form 16 to catch mismatches.",
  },
  FY: {
    term: "Financial Year",
    expansion: "FY",
    description:
      "Indian tax year, running 1 April → 31 March. FY 2025-26 covers April 2025 to March 2026. Income earned in this window is taxed in the next assessment year.",
  },
  AY: {
    term: "Assessment Year",
    expansion: "AY",
    description:
      "The year following the FY, when income is assessed and ITR filed. Income earned in FY 2024-25 is assessed in AY 2025-26 — pick the FY when filing returns, not the AY.",
  },
  "Tax Readiness": {
    term: "Tax Readiness",
    description:
      "Score from 0 to 100 reflecting how complete your document set is for filing this year's ITR. A higher score means fewer missing documents and lower chance of follow-up notices.",
  },
  "TDS Reconciliation": {
    term: "TDS Reconciliation",
    description:
      "Comparison between TDS shown on your Form 16 and Form 26AS. A non-zero gap means employer or bank reporting differs from what the IT department recorded — direction matters for ITR action.",
  },
};

export type GlossaryKey = keyof typeof TAX_GLOSSARY;

/** Loose section-label → glossary key mapping for free-form deduction sections. */
export function getGlossaryKeyForSection(section: string): string | null {
  const normalized = section.toUpperCase();
  if (normalized.includes("80CCD")) return "Section 80CCD";
  if (normalized.includes("80C")) return "Section 80C";
  if (normalized.includes("80D")) return "Section 80D";
  if (normalized.includes("24(B)") || normalized.includes("24B")) return "Section 24(b)";
  return null;
}
