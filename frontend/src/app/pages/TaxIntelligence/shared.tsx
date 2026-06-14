import { motion } from "motion/react";
import {
  Award,
  Briefcase,
  Building2,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FileText,
  Home,
  IndianRupee,
  Landmark,
  PiggyBank,
  Receipt,
  Shield,
  TrendingUp,
} from "lucide-react";

export type TaxStep = 1 | 2 | 3 | 4 | 5;

export interface DocGroups {
  title: string;
  subtitle: string;
  icon: typeof FileText;
  accent: string;
  bg: string;
  types: string[];
}

export interface RequiredDoc {
  type: string;
  label: string;
  icon: typeof FileText;
  description: string;
}

export type FullReport = {
  status?: string;
  taxReadiness?: Record<string, unknown>;
  incomeAggregation?: {
    totalIncome?: number;
    sources?: Array<{ source?: string; category?: string; amount?: number }>;
  };
  tdsReconciliation?: Record<string, unknown>;
  deductionSummary?: Record<string, unknown>;
  upcomingDeadlines?: Array<{
    title?: string;
    date?: string;
    description?: string;
    status?: string;
    daysLeft?: number;
  }>;
};

export const STEPS = [
  { num: 1 as const, label: "Upload", shortLabel: "Upload", subtitle: "Gather documents" },
  { num: 2 as const, label: "Extract", shortLabel: "Extract", subtitle: "AI processing" },
  { num: 3 as const, label: "Deductions", shortLabel: "Deductions", subtitle: "Income & savings" },
  { num: 4 as const, label: "Optimize", shortLabel: "Optimize", subtitle: "Maximize savings" },
  { num: 5 as const, label: "Report", shortLabel: "Report", subtitle: "Full dashboard" },
];

export const REQUIRED_DOCS: RequiredDoc[] = [
  { type: "form_16", label: "Form 16", icon: Receipt, description: "Employer TDS certificate" },
  { type: "form_26as", label: "Form 26AS", icon: FileText, description: "Annual TDS statement" },
  { type: "bank_statement", label: "Bank Statement", icon: Landmark, description: "Savings / current account" },
  { type: "salary_slip", label: "Salary Slips", icon: IndianRupee, description: "Monthly payslip" },
  { type: "investment_proof", label: "Investment Proofs", icon: TrendingUp, description: "80C \u2014 PPF, ELSS, LIC etc." },
  { type: "rent_receipt", label: "Rent Receipts", icon: Home, description: "HRA exemption proof" },
  { type: "capital_gains_statement", label: "Capital Gains", icon: Briefcase, description: "Equity / MF gains" },
  { type: "home_loan_interest_certificate", label: "Home Loan Cert", icon: Home, description: "Section 24(b) deduction" },
  { type: "health_insurance", label: "Health Insurance", icon: Shield, description: "Section 80D premium" },
  { type: "form_16a", label: "Form 16A", icon: Receipt, description: "TDS on non-salary income" },
];

export const DOC_GROUPS: DocGroups[] = [
  {
    title: "Income & TDS",
    subtitle: "The salary and withholding documents that anchor the rest of the planner.",
    icon: Building2,
    accent: "#C8A96F",
    bg: "rgba(200,169,111,0.08)",
    types: ["form_16", "salary_slip", "form_26as", "form_16a"],
  },
  {
    title: "Deductions & Reliefs",
    subtitle: "Proofs that reduce taxable income and improve your filing readiness.",
    icon: PiggyBank,
    accent: "#2C4E34",
    bg: "rgba(44,78,52,0.08)",
    types: ["investment_proof", "rent_receipt", "home_loan_interest_certificate", "health_insurance"],
  },
  {
    title: "Banking & Capital Gains",
    subtitle: "Supporting records for reconciliations, gains, and cash movement.",
    icon: TrendingUp,
    accent: "#B85C38",
    bg: "rgba(184,92,56,0.08)",
    types: ["bank_statement", "capital_gains_statement"],
  },
] as const;

export const FY_OPTIONS = ["2023-24", "2024-25", "2025-26"];

export function fmtINR(n: number) {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(n);
}

export function incomeIcon(source: string) {
  const s = source?.toLowerCase() || "";
  if (s.includes("salary") || s.includes("employment")) return Briefcase;
  if (s.includes("capital") || s.includes("gain")) return TrendingUp;
  if (s.includes("dividend")) return Award;
  if (s.includes("interest") || s.includes("fd") || s.includes("savings")) return Landmark;
  if (s.includes("rent") || s.includes("house") || s.includes("property")) return Home;
  if (s.includes("business") || s.includes("profession")) return Building2;
  return IndianRupee;
}

// ─── Stepper ─────────────────────────────────────────────────────────────────

export function StepperBar({
  currentStep,
  completedSteps,
  onStepClick,
}: {
  currentStep: TaxStep;
  completedSteps: Set<number>;
  onStepClick: (step: TaxStep) => void;
}) {
  return (
    <div className="w-full mb-8">
      {/* Desktop stepper */}
      <div className="hidden sm:flex items-center justify-between relative px-4">
        <div className="absolute top-5 left-12 right-12 h-[2px]" style={{ backgroundColor: "#E8E0D4" }} />
        <div
          className="absolute top-5 left-12 h-[2px] transition-all duration-500"
          style={{
            backgroundColor: "#C8A96F",
            width: `${((Math.max(currentStep - 1, 0)) / 4) * 100}%`,
            maxWidth: "calc(100% - 6rem)",
          }}
        />
        {STEPS.map((step) => {
          const isActive = currentStep === step.num;
          const isCompleted = completedSteps.has(step.num);
          const isClickable = isCompleted || step.num <= currentStep;
          return (
            <button
              key={step.num}
              onClick={() => isClickable && onStepClick(step.num)}
              className="relative flex flex-col items-center gap-2 z-10"
              style={{ cursor: isClickable ? "pointer" : "default" }}
              disabled={!isClickable}
            >
              <motion.div
                animate={{
                  scale: isActive ? 1.15 : 1,
                  boxShadow: isActive ? "0 0 0 4px rgba(200,169,111,0.2)" : "0 0 0 0px rgba(200,169,111,0)",
                }}
                transition={{ type: "spring", stiffness: 300, damping: 20 }}
                className="w-10 h-10 rounded-full flex items-center justify-center text-sm font-bold"
                style={{
                  backgroundColor: isCompleted ? "#2C4E34" : isActive ? "#C8A96F" : "#FFFFFF",
                  border: isCompleted || isActive ? "none" : "2px solid #E8E0D4",
                  color: isCompleted || isActive ? "#FFFFFF" : "#9A948C",
                }}
              >
                {isCompleted ? <Check className="w-4 h-4" /> : step.num}
              </motion.div>
              <div className="flex flex-col items-center">
                <span className="text-[11px] font-bold uppercase tracking-wider" style={{ color: isActive ? "#C8A96F" : isCompleted ? "#2C4E34" : "#9A948C" }}>
                  {step.label}
                </span>
                <span className="text-[9px] mt-0.5" style={{ color: isActive ? "#78716C" : "#B8B0A4" }}>
                  {step.subtitle}
                </span>
              </div>
            </button>
          );
        })}
      </div>
      {/* Mobile stepper */}
      <div className="flex sm:hidden items-center gap-1.5 px-1">
        {STEPS.map((step) => {
          const isActive = currentStep === step.num;
          const isCompleted = completedSteps.has(step.num);
          return (
            <div key={step.num} className="flex-1 flex flex-col items-center gap-1">
              <div
                className="w-full h-2 rounded-full transition-all duration-500"
                style={{ backgroundColor: isCompleted ? "#2C4E34" : isActive ? "#C8A96F" : "#E8E0D4" }}
              />
              <span className="text-[9px] font-bold uppercase tracking-wide" style={{ color: isActive ? "#C8A96F" : isCompleted ? "#2C4E34" : "#9A948C" }}>
                {step.shortLabel}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ─── Hero Section ────────────────────────────────────────────────────────────

export function StepHero({ title, subtitle, icon: Icon }: { title: string; subtitle: string; icon: typeof FileText }) {
  return (
    <div
      className="rounded-2xl p-6 mb-6 relative overflow-hidden"
      style={{
        background: "linear-gradient(135deg, rgba(200,169,111,0.08) 0%, rgba(44,78,52,0.06) 100%)",
        border: "1px solid rgba(200,169,111,0.15)",
      }}
    >
      <div
        className="absolute inset-0 opacity-[0.03]"
        style={{ backgroundImage: "radial-gradient(circle at 2px 2px, #C8A96F 1px, transparent 0)", backgroundSize: "16px 16px" }}
      />
      <div className="relative flex items-center gap-4">
        <div className="w-12 h-12 rounded-xl flex items-center justify-center shrink-0" style={{ backgroundColor: "rgba(200,169,111,0.12)" }}>
          <Icon className="w-6 h-6" style={{ color: "#C8A96F" }} />
        </div>
        <div>
          <h2 className="text-xl font-bold mb-0.5" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
            {title}
          </h2>
          <p className="text-sm" style={{ color: "#78716C" }}>{subtitle}</p>
        </div>
      </div>
    </div>
  );
}

// ─── Navigation Buttons ──────────────────────────────────────────────────────

export function StepNav({ onBack, onNext, nextLabel = "Continue", nextDisabled = false, showBack = true }: {
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: string;
  nextDisabled?: boolean;
  showBack?: boolean;
}) {
  return (
    <div className="flex items-center gap-3 mt-8">
      {showBack && onBack && (
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 h-12 px-5 rounded-xl text-sm font-semibold transition-all hover:opacity-80"
          style={{ backgroundColor: "#F5F0E8", color: "#4D463A", border: "1px solid #E8E0D4" }}
        >
          <ChevronLeft className="w-4 h-4" />
          Back
        </button>
      )}
      {onNext && (
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={onNext}
          disabled={nextDisabled}
          className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl text-sm font-bold text-white transition-all disabled:opacity-40"
          style={{ background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)", boxShadow: "0 4px 12px rgba(200,169,111,0.3)" }}
        >
          {nextLabel}
          <ChevronRight className="w-4 h-4" />
        </motion.button>
      )}
    </div>
  );
}

// ─── Skeleton ────────────────────────────────────────────────────────────────

export function CardSkeleton() {
  return (
    <div className="rounded-2xl p-5 animate-pulse" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
      <div className="h-4 w-32 rounded-lg mb-3" style={{ backgroundColor: "#F5F0E8" }} />
      <div className="h-8 w-48 rounded-lg mb-2" style={{ backgroundColor: "#F5F0E8" }} />
      <div className="h-3 w-full rounded-lg" style={{ backgroundColor: "#F5F0E8" }} />
    </div>
  );
}

// ─── Circular Score ──────────────────────────────────────────────────────────

export function CircularScore({ score, size = 140 }: { score: number; size?: number }) {
  const radius = (size - 16) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const color = score >= 70 ? "#2C4E34" : score >= 40 ? "#D97706" : "#DC6B5A";
  const label = score >= 70 ? "Ready" : score >= 40 ? "Partial" : "Low";

  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <defs>
          <linearGradient id="scoreGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={color} stopOpacity="1" />
            <stop offset="100%" stopColor={color} stopOpacity="0.6" />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="#E8E0D4" strokeWidth={8} />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="url(#scoreGrad)"
          strokeWidth={8}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: offset }}
          transition={{ duration: 1.2, ease: "easeOut" }}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <motion.span
          className="text-3xl font-bold tabular-nums"
          style={{ fontFamily: "'Playfair Display', serif", color }}
          initial={{ opacity: 0, scale: 0.5 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.3, duration: 0.5 }}
        >
          {score}
        </motion.span>
        <span className="text-[10px] font-semibold uppercase tracking-wider" style={{ color: "#78716C" }}>
          {label}
        </span>
      </div>
    </div>
  );
}

// ─── Deduction Bar ───────────────────────────────────────────────────────────

export function DeductionBar({ label, section, utilized, limit }: { label: string; section: string; utilized: number; limit: number }) {
  const pct = limit > 0 ? Math.min((utilized / limit) * 100, 100) : 0;
  const color = pct >= 90 ? "#2C4E34" : pct >= 40 ? "#D97706" : "#DC6B5A";
  const statusText = pct >= 90 ? "Fully utilized" : pct >= 40 ? "Partially utilized" : "Room to save more";

  return (
    <div className="rounded-xl p-4 transition-all hover:shadow-sm" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
      <div className="flex items-center justify-between mb-2">
        <div>
          <p className="text-sm font-bold" style={{ color: "#1C1917" }}>{label}</p>
          <p className="text-[10px] font-medium" style={{ color: "#9A948C" }}>{section}</p>
        </div>
        <p className="text-sm font-bold tabular-nums" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
          {fmtINR(utilized)} <span className="text-[10px] font-normal" style={{ color: "#9A948C" }}>/ {fmtINR(limit)}</span>
        </p>
      </div>
      <div className="w-full h-2.5 rounded-full overflow-hidden" style={{ backgroundColor: "#F5F0E8" }}>
        <motion.div
          className="h-full rounded-full"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.6, ease: "easeOut" }}
          style={{ backgroundColor: color }}
        />
      </div>
      <div className="flex items-center gap-1.5 mt-1.5">
        {pct >= 90 && <CheckCircle2 className="w-3 h-3" style={{ color }} />}
        <p className="text-[10px] font-semibold" style={{ color }}>{statusText}</p>
      </div>
    </div>
  );
}

// ─── Glass Card ──────────────────────────────────────────────────────────────

export function GlassCard({ children, accent, delay = 0 }: { children: React.ReactNode; accent?: string; delay?: number }) {
  const accentColor =
    accent === "sage"
      ? "#2C4E34"
      : accent === "gold"
        ? "#C8A96F"
        : accent === "warn"
          ? "#D97706"
          : accent === "red"
            ? "#DC6B5A"
            : "#E8E0D4";
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay }}
      className="rounded-2xl p-5 relative overflow-hidden"
      style={{
        backgroundColor: "#FFFFFF",
        border: "1px solid #E8E0D4",
        borderTop: accent ? `3px solid ${accentColor}` : undefined,
        boxShadow: "0 1px 3px rgba(0,0,0,0.04)",
      }}
    >
      {children}
    </motion.div>
  );
}

export function SectionLabel({ icon: Icon, label }: { icon: React.ElementType; label: string }) {
  return (
    <div className="flex items-center gap-2 mb-4">
      <Icon className="w-4 h-4" style={{ color: "#C8A96F" }} />
      <h3 className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "#9A948C" }}>
        {label}
      </h3>
    </div>
  );
}
