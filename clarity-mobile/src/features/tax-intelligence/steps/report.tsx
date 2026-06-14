import { useCallback, useEffect, useRef, useState } from "react";
import {
  Dimensions,
  Modal,
  Pressable,
  StyleSheet,
  View,
} from "react-native";
import { AlertCircle, Check, CheckCircle2, ChevronDown, FileText, MessageCircle } from "lucide-react-native";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";
import { AppButton, AppCard, AppSkeleton, AppText, ErrorState, HelpIcon, SEBIDisclaimer } from "@/src/components/ui";
import { getVaultIntelligence } from "@/src/api";
import { trackEvent } from "@/src/utils/telemetry";
import { animation, colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { easing } from "@/src/theme/easing";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import {
  CircularScore,
  DeductionBar,
  FY_OPTIONS,
  StepNav,
  type TaxReportState,
  deriveDefaultDeadlines,
  fmtINR,
  formatINRForA11y,
  getCurrentFY,
  isRecord,
  normalizeDeadlines,
  normalizeDeductions,
  normalizeIncome,
  normalizeMissingDocs,
  styles,
  toDisplayDate,
} from "../shared";

// Translates an Indian FY label ("2024-25") to the Apr–Mar window string
// ("Apr 2024 — Mar 2025") shown under each dropdown option. Returns null
// for malformed input so the helper degrades gracefully.
function fyDateWindow(fy: string): string | null {
  const match = /^(\d{4})-(\d{2})$/.exec(fy);
  if (!match) return null;
  const startYear = Number(match[1]);
  const endYearShort = Number(match[2]);
  if (!Number.isFinite(startYear) || !Number.isFinite(endYearShort)) return null;
  // Indian FY runs Apr Y → Mar (Y+1). The two-digit suffix is informational.
  return `Apr ${startYear} — Mar ${startYear + 1}`;
}

// ─── Year dropdown ───────────────────────────────────────────────────────
//   Custom Reanimated dropdown — no native Picker (cross-platform parity),
//   no extra libraries. Uses Modal so the outside-tap dismissal and
//   Android hardware-back are reliable across iOS and Android. Trigger
//   position is captured with measureInWindow so the panel anchors right-
//   aligned underneath, regardless of where the trigger sits in the layout.
function YearDropdown({
  value,
  options,
  onChange,
}: {
  value: string;
  options: readonly string[];
  onChange: (next: string) => void;
}) {
  const triggerRef = useRef<View>(null);
  const [open, setOpen] = useState(false);
  const [anchor, setAnchor] = useState({ top: 0, right: 0, width: 0 });

  const chevronProgress = useSharedValue(0);
  const panelProgress = useSharedValue(0);

  useEffect(() => {
    chevronProgress.value = withTiming(open ? 1 : 0, {
      duration: animation.duration.fast,
      easing: easing.standard,
    });
    panelProgress.value = withTiming(open ? 1 : 0, {
      duration: animation.duration.base,
      easing: easing.standard,
    });
  }, [open, chevronProgress, panelProgress]);

  const chevronStyle = useAnimatedStyle(() => ({
    transform: [{ rotate: `${chevronProgress.value * 180}deg` }],
  }));

  const panelStyle = useAnimatedStyle(() => ({
    opacity: panelProgress.value,
    transform: [{ translateY: (1 - panelProgress.value) * -8 }],
  }));

  const openDropdown = () => {
    triggerRef.current?.measureInWindow((x, y, width, height) => {
      const screenWidth = Dimensions.get("window").width;
      // Keep the panel at least spacing.md off the right edge so the
      // shadow doesn't kiss the screen border on narrow devices.
      const rightOffset = Math.max(spacing.md, screenWidth - x - width);
      setAnchor({
        top: y + height + spacing.xs,
        right: rightOffset,
        width,
      });
      setOpen(true);
    });
  };

  const handleSelect = (next: string) => {
    setOpen(false);
    if (next !== value) onChange(next);
  };

  return (
    <>
      <Pressable
        ref={triggerRef}
        onPress={openDropdown}
        style={dropdownStyles.trigger}
        accessible
        accessibilityRole="combobox"
        accessibilityLabel="Financial year"
        accessibilityHint="Double tap to select a financial year"
        accessibilityState={{ expanded: open }}
        accessibilityValue={{ text: `FY ${value}` }}
      >
        <AppText variant="label" color="foreground">
          FY {value}
        </AppText>
        <Animated.View style={chevronStyle}>
          <ChevronDown size={16} color={colors.mutedForeground} />
        </Animated.View>
      </Pressable>

      <Modal
        transparent
        visible={open}
        onRequestClose={() => setOpen(false)}
        animationType="none"
        statusBarTranslucent
      >
        <Pressable
          style={StyleSheet.absoluteFillObject}
          onPress={() => setOpen(false)}
          accessibilityLabel="Close financial year list"
          accessibilityRole="button"
        />
        <Animated.View
          pointerEvents="box-none"
          style={[
            dropdownStyles.panel,
            {
              top: anchor.top,
              right: anchor.right,
              minWidth: Math.max(anchor.width, 140),
            },
            panelStyle,
          ]}
          accessible
          accessibilityRole="menu"
          accessibilityLabel="Available financial years"
          accessibilityViewIsModal
        >
          {options.map((opt) => {
            const selected = opt === value;
            const window = fyDateWindow(opt);
            return (
              <Pressable
                key={opt}
                onPress={() => handleSelect(opt)}
                style={[
                  dropdownStyles.option,
                  selected && dropdownStyles.optionSelected,
                ]}
                accessible
                accessibilityRole="menuitem"
                accessibilityLabel={
                  window
                    ? `Financial year FY ${opt}, ${window}`
                    : `Financial year FY ${opt}`
                }
                accessibilityState={{ selected }}
              >
                <View style={dropdownStyles.optionTextWrap}>
                  <AppText
                    variant="label"
                    color={selected ? "primary" : "foreground"}
                  >
                    FY {opt}
                  </AppText>
                  {window ? (
                    <AppText variant="caption" color="mutedForeground">
                      {window}
                    </AppText>
                  ) : null}
                </View>
                {selected ? (
                  <Check size={14} color={colors.primary} />
                ) : (
                  <View style={dropdownStyles.checkPlaceholder} />
                )}
              </Pressable>
            );
          })}
        </Animated.View>
      </Modal>
    </>
  );
}

// ─── TDS gap display (Audit C4) ──────────────────────────────────────────
//   The previous tile rendered Math.abs(report.tdsGap) which discarded
//   the sign — the entire information content of a TDS mismatch is
//   *which side* is heavier. Form 16 over 26AS = possible refund or
//   employer non-deposit; 26AS over Form 16 = incomplete Form 16 →
//   request a corrected one. Render direction explicitly with action
//   guidance so users know what to actually do. Both mismatch
//   directions use neutral colours — neither is inherently bad, just
//   different. Match state stays accent (positive confirmation).
function TdsGapDisplay({ gap }: { gap: number }) {
  if (gap === 0) {
    return (
      <View
        style={tdsStyles.matchRow}
        accessible
        accessibilityRole="text"
        accessibilityLabel="Form 16 and Form 26AS match. No TDS discrepancy."
      >
        <CheckCircle2 size={16} color={colors.accent} />
        <AppText variant="label" color="accent">
          Form 16 and Form 26AS match
        </AppText>
      </View>
    );
  }

  const isForm16Over = gap > 0;
  const absGap = Math.abs(gap);

  const headline = isForm16Over
    ? `Form 16 over by ₹${fmtINR(absGap)}`
    : `Form 26AS over by ₹${fmtINR(absGap)}`;

  const directionBadge = isForm16Over
    ? "Form 16 › Form 26AS"
    : "Form 26AS › Form 16";

  const explanation = isForm16Over
    ? "Your employer's certificate shows more TDS than the IT department's records. This may mean a refund, or your employer may not have deposited your TDS — check with HR."
    : "The IT department recorded more TDS than your Form 16 shows. Request a corrected Form 16 from your employer before filing your ITR.";

  const actionLabel = isForm16Over
    ? "Check with HR or expect a possible refund"
    : "Request a corrected Form 16 before filing";

  // Indian-numeral words for screen readers — matches H1's pattern so
  // the gap doesn't get spelled digit-by-digit.
  const a11yAmount = formatINRForA11y(absGap);
  const a11yLabel = isForm16Over
    ? `TDS mismatch detected. Form 16 reports ${a11yAmount} more than Form 26AS. ${explanation}`
    : `TDS mismatch detected. Form 26AS records ${a11yAmount} more than Form 16. ${explanation}`;

  return (
    <View
      style={tdsStyles.gapBlock}
      accessible
      accessibilityRole="none"
      accessibilityLabel={a11yLabel}
      accessibilityLiveRegion="polite"
    >
      <AppText variant="h4">{headline}</AppText>

      <View style={tdsStyles.directionBadge}>
        <AppText variant="caption" color="mutedForeground">
          {directionBadge}
        </AppText>
      </View>

      <AppText
        variant="bodySm"
        color="mutedForeground"
        style={tdsStyles.explanation}
      >
        {explanation}
      </AppText>

      <View style={tdsStyles.actionRow}>
        <AlertCircle size={14} color={colors.primary} />
        <AppText variant="caption" color="primary" style={{ flex: 1 }}>
          {actionLabel}
        </AppText>
      </View>
    </View>
  );
}

export function StepReport({
  onBack,
  onAskAI,
}: {
  onBack: () => void;
  onAskAI: () => void;
}) {
  // Default FY is computed from the system date at mount (Apr-Mar window).
  // Lazy initializer so we read `Date.now()` once per session rather than on
  // every re-render. Used to live as a hardcoded "2024-25" — the audit
  // flagged that as ship-blocking once the year rolled past 2024.
  const [fy, setFy] = useState<string>(() => getCurrentFY());

  const handleFyChange = useCallback(
    (next: string) => {
      if (next === fy) return;
      trackEvent("tax_intelligence_fy_change", { from: fy, to: next });
      setFy(next);
    },
    [fy],
  );

  // Entrance animations — header slides up, body + nav fade in.
  const headerStyle = useSlideUp({ delay: 0 });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const navStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });

  const [report, setReport] = useState<TaxReportState>({
    loading: true,
    error: null,
    readinessScore: 0,
    missingDocs: [],
    uploaded: [],
    incomeSources: [],
    totalIncome: 0,
    tdsForm16: 0,
    tdsForm26: 0,
    tdsGap: 0,
    deductions: [],
    deadlines: [],
  });

  const loadReport = useCallback(async (financialYear: string) => {
    setReport((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const response = await getVaultIntelligence("full-report", financialYear);
      const payload = response.data ?? response;
      const rawReport = isRecord(payload) && isRecord(payload.report) ? payload.report : payload;
      const taxReadiness = isRecord(rawReport) && isRecord(rawReport.taxReadiness) ? rawReport.taxReadiness : {};
      const incomeAggregation =
        isRecord(rawReport) && isRecord(rawReport.incomeAggregation) ? rawReport.incomeAggregation : {};
      const tdsReconciliation =
        isRecord(rawReport) && isRecord(rawReport.tdsReconciliation) ? rawReport.tdsReconciliation : {};
      const deductionSummary =
        isRecord(rawReport) && isRecord(rawReport.deductionSummary) ? rawReport.deductionSummary : {};

      const readinessScore =
        typeof taxReadiness.score === "number"
          ? Math.max(0, Math.min(100, Math.round(taxReadiness.score)))
          : 0;

      const uploadedRaw = taxReadiness.uploaded ?? taxReadiness.uploadedDocTypes;
      const uploaded = Array.isArray(uploadedRaw) ? uploadedRaw.filter((entry): entry is string => typeof entry === "string") : [];

      const missingRaw =
        taxReadiness.missingDocuments ?? taxReadiness.missingDocTypes ?? taxReadiness.missing;
      const missingDocs = normalizeMissingDocs(missingRaw);

      const incomeSources = normalizeIncome(incomeAggregation.sources);
      const totalIncome =
        typeof incomeAggregation.totalIncome === "number"
          ? incomeAggregation.totalIncome
          : typeof incomeAggregation.total_income === "number"
            ? incomeAggregation.total_income
            : 0;

      const tdsForm16 =
        typeof tdsReconciliation.totalForm16 === "number"
          ? tdsReconciliation.totalForm16
          : typeof tdsReconciliation.form16Tds === "number"
            ? tdsReconciliation.form16Tds
            : 0;

      const tdsForm26 =
        typeof tdsReconciliation.totalForm26as === "number"
          ? tdsReconciliation.totalForm26as
          : typeof tdsReconciliation.form26asTotalTds === "number"
            ? tdsReconciliation.form26asTotalTds
            : 0;

      const tdsGap =
        typeof tdsReconciliation.gap === "number"
          ? tdsReconciliation.gap
          : typeof tdsReconciliation.discrepancy === "number"
            ? tdsReconciliation.discrepancy
            : tdsForm16 - tdsForm26;

      const deductions = normalizeDeductions(
        deductionSummary.deductions ?? deductionSummary.deductionItems,
      );

      const deadlines = normalizeDeadlines(
        isRecord(rawReport) ? rawReport.upcomingDeadlines : undefined,
      );

      setReport({
        loading: false,
        error: null,
        readinessScore,
        missingDocs,
        uploaded,
        incomeSources,
        totalIncome,
        tdsForm16,
        tdsForm26,
        tdsGap,
        deductions,
        deadlines,
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Failed to load tax report.";
      setReport((prev) => ({ ...prev, loading: false, error: message }));
    }
  }, []);

  useEffect(() => {
    void loadReport(fy);
  }, [fy, loadReport]);

  return (
    <View style={styles.stepWrap}>
      <Animated.View style={[styles.rowBetween, headerStyle]}>
        <View style={{ flex: 1, marginRight: spacing.sm }}>
          <AppText variant="displayMd" numberOfLines={1}>
            Tax Report
          </AppText>
          <AppText variant="bodySm" color="muted">
            Complete ITR intelligence dashboard
          </AppText>
        </View>
        <YearDropdown value={fy} options={FY_OPTIONS} onChange={handleFyChange} />
      </Animated.View>

      <Animated.View style={[{ gap: spacing.sm }, bodyStyle]}>
      {report.loading ? (
        <View
          style={{ gap: spacing.sm }}
          accessible
          accessibilityLabel="Loading tax report"
          accessibilityState={{ busy: true }}
        >
          <AppSkeleton height={130} />
          <AppSkeleton height={120} />
          <AppSkeleton height={120} />
        </View>
      ) : report.error ? (
        // Error replaces the entire report body — without report data,
        // the readiness/income/TDS/deductions cards have nothing to show.
        // A retry replays the same financial-year load.
        <ErrorState
          variant="card"
          title="Couldn't load tax data"
          subtitle="Upload more documents and try again"
          onRetry={() => void loadReport(fy)}
          error={report.error}
        />
      ) : (
        <>
          <AppCard style={styles.reportSection}>
            <View style={readinessStyles.sectionLabelRow}>
              <AppText variant="label" color="muted">
                Tax Readiness
              </AppText>
              <HelpIcon term="Tax Readiness" />
            </View>
            <View style={readinessStyles.scoreRow}>
              <CircularScore score={report.readinessScore} size={120} />
              <View style={readinessStyles.scoreMeta}>
                <AppText variant="bodySm" color="mutedForeground">
                  {report.readinessScore >= 70
                    ? "Your ITR is nearly ready to file"
                    : report.readinessScore >= 40
                      ? "Upload more documents to improve readiness"
                      : "Upload key tax documents to start"}
                </AppText>
                <AppText variant="bodySm" color="muted">
                  {report.uploaded.length} uploaded • {report.missingDocs.length} missing
                </AppText>
              </View>
            </View>
          </AppCard>

          <AppCard style={styles.reportSection}>
            <AppText variant="label" color="muted">
              Income Summary
            </AppText>
            <AppText
              variant="displayMd"
              accessibilityLabel={
                report.totalIncome > 0
                  ? `Total income ${formatINRForA11y(report.totalIncome)}`
                  : "Total income unknown"
              }
            >
              {report.totalIncome > 0 ? `₹${fmtINR(report.totalIncome)}` : "—"}
            </AppText>
            {report.incomeSources.length > 0 ? (
              report.incomeSources.map((item, index) => (
                <View key={`${item.source}-${index}`} style={styles.rowBetween}>
                  <AppText variant="bodySm" color="muted">
                    {item.source}
                  </AppText>
                  <AppText
                    variant="bodySm"
                    accessibilityLabel={`${item.source}: ${formatINRForA11y(item.amount)}`}
                  >
                    ₹{fmtINR(item.amount)}
                  </AppText>
                </View>
              ))
            ) : (
              <AppText variant="bodySm" color="muted">
                Upload income documents to view detailed distribution.
              </AppText>
            )}
          </AppCard>
          <AppCard style={styles.reportSection}>
            <View style={readinessStyles.sectionLabelRow}>
              <AppText variant="label" color="muted">
                TDS Reconciliation
              </AppText>
              <HelpIcon term="TDS Reconciliation" />
            </View>
            <View style={styles.tdsGrid}>
              <View style={styles.tdsTile}>
                <AppText variant="bodySm" color="muted">
                  Form 16
                </AppText>
                <AppText
                  variant="subtitle"
                  accessibilityLabel={
                    report.tdsForm16 > 0
                      ? `Form 16 TDS ${formatINRForA11y(report.tdsForm16)}`
                      : "Form 16 TDS unknown"
                  }
                >
                  {report.tdsForm16 > 0 ? `₹${fmtINR(report.tdsForm16)}` : "—"}
                </AppText>
              </View>
              <View style={styles.tdsTile}>
                <AppText variant="bodySm" color="muted">
                  Form 26AS
                </AppText>
                <AppText
                  variant="subtitle"
                  accessibilityLabel={
                    report.tdsForm26 > 0
                      ? `Form 26AS TDS ${formatINRForA11y(report.tdsForm26)}`
                      : "Form 26AS TDS unknown"
                  }
                >
                  {report.tdsForm26 > 0 ? `₹${fmtINR(report.tdsForm26)}` : "—"}
                </AppText>
              </View>
            </View>
            {/* Audit C4: gap display below the Form 16 / Form 26AS tiles
                — too tall for the grid row, and the direction +
                explanation + action need their own breathing room. */}
            <TdsGapDisplay gap={report.tdsGap} />
          </AppCard>

          <AppCard style={styles.reportSection}>
            <AppText variant="label" color="muted">
              Deductions Tracker
            </AppText>
            {report.deductions.length > 0 ? (
              report.deductions.map((item, index) => <DeductionBar key={`${item.section}-${index}`} item={item} />)
            ) : (
              <AppText variant="bodySm" color="muted">
                No deductions available from current data.
              </AppText>
            )}
          </AppCard>

          <AppCard style={styles.reportSection}>
            <AppText variant="label" color="muted">
              Upcoming Deadlines
            </AppText>
            {/* Audit (H2): mobile previously rendered "No deadlines returned"
                during tax season — exactly when users most need the
                reminders. Mirror frontend's behaviour and fall back to
                derived advance-tax + ITR dates for the selected FY when
                the backend has nothing of its own. The fallback is
                clearly marked as "estimated" so users know they're
                seeing rule-based dates, not personalised ones. */}
            {(report.deadlines.length > 0
              ? report.deadlines
              : deriveDefaultDeadlines(fy)
            ).map((item, index) => (
              <View key={`${item.title}-${index}`} style={styles.deadlineRow}>
                <View style={styles.deadlineDot} />
                <View style={{ flex: 1 }}>
                  <AppText variant="subtitle">{item.title}</AppText>
                  <AppText variant="bodySm" color="muted">
                    {toDisplayDate(item.date)}
                    {typeof item.daysLeft === "number" ? ` • ${item.daysLeft} day(s) left` : ""}
                  </AppText>
                  {item.description ? (
                    <AppText variant="bodySm" color="muted">
                      {item.description}
                    </AppText>
                  ) : null}
                </View>
              </View>
            ))}
            {report.deadlines.length === 0 ? (
              <AppText variant="caption" color="mutedForeground">
                Estimated from tax-year rules — exact dates may shift if the IT
                department announces extensions.
              </AppText>
            ) : null}
          </AppCard>

          {report.missingDocs.length > 0 ? (
            <AppCard style={styles.reportSection}>
              <AppText variant="label" color="muted">
                Missing Documents
              </AppText>
              {report.missingDocs.map((doc, index) => (
                <View key={`${doc.type}-${index}`} style={styles.missingRow}>
                  <View style={missingDocStyles.iconWrap}>
                    <FileText size={17} color={colors.error} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <AppText variant="subtitle">{doc.label}</AppText>
                    {doc.reason ? (
                      <AppText variant="bodySm" color="muted">
                        {doc.reason}
                      </AppText>
                    ) : null}
                  </View>
                </View>
              ))}
            </AppCard>
          ) : null}

          <AppButton
            label="Ask Clarity AI About Taxes"
            variant="secondary"
            leftIcon={<MessageCircle size={16} color={colors.primary} />}
            onPress={onAskAI}
          />
          <SEBIDisclaimer variant="banner" />
        </>
      )}
      </Animated.View>

      <Animated.View style={navStyle}>
        <StepNav onBack={onBack} showBack />
      </Animated.View>
    </View>
  );
}

const dropdownStyles = StyleSheet.create({
  trigger: {
    // alignSelf prevents the rowBetween parent from stretching the
    // trigger vertically; flexShrink: 0 keeps it from being squeezed
    // when the title text is wide.
    alignSelf: "center",
    flexShrink: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    minHeight: 44,
  },
  panel: {
    position: "absolute",
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    overflow: "hidden",
    paddingVertical: spacing.xs,
    ...shadows.md,
  },
  option: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: spacing.md,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    minHeight: 44,
  },
  optionTextWrap: {
    flex: 1,
    gap: 2,
  },
  optionSelected: {
    backgroundColor: colors.primaryMuted,
  },
  checkPlaceholder: {
    width: 14,
    height: 14,
  },
});

const missingDocStyles = StyleSheet.create({
  iconWrap: {
    width: 32,
    height: 32,
    borderRadius: radii.md,
    backgroundColor: colors.errorMuted,
    alignItems: "center",
    justifyContent: "center",
  },
});

const readinessStyles = StyleSheet.create({
  scoreRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.lg,
  },
  scoreMeta: {
    flex: 1,
    gap: spacing.xs,
  },
  sectionLabelRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
  },
});

const tdsStyles = StyleSheet.create({
  // Match state — single neutral row with accent checkmark.
  matchRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    paddingVertical: spacing.sm,
  },
  // Mismatch block — vertical stack: headline → direction badge →
  // explanation → action row. Sits below the Form 16/26AS grid inside
  // the same TDS Reconciliation card.
  gapBlock: {
    gap: spacing.xs,
    paddingTop: spacing.sm,
  },
  // Subtle direction pill ("Form 16 › Form 26AS") on a neutral surface
  // — does NOT use error/danger colours per audit C4. Either mismatch
  // direction is informational, not alarming.
  directionBadge: {
    alignSelf: "flex-start",
    backgroundColor: colors.surface2,
    borderRadius: radii.sm,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
  },
  explanation: {
    marginTop: spacing.xs,
  },
  // Action guidance pill — primary tint, signals "do this", not "error".
  actionRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
    marginTop: spacing.sm,
    padding: spacing.sm,
    backgroundColor: colors.primaryMuted,
    borderRadius: radii.md,
  },
});
