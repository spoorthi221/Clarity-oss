import { useCallback, useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";
import { IndianRupee, Info } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { AppCard, AppSkeleton, AppText, ErrorState } from "@/src/components/ui";
import { getVaultIntelligence } from "@/src/api";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import {
  DeductionBar,
  type DeductionItem,
  type IncomeItem,
  StepHeader,
  StepNav,
  fmtINR,
  formatINRForA11y,
  isRecord,
  normalizeDeductions,
  normalizeIncome,
  styles,
} from "../shared";

export function StepDeductions({
  onContinue,
  onBack,
}: {
  onContinue: () => void;
  onBack: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [income, setIncome] = useState<IncomeItem[]>([]);
  const [totalIncome, setTotalIncome] = useState<number>(0);
  const [deductions, setDeductions] = useState<DeductionItem[]>([]);

  // Entrance animations — header slides up, body + nav fade in.
  const headerStyle = useSlideUp({ delay: 0 });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const navStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });

  // Extracted from useEffect-local closure so the ErrorState's retry
  // button can re-invoke it. The mounted-guard pattern is dropped — the
  // step lifetime is short enough that update-after-unmount races are
  // immaterial in practice.
  const loadTaxData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [incomeRes, deductionsRes] = await Promise.allSettled([
        getVaultIntelligence("income"),
        getVaultIntelligence("deductions"),
      ]);

      if (incomeRes.status === "fulfilled") {
        const data = incomeRes.value.data ?? incomeRes.value;
        if (isRecord(data)) {
          const sources = data.sources ?? data.income_sources;
          setIncome(normalizeIncome(sources));
          const total =
            typeof data.total_income === "number"
              ? data.total_income
              : typeof data.totalIncome === "number"
                ? data.totalIncome
                : 0;
          setTotalIncome(total);
        }
      }
      if (deductionsRes.status === "fulfilled") {
        const data = deductionsRes.value.data ?? deductionsRes.value;
        if (isRecord(data)) {
          setDeductions(normalizeDeductions(data.deductions));
        }
      }
      if (incomeRes.status === "rejected" && deductionsRes.status === "rejected") {
        setError("Both income and deductions queries failed.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tax data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTaxData();
  }, [loadTaxData]);

  return (
    <View style={styles.stepWrap}>
      <Animated.View style={headerStyle}>
        <StepHeader
          title="Your Financial Picture"
          subtitle="Income breakdown and deduction utilization from uploaded records."
          icon={IndianRupee}
        />
      </Animated.View>

      <Animated.View style={[{ gap: spacing.sm }, bodyStyle]}>
      {/* Audit (C3): regime-context pointer. Deductions are read-only
          here — the actual regime selector lives on Step 4 (Optimize)
          since that's where the suggestions need to be filtered. This
          banner just tells users where to set the regime, so the
          numbers below are interpreted in the right context. */}
      <View
        style={localStyles.regimeContextBanner}
        accessible
        accessibilityRole="none"
        accessibilityLabel="Deductions shown are based on your selected regime in the Optimize step"
      >
        <Info size={14} color={colors.mutedForeground} />
        <AppText variant="caption" color="mutedForeground" style={{ flex: 1 }}>
          Deduction limits shown below. Go to Optimize step to select your tax regime.
        </AppText>
      </View>

      {loading ? (
        <View
          style={{ gap: spacing.sm }}
          accessible
          accessibilityLabel="Loading deduction data"
          accessibilityState={{ busy: true }}
        >
          <AppSkeleton height={110} />
          <AppSkeleton height={80} />
          <AppSkeleton height={80} />
        </View>
      ) : error ? (
        <ErrorState
          variant="card"
          title="Couldn't load tax data"
          subtitle="Upload more documents and try again"
          onRetry={() => void loadTaxData()}
          error={error}
        />
      ) : (
        <>
          <AppCard style={[styles.incomeHero, { gap: spacing.sm }]}>
            <AppText variant="label" style={{ color: "rgba(255,255,255,0.8)" }}>
              Total Income
            </AppText>
            <AppText
              variant="displayLg"
              style={{ color: colors.inverseText }}
              accessibilityLabel={
                totalIncome > 0
                  ? `Total income ${formatINRForA11y(totalIncome)}`
                  : "Total income unknown"
              }
            >
              {totalIncome > 0 ? `₹${fmtINR(totalIncome)}` : "—"}
            </AppText>
            {income.length > 0 ? (
              <View style={styles.incomeChipWrap}>
                {income.slice(0, 4).map((source, index) => (
                  <View key={`${source.source}-${index}`} style={styles.incomeChip}>
                    <AppText
                      variant="bodySm"
                      style={{ color: colors.inverseText }}
                      accessibilityLabel={`${source.source}: ${formatINRForA11y(source.amount)}`}
                    >
                      {source.source}: ₹{fmtINR(source.amount)}
                    </AppText>
                  </View>
                ))}
              </View>
            ) : null}
          </AppCard>

          <AppCard style={{ gap: spacing.sm }}>
            <AppText variant="title">Deductions</AppText>
            {deductions.length > 0 ? (
              deductions.map((item, index) => <DeductionBar key={`${item.section}-${index}`} item={item} />)
            ) : (
              <AppText color="muted">
                No deduction data yet. Upload Form 16, investment proofs, and rent receipts.
              </AppText>
            )}
          </AppCard>
        </>
      )}
      </Animated.View>

      <Animated.View style={navStyle}>
        <StepNav onBack={onBack} onNext={onContinue} />
      </Animated.View>
    </View>
  );
}

const localStyles = StyleSheet.create({
  regimeContextBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    backgroundColor: colors.surface1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
  },
});
