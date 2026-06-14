import { useEffect, useMemo, useState } from "react";
import {
  Pressable, RefreshControl, ScrollView, View, StyleSheet, Dimensions, Platform, ActivityIndicator
} from "react-native";
import { FlashList } from "@shopify/flash-list";
import {
  Shield, Calendar, AlertTriangle, Clock, CreditCard, ChevronRight, Bell,
  ArrowRight, Search, RefreshCcw, Landmark, FileText, CheckCircle2, History
} from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated from "react-native-reanimated";

import {
  completeReminder,
  dismissReminder,
  getReminders,
  getVaultAlerts,
  snoozeReminder,
  type Reminder,
  type VaultAlert,
} from "@/src/api";
import { AppButton, AppCard, AppScreen, AppSkeleton, AppText, EmptyState, ErrorState } from "@/src/components/ui";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { colors, radii, spacing, shadows } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

type AlertFilter = "all" | "alerts" | "reminders";

const { width: scrWidth } = Dimensions.get("window");

const ALERT_ICONS: Record<string, any> = {
  insurance: Shield,
  tax_deadline: Calendar,
  missing_doc: AlertTriangle,
  stale_data: Clock,
  loan: CreditCard,
  credit_card: CreditCard,
};

const ALERT_COLORS: Record<string, { border: string; icon: string; bg: string }> = {
  critical: { border: colors.secondary, icon: colors.secondary, bg: colors.secondaryTint08 },
  warning: { border: colors.primary, icon: colors.primary, bg: colors.primaryTint08 },
  info: { border: colors.accent, icon: colors.accent, bg: colors.accentTint08 },
};

function toDisplayDate(value?: string): string {
  if (!value) return "--";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function AlertsScreen() {
  useScreenTelemetry("alerts_inbox");
  const insets = useSafeAreaInsets();
  const [filter, setFilter] = useState<AlertFilter>("all");
  const [alertsLoading, setAlertsLoading] = useState(true);
  const [remindersLoading, setRemindersLoading] = useState(true);
  const [busyReminderId, setBusyReminderId] = useState<string | null>(null);
  const [alertsError, setAlertsError] = useState<string | null>(null);
  const [remindersError, setRemindersError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<VaultAlert[]>([]);
  const [reminders, setReminders] = useState<Reminder[]>([]);

  const bothFailed = !!alertsError && !!remindersError;
  const isAnyLoading = alertsLoading || remindersLoading;
  const isInitialLoading =
    alertsLoading && remindersLoading && alerts.length === 0 && reminders.length === 0;

  // Entrance animations — header slides up, body fades in.
  const headerStyle = useSlideUp({ delay: 0 });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });

  const loadInbox = async (which?: "alerts" | "reminders") => {
    const fetchAlerts = !which || which === "alerts";
    const fetchReminders = !which || which === "reminders";

    const tasks: Promise<unknown>[] = [];
    if (fetchAlerts) {
      setAlertsLoading(true);
      tasks.push(
        getVaultAlerts()
          .then((res) => {
            setAlerts(res.alerts || []);
            setAlertsError(null);
          })
          .catch((err: unknown) => {
            const message = err instanceof Error ? err.message : "Unable to load alerts.";
            setAlertsError(message);
          })
          .finally(() => setAlertsLoading(false)),
      );
    }
    if (fetchReminders) {
      setRemindersLoading(true);
      tasks.push(
        getReminders()
          .then((res) => {
            setReminders(res || []);
            setRemindersError(null);
          })
          .catch((err: unknown) => {
            const message = err instanceof Error ? err.message : "Unable to load reminders.";
            setRemindersError(message);
          })
          .finally(() => setRemindersLoading(false)),
      );
    }

    await Promise.all(tasks);
  };

  useEffect(() => {
    void loadInbox();
  }, []);

  const visibleAlerts = useMemo(() => (filter === "reminders" ? [] : alerts), [alerts, filter]);
  const visibleReminders = useMemo(
    () => (filter === "alerts" ? [] : reminders),
    [reminders, filter],
  );

  const runReminderAction = async (
    reminderId: string,
    action: "snooze" | "complete" | "dismiss",
  ) => {
    setBusyReminderId(reminderId);
    setActionError(null);
    try {
      if (action === "snooze") await snoozeReminder(reminderId, 24);
      if (action === "complete") await completeReminder(reminderId);
      if (action === "dismiss") await dismissReminder(reminderId);
      await loadInbox("reminders");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Couldn't update reminder.");
    } finally {
      setBusyReminderId(null);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScrollView
        stickyHeaderIndices={[0]}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 100 }}
        refreshControl={
          <RefreshControl
            refreshing={isAnyLoading}
            onRefresh={() => void loadInbox()}
            tintColor={colors.primary}
          />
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
            <View>
              <AppText style={styles.headerLabel}>INBOX</AppText>
              <AppText style={styles.headerTitle}>Alerts & Notifications</AppText>
            </View>
            <Pressable onPress={() => void loadInbox()} style={styles.refreshBtn}>
              {isAnyLoading ? (
                <ActivityIndicator size="small" color={colors.primary} />
              ) : (
                <RefreshCcw size={20} color={colors.primary} />
              ) }
            </Pressable>
          </View>

          {/* Filter Tabs */}
          <View style={styles.filterRow}>
            {[
              { id: "all", label: "All" },
              { id: "alerts", label: "Alerts" },
              { id: "reminders", label: "Reminders" },
            ].map((f) => (
              <Pressable
                key={f.id}
                onPress={() => setFilter(f.id as AlertFilter)}
                style={[
                  styles.filterTab,
                  filter === f.id && styles.filterTabActive
                ]}
              >
                <AppText style={[
                  styles.filterLabel,
                  filter === f.id && styles.filterLabelActive
                ]}>
                  {f.label}
                </AppText>
              </Pressable>
            ))}
          </View>
          </Animated.View>
        </View>

        <Animated.View style={[styles.content, bodyStyle]}>
          {bothFailed ? (
            <View style={{ marginBottom: spacing.lg }}>
              <ErrorState
                variant="card"
                title="Couldn't load alerts"
                subtitle="We'll keep trying — pull to refresh"
                onRetry={() => void loadInbox()}
                error={alertsError ?? remindersError ?? undefined}
              />
            </View>
          ) : null}

          {/* ─── Alerts Section ────────────────────────────────── */}
          {!bothFailed && (alertsError || (filter !== "reminders" && visibleAlerts.length > 0)) && (
            <View style={styles.section}>
              <AppText style={styles.sectionTitle}>Vault Intelligence</AppText>
              {alertsError ? (
                <View style={{ marginBottom: spacing.md }}>
                  <ErrorState
                    variant="inline"
                    title="Couldn't load alerts"
                    subtitle="Tap to retry"
                    onRetry={() => void loadInbox("alerts")}
                    error={alertsError}
                  />
                </View>
              ) : null}
              {visibleAlerts.length > 0 && (
              <FlashList
                scrollEnabled={false}
                data={visibleAlerts}
                keyExtractor={(alert, i) => `${alert.type}-${i}`}
                ItemSeparatorComponent={() => <View style={{ height: spacing.md }} />}
                renderItem={({ item: alert }) => {
                  const Icon = ALERT_ICONS[alert.type] || AlertTriangle;
                  const severity = alert.severity || "warning";
                  const c = ALERT_COLORS[severity] || ALERT_COLORS.warning;
                  return (
                    <View style={[styles.itemCard, { borderLeftColor: c.border }]}>
                      <View style={[styles.itemIconBg, { backgroundColor: c.bg }]}>
                        <Icon size={18} color={c.icon} />
                      </View>
                      <View style={styles.itemContent}>
                        <View style={styles.itemHeaderRow}>
                          <AppText style={[styles.itemTitle, { color: c.icon }]}>
                            {alert.title}
                          </AppText>
                          <View style={[styles.severityPill, { backgroundColor: c.bg }]}>
                            <AppText style={[styles.severityText, { color: c.icon }]}>
                              {severity.toUpperCase()}
                            </AppText>
                          </View>
                        </View>
                        <AppText style={styles.itemMsg}>{alert.message}</AppText>
                      </View>
                    </View>
                  );
                }}
              />
              )}
            </View>
          )}

          {/* ─── Reminders Section ─────────────────────────────── */}
          {/* Note: section header still renders when filter hides this source but an error
              is set — we surface the error regardless of filter so users aren't blind to a
              failed fetch. (Issue 3 Option A.) */}
          {!bothFailed && (actionError || remindersError || (filter !== "alerts" && visibleReminders.length > 0)) && (
            <View style={styles.section}>
              <AppText style={styles.sectionTitle}>Actionable Tasks</AppText>
              {actionError ? (
                <View style={{ marginBottom: spacing.md }}>
                  <ErrorState
                    variant="inline"
                    title="Couldn't update reminder"
                    subtitle="Tap to dismiss"
                    onRetry={() => setActionError(null)}
                    error={actionError}
                  />
                </View>
              ) : null}
              {remindersError ? (
                <View style={{ marginBottom: spacing.md }}>
                  <ErrorState
                    variant="inline"
                    title="Couldn't load reminders"
                    subtitle="Tap to retry"
                    onRetry={() => void loadInbox("reminders")}
                    error={remindersError}
                  />
                </View>
              ) : null}
              {visibleReminders.length > 0 && (
              <FlashList
                scrollEnabled={false}
                data={visibleReminders}
                keyExtractor={(reminder) => reminder.id}
                ItemSeparatorComponent={() => <View style={{ height: spacing.md }} />}
                renderItem={({ item: reminder }) => (
                  <View style={[styles.itemCard, { borderLeftColor: colors.border }]}>
                    <View style={[styles.itemIconBg, { backgroundColor: 'rgba(208,197,181,0.1)' }]}>
                      <Bell size={18} color={colors.mutedForeground} />
                    </View>
                    <View style={styles.itemContent}>
                      <AppText style={styles.reminderTitle}>{reminder.title}</AppText>
                      <AppText style={styles.itemMsg}>{reminder.message}</AppText>

                      <View style={styles.reminderFooter}>
                        <Clock size={12} color={colors.mutedForeground} />
                        <AppText style={styles.reminderDate}>
                          Due: {toDisplayDate(reminder.dueAt)}
                        </AppText>
                      </View>

                      <View style={styles.reminderActions}>
                        <Pressable
                          onPress={() => void runReminderAction(reminder.id, "complete")}
                          disabled={busyReminderId === reminder.id}
                          style={[styles.remBtn, styles.remBtnPrimary]}
                        >
                          <CheckCircle2 size={14} color="#fff" />
                          <AppText style={styles.remBtnTextPrimary}>Complete</AppText>
                        </Pressable>
                        <Pressable
                          onPress={() => void runReminderAction(reminder.id, "snooze")}
                          disabled={busyReminderId === reminder.id}
                          style={[styles.remBtn, styles.remBtnSecondary]}
                        >
                          <History size={14} color={colors.primary} />
                          <AppText style={styles.remBtnTextSecondary}>Snooze</AppText>
                        </Pressable>
                      </View>
                    </View>
                  </View>
                )}
              />
              )}
            </View>
          )}

          {isInitialLoading && !bothFailed && (
            <View
              style={styles.loaderArea}
              accessible
              accessibilityLabel="Loading alerts"
              accessibilityState={{ busy: true }}
            >
              <AppSkeleton width="100%" height={80} style={{ marginBottom: 16 }} borderRadius={radii.lg} />
              <AppSkeleton width="100%" height={80} style={{ marginBottom: 16 }} borderRadius={radii.lg} />
              <AppSkeleton width="100%" height={80} borderRadius={radii.lg} />
            </View>
          )}

          {!isAnyLoading && !alertsError && !remindersError && visibleAlerts.length === 0 && visibleReminders.length === 0 && (
            <EmptyState
              icon={Bell}
              title="All caught up"
              subtitle="No alerts or reminders right now"
            />
          )}
        </Animated.View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  header: {
    paddingHorizontal: 24,
    paddingBottom: 20,
    backgroundColor: "rgba(255,248,245,0.9)",
    borderBottomWidth: 1,
    borderBottomColor: "rgba(208,197,181,0.2)",
  },
  headerInner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginBottom: 20,
  },
  headerLabel: {
    fontSize: 10,
    fontWeight: "bold",
    letterSpacing: 2,
    color: colors.mutedForeground,
    marginBottom: 4,
  },
  headerTitle: {
    fontSize: 24,
    fontFamily: fontFamilies.displayBold,
    color: colors.foreground,
  },
  refreshBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: "rgba(200,169,110,0.1)",
    alignItems: "center",
    justifyContent: "center",
  },
  filterRow: {
    flexDirection: "row",
    backgroundColor: "rgba(208,197,181,0.15)",
    padding: 4,
    borderRadius: 12,
  },
  filterTab: {
    flex: 1,
    paddingVertical: 8,
    alignItems: "center",
    borderRadius: 8,
  },
  filterTabActive: {
    backgroundColor: "#ffffff",
    ...Platform.select({
      ios: { shadowColor: "#000", shadowOffset: { width: 0, height: 2 }, shadowOpacity: 0.1, shadowRadius: 4 },
      android: { elevation: 2 },
    }),
  },
  filterLabel: {
    fontSize: 13,
    fontWeight: "600",
    color: colors.mutedForeground,
  },
  filterLabelActive: {
    color: colors.primary,
  },
  content: {
    padding: 24,
  },
  section: {
    marginBottom: 32,
  },
  sectionTitle: {
    fontSize: 18,
    fontFamily: fontFamilies.displaySemi,
    fontStyle: "italic",
    color: colors.foreground,
    marginBottom: 16,
  },
  itemList: {
    gap: 16,
  },
  itemCard: {
    flexDirection: "row",
    gap: 16,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderLeftWidth: 4,
    borderRadius: 20,
    padding: 16,
    ...Platform.select({
      ios: { shadowColor: "#000", shadowOffset: { width: 0, height: 4 }, shadowOpacity: 0.04, shadowRadius: 10 },
      android: { elevation: 2 },
    }),
  },
  itemIconBg: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: "center",
    justifyContent: "center",
  },
  itemContent: {
    flex: 1,
  },
  itemHeaderRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    marginBottom: 6,
  },
  itemTitle: {
    fontSize: 14,
    fontWeight: "bold",
    flex: 1,
    marginRight: 8,
  },
  itemMsg: {
    fontSize: 13,
    color: colors.mutedForeground,
    lineHeight: 18,
  },
  severityPill: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 10,
  },
  severityText: {
    fontSize: 9,
    fontWeight: "bold",
  },
  reminderTitle: {
    fontSize: 14,
    fontWeight: "bold",
    color: colors.foreground,
    marginBottom: 4,
  },
  reminderFooter: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    marginTop: 12,
    marginBottom: 16,
  },
  reminderDate: {
    fontSize: 12,
    color: colors.mutedForeground,
    fontWeight: "500",
  },
  reminderActions: {
    flexDirection: "row",
    gap: 10,
  },
  remBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    height: 38,
    borderRadius: 12,
  },
  remBtnPrimary: {
    backgroundColor: colors.primary,
  },
  remBtnSecondary: {
    backgroundColor: "rgba(200,169,110,0.1)",
    borderWidth: 1,
    borderColor: colors.primaryTint20,
  },
  remBtnTextPrimary: {
    color: "#ffffff",
    fontSize: 13,
    fontWeight: "bold",
  },
  remBtnTextSecondary: {
    color: colors.primary,
    fontSize: 13,
    fontWeight: "bold",
  },
  loaderArea: {
    marginTop: 20,
  },
});
