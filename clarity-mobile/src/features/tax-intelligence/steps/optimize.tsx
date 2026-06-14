import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import {
  Briefcase,
  Building2,
  Home,
  Info,
  MessageCircle,
  PiggyBank,
  Shield,
  Sparkles,
  TrendingUp,
  type LucideIcon,
} from "lucide-react-native";
import Animated from "react-native-reanimated";
import { AppButton, AppCard, AppSkeleton, AppText, EmptyState, ErrorState } from "@/src/components/ui";
import { getVaultIntelligence } from "@/src/api";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import {
  StepHeader,
  StepNav,
  fmtINR,
  formatINRForA11y,
  isRecord,
  normalizeDeductions,
  styles,
} from "../shared";

// ─── Tax-regime selector (Audit C3) ──────────────────────────────────────
//   The 80C/80D/HRA suggestions on this screen are old-regime-only —
//   the new regime (default for new filers since FY 2023-24) does not
//   allow most deductions. Showing PPF/ELSS advice to a new-regime user
//   could push them into multi-year locked instruments with zero tax
//   benefit. Until the backend can pipe a regime hint to /full-report,
//   filter client-side: a regime toggle at the top of Step 4 controls
//   whether the suggestions list or a new-regime guidance banner shows.
type TaxRegime = "old" | "new";

type NewRegimeGuidanceItem = {
  icon: LucideIcon;
  title: string;
  description: string;
};

const NEW_REGIME_GUIDANCE: readonly NewRegimeGuidanceItem[] = [
  {
    icon: Briefcase,
    title: "Standard Deduction — ₹75,000",
    description:
      "Auto-applied for salaried employees. No action needed.",
  },
  {
    icon: Building2,
    title: "Employer NPS — 80CCD(2)",
    description:
      "Employer contributions to NPS up to 10% of salary still deductible. Check your salary slip for the NPS column.",
  },
  {
    icon: Home,
    title: "Home Loan Interest — let-out property only",
    description:
      "Interest on a home loan for a rented-out property is still deductible. Self-occupied home loan interest is NOT deductible in the new regime.",
  },
] as const;

export function StepOptimization({
  onContinue,
  onBack,
  onAskAI,
}: {
  onContinue: () => void;
  onBack: () => void;
  onAskAI: () => void;
}) {
  // Default to NEW — IT department's default for new filers from
  // FY 2023-24 onwards. Frontend-only state for now; not piped to
  // the /full-report backend call (deferred to a follow-up).
  const [regime, setRegime] = useState<TaxRegime>("new");
  const [loading, setLoading] = useState(true);
  // Real error state (was previously injected as a fake "suggestion" with
  // an AlertTriangle icon — that conflated error UI with data UI). Now
  // fires the inline ErrorState card with retry.
  const [error, setError] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<
    {
      section: string;
      label: string;
      current: number;
      limit: number;
      gap: number;
      suggestion: string;
      icon: LucideIcon;
    }[]
  >([]);

  // Entrance animations — header slides up, body + nav fade in.
  const headerStyle = useSlideUp({ delay: 0 });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const navStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });

  // Extracted from useEffect-local closure so the ErrorState's retry
  // button can re-invoke it.
  const loadOptimizations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await getVaultIntelligence("deductions");
      const data = response.data ?? response;
      const rows = isRecord(data) ? normalizeDeductions(data.deductions) : [];

      const mapped = rows
        .map((item) => {
          const gap = Math.max(0, item.limit - item.utilized);
          const section = item.section || "";
          const match80C = section.includes("80C");
          const match80D = section.includes("80D");
          const match24b = section.includes("24(b)");
          const match80CCD = section.includes("80CCD");

          let suggestion = `You can save more under ${section || item.label}.`;
          let icon: LucideIcon = Sparkles;

          if (match80C) {
            suggestion = "Invest in PPF, ELSS, or LIC premiums to use remaining 80C limit.";
            icon = PiggyBank;
          } else if (match80D) {
            suggestion = "Consider increasing health insurance coverage for 80D benefit.";
            icon = Shield;
          } else if (match24b) {
            suggestion = "Home loan interest under 24(b) can improve your tax savings.";
            icon = Home;
          } else if (match80CCD) {
            suggestion = "NPS can unlock extra tax benefit beyond standard deductions.";
            icon = TrendingUp;
          }

          return {
            section: item.section,
            label: item.label,
            current: item.utilized,
            limit: item.limit,
            gap,
            suggestion,
            icon,
          };
        })
        .filter((entry) => entry.gap > 0);

      // Don't synthesize a fake "General" suggestion when there's nothing
      // to recommend — the empty state below renders an explicit
      // EmptyState instead, so the cards section stays semantically clean.
      setSuggestions(mapped);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load optimization data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOptimizations();
  }, [loadOptimizations]);

  const totalSavings = suggestions.reduce((sum, item) => sum + item.gap, 0);

  return (
    <View style={styles.stepWrap}>
      <Animated.View style={headerStyle}>
        <StepHeader
          title="Maximize Your Savings"
          subtitle="Find under-utilized deduction limits and improve filing outcomes."
          icon={Sparkles}
        />
      </Animated.View>

      <Animated.View style={[{ gap: spacing.sm }, bodyStyle]}>
      {/* Regime selector — always visible above the conditional body so
          the toggle is reachable while data is loading or in error. */}
      <View style={localStyles.regimeSelector}>
        <AppText
          variant="label"
          color="mutedForeground"
          style={localStyles.regimeSelectorLabel}
        >
          Tax Regime
        </AppText>
        <View
          style={localStyles.regimeToggleRow}
          accessibilityRole="radiogroup"
          accessibilityLabel="Select your tax regime"
        >
          <Pressable
            style={[
              localStyles.regimeOption,
              regime === "new" && localStyles.regimeOptionActive,
            ]}
            onPress={() => setRegime("new")}
            accessible
            accessibilityRole="radio"
            accessibilityLabel="New tax regime"
            accessibilityHint="Lower slab rates, fewer deductions apply"
            accessibilityState={{ checked: regime === "new", selected: regime === "new" }}
          >
            <AppText
              variant="label"
              color={regime === "new" ? "primaryForeground" : "mutedForeground"}
            >
              New Regime
            </AppText>
            <AppText
              variant="caption"
              color={regime === "new" ? "primaryForeground" : "soft"}
            >
              Default from FY 2023-24
            </AppText>
          </Pressable>

          <Pressable
            style={[
              localStyles.regimeOption,
              regime === "old" && localStyles.regimeOptionActive,
            ]}
            onPress={() => setRegime("old")}
            accessible
            accessibilityRole="radio"
            accessibilityLabel="Old tax regime"
            accessibilityHint="Higher slab rates, full deductions available"
            accessibilityState={{ checked: regime === "old", selected: regime === "old" }}
          >
            <AppText
              variant="label"
              color={regime === "old" ? "primaryForeground" : "mutedForeground"}
            >
              Old Regime
            </AppText>
            <AppText
              variant="caption"
              color={regime === "old" ? "primaryForeground" : "soft"}
            >
              Opt-in required
            </AppText>
          </Pressable>
        </View>
      </View>

      {loading ? (
        <View
          style={{ gap: spacing.sm }}
          accessible
          accessibilityLabel="Loading optimization suggestions"
          accessibilityState={{ busy: true }}
        >
          <AppSkeleton height={120} />
          <AppSkeleton height={90} />
          <AppSkeleton height={90} />
        </View>
      ) : error ? (
        <ErrorState
          variant="card"
          title="Couldn't load tax data"
          subtitle="Upload more documents and try again"
          onRetry={() => void loadOptimizations()}
          error={error}
        />
      ) : (
        // Wrapped so the Ask-Clarity-AI CTA renders for every non-error
        // branch (new regime, empty suggestions, and the populated list)
        // — without this lift the button only showed in the final
        // fallback and disappeared the moment the user switched regimes.
        <>
          {regime === "new" ? (
        // Audit C3: new-regime users see only guidance that actually
        // applies to them. The suggestions list (and the gross-deduction
        // savings banner derived from it) are old-regime-only and would
        // mislead a new-regime user into locking cash in PPF/ELSS for
        // zero tax benefit.
        <View
          style={localStyles.newRegimeBanner}
          accessible
          accessibilityRole="none"
          accessibilityLabel="New regime selected. Most standard deductions do not apply. Showing new-regime relevant guidance only."
        >
          <View style={localStyles.newRegimeBannerHeader}>
            <Info size={16} color={colors.primary} />
            <AppText variant="subtitle">New Regime — What Still Applies</AppText>
          </View>

          <AppText variant="bodySm" color="mutedForeground">
            Under the new regime, most deductions (80C, 80D, HRA, 24(b)) do not apply. The following still work:
          </AppText>

          {NEW_REGIME_GUIDANCE.map((item) => {
            const ItemIcon = item.icon;
            return (
              <View key={item.title} style={localStyles.newRegimeItem}>
                <View style={localStyles.newRegimeItemIcon}>
                  <ItemIcon size={16} color={colors.primary} />
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="label">{item.title}</AppText>
                  <AppText variant="caption" color="mutedForeground">
                    {item.description}
                  </AppText>
                </View>
              </View>
            );
          })}

          <View style={localStyles.newRegimeSwitchPrompt}>
            <AppText variant="caption" color="mutedForeground">
              On the old regime?
            </AppText>
            <Pressable
              onPress={() => setRegime("old")}
              hitSlop={8}
              accessibilityRole="button"
              accessibilityLabel="Switch to old regime to see all deductions"
            >
              <AppText variant="caption" color="primary">
                Switch to Old Regime
              </AppText>
            </Pressable>
          </View>
        </View>
          ) : suggestions.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No optimization suggestions yet"
              subtitle="Upload more tax documents — Form 16, investment proofs, rent receipts — to unlock personalized suggestions."
            />
          ) : (
            <>
              {totalSavings > 0 ? (
                <AppCard style={styles.savingsBanner}>
                  <Sparkles size={22} color={colors.accent} />
                  <View style={{ flex: 1 }}>
                    {/* Audit (C2): the previous "Potential Savings" label
                        misled users into thinking the gross unused-deduction
                        headroom was the rupees they'd save. Actual tax saved
                        = gap × marginal slab rate, which we don't know. Keep
                        the gross number, relabel to "Potential Additional
                        Deduction", and append a slab-rate disclaimer so the
                        figure can't be read as bottom-line savings. */}
                    <View style={localStyles.savingsHeader}>
                      <AppText variant="label" color="success">
                        Potential Additional Deduction
                      </AppText>
                      <Info size={14} color={colors.mutedForeground} />
                    </View>
                    <View
                      accessible
                      accessibilityRole="text"
                      accessibilityLabel={
                        `Potential additional deduction ${formatINRForA11y(totalSavings)}. ` +
                        `Actual tax saved depends on your slab rate.`
                      }
                    >
                      <AppText variant="displayMd" color="success">
                        ₹{fmtINR(totalSavings)}
                      </AppText>
                      <AppText
                        variant="caption"
                        color="mutedForeground"
                        style={localStyles.savingsDisclaimer}
                      >
                        Actual tax saved depends on your slab rate
                      </AppText>
                    </View>
                  </View>
                </AppCard>
              ) : null}

              <View style={{ gap: spacing.sm }}>
                {suggestions.map((item, index) => (
                  <AppCard key={`${item.section}-${index}`} style={{ gap: spacing.xs }}>
                    <View style={styles.rowBetween}>
                      <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, flex: 1 }}>
                        <item.icon size={16} color={colors.primary} />
                        <AppText variant="subtitle">{item.label}</AppText>
                      </View>
                      {item.gap > 0 ? (
                        <AppText
                          variant="label"
                          color="success"
                          accessibilityLabel={`Plus ${formatINRForA11y(item.gap)}`}
                        >
                          +₹{fmtINR(item.gap)}
                        </AppText>
                      ) : null}
                    </View>
                    <AppText variant="bodySm" color="muted">
                      {item.suggestion}
                    </AppText>
                    {item.gap > 0 ? (
                      <AppText
                        variant="bodySm"
                        color="muted"
                        accessibilityLabel={`Current ${formatINRForA11y(item.current)}, limit ${formatINRForA11y(item.limit)}`}
                      >
                        Current: ₹{fmtINR(item.current)} / Limit: ₹{fmtINR(item.limit)}
                      </AppText>
                    ) : null}
                  </AppCard>
                ))}
              </View>
            </>
          )}

          <AppButton
            label="Ask Clarity AI for Advice"
            variant="secondary"
            leftIcon={<MessageCircle size={16} color={colors.primary} />}
            onPress={onAskAI}
          />
        </>
      )}
      </Animated.View>

      <Animated.View style={navStyle}>
        <StepNav onBack={onBack} onNext={onContinue} nextLabel="View Report" />
      </Animated.View>
    </View>
  );
}

const localStyles = StyleSheet.create({
  savingsHeader: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
  },
  savingsDisclaimer: {
    marginTop: spacing.xs,
  },
  // ── Regime selector ────────────────────────────────────────────
  regimeSelector: {
    marginBottom: spacing.sm,
  },
  regimeSelectorLabel: {
    marginBottom: spacing.sm,
  },
  regimeToggleRow: {
    flexDirection: "row",
    backgroundColor: colors.surface1,
    borderRadius: radii.lg,
    padding: spacing.xs,
    gap: spacing.xs,
  },
  regimeOption: {
    flex: 1,
    minHeight: 44,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: radii.md,
    alignItems: "center",
    // Tight inner gap between primary label and the smaller caption —
    // 2px is half spacing.xs (4); kept as a numeric literal because
    // there's no half-step token and a full xs gap reads too loose.
    gap: 2,
  },
  regimeOptionActive: {
    backgroundColor: colors.primary,
  },
  // ── New-regime banner ──────────────────────────────────────────
  newRegimeBanner: {
    backgroundColor: colors.surface1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.xl,
    padding: spacing.lg,
    gap: spacing.md,
  },
  newRegimeBannerHeader: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  newRegimeItem: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.md,
    paddingVertical: spacing.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
  },
  newRegimeItemIcon: {
    width: 32,
    height: 32,
    borderRadius: radii.md,
    backgroundColor: colors.primaryMuted,
    alignItems: "center",
    justifyContent: "center",
  },
  newRegimeSwitchPrompt: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: spacing.xs,
    paddingTop: spacing.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
  },
});
