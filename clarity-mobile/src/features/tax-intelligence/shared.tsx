import { useEffect } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import Animated, {
  Easing,
  useAnimatedProps,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withTiming,
} from "react-native-reanimated";
import Svg, { Circle } from "react-native-svg";
import {
  Building2,
  Check,
  FileText,
  Home,
  IndianRupee,
  PiggyBank,
  Receipt,
  Shield,
  TrendingUp,
  Briefcase,
  type LucideIcon,
} from "lucide-react-native";
import { AppButton, AppText, HelpIcon } from "@/src/components/ui";
import { getGlossaryKeyForSection } from "@/src/lib/tax-glossary";
import { animation, colors, radii, spacing } from "@/src/theme/tokens";
import { easing } from "@/src/theme/easing";

export type TaxStep = 1 | 2 | 3 | 4 | 5;

export type DeadlineItem = {
  title: string;
  date?: string;
  description?: string;
  status?: string;
  daysLeft?: number;
};

export type DeductionItem = {
  section: string;
  label: string;
  utilized: number;
  limit: number;
};

export type IncomeItem = {
  source: string;
  amount: number;
};

export type TaxReportState = {
  loading: boolean;
  error: string | null;
  readinessScore: number;
  missingDocs: { type: string; label: string; reason?: string }[];
  uploaded: string[];
  incomeSources: IncomeItem[];
  totalIncome: number;
  tdsForm16: number;
  tdsForm26: number;
  tdsGap: number;
  deductions: DeductionItem[];
  deadlines: DeadlineItem[];
};

export type RequiredDoc = {
  type: string;
  label: string;
  description: string;
  icon: LucideIcon;
  // "priority" docs anchor the tax pack — Form 16 and Form 26AS are the
  // bare-minimum pair for any salaried filer. Mirrors the frontend's
  // `isPriority` flag at TaxIntelligence.tsx:237 (first two docs in the
  // first group). Used to show a Priority badge on the missing-doc row
  // so users know what to upload first.
  tier?: "priority" | "standard";
};

export type DocGroup = {
  title: string;
  subtitle: string;
  accent: string;
  background: string;
  icon: LucideIcon;
  types: string[];
};

export const STEPS: { num: TaxStep; label: string; shortLabel: string; subtitle: string }[] = [
  { num: 1, label: "Upload", shortLabel: "Upload", subtitle: "Gather documents" },
  { num: 2, label: "Extract", shortLabel: "Extract", subtitle: "AI processing" },
  { num: 3, label: "Deductions", shortLabel: "Deductions", subtitle: "Income and savings" },
  { num: 4, label: "Optimize", shortLabel: "Optimize", subtitle: "Maximize savings" },
  { num: 5, label: "Report", shortLabel: "Report", subtitle: "Full dashboard" },
];

export const REQUIRED_DOCS: RequiredDoc[] = [
  { type: "form_16", label: "Form 16", description: "Employer TDS certificate", icon: Receipt, tier: "priority" },
  { type: "form_26as", label: "Form 26AS", description: "Annual TDS statement", icon: FileText, tier: "priority" },
  { type: "bank_statement", label: "Bank Statement", description: "Savings/current account", icon: Building2 },
  { type: "salary_slip", label: "Salary Slips", description: "Monthly payslips", icon: IndianRupee },
  { type: "investment_proof", label: "Investment Proofs", description: "80C proof", icon: TrendingUp },
  { type: "rent_receipt", label: "Rent Receipts", description: "HRA exemption proof", icon: Home },
  { type: "capital_gains_statement", label: "Capital Gains", description: "Equity/MF gains", icon: Briefcase },
  { type: "home_loan_interest_certificate", label: "Home Loan Cert", description: "Section 24(b)", icon: Home },
  { type: "health_insurance", label: "Health Insurance", description: "Section 80D", icon: Shield },
  { type: "form_16a", label: "Form 16A", description: "TDS on non-salary income", icon: Receipt },
];

export const DOC_GROUPS: DocGroup[] = [
  {
    title: "Income and TDS",
    subtitle: "Salary and withholding records that anchor your tax plan.",
    accent: colors.primary,
    background: "rgba(200,169,110,0.10)",
    icon: Building2,
    types: ["form_16", "salary_slip", "form_26as", "form_16a"],
  },
  {
    title: "Deductions and Reliefs",
    subtitle: "Proofs that reduce taxable income and improve readiness.",
    accent: colors.accent,
    background: "rgba(107,143,113,0.10)",
    icon: PiggyBank,
    types: ["investment_proof", "rent_receipt", "home_loan_interest_certificate", "health_insurance"],
  },
  {
    title: "Banking and Gains",
    subtitle: "Supporting records for reconciliation and gains.",
    accent: colors.secondary,
    background: "rgba(184,92,56,0.10)",
    icon: TrendingUp,
    types: ["bank_statement", "capital_gains_statement"],
  },
];

// ─── Indian financial-year helpers ───────────────────────────────────────
//   FY runs April → March in India. The previous hardcoded FY_OPTIONS
//   list (2023-24, 2024-25, 2025-26) and the `useState("2024-25")`
//   default in StepReport went stale within a year of being written —
//   the Production Readiness Audit flagged this as ship-blocking
//   because the picker showed two-year-old data on launch. Compute both
//   the option set and the default from system date so the planner
//   always reflects the user's actual filing window.

// Returns the FY string ("YYYY-YY") that contains the supplied date.
// April 2026-Mar 2027 → "2026-27". The two-digit suffix is informational
// only; downstream code keys off the four-digit start year.
export function getCurrentFY(date: Date = new Date()): string {
  const month = date.getMonth(); // 0-indexed, 3 = April
  const year = date.getFullYear();
  const startYear = month >= 3 ? year : year - 1;
  const endShort = String((startYear + 1) % 100).padStart(2, "0");
  return `${startYear}-${endShort}`;
}

// Returns the three FY labels users typically need: the previous two
// (one being actively filed in Apr-Jul, one already filed) and the
// current FY (for in-year planning). Centralised so the option set,
// the default, and any future tax-screen surface stay in sync.
export function buildFYOptions(currentFY: string = getCurrentFY()): string[] {
  const match = /^(\d{4})-/.exec(currentFY);
  if (!match) return [currentFY];
  const startYear = Number(match[1]);
  const fy = (start: number) =>
    `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
  return [fy(startYear - 2), fy(startYear - 1), fy(startYear)];
}

export const FY_OPTIONS: readonly string[] = buildFYOptions();

export function fmtINR(value: number): string {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value || 0);
}

// ─── Accessible Indian-numeral currency string ───────────────────────────
//   Screen readers spell "₹2,66,901" digit-by-digit ("rupee, two, six,
//   six, ..."), which is unparseable for monetary values. This helper
//   builds an accessibilityLabel that breaks the amount into the
//   familiar Indian "crore / lakh / thousand" ladder so TalkBack and
//   VoiceOver announce it correctly. Decimals are rounded — tax planner
//   surfaces deal in whole rupees.
export function formatINRForA11y(value: number): string {
  if (!Number.isFinite(value)) return "amount unavailable";
  const sign = value < 0 ? "minus " : "";
  const abs = Math.abs(Math.round(value));
  if (abs === 0) return `${sign}zero rupees`;

  const crore = Math.floor(abs / 10000000);
  const lakh = Math.floor((abs % 10000000) / 100000);
  const thousand = Math.floor((abs % 100000) / 1000);
  const remainder = abs % 1000;

  const parts: string[] = [];
  if (crore > 0) parts.push(`${crore} crore`);
  if (lakh > 0) parts.push(`${lakh} lakh`);
  if (thousand > 0) parts.push(`${thousand} thousand`);
  if (remainder > 0) parts.push(`${remainder}`);

  return `${sign}${parts.join(" ")} rupees`;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function toDisplayDate(value?: string): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function normalizeMissingDocs(raw: unknown): { type: string; label: string; reason?: string }[] {
  if (!Array.isArray(raw)) return [];
  return raw
    .map((entry) => {
      if (typeof entry === "string") {
        return { type: entry, label: entry.replace(/_/g, " ") };
      }
      if (!isRecord(entry)) return null;
      const type = typeof entry.type === "string" ? entry.type : "missing_document";
      const label =
        typeof entry.label === "string"
          ? entry.label
          : typeof entry.type === "string"
            ? entry.type.replace(/_/g, " ")
            : "Missing document";
      const reason = typeof entry.reason === "string" ? entry.reason : undefined;
      return { type, label, reason };
    })
    .filter((item): item is { type: string; label: string; reason?: string } => Boolean(item));
}

// Derive the canonical Indian tax-year deadline schedule for a given FY
// when the backend returns nothing. Frontend (TaxIntelligence.tsx:662)
// has a hardcoded fallback list — mobile previously showed an empty
// state, which was harmful during ITR season (Apr-Jul) when users most
// need the reminders. Dates are derived from FY:
//   • Advance tax instalments: 15 Jun / 15 Sep / 15 Dec of FY year,
//     plus 15 Mar of the following calendar year.
//   • ITR filing: 31 Jul of the assessment year (start year + 1).
export function deriveDefaultDeadlines(fy: string): DeadlineItem[] {
  const match = /^(\d{4})-/.exec(fy);
  if (!match) return [];
  const startYear = Number(match[1]);
  if (!Number.isFinite(startYear)) return [];
  const ay = startYear + 1;
  return [
    {
      title: "Advance Tax — Q1",
      date: `${startYear}-06-15`,
      description: "First installment (15% of total liability)",
    },
    {
      title: "Advance Tax — Q2",
      date: `${startYear}-09-15`,
      description: "Second installment (45% cumulative)",
    },
    {
      title: "Advance Tax — Q3",
      date: `${startYear}-12-15`,
      description: "Third installment (75% cumulative)",
    },
    {
      title: "Advance Tax — Q4",
      date: `${ay}-03-15`,
      description: "Final installment (100%)",
    },
    {
      title: "ITR Filing Deadline",
      date: `${ay}-07-31`,
      description: `Last date to file ITR for FY ${fy} without penalty`,
    },
  ];
}

export function normalizeDeadlines(raw: unknown): DeadlineItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.reduce<DeadlineItem[]>((acc, entry) => {
    if (!isRecord(entry)) return acc;
    acc.push({
      title: typeof entry.title === "string" ? entry.title : "Tax Deadline",
      date: typeof entry.date === "string" ? entry.date : undefined,
      description: typeof entry.description === "string" ? entry.description : undefined,
      status: typeof entry.status === "string" ? entry.status : undefined,
      daysLeft: typeof entry.daysLeft === "number" ? entry.daysLeft : undefined,
    });
    return acc;
  }, []);
}

export function normalizeIncome(raw: unknown): IncomeItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.reduce<IncomeItem[]>((acc, entry) => {
    if (!isRecord(entry)) return acc;
    const source =
      typeof entry.source === "string"
        ? entry.source
        : typeof entry.category === "string"
          ? entry.category
          : "Other";
    const amount = typeof entry.amount === "number" ? entry.amount : 0;
    acc.push({ source, amount });
    return acc;
  }, []);
}

export function normalizeDeductions(raw: unknown): DeductionItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.reduce<DeductionItem[]>((acc, entry) => {
    if (!isRecord(entry)) return acc;
    const section = typeof entry.section === "string" ? entry.section : "";
    const label =
      typeof entry.label === "string"
        ? entry.label
        : typeof entry.type === "string"
          ? entry.type
          : section || "Deduction";
    const utilized =
      typeof entry.utilized === "number"
        ? entry.utilized
        : typeof entry.claimed === "number"
          ? entry.claimed
          : typeof entry.amount === "number"
            ? entry.amount
            : 0;
    const limit =
      typeof entry.limit === "number"
        ? entry.limit
        : typeof entry.maximum === "number"
          ? entry.maximum
          : 0;
    acc.push({ section, label, utilized, limit });
    return acc;
  }, []);
}

// ─── Stepper internals ───────────────────────────────────────────────────
//   STEP_SIZE: 32 — matches the brief spec exactly.
//   CONNECTOR_HEIGHT: 2px line between nodes.
//   HIT_SLOP: expands 32px node into a 48×48 tap target (≥44pt rule).
const STEP_SIZE = 32;
const CONNECTOR_HEIGHT = 2;
const STEP_HIT_SLOP = { top: 8, bottom: 8, left: 8, right: 8 } as const;

function ConnectorHalf({ filled }: { filled: boolean }) {
  // Width animation drives a left-to-right fill overlay. The base track
  // (colors.border) is always rendered; the overlay (colors.accent) grows
  // 0 → 100% when the segment becomes filled, easing.standard at the
  // brief's `slow` (300ms) duration.
  const fillProgress = useSharedValue(filled ? 1 : 0);

  useEffect(() => {
    fillProgress.value = withTiming(filled ? 1 : 0, {
      duration: animation.duration.slow,
      easing: easing.standard,
    });
  }, [filled, fillProgress]);

  const fillStyle = useAnimatedStyle(() => ({
    width: `${fillProgress.value * 100}%`,
  }));

  return (
    <View style={styles.connectorTrack}>
      <Animated.View style={[styles.connectorFill, fillStyle]} />
    </View>
  );
}

function StepNodeButton({
  step,
  isActive,
  isCompleted,
  isClickable,
  onPress,
}: {
  step: { num: TaxStep; label: string; shortLabel: string; subtitle: string };
  isActive: boolean;
  isCompleted: boolean;
  isClickable: boolean;
  onPress: () => void;
}) {
  // Active scale — pops the current step from 0.85 → 1.0 on transition.
  // Duration: animation.duration.base (180ms), easing.standard.
  const activeScale = useSharedValue(isActive ? 1 : 0.85);
  // Checkmark scale — pops 0 → 1.0 the moment the node becomes completed.
  // Duration: animation.duration.fast (100ms), easing.standard.
  const checkScale = useSharedValue(isCompleted ? 1 : 0);

  useEffect(() => {
    activeScale.value = withTiming(isActive ? 1 : 0.85, {
      duration: animation.duration.base,
      easing: easing.standard,
    });
  }, [isActive, activeScale]);

  useEffect(() => {
    checkScale.value = withTiming(isCompleted ? 1 : 0, {
      duration: animation.duration.fast,
      easing: easing.standard,
    });
  }, [isCompleted, checkScale]);

  const nodeAnim = useAnimatedStyle(() => ({
    transform: [{ scale: activeScale.value }],
  }));

  const checkAnim = useAnimatedStyle(() => ({
    transform: [{ scale: checkScale.value }],
  }));

  const a11yLabel = isCompleted
    ? `Step ${step.num}: ${step.label} — ${step.subtitle}, completed`
    : isActive
      ? `Step ${step.num}: ${step.label} — ${step.subtitle}, current step`
      : `Step ${step.num}: ${step.label} — ${step.subtitle}, not yet reached`;

  return (
    <Pressable
      onPress={isClickable ? onPress : undefined}
      disabled={!isClickable}
      hitSlop={STEP_HIT_SLOP}
      accessible
      accessibilityRole="button"
      accessibilityLabel={a11yLabel}
      accessibilityState={{ disabled: !isClickable, selected: isActive }}
    >
      <Animated.View
        style={[
          styles.stepNode,
          isCompleted
            ? styles.stepNodeCompleted
            : isActive
              ? styles.stepNodeActive
              : styles.stepNodeUpcoming,
          nodeAnim,
        ]}
      >
        {isCompleted ? (
          <Animated.View style={checkAnim}>
            <Check size={16} color={colors.inverseText} />
          </Animated.View>
        ) : (
          <AppText
            variant="label"
            color={isActive ? "inverseText" : "mutedForeground"}
          >
            {step.num}
          </AppText>
        )}
      </Animated.View>
    </Pressable>
  );
}

export function StepperBar({
  currentStep,
  completedSteps,
  onStepClick,
}: {
  currentStep: TaxStep;
  completedSteps: Set<number>;
  onStepClick: (step: TaxStep) => void;
}) {
  const totalSteps = STEPS.length;
  const currentMeta = STEPS.find((s) => s.num === currentStep);

  return (
    <View
      accessibilityRole="progressbar"
      accessibilityLabel={
        currentMeta
          ? `Step ${currentStep} of ${totalSteps}: ${currentMeta.label}`
          : `Step ${currentStep} of ${totalSteps}`
      }
      accessibilityValue={{ min: 1, max: totalSteps, now: currentStep }}
      importantForAccessibility="yes"
    >
      <View style={styles.stepperRow}>
        {STEPS.map((step, idx) => {
          const isFirst = idx === 0;
          const isLast = idx === STEPS.length - 1;
          const isActive = currentStep === step.num;
          const isCompleted = completedSteps.has(step.num);
          // Same clickability rule as the previous implementation: any
          // already-visited step can be revisited; future steps stay locked.
          const isClickable = isCompleted || step.num <= currentStep;

          // Left half belongs to the segment between (step.num - 1) and
          // step.num — fills when the previous step is completed. Right
          // half belongs to the segment between step.num and (step.num + 1)
          // — fills when this step is completed.
          const leftFilled = !isFirst && completedSteps.has(step.num - 1);
          const rightFilled = !isLast && isCompleted;

          return (
            <View key={step.num} style={styles.stepperCol}>
              <View style={styles.stepperIndicatorRow}>
                {isFirst ? (
                  <View style={styles.connectorSpacer} />
                ) : (
                  <ConnectorHalf filled={leftFilled} />
                )}
                <StepNodeButton
                  step={step}
                  isActive={isActive}
                  isCompleted={isCompleted}
                  isClickable={isClickable}
                  onPress={() => onStepClick(step.num)}
                />
                {isLast ? (
                  <View style={styles.connectorSpacer} />
                ) : (
                  <ConnectorHalf filled={rightFilled} />
                )}
              </View>
              <AppText
                variant="caption"
                numberOfLines={1}
                align="center"
                color={
                  isActive ? "primary" : isCompleted ? "accent" : "mutedForeground"
                }
                style={styles.stepperLabel}
              >
                {step.shortLabel}
              </AppText>
              {/* Subtitle is intentionally not rendered visually — at five
                  equal-width columns on iPhone-SE-class widths "Gather
                  documents" / "Maximize savings" truncate to "Gather
                  docu…" which reads as broken UI. The frontend's mobile
                  stepper variant drops subtitles for the same reason.
                  Subtitles still appear in the StepNodeButton
                  accessibilityLabel above so screen-reader users get
                  the full step context. */}
            </View>
          );
        })}
      </View>
    </View>
  );
}

// Continuous 1Hz spin for loading-state icons. lucide-react-native renders
// icons as static SVGs — without this the Loader2 in the loading hero looks
// frozen. Reanimated handles the rotation off the JS thread.
function SpinningIcon({ Icon }: { Icon: LucideIcon }) {
  const rotation = useSharedValue(0);
  useEffect(() => {
    rotation.value = withRepeat(
      withTiming(360, { duration: 1000, easing: Easing.linear }),
      -1,
      false,
    );
  }, [rotation]);
  const spinStyle = useAnimatedStyle(() => ({
    transform: [{ rotate: `${rotation.value}deg` }],
  }));
  return (
    <Animated.View style={spinStyle}>
      <Icon size={20} color={colors.primary} />
    </Animated.View>
  );
}

export function StepHeader({
  title,
  subtitle,
  icon: Icon,
  spinning = false,
}: {
  title: string;
  subtitle: string;
  icon: LucideIcon;
  spinning?: boolean;
}) {
  return (
    <View style={styles.hero}>
      <View style={styles.heroIcon}>
        {spinning ? (
          <SpinningIcon Icon={Icon} />
        ) : (
          <Icon size={20} color={colors.primary} />
        )}
      </View>
      <View style={{ flex: 1, gap: 4 }}>
        <AppText variant="displayMd">{title}</AppText>
        <AppText variant="bodySm" color="muted">
          {subtitle}
        </AppText>
      </View>
    </View>
  );
}

export function StepNav({
  onBack,
  onNext,
  nextLabel = "Continue",
  nextDisabled = false,
  showBack = true,
}: {
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: string;
  nextDisabled?: boolean;
  showBack?: boolean;
}) {
  return (
    <View style={styles.stepNav}>
      {showBack && onBack ? (
        <View style={{ flex: 0.4 }}>
          <AppButton label="Back" variant="secondary" onPress={onBack} />
        </View>
      ) : null}
      {onNext ? (
        <View style={{ flex: 1 }}>
          <AppButton label={nextLabel} onPress={onNext} disabled={nextDisabled} />
        </View>
      ) : null}
    </View>
  );
}

// ─── CircularScore ────────────────────────────────────────────────────────
//   Mirror of the frontend CircularScore (frontend/src/app/pages/
//   TaxIntelligence/shared.tsx:288). Uses react-native-svg for the
//   stroked arc and Reanimated to animate strokeDashoffset from full
//   circumference to the target offset, matching the frontend's
//   easeOut sweep. Score-band colour mapping follows the frontend:
//   ≥70 = ready (accent), ≥40 = partial (warn), else low (danger).
const AnimatedCircle = Animated.createAnimatedComponent(Circle);

export function CircularScore({
  score,
  size = 140,
  strokeWidth = 8,
}: {
  score: number;
  size?: number;
  strokeWidth?: number;
}) {
  const clampedScore = Math.max(0, Math.min(100, Math.round(score)));
  const radius = (size - strokeWidth * 2) / 2;
  const circumference = 2 * Math.PI * radius;

  const arcColor =
    clampedScore >= 70
      ? colors.accent
      : clampedScore >= 40
        ? colors.warn
        : colors.error;
  const label =
    clampedScore >= 70 ? "Ready" : clampedScore >= 40 ? "Partial" : "Low";

  // strokeDashoffset animates from full circumference (empty) to the
  // computed offset (filled to score%). Reanimated drives the SVG attr
  // via useAnimatedProps so the work stays off the JS thread.
  const progress = useSharedValue(0);
  useEffect(() => {
    progress.value = withTiming(clampedScore / 100, {
      duration: animation.duration.slow * 4, // 1.2s, matches frontend
      easing: easing.standard,
    });
  }, [clampedScore, progress]);

  const animatedProps = useAnimatedProps(() => ({
    strokeDashoffset: circumference - circumference * progress.value,
  }));

  return (
    <View
      style={{ width: size, height: size }}
      accessible
      accessibilityRole="progressbar"
      accessibilityLabel={`Tax readiness ${clampedScore}%`}
      accessibilityValue={{ min: 0, max: 100, now: clampedScore }}
    >
      <Svg width={size} height={size}>
        {/* Track */}
        <Circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={colors.border}
          strokeWidth={strokeWidth}
          fill="none"
        />
        {/* Arc — rotated -90° so the sweep starts from 12 o'clock */}
        <AnimatedCircle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={arcColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          fill="none"
          originX={size / 2}
          originY={size / 2}
          rotation={-90}
          animatedProps={animatedProps}
        />
      </Svg>
      <View style={circularScoreStyles.center}>
        <AppText
          variant="displayMd"
          align="center"
          style={{ color: arcColor }}
        >
          {clampedScore}
        </AppText>
        <AppText variant="caption" color="mutedForeground" align="center">
          {label}
        </AppText>
      </View>
    </View>
  );
}

const circularScoreStyles = StyleSheet.create({
  center: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: "center",
    justifyContent: "center",
  },
});

export function DeductionBar({ item }: { item: DeductionItem }) {
  const pct = item.limit > 0 ? Math.min((item.utilized / item.limit) * 100, 100) : 0;
  const roundedPct = Math.round(pct);
  // Audit (H5): low-utilization rendered as red was inverted semantics —
  // unused deduction headroom is an OPPORTUNITY, not a failure. Map the
  // bands to gold (low + partial, both signal "act") and accent only at
  // the >=90% mark. Status text mirrors the frontend wording so screen
  // readers and sighted users get matching guidance.
  const color = pct >= 90 ? colors.accent : pct >= 40 ? colors.warn : colors.primary;
  const statusLabel =
    pct >= 90
      ? "Fully utilized"
      : pct >= 40
        ? "Partially utilized"
        : "Room to save more";
  const statusColor = pct >= 90 ? "accent" : "primary";

  const sectionLabel = item.section || "Deduction";
  const glossaryKey = item.section ? getGlossaryKeyForSection(item.section) : null;
  const a11yLabel = `${item.label}, ${sectionLabel} utilization`;
  const a11yValueText = `${formatINRForA11y(item.utilized)} of ${formatINRForA11y(item.limit)}, ${roundedPct} percent — ${statusLabel}`;

  return (
    <View
      style={styles.deductionCard}
      accessible
      accessibilityRole="progressbar"
      accessibilityLabel={a11yLabel}
      accessibilityValue={{ min: 0, max: 100, now: roundedPct, text: a11yValueText }}
    >
      <View style={styles.rowBetween}>
        <View style={{ flex: 1 }}>
          <AppText variant="subtitle">{item.label}</AppText>
          <View style={styles.deductionSectionRow}>
            <AppText variant="bodySm" color="muted">
              {sectionLabel}
            </AppText>
            {glossaryKey ? <HelpIcon term={glossaryKey} size={12} /> : null}
          </View>
        </View>
        <AppText
          variant="subtitle"
          accessibilityLabel={`${formatINRForA11y(item.utilized)} of ${formatINRForA11y(item.limit)}`}
        >
          {fmtINR(item.utilized)} / {fmtINR(item.limit)}
        </AppText>
      </View>
      <View style={styles.progressTrack}>
        <View style={[styles.progressFill, { width: `${pct}%`, backgroundColor: color }]} />
      </View>
      <AppText variant="caption" color={statusColor}>
        {statusLabel}
      </AppText>
    </View>
  );
}

export const styles = StyleSheet.create({
  stepperRow: {
    flexDirection: "row",
    alignItems: "flex-start",
  },
  stepperCol: {
    flex: 1,
    alignItems: "center",
    gap: spacing.xs,
  },
  stepperIndicatorRow: {
    width: "100%",
    height: STEP_SIZE,
    flexDirection: "row",
    alignItems: "center",
  },
  stepperLabel: {
    width: "100%",
    paddingHorizontal: 2,
  },
  stepNode: {
    width: STEP_SIZE,
    height: STEP_SIZE,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  stepNodeActive: {
    backgroundColor: colors.primary,
    borderWidth: 0,
  },
  stepNodeCompleted: {
    backgroundColor: colors.accent,
    borderWidth: 0,
  },
  stepNodeUpcoming: {
    backgroundColor: colors.surface2,
    borderWidth: 1,
    borderColor: colors.border,
  },
  connectorTrack: {
    flex: 1,
    height: CONNECTOR_HEIGHT,
    backgroundColor: colors.border,
    overflow: "hidden",
  },
  connectorFill: {
    height: CONNECTOR_HEIGHT,
    backgroundColor: colors.accent,
  },
  connectorSpacer: {
    flex: 1,
    height: CONNECTOR_HEIGHT,
  },
  hero: {
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.primaryTint20,
    backgroundColor: colors.card,
    padding: spacing.lg,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
  },
  heroIcon: {
    width: 44,
    height: 44,
    borderRadius: radii.lg,
    backgroundColor: colors.primaryTint12,
    alignItems: "center",
    justifyContent: "center",
  },
  stepWrap: {
    gap: spacing.md,
  },
  rowBetween: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: spacing.sm,
  },
  pillBadge: {
    borderRadius: radii.pill,
    borderWidth: 1,
    borderColor: colors.primaryTint20,
    backgroundColor: colors.primaryTint12,
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
  },
  progressTrack: {
    height: 8,
    borderRadius: radii.pill,
    backgroundColor: colors.surface2,
    overflow: "hidden",
  },
  progressFill: {
    height: "100%",
    borderRadius: radii.pill,
  },
  groupIcon: {
    width: 34,
    height: 34,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
  },
  groupCount: {
    borderRadius: radii.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: 4,
  },
  requirementRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    padding: spacing.md,
  },
  requirementIcon: {
    width: 34,
    height: 34,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
  },
  miniUploadButton: {
    borderRadius: radii.lg,
    borderWidth: 1,
    backgroundColor: colors.surface1,
    paddingHorizontal: spacing.sm,
    paddingVertical: 6,
  },
  stepNav: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  extractionStats: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  docStatusRow: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    padding: spacing.md,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: spacing.sm,
  },
  docStatusMeta: {
    flex: 1,
    gap: 2,
  },
  docStatusMetaRight: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  deductionCard: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    padding: spacing.md,
    gap: spacing.sm,
    backgroundColor: colors.card,
  },
  deductionSectionRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
  },
  incomeHero: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
  incomeChipWrap: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.xs,
  },
  incomeChip: {
    borderRadius: radii.md,
    backgroundColor: "rgba(255,255,255,0.22)",
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
  },
  savingsBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    backgroundColor: colors.accentTint08,
    borderColor: colors.accentTint20,
  },
  reportSection: {
    gap: spacing.sm,
  },
  tdsGrid: {
    flexDirection: "row",
    gap: spacing.sm,
  },
  tdsTile: {
    flex: 1,
    borderRadius: radii.lg,
    backgroundColor: colors.surface1,
    padding: spacing.md,
    gap: 4,
  },
  deadlineRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    borderRadius: radii.lg,
    padding: spacing.md,
  },
  deadlineDot: {
    width: 8,
    height: 8,
    borderRadius: radii.pill,
    backgroundColor: colors.primary,
    marginTop: 7,
  },
  missingRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    backgroundColor: colors.surface1,
    padding: spacing.md,
  },
});
