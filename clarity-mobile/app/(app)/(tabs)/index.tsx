import { useEffect, useMemo, useRef, useState } from "react";
import { router, type Href } from "expo-router";
import { Pressable, RefreshControl, ScrollView, View, Modal, TouchableOpacity, Dimensions, Platform, StyleSheet } from "react-native";
import { Image } from "expo-image";
import { FlashList } from "@shopify/flash-list";
import { useQueries } from "@tanstack/react-query";
import {
  User, Settings, LogOut, Upload,
  Sparkles, Shield, Calendar, AlertTriangle, Clock, CreditCard, Bell,
  BarChart3, FileText, ChevronRight
} from "lucide-react-native";
import Svg, { Defs, RadialGradient, Stop, Rect } from "react-native-svg";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withSequence,
  withTiming,
} from "react-native-reanimated";

import {
  fetchMarketList,
  getVaultAlerts,
  getVaultStats,
  type MarketIndex,
  type VaultAlert,
} from "@/src/api";
import { AppCard, AppSkeleton, AppText, EmptyState, ErrorState } from "@/src/components/ui";
import { useScreenState } from "@/src/hooks";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { useAuthStore } from "@/src/state/auth-store";
import { colors, radii } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { dashboardPalette, dashboardAlertColors } from "@/src/theme/dashboard-palette";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

const { width: scrWidth } = Dimensions.get("window");

const ALERT_ICONS: Record<string, any> = {
  insurance: Shield,
  tax_deadline: Calendar,
  missing_doc: AlertTriangle,
  stale_data: Clock,
  loan: CreditCard,
  credit_card: CreditCard,
};

type DashboardData = {
  indices: MarketIndex[];
  vaultCount: number | null;
  alerts: VaultAlert[];
};

function formatINR(value: number): string {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value);
}

// Notification badge — bumps (scale 1.0 → 1.2 → 1.0) when the alert
// count INCREASES. Dismissals (count decreases) do not bump. Initial
// 0 → N transition on cold app load also bumps once, since prevCount
// starts at 0. Defined at module level so the hook count is stable
// regardless of where it renders.
function NotifBadge({ count }: { count: number }) {
  const scale = useSharedValue(1);
  const prevCount = useRef(count);

  useEffect(() => {
    if (count > prevCount.current) {
      const [, peak, settle] = PRESETS.badgeBump.scaleSequence;
      scale.value = withSequence(
        withTiming(peak, {
          duration: PRESETS.badgeBump.duration,
          easing: PRESETS.badgeBump.easing,
        }),
        withTiming(settle, {
          duration: PRESETS.badgeBump.duration,
          easing: PRESETS.badgeBump.easing,
        }),
      );
    }
    prevCount.current = count;
  }, [count, scale]);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
  }));

  if (count === 0) return null;
  return <Animated.View style={[styles.notifBadge, animatedStyle]} />;
}

function pickPrimaryIndices(indices: MarketIndex[]): MarketIndex[] {
  const find = (label: string) =>
    indices.find(
      (idx) =>
        idx.name.toUpperCase().includes(label.toUpperCase()) ||
        idx.id.toUpperCase().includes(label.toUpperCase()),
    );
  const picked = [
    find("NIFTY 50") || find("NIFTY"),
    find("SENSEX"),
    find("BANKNIFTY") || find("BANK NIFTY"),
  ].filter(Boolean) as MarketIndex[];
  if (picked.length > 0) return picked;
  return indices.slice(0, 3);
}

export default function DashboardScreen() {
  useScreenTelemetry("dashboard_home");
  const insets = useSafeAreaInsets();
  const user = useAuthStore((s) => s.user);

  const [showMenu, setShowMenu] = useState(false);

  // Entrance animations — header slides up, content sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  const headerStyle = useSlideUp({ delay: 0 });
  const marketStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const actionsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const alertsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const ctaStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });

  const results = useQueries({
    queries: [
      { queryKey: ["dashboard", "market"], queryFn: () => fetchMarketList() },
      { queryKey: ["dashboard", "vaultStats"], queryFn: () => getVaultStats() },
      { queryKey: ["dashboard", "vaultAlerts"], queryFn: () => getVaultAlerts() },
    ],
  });
  const [marketRes, statsRes, alertsRes] = results;

  const loading = results.some((r) => r.isLoading);
  const isRefreshing = results.some((r) => r.isFetching && !r.isLoading);
  const allFailed = results.every((r) => r.isError);
  const onRefresh = () => {
    void Promise.all(results.map((r) => r.refetch()));
  };

  const data: DashboardData = {
    indices:
      marketRes.data?.indices ? pickPrimaryIndices(marketRes.data.indices) : [],
    vaultCount: statsRes.data?.stats.totalDocuments ?? null,
    alerts: alertsRes.data?.alerts ?? [],
  };

  // Composite screen state. Dashboard has 3 independent queries, so the
  // fullscreen "we couldn't load" takeover only fires when ALL three
  // failed AND nothing is in cache anywhere — partial successes still
  // render normally with their own per-section skeletons.
  const hasAnyData = Boolean(marketRes.data || statsRes.data || alertsRes.data);
  const firstError = results.find((r) => r.error)?.error as Error | undefined;
  const dashboardError = allFailed
    ? firstError ?? new Error("Dashboard data failed to load")
    : null;
  const screenState = useScreenState<DashboardData>({
    data: hasAnyData ? data : null,
    isLoading: loading,
    error: dashboardError,
  });

  const displayName = useMemo(() => {
    const first = user?.name?.trim().split(" ")[0];
    if (first) return first;
    if (user?.email) return user.email.split("@")[0];
    return "there";
  }, [user?.email, user?.name]);

  const greeting = useMemo(() => {
    const hour = new Date().getHours();
    if (hour < 12) return "Morning";
    if (hour < 17) return "Afternoon";
    return "Evening";
  }, []);

  // Fullscreen error takeover — only when every query failed AND nothing
  // is cached. Partial failures fall through to the normal render path.
  if (screenState.isError) {
    return (
      <View style={{ flex: 1, backgroundColor: dashboardPalette.surface }}>
        <ErrorState
          variant="fullscreen"
          title="We couldn't load your dashboard"
          subtitle="Check your connection and try again"
          onRetry={onRefresh}
          error={dashboardError ?? undefined}
        />
      </View>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: dashboardPalette.surface }}>
      {/* ─── Mandala texture overlay (SVG Radial Gradient) ─── */}
      <View style={[StyleSheet.absoluteFill, { zIndex: 0 }]}>
        <Svg height="100%" width="100%">
          <Defs>
            <RadialGradient id="mandala" cx="50%" cy="0%" rx="60%" ry="50%" fx="50%" fy="0%">
              <Stop offset="0%" stopColor="rgba(200,169,111,0.08)" stopOpacity="1" />
              <Stop offset="100%" stopColor="transparent" stopOpacity="1" />
            </RadialGradient>
          </Defs>
          <Rect x="0" y="0" width="100%" height="100%" fill="url(#mandala)" />
        </Svg>
      </View>

      <ScrollView
        stickyHeaderIndices={[0]}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 24 }}
        refreshControl={
          <RefreshControl refreshing={isRefreshing} onRefresh={onRefresh} tintColor={dashboardPalette.primary} />
        }
      >
        {/* ─── Header ──────────────────────────────────────────
              The outer wrapper MUST be a plain View, not Animated.View.
              ScrollView clones the child at the index named in
              `stickyHeaderIndices` to render the sticky overlay; when
              that child is an Animated.View carrying a useAnimatedStyle
              output, Reanimated's cleanup hits RN's deepFreeze guard on
              the cloned ref and crashes with "set the key 'current' with
              the value 'undefined' on a frozen object". See Reanimated
              issue #8284. The entrance animation still runs — it just
              lives on an inner Animated.View that ScrollView never
              clones. */}
        <View style={[styles.header, { paddingTop: insets.top }]}>
          <Animated.View style={headerStyle}>
          <View style={styles.headerInner}>
            <View style={styles.headerProfileRow}>
              <Pressable onPress={() => setShowMenu(true)} style={styles.profileBtn}>
                {user?.photoURL ? (
                  <Image
                    source={{ uri: user.photoURL }}
                    style={styles.profileImg}
                    contentFit="cover"
                    transition={200}
                  />
                ) : (
                  <View style={styles.profilePlaceholder}>
                    <AppText style={styles.profileInitial}>
                      {(user?.name || user?.email || "U")[0].toUpperCase()}
                    </AppText>
                  </View>
                )}
              </Pressable>
              <View>
                <AppText style={styles.greetingLabel}>GOOD {greeting.toUpperCase()}</AppText>
                <AppText style={styles.userName}>{displayName}</AppText>
              </View>
            </View>

            <Pressable
              onPress={() => router.push("/(app)/(tabs)/alerts")}
              style={styles.notificationBtn}
            >
              <Bell size={20} color={dashboardPalette.onSurfaceVariant} />
              <NotifBadge count={data.alerts.length} />
            </Pressable>
          </View>
          </Animated.View>
        </View>

        <View style={styles.mainContent}>
          {/* ─── Market Pulse ────────────────────────────────── */}
          <Animated.View style={[styles.section, marketStyle]}>
            <View style={styles.sectionHeader}>
              <AppText style={styles.sectionSubTitle}>MARKET PULSE</AppText>
              <Pressable onPress={() => router.push("/(app)/(tabs)/market")}>
                <AppText style={styles.viewAllBtn}>View All</AppText>
              </Pressable>
            </View>
            {loading ? (
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.marketCarousel}>
                {[1, 2, 3].map(i => (
                  <View key={i} style={styles.marketCardSkeleton}>
                    <AppSkeleton width={130} height={90} borderRadius={radii.xl} />
                  </View>
                ))}
              </ScrollView>
            ) : (
              <View style={styles.marketCarouselWrap}>
                <FlashList
                  horizontal
                  data={data.indices}
                  keyExtractor={(idx) => idx.id}
                  showsHorizontalScrollIndicator={false}
                  contentContainerStyle={styles.marketCarousel}
                  ItemSeparatorComponent={() => <View style={{ width: 12 }} />}
                  renderItem={({ item: idx }) => {
                    const up = idx.changePercent >= 0;
                    return (
                      <Pressable
                        onPress={() => router.push("/(app)/(tabs)/market")}
                        style={styles.marketCard}
                      >
                        <AppText style={styles.marketName}>{idx.name}</AppText>
                        <AppText style={styles.marketValue}>{formatINR(idx.value)}</AppText>
                        <View style={[styles.marketBadge, { backgroundColor: up ? 'rgba(107,142,109,0.1)' : 'rgba(179,90,68,0.1)' }]}>
                          <AppText style={[styles.marketPercent, { color: up ? dashboardPalette.sage : dashboardPalette.terracotta }]}>
                            {up ? "+" : ""}{idx.changePercent.toFixed(2)}%
                          </AppText>
                        </View>
                      </Pressable>
                    );
                  }}
                />
              </View>
            )}
          </Animated.View>

          {/* ─── What would you like to do? ──────────────────── */}
          <Animated.View style={[styles.section, actionsStyle]}>
            <AppText style={styles.sectionTitle}>What would you like to do?</AppText>
            <View style={styles.actionGrid}>
              {([
                { icon: Upload, label: "Upload", path: "/(app)/(tabs)/vault", color: dashboardPalette.primary, bg: "rgba(200,169,111,0.15)" },
                { icon: Sparkles, label: "Clarity AI", path: "/(app)/(tabs)/ai-chat", color: dashboardPalette.tertiary, bg: "rgba(154,69,35,0.1)" },
                { icon: BarChart3, label: "Markets", path: "/(app)/(tabs)/market", color: dashboardPalette.secondary, bg: "rgba(68,102,75,0.12)" },
                { icon: FileText, label: "Tax Planner", path: "/(app)/(tabs)/tax-intelligence", color: dashboardPalette.primary, bg: "rgba(200,169,111,0.12)" },
              ] as const satisfies readonly { icon: typeof Upload; label: string; path: Href; color: string; bg: string }[]).map((action, i) => (
                <Pressable
                  key={action.label}
                  onPress={() => router.push(action.path)}
                  style={styles.actionBtn}
                >
                  <View style={[styles.actionIconContainer, { backgroundColor: action.bg }]}>
                    <action.icon size={22} color={action.color} />
                  </View>
                  <AppText style={styles.actionLabel}>{action.label}</AppText>
                </Pressable>
              ))}
            </View>
          </Animated.View>

          {/* ─── Curated for You ────────────────────────────── */}
          <Animated.View style={[styles.section, alertsStyle]}>
            <AppText style={styles.sectionTitle}>Curated for You</AppText>
            <View style={styles.alertsList}>
              {loading ? (
                <>
                  <AppSkeleton width="100%" height={80} style={{ marginBottom: 12 }} borderRadius={radii.lg} />
                  <AppSkeleton width="100%" height={80} borderRadius={radii.lg} />
                </>
              ) : data.alerts.length > 0 ? (
                data.alerts.slice(0, 3).map((alert, i) => {
                  const Icon = ALERT_ICONS[alert.type] || AlertTriangle;
                  const severity = alert.severity || "warning";
                  const c = dashboardAlertColors[severity] || dashboardAlertColors.warning;
                  return (
                    <Pressable
                      key={`${alert.type}-${i}`}
                      onPress={() => router.push("/(app)/(tabs)/alerts")}
                      style={[styles.alertCard, { borderLeftColor: c.border }]}
                    >
                      <View style={[styles.alertIconBg, { backgroundColor: c.bg }]}>
                        <Icon size={18} color={c.icon} />
                      </View>
                      <View style={styles.alertContent}>
                        <AppText style={[styles.alertTitle, { color: c.icon }]} numberOfLines={1}>{alert.title}</AppText>
                        <AppText style={styles.alertMsg} numberOfLines={1}>{alert.message}</AppText>
                      </View>
                      <ChevronRight size={14} color={dashboardPalette.outline} />
                    </Pressable>
                  );
                })
              ) : (
                <AppCard style={{ padding: 20 }}>
                  <AppText style={{ color: dashboardPalette.onSurfaceVariant, fontSize: 13, textAlign: "center" }}>
                    No active alerts right now.
                  </AppText>
                </AppCard>
              )}
            </View>
          </Animated.View>

          {/* ─── Upload CTA — sub-empty state for zero confirmed docs ─── */}
          {/* Strict equality with 0 (not falsy) so this only fires once
              the stats query has confirmed zero documents — `null` means
              the query hasn't returned yet, which we treat as unknown. */}
          {!loading && data.vaultCount === 0 && (
            <Animated.View style={ctaStyle}>
              <EmptyState
                compact
                icon={Upload}
                title="Upload your first document"
                subtitle="ITR, bank statements, Form 16 — Clarity extracts and cross-references everything"
                actionLabel="Upload document"
                onAction={() => router.push("/(app)/(tabs)/vault")}
              />
            </Animated.View>
          )}
        </View>
      </ScrollView>

      {/* User Menu Modal */}
      <Modal
        visible={showMenu}
        transparent
        animationType="fade"
        // Android requires onRequestClose so the hardware back button
        // dismisses the menu instead of exiting the app. No-op on iOS
        // (iOS has no hardware back). statusBarTranslucent lets the
        // overlay extend under the status bar with edge-to-edge enabled.
        onRequestClose={() => setShowMenu(false)}
        statusBarTranslucent
      >
        <TouchableOpacity
          style={styles.modalOverlay}
          activeOpacity={1}
          onPressOut={() => setShowMenu(false)}
        >
          <View style={styles.menuContainer}>
            <View style={styles.menuHeader}>
              <AppText style={styles.menuName}>{user?.name || "User"}</AppText>
              <AppText style={styles.menuEmail}>{user?.email || ""}</AppText>
            </View>
            <TouchableOpacity style={styles.menuItem} onPress={() => { setShowMenu(false); router.push("/(app)/(tabs)/profile"); }}>
              <User size={16} color={dashboardPalette.onSurface} strokeWidth={2} />
              <AppText style={styles.menuText}>Profile</AppText>
            </TouchableOpacity>
            <TouchableOpacity style={styles.menuItem} onPress={() => { setShowMenu(false); router.push("/(app)/(tabs)/settings"); }}>
              <Settings size={16} color={dashboardPalette.onSurface} strokeWidth={2} />
              <AppText style={styles.menuText}>Settings</AppText>
            </TouchableOpacity>
            <TouchableOpacity style={[styles.menuItem, { borderBottomWidth: 0 }]} onPress={() => { useAuthStore.getState().signOut(); router.replace("/"); }}>
              <LogOut size={16} color={dashboardPalette.terracotta} strokeWidth={2} />
              <AppText style={[styles.menuText, { color: dashboardPalette.terracotta }]}>Sign out</AppText>
            </TouchableOpacity>
          </View>
        </TouchableOpacity>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  header: {
    paddingHorizontal: 24,
    paddingBottom: 16,
    backgroundColor: "rgba(255,248,245,0.85)",
  },
  headerInner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  headerProfileRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  profileBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    borderWidth: 2,
    borderColor: dashboardPalette.primaryContainer,
    padding: 2,
  },
  profileImg: {
    width: "100%",
    height: "100%",
    borderRadius: 20,
  },
  profilePlaceholder: {
    flex: 1,
    borderRadius: 24,
    backgroundColor: colors.primaryMuted,
    alignItems: "center",
    justifyContent: "center",
  },
  profileInitial: {
    fontSize: 14,
    fontWeight: "bold",
    color: dashboardPalette.primary,
  },
  greetingLabel: {
    fontSize: 11,
    fontWeight: "600",
    letterSpacing: 1.5,
    color: dashboardPalette.onSurfaceVariant,
  },
  userName: {
    fontSize: 20,
    fontFamily: fontFamilies.displayBold,
    color: dashboardPalette.onSurface,
  },
  notificationBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: "rgba(200,169,111,0.08)",
    alignItems: "center",
    justifyContent: "center",
  },
  notifBadge: {
    position: "absolute",
    top: 8,
    right: 8,
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: dashboardPalette.terracotta,
    borderWidth: 2,
    borderColor: dashboardPalette.surface,
  },
  mainContent: {
    paddingHorizontal: 24,
    paddingTop: 8,
  },
  section: {
    marginBottom: 28,
  },
  sectionTitle: {
    fontSize: 18,
    fontFamily: fontFamilies.displaySemi,
    fontStyle: "italic",
    color: dashboardPalette.onSurface,
    marginBottom: 16,
  },
  sectionSubTitle: {
    fontSize: 10,
    fontWeight: "800",
    letterSpacing: 2,
    color: dashboardPalette.onSurfaceVariant,
  },
  sectionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 16,
  },
  viewAllBtn: {
    fontSize: 11,
    fontWeight: "bold",
    color: dashboardPalette.primary,
  },
  actionGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 12,
  },
  actionBtn: {
    width: (scrWidth - 48 - 12) / 2,
    backgroundColor: "#f6f2ec",
    borderWidth: 1,
    borderColor: "rgba(208,197,181,0.3)",
    borderRadius: 20,
    padding: 20,
    alignItems: "center",
    gap: 12,
  },
  actionIconContainer: {
    width: 50,
    height: 50,
    borderRadius: 25,
    alignItems: "center",
    justifyContent: "center",
  },
  actionLabel: {
    fontSize: 13,
    fontWeight: "bold",
    color: dashboardPalette.onSurface,
  },
  marketCarousel: {
    paddingLeft: 0,
    paddingRight: 24,
  },
  marketCarouselWrap: {
    height: 100,
  },
  marketCard: {
    width: 140,
    backgroundColor: dashboardPalette.surfaceLowest,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
    borderRadius: 18,
    padding: 14,
  },
  marketCardSkeleton: {
    width: 140,
  },
  marketName: {
    fontSize: 10,
    fontWeight: "bold",
    color: dashboardPalette.onSurfaceVariant,
    marginBottom: 4,
  },
  marketValue: {
    fontSize: 15,
    fontWeight: "bold",
    color: dashboardPalette.onSurface,
    marginBottom: 6,
  },
  marketBadge: {
    alignSelf: "flex-start",
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 12,
  },
  marketPercent: {
    fontSize: 10,
    fontWeight: "bold",
  },
  alertsList: {
    gap: 12,
  },
  alertCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: dashboardPalette.surfaceLowest,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
    borderLeftWidth: 3,
    borderRadius: 18,
    padding: 14,
  },
  alertIconBg: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: "center",
    justifyContent: "center",
  },
  alertContent: {
    flex: 1,
  },
  alertTitle: {
    fontSize: 12,
    fontWeight: "bold",
  },
  alertMsg: {
    fontSize: 11,
    color: dashboardPalette.onSurfaceVariant,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: "rgba(0,0,0,0.4)",
  },
  menuContainer: {
    position: "absolute",
    top: 70,
    left: 24,
    width: 220,
    backgroundColor: colors.card,
    borderRadius: 16,
    padding: 8,
    ...Platform.select({
      ios: { shadowColor: "#000", shadowOffset: { width: 0, height: 10 }, shadowOpacity: 0.15, shadowRadius: 20 },
      android: { elevation: 10 },
    }),
  },
  menuHeader: {
    padding: 12,
    borderBottomWidth: 1,
    borderBottomColor: colors.primaryMuted,
    marginBottom: 4,
  },
  menuName: {
    fontSize: 14,
    fontWeight: "bold",
    color: dashboardPalette.onSurface,
  },
  menuEmail: {
    fontSize: 11,
    color: dashboardPalette.onSurfaceVariant,
  },
  menuItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    padding: 12,
    borderBottomWidth: 1,
    borderBottomColor: "rgba(245,239,224,0.3)",
  },
  menuText: {
    fontSize: 14,
    fontWeight: "500",
    color: dashboardPalette.onSurface,
  },
});
