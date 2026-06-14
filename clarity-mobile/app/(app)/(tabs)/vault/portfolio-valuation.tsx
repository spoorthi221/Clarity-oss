import { ComponentType, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { router } from "expo-router";
import { AccessibilityInfo, Pressable, StyleSheet, TextInput, View } from "react-native";
import Svg, { Circle, G } from "react-native-svg";
import Animated, {
  type SharedValue,
  useAnimatedProps,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";
import {
  ArrowLeft,
  ArrowRight,
  Briefcase,
  CircleDollarSign,
  CreditCard,
  FileText,
  HeartPulse,
  Home,
  Landmark,
  RefreshCw,
  ScrollText,
  Shield,
  ShieldCheck,
  TrendingUp,
  Upload,
} from "lucide-react-native";
import {
  getPortfolioValuation,
  type PortfolioAssetCategory,
  type PortfolioInsurancePolicy,
  type PortfolioLiability,
  type PortfolioValuation,
} from "@/src/api";
import { AppButton, AppCard, AppScreen, AppSkeleton, AppText } from "@/src/components/ui";
import { UploadSheet, type UploadSheetRef } from "@/src/features/vault/UploadSheet";
import { VaultPinGate } from "@/src/features/vault/VaultPinGate";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { useAuthStore } from "@/src/state/auth-store";
import { dashboardPalette } from "@/src/theme/dashboard-palette";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontWeights, typography } from "@/src/theme/typography";
import { PRESETS, useCountUp, useFadeIn, useSlideUp } from "@/src/animations";

type CategoryIcon = ComponentType<{
  size?: number;
  color?: string;
  accessibilityElementsHidden?: boolean;
  importantForAccessibility?: "auto" | "yes" | "no" | "no-hide-descendants";
}>;

const CATEGORY_ICONS: Record<string, CategoryIcon> = {
  "Mutual Funds": Briefcase,
  Stocks: TrendingUp,
  Bank: Landmark,
  FDs: FileText,
  "EPF/NPS": ScrollText,
  Other: CircleDollarSign,
  "Home Loan": Home,
  "Credit Card": CreditCard,
  "Life Cover": Shield,
  "Health Cover": HeartPulse,
};

// Mirrors frontend CHART_COLORS byte-for-byte (with the documented
// #c8a96f → #c8a96e gold typo fix that already lives in dashboardPalette).
const CHART_COLORS: readonly string[] = [
  dashboardPalette.primary,
  dashboardPalette.tertiary,
  dashboardPalette.secondary,
  dashboardPalette.gold,
  dashboardPalette.outline,
  colors.foreground,
];

const DONUT_SIZE = 220;
const DONUT_STROKE = 22;
const DONUT_RADIUS = (DONUT_SIZE - DONUT_STROKE) / 2;
const DONUT_CIRCUMFERENCE = 2 * Math.PI * DONUT_RADIUS;
const DONUT_GAP = 4;
const DONUT_CENTER = DONUT_SIZE / 2;

const AnimatedCircle = Animated.createAnimatedComponent(Circle);

// AnimatedTextInput at module level (per standing rule: never recreate
// Animated components inside render). Used by NetWorthCard's count-up
// animation to drive text content without JS-thread re-renders.
const AnimatedTextInput = Animated.createAnimatedComponent(TextInput);

function fmtINR(value: number): string {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value);
}

// Worklet-safe Indian-format integer comma-grouping (12,34,567 style).
// Intl.NumberFormat is not available in Reanimated worklets, so the
// useAnimatedProps callback for count-up text uses this implementation.
// Behaviour matches fmtINR for whole numbers (which is all useCountUp
// produces during animation: rounded each frame).
function fmtINRWorklet(value: number): string {
  "worklet";
  const rounded = Math.round(value);
  if (rounded === 0) return "0";
  const sign = rounded < 0 ? "-" : "";
  const absStr = String(Math.abs(rounded));
  if (absStr.length <= 3) return sign + absStr;
  const last3 = absStr.slice(-3);
  let rest = absStr.slice(0, -3);
  let result = last3;
  while (rest.length > 0) {
    if (rest.length <= 2) {
      result = rest + "," + result;
      break;
    }
    result = rest.slice(-2) + "," + result;
    rest = rest.slice(0, -2);
  }
  return sign + result;
}

function fmtINRCompact(value: number): string {
  if (value >= 10000000) return `${(value / 10000000).toFixed(2)} Cr`;
  if (value >= 100000) return `${(value / 100000).toFixed(2)}L`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return fmtINR(value);
}

// Spoken-form rupee value for screen readers — TalkBack/VoiceOver pronounce
// "₹2,45,000" as glyph-by-glyph noise; "2 lakh 45 thousand rupees" is intelligible.
function speakINR(value: number): string {
  const safe = Math.max(0, Math.round(value));
  if (safe >= 10000000) {
    const cr = safe / 10000000;
    return `${cr.toFixed(2)} crore rupees`;
  }
  if (safe >= 100000) {
    const lakh = safe / 100000;
    return `${lakh.toFixed(2)} lakh rupees`;
  }
  if (safe >= 1000) {
    return `${(safe / 1000).toFixed(1)} thousand rupees`;
  }
  return `${safe} rupees`;
}

export default function PortfolioValuationScreen() {
  useScreenTelemetry("vault_portfolio_valuation");
  const isVaultUnlocked = useAuthStore((s) => s.isVaultUnlocked);

  const [data, setData] = useState<PortfolioValuation | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const uploadSheetRef = useRef<UploadSheetRef>(null);

  useEffect(() => {
    AccessibilityInfo.announceForAccessibility("Portfolio Valuation");
  }, []);

  const loadValuation = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const portfolio = await getPortfolioValuation();
      setData(portfolio);
    } catch (loadError) {
      const message =
        loadError instanceof Error ? loadError.message : "Failed to load portfolio.";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isVaultUnlocked) return;
    void loadValuation();
  }, [isVaultUnlocked, loadValuation]);

  const activeAssetCategories = useMemo(
    () => (data?.assetCategories ?? []).filter((cat) => cat.value > 0),
    [data?.assetCategories],
  );

  const hasAssets = activeAssetCategories.length > 0;
  const hasLiabilities = (data?.liabilities ?? []).length > 0;
  const hasInsurance = (data?.insurance?.policies ?? []).length > 0;
  const hasAnyData =
    !!data && (hasAssets || hasLiabilities || hasInsurance || data.netWorth > 0);

  // Entrance animations — header slides up, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  // Declared before the PIN-locked early return so hook count stays stable.
  const headerStyle = useSlideUp({ delay: 0 });
  const netWorthStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const donutStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const ownStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const oweStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });
  const insuranceStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 5 });
  const footerStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 6 });

  // ─── Locked vault — render PIN gate before any portfolio data ──
  if (!isVaultUnlocked) {
    return (
      <AppScreen scroll>
        <Animated.View style={headerStyle}>
          <Header title="Portfolio Valuation" />
        </Animated.View>
        <AppText color="muted">Unlock vault to view your portfolio valuation.</AppText>
        <VaultPinGate onUnlocked={() => void loadValuation()} />
      </AppScreen>
    );
  }

  return (
    <AppScreen scroll keyboardAvoiding>
      <Animated.View style={headerStyle}>
        <Header title="Portfolio Valuation" />
      </Animated.View>

      {/* 1 — Loading skeleton */}
      {loading && !data ? <LoadingSkeleton /> : null}

      {/* 2 — Error fallback */}
      {!loading && error ? (
        <AppCard>
          <View
            style={styles.errorWrap}
            accessibilityRole="alert"
            accessibilityLiveRegion="polite"
            accessibilityLabel="Error: Couldn't calculate your portfolio. We hit a snag pulling your numbers."
          >
            <AppText style={styles.errorTitle}>Couldn&apos;t calculate your portfolio</AppText>
            <AppText variant="bodySm" color="muted">
              We hit a snag pulling your numbers
            </AppText>
            <AppButton
              label="Try again"
              variant="secondary"
              leftIcon={
                <RefreshCw
                  size={16}
                  color={colors.foreground}
                  accessibilityElementsHidden
                  importantForAccessibility="no"
                />
              }
              accessibilityLabel="Try again"
              accessibilityHint="Retries loading your portfolio"
              onPress={() => void loadValuation()}
            />
            <AppButton
              label="Go back"
              variant="ghost"
              accessibilityLabel="Go back"
              accessibilityHint="Returns to the previous screen"
              onPress={() => router.back()}
            />
          </View>
        </AppCard>
      ) : null}

      {/* 3 — Full empty state (no data of any kind) */}
      {!loading && !error && data && !hasAnyData ? (
        <FullEmptyState onUpload={() => uploadSheetRef.current?.open()} />
      ) : null}

      {/* Body — only when data is present and non-empty */}
      {!loading && !error && data && hasAnyData ? (
        <>
          {/* 4 — Net Worth Card */}
          <Animated.View style={netWorthStyle}>
            <NetWorthCard
              netWorth={data.netWorth}
              totalAssets={data.totalAssets}
              totalLiabilities={data.totalLiabilities}
              totalDocuments={data.totalDocuments}
            />
          </Animated.View>

          {/* 5 — Donut + Legend (or inline empty for assets) */}
          {hasAssets ? (
            <Animated.View style={donutStyle}>
              <DonutSection
                categories={activeAssetCategories}
                totalAssets={data.totalAssets}
              />
            </Animated.View>
          ) : null}

          {/* 6 — Bento cards (only when there are assets) */}
          <Animated.View style={ownStyle}>
            {hasAssets ? (
              <Section title="What You Own">
                <BentoGrid categories={activeAssetCategories} />
              </Section>
            ) : (
              <Section title="What You Own">
                <InlineEmpty
                  title="No assets found"
                  message="Upload bank, demat or investment statements to track your assets"
                  onUpload={() => uploadSheetRef.current?.open()}
                />
              </Section>
            )}
          </Animated.View>

          {/* 7 — What You Owe */}
          <Animated.View style={oweStyle}>
            <Section title="What You Owe">
              {hasLiabilities ? (
                <OweList liabilities={data.liabilities} />
              ) : (
                <InlineEmpty
                  title="No liabilities detected"
                  message="Upload sanction letters or loan statements to track them here"
                  onUpload={() => uploadSheetRef.current?.open()}
                />
              )}
            </Section>
          </Animated.View>

          {/* 8 — Insurance Coverage */}
          <Animated.View style={insuranceStyle}>
            <Section title="Insurance Coverage">
              {hasInsurance ? (
                <InsuranceGrid policies={data.insurance.policies} />
              ) : (
                <InlineEmpty
                  icon={ShieldCheck}
                  title="No insurance found"
                  message="Upload life or medical policies to track premiums and renewals"
                  onUpload={() => uploadSheetRef.current?.open()}
                />
              )}
            </Section>
          </Animated.View>

          {/* 9 — Footer */}
          <Animated.View style={footerStyle}>
            <Footer
              totalDocuments={data.totalDocuments}
              onViewAll={() => router.push("/(app)/(tabs)/vault/collections")}
            />
          </Animated.View>
        </>
      ) : null}

      <UploadSheet ref={uploadSheetRef} onUploadComplete={() => void loadValuation()} />
    </AppScreen>
  );
}

// ─── Header ────────────────────────────────────────────────────────────
function Header({ title }: { title: string }) {
  return (
    <View style={styles.header}>
      <Pressable
        onPress={() => router.back()}
        style={({ pressed }) => [styles.backButton, pressed && styles.pressed]}
        hitSlop={8}
        accessibilityRole="button"
        accessibilityLabel="Go back to vault"
        accessibilityHint="Returns to the document vault"
      >
        <ArrowLeft
          size={18}
          color={colors.foreground}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
      </Pressable>
      <AppText variant="displayMd" accessibilityRole="header">
        {title}
      </AppText>
    </View>
  );
}

// ─── 1. Loading skeleton ───────────────────────────────────────────────
function LoadingSkeleton() {
  return (
    <View
      accessible
      accessibilityLabel="Loading portfolio data"
      accessibilityState={{ busy: true }}
    >
      <AppSkeleton width="100%" height={220} borderRadius={radii.x2l} />
      <View style={styles.donutSkeletonWrap}>
        <AppSkeleton width={DONUT_SIZE} height={DONUT_SIZE} borderRadius={DONUT_SIZE / 2} />
      </View>
      <View style={[styles.bentoGrid, styles.loadingBentoGap]}>
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <AppSkeleton key={i} width="48%" height={140} borderRadius={radii.xl} />
        ))}
      </View>
    </View>
  );
}

// ─── 3. Full empty state ───────────────────────────────────────────────
function FullEmptyState({ onUpload }: { onUpload: () => void }) {
  return (
    <View
      style={styles.fullEmptyCard}
      accessible
      accessibilityLabel="Your financial dashboard is empty. Upload your financial documents to the vault to automatically generate your complete portfolio valuation."
    >
      <View
        style={styles.fullEmptyIconCircle}
        accessible={false}
        importantForAccessibility="no"
      >
        <Briefcase
          size={36}
          color={dashboardPalette.primary}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
      </View>
      <AppText variant="h2" align="center" style={styles.fullEmptyTitle}>
        Your financial dashboard is empty
      </AppText>
      <AppText
        variant="bodySm"
        color="muted"
        align="center"
        style={styles.fullEmptyMessage}
      >
        Upload financial documents to generate your complete portfolio valuation
      </AppText>
      <AppButton
        label="Upload documents"
        leftIcon={
          <Upload
            size={16}
            color={colors.inverseText}
            accessibilityElementsHidden
            importantForAccessibility="no"
          />
        }
        accessibilityLabel="Upload documents"
        accessibilityHint="Opens the document upload sheet"
        onPress={onUpload}
      />
    </View>
  );
}

// ─── 4. Net Worth Card ─────────────────────────────────────────────────
function NetWorthCard({
  netWorth,
  totalAssets,
  totalLiabilities,
  totalDocuments,
}: {
  netWorth: number;
  totalAssets: number;
  totalLiabilities: number;
  totalDocuments: number;
}) {
  const docWord = `document${totalDocuments !== 1 ? "s" : ""}`;

  // Count-up animations for all three financial values — the premium
  // fintech "wealth reveal" moment. Each value animates 0 → target on
  // mount via PRESETS.valueChange (slow + standard easing), driven on
  // the UI thread through useAnimatedProps + AnimatedTextInput.
  // Screen readers hear the final values via the parent View's
  // accessibilityLabel; the animated inputs are marked
  // importantForAccessibility="no" to avoid frame-by-frame announcements.
  const netWorthValue = useCountUp(netWorth);
  const assetsValue = useCountUp(totalAssets);
  const liabilitiesValue = useCountUp(totalLiabilities);

  const netWorthProps = useAnimatedProps(() => {
    const text = "₹" + fmtINRWorklet(netWorthValue.value);
    return { text, defaultValue: text } as Partial<{
      text: string;
      defaultValue: string;
    }>;
  });
  const assetsProps = useAnimatedProps(() => {
    const text = "₹" + fmtINRWorklet(assetsValue.value);
    return { text, defaultValue: text } as Partial<{
      text: string;
      defaultValue: string;
    }>;
  });
  const liabilitiesProps = useAnimatedProps(() => {
    const text = "₹" + fmtINRWorklet(liabilitiesValue.value);
    return { text, defaultValue: text } as Partial<{
      text: string;
      defaultValue: string;
    }>;
  });

  return (
    <View
      style={styles.netWorthCard}
      accessible
      accessibilityLabel={`Net worth: ${speakINR(netWorth)}. Extracted from ${totalDocuments} ${docWord}. Total assets: ${speakINR(totalAssets)}. Total liabilities: ${speakINR(totalLiabilities)}.`}
    >
      <AppText style={styles.eyebrow}>NET WORTH</AppText>
      <AnimatedTextInput
        editable={false}
        animatedProps={netWorthProps}
        style={[
          typography.displayLg,
          styles.netWorthValue,
          styles.animatedNumber,
          { textAlign: "center" },
        ]}
        importantForAccessibility="no"
      />
      <AppText variant="bodySm" color="muted" align="center" style={styles.netWorthSubtitle}>
        Extracted from {totalDocuments} {docWord}
      </AppText>

      <View style={styles.netWorthDivider} />

      <View style={styles.netWorthSplit}>
        <View style={styles.netWorthSplitCol}>
          <AppText style={styles.splitLabel}>ASSETS</AppText>
          <AnimatedTextInput
            editable={false}
            animatedProps={assetsProps}
            style={[
              styles.splitValue,
              styles.animatedNumber,
              { color: dashboardPalette.secondary },
            ]}
            importantForAccessibility="no"
          />
        </View>
        <View style={[styles.netWorthSplitCol, styles.netWorthSplitColRight]}>
          <AppText style={styles.splitLabel}>LIABILITIES</AppText>
          <AnimatedTextInput
            editable={false}
            animatedProps={liabilitiesProps}
            style={[
              styles.splitValue,
              styles.animatedNumber,
              { color: dashboardPalette.tertiary },
              { textAlign: "right" },
            ]}
            importantForAccessibility="no"
          />
        </View>
      </View>
    </View>
  );
}

// ─── 5. Donut + Legend ─────────────────────────────────────────────────
function DonutSection({
  categories,
  totalAssets,
}: {
  categories: PortfolioAssetCategory[];
  totalAssets: number;
}) {
  const total = categories.reduce((sum, c) => sum + c.value, 0) || 1;

  const segments = useMemo(() => {
    let cumulative = 0;
    return categories.map((cat, i) => {
      const fraction = cat.value / total;
      const segLength = Math.max(0, fraction * DONUT_CIRCUMFERENCE - DONUT_GAP);
      const offset = -cumulative;
      cumulative += fraction * DONUT_CIRCUMFERENCE;
      return {
        key: cat.key,
        color: CHART_COLORS[i % CHART_COLORS.length],
        segLength,
        offset,
      };
    });
  }, [categories, total]);

  // Single shared progress drives every segment's strokeDasharray length
  // simultaneously on the UI thread. Triggers once on mount (i.e. when the
  // donut first renders after data loads) — no repeat, no loop.
  const progress = useSharedValue(0);
  useEffect(() => {
    progress.value = 0;
    progress.value = withTiming(1, {
      duration: PRESETS.valueChange.duration,
      easing: PRESETS.valueChange.easing,
    });
  }, [progress]);

  const breakdown = categories
    .map((cat) => `${cat.label} ${Math.round((cat.value / total) * 100)} percent`)
    .join(", ");
  const donutLabel = `Asset allocation chart. Total assets: ${speakINR(totalAssets)} across ${categories.length} categories. ${breakdown}.`;

  return (
    <Section title="Asset Distribution">
      <View
        style={styles.donutWrap}
        accessible
        accessibilityLabel={donutLabel}
        accessibilityRole="image"
      >
        <Svg width={DONUT_SIZE} height={DONUT_SIZE}>
          <G rotation={-90} origin={`${DONUT_CENTER}, ${DONUT_CENTER}`}>
            {segments.map((seg) => (
              <DonutSegment
                key={seg.key}
                color={seg.color}
                segLength={seg.segLength}
                offset={seg.offset}
                progress={progress}
              />
            ))}
          </G>
        </Svg>
        <View style={styles.donutCenter} pointerEvents="none">
          <AppText style={styles.donutCenterEyebrow}>
            {categories.length} CATEGORIES
          </AppText>
          <AppText variant="displayMd" align="center">
            ₹{fmtINRCompact(totalAssets)}
          </AppText>
        </View>
      </View>

      <View
        style={styles.legendWrap}
        accessible={false}
        importantForAccessibility="no-hide-descendants"
      >
        {categories.map((cat, i) => (
          <View key={cat.key} style={styles.legendItem}>
            <View
              style={[
                styles.legendDot,
                { backgroundColor: CHART_COLORS[i % CHART_COLORS.length] },
              ]}
            />
            <AppText variant="bodySm" color="muted">
              {cat.label}
            </AppText>
          </View>
        ))}
      </View>
    </Section>
  );
}

// ─── Animated SVG segment for the donut ────────────────────────────────
// Each segment owns its own useAnimatedProps hook so the shared progress
// value drives every segment's strokeDasharray length on the UI thread.
// Reanimated v4 auto-marks the callback as a worklet — no directive needed.
function DonutSegment({
  color,
  segLength,
  offset,
  progress,
}: {
  color: string;
  segLength: number;
  offset: number;
  progress: SharedValue<number>;
}) {
  const animatedProps = useAnimatedProps(() => ({
    strokeDasharray: [segLength * progress.value, DONUT_CIRCUMFERENCE],
  }));
  return (
    <AnimatedCircle
      cx={DONUT_CENTER}
      cy={DONUT_CENTER}
      r={DONUT_RADIUS}
      fill="none"
      stroke={color}
      strokeWidth={DONUT_STROKE}
      strokeDashoffset={offset}
      strokeLinecap="butt"
      animatedProps={animatedProps}
    />
  );
}

// ─── 6. Bento Grid ─────────────────────────────────────────────────────
function BentoGrid({ categories }: { categories: PortfolioAssetCategory[] }) {
  return (
    <View style={styles.bentoGrid}>
      {categories.map((cat) => {
        const Icon = CATEGORY_ICONS[cat.label] || FileText;
        const source = (cat.sourceLabel || "verified").toUpperCase();
        return (
          <View
            key={cat.key}
            style={styles.bentoCard}
            accessible
            accessibilityLabel={`${cat.label}: ${speakINR(cat.value)}. Source: ${source}.`}
          >
            <Icon
              size={26}
              color={dashboardPalette.primary}
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
            <AppText variant="label" color="mutedForeground" style={styles.bentoLabel}>
              {cat.label}
            </AppText>
            <AppText style={styles.bentoValue}>
              ₹{fmtINR(cat.value)}
            </AppText>
            <AppText variant="caption" color="muted" style={styles.bentoSource}>
              {source}
            </AppText>
          </View>
        );
      })}
    </View>
  );
}

// ─── 7. What You Owe ───────────────────────────────────────────────────
function OweList({ liabilities }: { liabilities: PortfolioLiability[] }) {
  return (
    <View style={styles.oweList}>
      {liabilities.map((liability) => {
        const Icon = CATEGORY_ICONS[liability.label] || Home;
        const meta = [liability.provider, liability.sourceLabel].filter(Boolean).join(", ");
        return (
          <View
            key={liability.key}
            style={styles.oweRow}
            accessible
            accessibilityLabel={`${liability.label}: ${speakINR(liability.value)}. ${meta}.`}
          >
            <View style={styles.oweLeft}>
              <View
                style={styles.oweIconCircle}
                accessible={false}
                importantForAccessibility="no"
              >
                <Icon
                  size={20}
                  color={dashboardPalette.tertiary}
                  accessibilityElementsHidden
                  importantForAccessibility="no"
                />
              </View>
              <View style={styles.oweTextCol}>
                <AppText variant="subtitle">{liability.label}</AppText>
                <AppText variant="caption" color="muted">
                  {liability.provider}
                  {liability.sourceLabel ? ` · ${liability.sourceLabel}` : ""}
                </AppText>
              </View>
            </View>
            <AppText style={[styles.oweValue, { color: dashboardPalette.tertiary }]}>
              ₹{fmtINR(liability.value)}
            </AppText>
          </View>
        );
      })}
    </View>
  );
}

// ─── 8. Insurance Coverage ─────────────────────────────────────────────
function InsuranceGrid({ policies }: { policies: PortfolioInsurancePolicy[] }) {
  return (
    <View style={styles.insuranceGrid}>
      {policies.map((policy, idx) => {
        const Icon = CATEGORY_ICONS[policy.label] || Shield;
        const isExpired = policy.status === "expired";
        const cardStyle = isExpired
          ? styles.insuranceCardExpired
          : styles.insuranceCardActive;
        const statusWord = isExpired ? "Expired" : "Active";
        const provider = policy.provider || "Provider";
        return (
          <View
            key={`${policy.docId}-${idx}`}
            style={[styles.insuranceCard, cardStyle]}
            accessible
            accessibilityLabel={`${policy.label}, ${statusWord}. Sum assured: ${speakINR(policy.sumAssured)}. Provider: ${provider}.`}
          >
            <View
              style={styles.insuranceDecoIcon}
              pointerEvents="none"
              accessible={false}
              importantForAccessibility="no-hide-descendants"
            >
              <Icon
                size={96}
                color={colors.inverseText}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
            </View>
            <Icon
              size={22}
              color={colors.inverseText}
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
            <AppText style={styles.insuranceLabel}>
              {policy.label.toUpperCase()}
            </AppText>
            <AppText variant="displayMd" style={styles.insuranceValue}>
              {fmtINRCompact(policy.sumAssured)}
            </AppText>
            <AppText style={styles.insuranceProvider}>
              {provider}
              {policy.label.toLowerCase().includes("life") ? " policy" : ""}
            </AppText>
            {isExpired ? (
              <View style={styles.insuranceExpiredBadge}>
                <AppText style={styles.insuranceExpiredBadgeText}>EXPIRED</AppText>
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

// ─── 9. Footer ─────────────────────────────────────────────────────────
function Footer({
  totalDocuments,
  onViewAll,
}: {
  totalDocuments: number;
  onViewAll: () => void;
}) {
  return (
    <View style={styles.footer}>
      <AppText variant="bodySm" color="muted" style={styles.footerText}>
        Data extracted from {totalDocuments} document{totalDocuments !== 1 ? "s" : ""}
      </AppText>
      <Pressable
        onPress={onViewAll}
        style={({ pressed }) => [styles.footerLink, pressed && styles.pressed]}
        hitSlop={8}
        accessibilityRole="button"
        accessibilityLabel="View all documents"
        accessibilityHint="Opens the collections list"
      >
        <AppText style={styles.footerLinkText}>View all</AppText>
        <ArrowRight
          size={16}
          color={dashboardPalette.primary}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
      </Pressable>
    </View>
  );
}

// ─── Section wrapper ───────────────────────────────────────────────────
function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.section}>
      <AppText variant="h2" accessibilityRole="header" style={styles.sectionTitle}>
        {title}
      </AppText>
      {children}
    </View>
  );
}

// ─── Inline empty state (per-section) ──────────────────────────────────
// `icon` prop allows per-section iconography (FileText for assets/liabilities,
// ShieldCheck for insurance) per the approved Phase 0 copy/icon table.
function InlineEmpty({
  title,
  message,
  onUpload,
  icon: Icon = FileText,
}: {
  title: string;
  message: string;
  onUpload: () => void;
  icon?: CategoryIcon;
}) {
  return (
    <View
      style={styles.inlineEmpty}
      accessible
      accessibilityLabel={`${title}. ${message}`}
    >
      <View
        style={styles.inlineEmptyIconCircle}
        accessible={false}
        importantForAccessibility="no"
      >
        <Icon
          size={22}
          color={dashboardPalette.primary}
          accessibilityElementsHidden
          importantForAccessibility="no"
        />
      </View>
      <AppText variant="h4" align="center" style={styles.inlineEmptyTitle}>
        {title}
      </AppText>
      <AppText
        variant="bodySm"
        color="muted"
        align="center"
        style={styles.inlineEmptyMessage}
      >
        {message}
      </AppText>
      <Pressable
        onPress={onUpload}
        style={({ pressed }) => [styles.inlineEmptyButton, pressed && styles.pressed]}
        accessibilityRole="button"
        accessibilityLabel="Upload document"
        accessibilityHint="Opens the document upload sheet"
      >
        <AppText style={styles.inlineEmptyButtonText}>Upload document</AppText>
      </Pressable>
    </View>
  );
}

// ─── Styles ────────────────────────────────────────────────────────────
const styles = StyleSheet.create({
  // Header
  header: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  backButton: {
    width: 36,
    height: 36,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface1,
  },
  pressed: {
    opacity: 0.7,
  },

  // Loading skeleton
  donutSkeletonWrap: {
    alignItems: "center",
    paddingVertical: spacing.md,
  },
  loadingBentoGap: {
    marginTop: spacing.lg,
  },

  // Error
  errorWrap: {
    gap: spacing.sm,
  },
  errorTitle: {
    fontWeight: fontWeights.semibold,
    color: colors.foreground,
  },

  // Full empty state
  fullEmptyCard: {
    backgroundColor: colors.surface1,
    borderRadius: radii.x2l,
    padding: spacing.x2l,
    alignItems: "center",
    gap: spacing.md,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
  },
  fullEmptyIconCircle: {
    width: 80,
    height: 80,
    borderRadius: 40,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.primaryTint20,
  },
  fullEmptyTitle: {
    color: colors.foreground,
  },
  fullEmptyMessage: {
    maxWidth: 320,
    marginBottom: spacing.sm,
  },

  // Net worth card
  netWorthCard: {
    backgroundColor: colors.surface1,
    borderRadius: radii.x2l,
    padding: spacing.xl,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
    ...shadows.sm,
  },
  eyebrow: {
    ...typography.caption,
    color: colors.mutedForeground,
    fontWeight: fontWeights.bold,
    letterSpacing: 2,
    textAlign: "center",
  },
  netWorthValue: {
    marginTop: spacing.sm,
    color: colors.foreground,
  },
  // Strips TextInput's default vertical padding + Android font padding
  // so AnimatedTextInput-driven count-up text aligns identically to the
  // surrounding AppText elements.
  animatedNumber: {
    padding: 0,
    margin: 0,
    includeFontPadding: false,
  },
  netWorthSubtitle: {
    fontStyle: "italic",
    marginTop: spacing.xs,
  },
  netWorthDivider: {
    height: StyleSheet.hairlineWidth,
    backgroundColor: colors.border,
    marginVertical: spacing.lg,
  },
  netWorthSplit: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  netWorthSplitCol: {
    gap: spacing.xs,
    alignItems: "flex-start",
  },
  netWorthSplitColRight: {
    alignItems: "flex-end",
  },
  splitLabel: {
    ...typography.caption,
    fontSize: 10,
    fontWeight: fontWeights.bold,
    color: colors.mutedForeground,
    letterSpacing: 1.5,
  },
  splitValue: {
    ...typography.h3,
    fontWeight: fontWeights.bold,
  },

  // Section wrapper
  section: {
    gap: spacing.lg,
  },
  sectionTitle: {
    color: colors.foreground,
  },

  // Donut
  donutWrap: {
    width: DONUT_SIZE,
    height: DONUT_SIZE,
    alignSelf: "center",
    alignItems: "center",
    justifyContent: "center",
  },
  donutCenter: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: "center",
    justifyContent: "center",
    gap: spacing.xs,
  },
  donutCenterEyebrow: {
    ...typography.caption,
    fontSize: 10,
    color: colors.mutedForeground,
    fontWeight: fontWeights.bold,
    letterSpacing: 1.5,
  },

  // Legend
  legendWrap: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "center",
    gap: spacing.md,
  },
  legendItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
  },
  legendDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
  },

  // Bento grid
  bentoGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.md,
  },
  bentoCard: {
    width: "48%",
    flexGrow: 1,
    backgroundColor: colors.surface1,
    borderRadius: radii.xl,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
    gap: spacing.xs,
  },
  bentoLabel: {
    marginTop: spacing.sm,
    fontWeight: fontWeights.semibold,
  },
  bentoValue: {
    ...typography.h3,
    fontWeight: fontWeights.bold,
    color: colors.foreground,
  },
  bentoSource: {
    marginTop: spacing.xs,
    letterSpacing: 1.5,
    fontWeight: fontWeights.medium,
  },

  // Owe list
  oweList: {
    gap: spacing.md,
  },
  oweRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: colors.surface1,
    borderRadius: radii.xl,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
    gap: spacing.md,
  },
  oweLeft: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    flex: 1,
    minWidth: 0,
  },
  oweIconCircle: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.secondaryTint08,
  },
  oweTextCol: {
    flex: 1,
    minWidth: 0,
    gap: 2,
  },
  oweValue: {
    ...typography.h3,
    fontWeight: fontWeights.bold,
  },

  // Insurance grid
  insuranceGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.md,
  },
  insuranceCard: {
    width: "48%",
    flexGrow: 1,
    borderRadius: radii.xl,
    padding: spacing.lg,
    overflow: "hidden",
    gap: spacing.xs,
    minHeight: 160,
  },
  insuranceCardActive: {
    backgroundColor: dashboardPalette.secondary,
  },
  insuranceCardExpired: {
    backgroundColor: colors.error,
  },
  insuranceDecoIcon: {
    position: "absolute",
    right: -16,
    bottom: -16,
    opacity: 0.12,
  },
  insuranceLabel: {
    ...typography.caption,
    fontSize: 11,
    color: colors.inverseText,
    fontWeight: fontWeights.bold,
    letterSpacing: 1.5,
    marginTop: spacing.xs,
    opacity: 0.9,
  },
  insuranceValue: {
    color: colors.inverseText,
  },
  insuranceProvider: {
    ...typography.caption,
    fontSize: 10,
    color: colors.inverseText,
    opacity: 0.85,
    fontWeight: fontWeights.medium,
  },
  insuranceExpiredBadge: {
    alignSelf: "flex-start",
    marginTop: spacing.xs,
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radii.sm,
    backgroundColor: colors.scrimLight,
  },
  insuranceExpiredBadgeText: {
    ...typography.caption,
    fontSize: 10,
    color: colors.foreground,
    fontWeight: fontWeights.bold,
    letterSpacing: 1,
  },

  // Inline empty (per-section)
  inlineEmpty: {
    backgroundColor: colors.surface1,
    borderRadius: radii.xl,
    padding: spacing.xl,
    alignItems: "center",
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
    borderStyle: "dashed",
  },
  inlineEmptyIconCircle: {
    width: 48,
    height: 48,
    borderRadius: 24,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.primaryTint12,
    marginBottom: spacing.xs,
  },
  inlineEmptyTitle: {
    color: colors.foreground,
    fontWeight: fontWeights.bold,
  },
  inlineEmptyMessage: {
    maxWidth: 320,
    marginBottom: spacing.sm,
  },
  inlineEmptyButton: {
    minHeight: 44,
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.sm,
    borderRadius: radii.lg,
    backgroundColor: colors.foreground,
    alignItems: "center",
    justifyContent: "center",
  },
  inlineEmptyButtonText: {
    ...typography.button,
    color: colors.inverseText,
    fontWeight: fontWeights.bold,
  },

  // Footer
  footer: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingTop: spacing.xl,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
    gap: spacing.md,
  },
  footerText: {
    flex: 1,
  },
  footerLink: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
    minHeight: 44,
    minWidth: 44,
    paddingHorizontal: spacing.sm,
  },
  footerLinkText: {
    ...typography.button,
    color: dashboardPalette.primary,
    fontWeight: fontWeights.bold,
  },
});
