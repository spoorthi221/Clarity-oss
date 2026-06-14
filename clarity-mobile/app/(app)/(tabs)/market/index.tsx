import { useEffect, useMemo, useState } from "react";
import { Linking, Pressable, RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import Svg, { Path, Circle } from "react-native-svg";
import Animated from "react-native-reanimated";
import {
  Sun,
  AlertCircle,
  RefreshCw,
  MessageCircle,
  TrendingUp,
  TrendingDown,
  Loader2,
  AlertTriangle,
  ChevronRight,
  Activity,
  BarChart3,
  Globe,
  Newspaper,
  Building2,
  Target,
  Calendar,
} from "lucide-react-native";
import { router } from "expo-router";
import { AppCard, AppScreen, AppSkeleton, AppText, SEBIDisclaimer } from "@/src/components/ui";
import {
  fetchMorningBrief,
  type MorningBriefResponse,
  type BriefMarket,
  type HeadlineItem,
  type SectorItem,
} from "@/src/api";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import { type LucideIcon } from "lucide-react-native";

// ─── Types ───────────────────────────────────────────────────────────────────

type BriefSection = {
  section?: string;
  data?: Record<string, unknown>;
  interpretation_guide?: string;
  last_updated?: string;
};

const HANDLED_SECTIONS = new Set([
  "india_today",
  "fii_dii",
  "global_cues",
  "sector_rotation",
  "key_levels",
  "sentiment",
  "calendar",
]);

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmt(n: number): string {
  return n.toLocaleString("en-IN", { maximumFractionDigits: 1 });
}

function pctColor(v: number): string {
  return v >= 0 ? "#16A34A" : "#DC2626";
}

function pctBg(v: number): string {
  return v >= 0 ? "rgba(22,163,74,0.08)" : "rgba(220,38,38,0.08)";
}

function biasTone(dir: string): { bg: string; border: string; text: string } {
  const d = dir.toLowerCase();
  if (d.includes("bull")) return { bg: "rgba(22,163,74,0.08)", border: "#16A34A", text: "#16A34A" };
  if (d.includes("bear")) return { bg: "rgba(217,119,6,0.08)", border: "#D97706", text: "#D97706" };
  return { bg: "rgba(107,127,113,0.08)", border: "#6B7F71", text: "#6B7F71" };
}

function sectionIcon(name: string): LucideIcon {
  const n = name.toLowerCase();
  if (n.includes("india")) return Newspaper;
  if (n.includes("fii") || n.includes("dii")) return Building2;
  if (n.includes("global")) return Globe;
  if (n.includes("sector")) return BarChart3;
  if (n.includes("key_level") || n.includes("level")) return Target;
  if (n.includes("sentiment")) return Activity;
  if (n.includes("calendar")) return Calendar;
  return ChevronRight;
}

function sectionTitle(key: string): string {
  return key.split("_").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
}

// ─── SectionCard — matches web: icon + title + "Ask" button ─────────────────

function SectionCard({
  title,
  icon: Icon,
  sectionKey,
  children,
}: {
  title: string;
  icon: LucideIcon;
  sectionKey: string;
  children: React.ReactNode;
}) {
  const handleAsk = () => {
    router.push({
      pathname: "/(app)/(tabs)/ai-chat",
      params: {
        initialMessage: `Explain the "${sectionKey.replace(/_/g, " ")}" section from today's morning brief and what it means for markets.`,
      },
    } as never);
  };

  return (
    <View style={styles.sectionCard}>
      <View style={styles.sectionHead}>
        <View style={styles.sectionTitleRow}>
          <Icon size={14} color="rgba(28,25,23,0.4)" />
          <AppText variant="title">{title}</AppText>
        </View>
        <Pressable onPress={handleAsk} style={styles.askPill}>
          <MessageCircle size={11} color="rgba(28,25,23,0.4)" />
          <AppText style={styles.askText}>Ask</AppText>
        </Pressable>
      </View>
      {children}
    </View>
  );
}

// ─── Market Pulse ─────────────────────────────────────────────────────────────

function MarketPulse({ data }: { data: MorningBriefResponse }) {
  if (!data.market_bias) return null;
  const tone = biasTone(data.market_bias.direction);
  return (
    <View style={[styles.marketPulse, { backgroundColor: tone.bg, borderColor: `${tone.border}20` }]}>
      <View style={styles.marketPulseHead}>
        <AppText style={styles.labelCaps}>Market Sentiment</AppText>
        <View style={[styles.biasPill, { backgroundColor: tone.bg, borderColor: `${tone.border}30` }]}>
          <AppText style={[styles.biasText, { color: tone.text }]}>{data.market_bias.direction}</AppText>
        </View>
      </View>
      <AppText style={styles.summaryText}>
        {data.quick_take || data.executive_summary || data.market_bias.reasoning}
      </AppText>
    </View>
  );
}

// ─── Global Markets ───────────────────────────────────────────────────────────

function GlobalMarkets({ section }: { section?: BriefSection }) {
  const markets = (section?.data?.markets || {}) as Record<string, BriefMarket>;
  const entries = Object.entries(markets);
  if (entries.length === 0) return null;

  return (
    <View style={styles.globalWrap}>
      <AppText style={styles.labelCaps}>Global Markets</AppText>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.globalScroller}>
        {entries.map(([name, m]) => {
          const up = m.change_pct >= 0;
          const color = pctColor(m.change_pct);
          const Arrow = up ? TrendingUp : TrendingDown;
          return (
            <View key={name} style={styles.globalCard}>
              <AppText style={styles.globalName}>{name}</AppText>
              <AppText style={styles.globalPrice}>{fmt(m.price)}</AppText>
              <View style={styles.globalChange}>
                <Arrow size={11} color={color} />
                <AppText style={[styles.globalChangePct, { color }]}>
                  {up ? "+" : ""}{m.change_pct.toFixed(1)}%
                </AppText>
              </View>
            </View>
          );
        })}
      </ScrollView>
    </View>
  );
}

// ─── Headlines ────────────────────────────────────────────────────────────────

function HeadlinesCard({ section }: { section?: BriefSection }) {
  const headlines = (section?.data?.headlines || []) as HeadlineItem[];
  if (headlines.length === 0) return null;

  return (
    <SectionCard title="India Today" icon={Newspaper} sectionKey="india_today">
      <View>
        {headlines.slice(0, 5).map((h, i) => (
          <Pressable
            key={`${h.title}-${i}`}
            onPress={() => h.link && Linking.openURL(h.link)}
            style={[styles.rowWithDivider, i === headlines.slice(0, 5).length - 1 && { borderBottomWidth: 0, paddingBottom: 0 }]}
          >
            <AppText style={styles.headlineText}>{h.title}</AppText>
            <View style={styles.inlineMeta}>
              {h.source && (
                <View style={styles.sourcePill}>
                  <AppText style={styles.sourceText}>{h.source}</AppText>
                </View>
              )}
              {h.published && (
                <AppText style={styles.dateText}>
                  {new Date(h.published).toLocaleDateString("en-IN", { month: "short", day: "numeric" })}
                </AppText>
              )}
            </View>
          </Pressable>
        ))}
      </View>
    </SectionCard>
  );
}

// ─── FII/DII ──────────────────────────────────────────────────────────────────

function FiiDiiCard({ section }: { section?: BriefSection }) {
  const summary = section?.data?.summary as string | undefined;
  if (!summary) return null;

  return (
    <SectionCard title="FII / DII Flows" icon={Building2} sectionKey="fii_dii">
      <AppText style={styles.summaryText}>{summary}</AppText>
      {section?.data?.note ? (
        <AppText style={styles.noteText}>{section.data.note as string}</AppText>
      ) : null}
    </SectionCard>
  );
}

// ─── Sentiment — SVG arc gauge matches web ────────────────────────────────────

function SentimentCard({ section }: { section?: BriefSection }) {
  const vix = section?.data?.india_vix as
    | { value: number; prev_close: number; change_pct: number }
    | undefined;
  if (!vix) return null;

  const level = vix.value > 25 ? "High Fear" : vix.value > 18 ? "Moderate" : "Low Fear";
  const levelColor = vix.value > 25 ? "#DC2626" : vix.value > 18 ? "#D97706" : "#16A34A";
  // Map VIX 8-40 to 0-100% then to stroke-dasharray 0-126
  const pct = Math.min(100, Math.max(0, ((vix.value - 8) / 32) * 100));
  const dash = pct * 1.26;

  return (
    <SectionCard title="Sentiment" icon={Activity} sectionKey="sentiment">
      <View style={styles.sentimentRow}>
        {/* SVG arc gauge — mirrors the web exactly */}
        <View style={styles.gaugeWrap}>
          <Svg width={96} height={56} viewBox="0 0 100 55">
            {/* Track */}
            <Path
              d="M10 50 A40 40 0 0 1 90 50"
              fill="none"
              stroke={colors.border}
              strokeWidth={8}
              strokeLinecap="round"
            />
            {/* Fill */}
            <Path
              d="M10 50 A40 40 0 0 1 90 50"
              fill="none"
              stroke={levelColor}
              strokeWidth={8}
              strokeLinecap="round"
              strokeDasharray={`${dash} 126`}
            />
          </Svg>
          <View style={styles.gaugeLabel}>
            <AppText style={[styles.vixValue, { color: levelColor }]}>{vix.value.toFixed(1)}</AppText>
          </View>
        </View>
        <View style={styles.sentimentMeta}>
          <AppText style={styles.vixLabel}>India VIX</AppText>
          <AppText style={[styles.fearLabel, { color: levelColor }]}>{level}</AppText>
          <AppText style={styles.prevText}>
            Prev: {vix.prev_close?.toFixed(1)} ({vix.change_pct >= 0 ? "+" : ""}{vix.change_pct?.toFixed(1)}%)
          </AppText>
        </View>
      </View>
    </SectionCard>
  );
}

// ─── Sector Rotation ──────────────────────────────────────────────────────────

function SectorCard({ section }: { section?: BriefSection }) {
  const top = (section?.data?.top_sectors || []) as SectorItem[];
  const bottom = (section?.data?.bottom_sectors || []) as SectorItem[];
  if (!top.length && !bottom.length) return null;

  const renderRow = (item: SectorItem) => {
    const width = Math.min(100, Math.abs(item.change_percent) * 15);
    const color = pctColor(item.change_percent);
    return (
      <View key={item.name} style={styles.sectorRow}>
        <AppText style={styles.sectorName} numberOfLines={1}>{item.name}</AppText>
        <View style={[styles.sectorTrack, { backgroundColor: pctBg(item.change_percent) }]}>
          <View style={[styles.sectorFill, { width: `${width}%`, backgroundColor: `${color}30` }]} />
        </View>
        <AppText style={[styles.sectorPct, { color }]}>
          {item.change_percent >= 0 ? "+" : ""}{item.change_percent.toFixed(1)}%
        </AppText>
      </View>
    );
  };

  return (
    <SectionCard title="Sector Rotation" icon={BarChart3} sectionKey="sector_rotation">
      {top.length > 0 && (
        <View style={styles.sectorGroup}>
          <AppText style={styles.sectorGroupLabel}>Leaders</AppText>
          {top.slice(0, 3).map(renderRow)}
        </View>
      )}
      {bottom.length > 0 && (
        <View style={styles.sectorGroup}>
          <AppText style={[styles.sectorGroupLabel, { color: "#DC2626" }]}>Laggards</AppText>
          {bottom.slice(0, 3).map(renderRow)}
        </View>
      )}
    </SectionCard>
  );
}

// ─── Key Levels ───────────────────────────────────────────────────────────────

function KeyLevelsCard({ section }: { section?: BriefSection }) {
  const sectionData = section?.data as Record<string, unknown> | undefined;
  if (!sectionData || sectionData.error) return null;
  const nifty = sectionData.NIFTY as Record<string, number> | undefined;
  const banknifty = sectionData.BANKNIFTY as Record<string, number> | undefined;
  if (!nifty && !banknifty) return null;

  const renderLevel = (label: string, level: Record<string, number>) => (
    <View key={label} style={styles.levelBlock}>
      <AppText style={styles.levelTitle}>{label}</AppText>
      <View style={styles.levelRows}>
        {level.resistance_2 != null && <LevelRow tag="R2" value={level.resistance_2} accent="#16A34A" />}
        {level.resistance_1 != null && <LevelRow tag="R1" value={level.resistance_1} accent="#16A34A" />}
        {level.current != null && <LevelRow tag="Now" value={level.current} now />}
        {level.support_1 != null && <LevelRow tag="S1" value={level.support_1} accent="#DC2626" />}
        {level.support_2 != null && <LevelRow tag="S2" value={level.support_2} accent="#DC2626" />}
      </View>
    </View>
  );

  return (
    <SectionCard title="Key Levels" icon={Target} sectionKey="key_levels">
      <View style={styles.levelGrid}>
        {nifty && renderLevel("NIFTY", nifty)}
        {banknifty && renderLevel("BANKNIFTY", banknifty)}
      </View>
    </SectionCard>
  );
}

function LevelRow({ tag, value, accent, now }: { tag: string; value: number; accent?: string; now?: boolean }) {
  return (
    <View style={[styles.levelRow, now && styles.levelNow]}>
      <AppText style={now ? styles.levelTagBold : [styles.levelTag, { color: accent }]}>{tag}</AppText>
      <AppText style={now ? styles.levelValBold : styles.levelVal}>{fmt(value)}</AppText>
    </View>
  );
}

// ─── Drivers & Risks ──────────────────────────────────────────────────────────

function DriversRisks({ data }: { data: MorningBriefResponse }) {
  const drivers = data.key_drivers || [];
  const risks = data.risk_factors || [];
  if (!drivers.length && !risks.length) return null;

  return (
    <View style={styles.doubleGrid}>
      {drivers.length > 0 && (
        <View style={styles.driversCard}>
          <View style={styles.driversHeader}>
            <TrendingUp size={14} color="#16A34A" />
            <AppText style={styles.driversTitle}>Key Drivers</AppText>
          </View>
          {drivers.map((d, i) => (
            <View key={`d-${i}`} style={styles.bulletRow}>
              <View style={[styles.dot, { backgroundColor: "#16A34A" }]} />
              <AppText style={styles.bulletText}>{d}</AppText>
            </View>
          ))}
        </View>
      )}
      {risks.length > 0 && (
        <View style={styles.driversCard}>
          <View style={styles.driversHeader}>
            <AlertTriangle size={14} color="#D97706" />
            <AppText style={styles.driversTitle}>Risk Factors</AppText>
          </View>
          {risks.map((r, i) => (
            <View key={`r-${i}`} style={styles.bulletRow}>
              <AlertTriangle size={10} color="#D97706" style={{ marginTop: 3 }} />
              <AppText style={styles.bulletText}>{r}</AppText>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}

// ─── Calendar ─────────────────────────────────────────────────────────────────

function CalendarCard({ section }: { section?: BriefSection }) {
  const headlines = (section?.data?.headlines || []) as HeadlineItem[];
  const summary = section?.data?.summary as string | undefined;
  if (!headlines.length && !summary) return null;

  return (
    <SectionCard title="Economic Calendar" icon={Calendar} sectionKey="calendar">
      {headlines.length > 0 ? (
        <View style={styles.stack}>
          {headlines.slice(0, 3).map((h, i) => (
            <Pressable key={`c-${i}`} onPress={() => h.link && Linking.openURL(h.link)}>
              <AppText style={styles.calHeadline}>{h.title}</AppText>
              {h.source && <AppText style={styles.dateText}>{h.source}</AppText>}
            </Pressable>
          ))}
        </View>
      ) : summary ? (
        <AppText style={styles.calHeadline}>{summary}</AppText>
      ) : null}
    </SectionCard>
  );
}

// ─── Fallback ─────────────────────────────────────────────────────────────────

function FallbackSection({ name, section }: { name: string; section: BriefSection }) {
  const d = (section.data || section) as Record<string, unknown>;
  const summary = d.summary as string | undefined;
  if (!summary) return null;
  const Icon = sectionIcon(name);
  return (
    <SectionCard title={sectionTitle(name)} icon={Icon} sectionKey={name}>
      <AppText style={styles.summaryText}>{summary}</AppText>
    </SectionCard>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function Skeleton() {
  return (
    <View
      style={styles.stack}
      accessible
      accessibilityLabel="Loading morning brief"
      accessibilityState={{ busy: true }}
    >
      <AppCard style={styles.stack}>
        <AppSkeleton width={120} height={10} />
        <AppSkeleton width="100%" height={12} />
        <AppSkeleton width="80%" height={12} />
      </AppCard>
      <View style={styles.globalScroller}>
        {[0, 1, 2, 3].map((i) => (
          <AppCard key={i} style={styles.skeletonGlobalCard}>
            <AppSkeleton width={64} height={10} />
            <AppSkeleton width={80} height={14} />
            <AppSkeleton width={60} height={10} />
          </AppCard>
        ))}
      </View>
      {[0, 1, 2, 3].map((i) => (
        <AppCard key={i} style={styles.stack}>
          <AppSkeleton width={140} height={12} />
          <AppSkeleton width="100%" height={10} />
          <AppSkeleton width="88%" height={10} />
          <AppSkeleton width="72%" height={10} />
        </AppCard>
      ))}
    </View>
  );
}

// ─── Main Screen ─────────────────────────────────────────────────────────────

export default function MarketMorningBriefScreen() {
  useScreenTelemetry("market_morning_brief");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<MorningBriefResponse | null>(null);
  const [triedGenerate, setTriedGenerate] = useState(false);

  // Entrance animations — header slides up, gradient bar + body fade in
  // staggered by stagger.itemDelay (50ms) increments.
  const headerStyle = useSlideUp({ delay: 0 });
  const gradientStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });

  const loadBrief = async () => {
    setLoading(true);
    setError(null);
    try {
      const brief = await fetchMorningBrief();
      setData(brief);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load morning brief.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void loadBrief(); }, []);

  const sections = useMemo(() => data?.sections || {}, [data?.sections]);
  const extraSections = useMemo(
    () => Object.entries(sections).filter(([key]) => !HANDLED_SECTIONS.has(key)),
    [sections],
  );
  const hasMeaningfulData = Boolean(data?.executive_summary || data?.quick_take || Object.keys(sections).length > 0);
  const today = new Date().toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });

  return (
    <AppScreen
      scroll
      contentStyle={styles.screenContent}
      refreshControl={
        <RefreshControl
          refreshing={loading}
          onRefresh={() => void loadBrief()}
          tintColor={colors.primary}
        />
      }
    >
      {/* ── Header ─────────────────────────────────────────────────────── */}
      <Animated.View style={[styles.header, headerStyle]}>
        <View>
          <AppText variant="displayMd">Morning Brief</AppText>
          <AppText variant="bodySm" color="muted">{data?.date || today}</AppText>
        </View>
        <View style={styles.headerRight}>
          {data?.market_status && (
            <View style={[styles.statusBadge, {
              backgroundColor: data.market_status === "Open" ? "rgba(22,163,74,0.1)" : "rgba(28,25,23,0.06)",
            }]}>
              <AppText style={[styles.statusText, {
                color: data.market_status === "Open" ? "#16A34A" : "rgba(28,25,23,0.45)",
              }]}>
                {data.market_status}
              </AppText>
            </View>
          )}
          <Pressable onPress={() => void loadBrief()} disabled={loading} style={styles.refreshBtn}>
            <RefreshCw size={15} color="rgba(28,25,23,0.4)" />
          </Pressable>
        </View>
      </Animated.View>

      {/* ── Gradient rule ─────────────────────────────────────────────── */}
      <Animated.View style={[styles.gradientBar, gradientStyle]}>
        <View style={[styles.gradientSegment, { backgroundColor: "#16A34A" }]} />
        <View style={[styles.gradientSegment, { backgroundColor: "#D97706" }]} />
        <View style={[styles.gradientSegment, { backgroundColor: "#DC2626" }]} />
      </Animated.View>

      {/* ── Body (loading / error / empty / content) ───────────────────── */}
      <Animated.View style={bodyStyle}>
      {/* ── Loading ────────────────────────────────────────────────────── */}
      {loading && <Skeleton />}

      {/* ── Error ─────────────────────────────────────────────────────── */}
      {!loading && error && (
        <View
          style={styles.errorCard}
          accessible
          accessibilityRole="alert"
          accessibilityLiveRegion="polite"
          accessibilityLabel="Error: Couldn't load the brief. We couldn't reach the markets just now."
        >
          <View style={styles.errorRow}>
            <AlertCircle size={15} color="#DC2626" />
            <AppText style={styles.errorTitle}>Couldn&apos;t load the brief</AppText>
          </View>
          <AppText style={styles.errorMsg}>We couldn&apos;t reach the markets just now</AppText>
          <Pressable
            onPress={() => void loadBrief()}
            style={styles.retryBtn}
            accessibilityRole="button"
            accessibilityLabel="Try again"
            accessibilityHint="Retries loading the morning brief"
          >
            <AppText style={styles.retryText}>Try again</AppText>
          </Pressable>
        </View>
      )}

      {/* ── Empty State ────────────────────────────────────────────────── */}
      {!loading && !error && !hasMeaningfulData && (() => {
        // Two variants per the approved Phase 0 table:
        //   triedGenerate=false → "No brief available" / "Generate brief"
        //   triedGenerate=true  → "Brief isn't ready yet" / "Generate now"
        const title = triedGenerate ? "Brief isn't ready yet" : "No brief available";
        const subtitle = triedGenerate
          ? "We'll have your morning brief shortly"
          : "Pull a fresh brief on demand";
        const ctaLabel = triedGenerate ? "Generate now" : "Generate brief";
        return (
          <View
            style={styles.emptyState}
            accessible
            accessibilityRole="text"
            accessibilityLabel={`${title}. ${subtitle}`}
          >
            <Sun
              size={40}
              color="rgba(217,119,6,0.4)"
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
            <AppText variant="displayMd" align="center">{title}</AppText>
            <AppText color="muted" align="center">{subtitle}</AppText>
            <Pressable
              onPress={() => { setTriedGenerate(true); void loadBrief(); }}
              style={styles.generateBtn}
              accessibilityRole="button"
              accessibilityLabel={ctaLabel}
              accessibilityHint="Requests a fresh morning brief"
            >
              <AppText color="inverseText">{ctaLabel}</AppText>
            </Pressable>
          </View>
        );
      })()}

      {/* ── Content ────────────────────────────────────────────────────── */}
      {!loading && !error && data && hasMeaningfulData && (
        <View style={styles.stack}>
          <MarketPulse data={data} />
          <GlobalMarkets section={sections.global_cues} />
          <HeadlinesCard section={sections.india_today} />
          <FiiDiiCard section={sections.fii_dii} />
          <SentimentCard section={sections.sentiment} />
          <KeyLevelsCard section={sections.key_levels} />
          <SectorCard section={sections.sector_rotation} />
          <DriversRisks data={data} />
          <CalendarCard section={sections.calendar} />
          {extraSections.map(([name, section]) => (
            <FallbackSection key={name} name={name} section={section as BriefSection} />
          ))}

          {/* SEBI disclaimer */}
          <SEBIDisclaimer variant="banner" />

          {data.disclaimer && (
            <AppText variant="bodySm" color="muted" align="center">{data.disclaimer}</AppText>
          )}
        </View>
      )}
      </Animated.View>
    </AppScreen>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  screenContent: { gap: spacing.md },

  // Header
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  headerRight: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  statusBadge: { borderRadius: radii.pill, paddingHorizontal: spacing.sm, paddingVertical: 3 },
  statusText: { fontSize: 10, fontWeight: "600" },
  refreshBtn: {
    width: 34, height: 34, borderRadius: 17,
    alignItems: "center", justifyContent: "center",
    backgroundColor: "rgba(28,25,23,0.04)",
  },

  // Gradient bar (3-segment approximation since RN can't do CSS gradients inline)
  gradientBar: { flexDirection: "row", height: 2, borderRadius: radii.pill, overflow: "hidden" },
  gradientSegment: { flex: 1 },

  // Market Pulse
  marketPulse: {
    borderWidth: 1, borderRadius: radii.xl, padding: spacing.lg, gap: spacing.sm,
  },
  marketPulseHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  labelCaps: { fontSize: 10, fontWeight: "700", letterSpacing: 1.2, textTransform: "uppercase", color: "rgba(28,25,23,0.4)" },
  biasPill: { borderWidth: 1, borderRadius: radii.pill, paddingHorizontal: spacing.md, paddingVertical: 3 },
  biasText: { fontSize: 11, fontWeight: "600" },
  summaryText: { color: "rgba(28,25,23,0.75)", lineHeight: 21, fontSize: 13 },
  noteText: { color: "rgba(28,25,23,0.4)", fontSize: 11, fontStyle: "italic", marginTop: 4 },

  // Global Markets
  globalWrap: { gap: spacing.sm },
  globalScroller: { flexDirection: "row", gap: spacing.sm },
  globalCard: { minWidth: 120, gap: 4, padding: spacing.md, backgroundColor: colors.card, borderWidth: 1, borderColor: colors.border, borderRadius: radii.xl },
  globalName: { fontSize: 10, color: "rgba(28,25,23,0.5)", fontWeight: "500", marginBottom: 2 },
  globalPrice: { fontSize: 14, fontWeight: "600", color: colors.foreground },
  globalChange: { flexDirection: "row", alignItems: "center", gap: 3, marginTop: 2 },
  globalChangePct: { fontSize: 11, fontWeight: "500" },

  // Section Card (shared)
  sectionCard: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.border, borderRadius: radii.xl, padding: spacing.lg, gap: spacing.sm },
  sectionHead: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  sectionTitleRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  askPill: { flexDirection: "row", alignItems: "center", gap: 3, paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: radii.pill, backgroundColor: "rgba(28,25,23,0.04)" },
  askText: { fontSize: 10, fontWeight: "500", color: "rgba(28,25,23,0.4)" },

  // Headlines
  rowWithDivider: { gap: spacing.xs, borderBottomWidth: 1, borderBottomColor: "#F0ECE4", paddingBottom: spacing.sm, marginBottom: spacing.sm },
  headlineText: { color: colors.foreground, lineHeight: 20, fontSize: 13 },
  inlineMeta: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  sourcePill: { borderRadius: radii.md, backgroundColor: colors.surface1, paddingHorizontal: spacing.sm, paddingVertical: 2 },
  sourceText: { fontSize: 10, fontWeight: "500", color: "rgba(28,25,23,0.5)" },
  dateText: { fontSize: 10, color: "rgba(28,25,23,0.35)" },

  // Sentiment gauge
  sentimentRow: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  gaugeWrap: { width: 96, height: 56, position: "relative" },
  gaugeLabel: { position: "absolute", bottom: 0, left: 0, right: 0, alignItems: "center" },
  vixValue: { fontSize: 18, fontWeight: "700" },
  sentimentMeta: { flex: 1, gap: 2 },
  vixLabel: { fontSize: 11, color: "rgba(28,25,23,0.5)", fontWeight: "500" },
  fearLabel: { fontSize: 13, fontWeight: "600", marginTop: 2 },
  prevText: { fontSize: 10, color: "rgba(28,25,23,0.4)", marginTop: 2 },

  // Sector
  sectorGroup: { gap: 4 },
  sectorGroupLabel: { fontSize: 10, fontWeight: "700", letterSpacing: 1.2, textTransform: "uppercase", color: "#16A34A" },
  sectorRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: 2 },
  sectorName: { width: 80, fontSize: 11, color: "rgba(28,25,23,0.7)" },
  sectorTrack: { flex: 1, height: 18, borderRadius: radii.md, overflow: "hidden" },
  sectorFill: { height: "100%", borderRadius: radii.md },
  sectorPct: { fontSize: 11, fontWeight: "500", width: 44, textAlign: "right" },

  // Key Levels
  levelGrid: { flexDirection: "row", gap: spacing.md },
  levelBlock: { flex: 1, gap: spacing.xs },
  levelTitle: { fontSize: 12, fontWeight: "600", color: colors.foreground },
  levelRows: { gap: 5 },
  levelRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  levelNow: { backgroundColor: colors.surface1, borderRadius: radii.md, paddingHorizontal: spacing.sm, paddingVertical: 3 },
  levelTag: { fontSize: 11 },
  levelTagBold: { fontSize: 11, fontWeight: "600", color: colors.foreground },
  levelVal: { fontSize: 11, fontWeight: "500", color: colors.foreground },
  levelValBold: { fontSize: 11, fontWeight: "700", color: colors.foreground },

  // Drivers & Risks
  doubleGrid: { gap: spacing.sm },
  driversCard: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.border, borderRadius: radii.xl, padding: spacing.lg, gap: spacing.sm },
  driversHeader: { flexDirection: "row", alignItems: "center", gap: 6 },
  driversTitle: { fontSize: 13, fontWeight: "600", color: colors.foreground },
  bulletRow: { flexDirection: "row", alignItems: "flex-start", gap: spacing.sm },
  dot: { width: 6, height: 6, borderRadius: radii.pill, marginTop: 5 },
  bulletText: { flex: 1, fontSize: 12, lineHeight: 18, color: "rgba(28,25,23,0.75)" },

  // Calendar
  calHeadline: { fontSize: 12, color: "rgba(28,25,23,0.75)", lineHeight: 18 },

  // Error
  errorCard: { backgroundColor: colors.card, borderWidth: 1, borderColor: "rgba(220,38,38,0.15)", borderRadius: radii.xl, padding: spacing.lg, gap: spacing.sm },
  errorRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  errorTitle: { color: "#DC2626", fontWeight: "500", fontSize: 13 },
  errorMsg: { color: "rgba(28,25,23,0.5)", fontSize: 12 },
  retryBtn: { alignSelf: "flex-start", backgroundColor: colors.surface1, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderRadius: radii.lg },
  retryText: { fontSize: 12, fontWeight: "500", color: colors.foreground },

  // Empty state
  emptyState: { alignItems: "center", gap: spacing.md, paddingVertical: 80 },
  generateBtn: { borderRadius: radii.xl, backgroundColor: colors.foreground, paddingHorizontal: spacing.xl, paddingVertical: spacing.md },


  // Misc
  stack: { gap: spacing.sm },
  skeletonGlobalCard: { minWidth: 120, gap: 4, padding: spacing.md },
});
