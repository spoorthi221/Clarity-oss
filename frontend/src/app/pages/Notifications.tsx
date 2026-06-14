import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Bell,
  AlertTriangle,
  FileText,
  TrendingUp,
  Sparkles,
  Loader2,
  RefreshCw,
  Clock,
  Check,
  AlarmClockOff,
  X,
} from "lucide-react";
import {
  getVaultAlerts,
  type VaultAlert,
  getReminders,
  snoozeReminder,
  completeReminder,
  dismissReminder,
  type Reminder,
} from "../../lib/api";
import { getCurrentUser } from "../../lib/auth";
import { InlineRowSkeleton } from "../components/LoadingSkeleton";

type FilterTab = "all" | "alerts" | "documents" | "markets" | "reminders";

const FILTER_TABS: { key: FilterTab; label: string }[] = [
  { key: "all", label: "All" },
  { key: "alerts", label: "Alerts" },
  { key: "reminders", label: "Reminders" },
  { key: "documents", label: "Documents" },
  { key: "markets", label: "Markets" },
];

function severityBorderColor(severity: VaultAlert["severity"]): string {
  switch (severity) {
    case "critical":
      return "border-l-secondary";
    case "warning":
      return "border-l-primary";
    case "info":
      return "border-l-accent";
    default:
      return "border-l-border";
  }
}

function severityIcon(severity: VaultAlert["severity"]) {
  switch (severity) {
    case "critical":
      return <AlertTriangle className="w-5 h-5 text-secondary" />;
    case "warning":
      return <Bell className="w-5 h-5 text-primary" />;
    case "info":
      return <FileText className="w-5 h-5 text-accent" />;
    default:
      return <Bell className="w-5 h-5 text-muted-foreground" />;
  }
}

function categorizeAlert(alert: VaultAlert): FilterTab {
  const t = alert.type?.toLowerCase() || "";
  if (
    t.includes("expir") ||
    t.includes("deadline") ||
    t.includes("overdue") ||
    alert.severity === "critical"
  ) {
    return "alerts";
  }
  if (
    t.includes("document") ||
    t.includes("upload") ||
    t.includes("parse") ||
    t.includes("vault")
  ) {
    return "documents";
  }
  if (
    t.includes("market") ||
    t.includes("stock") ||
    t.includes("price") ||
    t.includes("trade")
  ) {
    return "markets";
  }
  return "alerts";
}

function formatDueDate(dueAt: string): { text: string; isOverdue: boolean } {
  const due = new Date(dueAt);
  const now = new Date();
  const diffMs = due.getTime() - now.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays < 0) return { text: `Overdue by ${Math.abs(diffDays)} day(s)`, isOverdue: true };
  if (diffDays === 0) return { text: "Due today", isOverdue: false };
  if (diffDays === 1) return { text: "Due tomorrow", isOverdue: false };
  return { text: `Due in ${diffDays} days`, isOverdue: false };
}

function reminderBorderColor(reminder: Reminder, isOverdue: boolean): string {
  if (reminder.status === "completed") return "border-l-green-500";
  if (isOverdue) return "border-l-red-500";
  if (reminder.status === "snoozed") return "border-l-blue-400";
  return "border-l-amber-400";
}

/** Sort priority for the merged "all" tab. Lower = appears first. */
function sortPriority(
  item: { kind: "alert"; alert: VaultAlert } | { kind: "reminder"; reminder: Reminder },
): number {
  if (item.kind === "reminder") {
    const { isOverdue } = formatDueDate(item.reminder.dueAt);
    const diffDays = Math.floor(
      (new Date(item.reminder.dueAt).getTime() - Date.now()) / (1000 * 60 * 60 * 24),
    );
    if (isOverdue) return 0; // overdue reminders first
    if (diffDays === 0) return 1; // due today
    return 4; // upcoming reminders
  }
  // alerts
  if (item.alert.severity === "critical") return 2;
  if (item.alert.severity === "warning") return 3;
  return 5; // info
}

export function Notifications() {
  const user = getCurrentUser();
  const [alerts, setAlerts] = useState<VaultAlert[]>([]);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState<FilterTab>("all");
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const fetchData = async () => {
    if (!user) return;
    setIsLoading(true);
    setError("");
    try {
      const [alertsRes, remindersRes] = await Promise.all([
        getVaultAlerts(user.id),
        getReminders(user.id),
      ]);
      setAlerts(alertsRes.alerts || []);
      setReminders(remindersRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load notifications");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // --- reminder actions ---
  const handleSnooze = async (id: string) => {
    if (!user) return;
    setActionLoading(id);
    const ok = await snoozeReminder(user.id, id);
    if (ok) {
      setReminders((prev) =>
        prev.map((r) =>
          r.id === id
            ? { ...r, status: "snoozed" as const, dueAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString() }
            : r,
        ),
      );
    }
    setActionLoading(null);
  };

  const handleComplete = async (id: string) => {
    if (!user) return;
    setActionLoading(id);
    const ok = await completeReminder(user.id, id);
    if (ok) {
      setReminders((prev) => prev.filter((r) => r.id !== id));
    }
    setActionLoading(null);
  };

  const handleDismiss = async (id: string) => {
    if (!user) return;
    setActionLoading(id);
    const ok = await dismissReminder(user.id, id);
    if (ok) {
      setReminders((prev) => prev.filter((r) => r.id !== id));
    }
    setActionLoading(null);
  };

  // --- filtering ---
  const activeReminders = reminders.filter((r) => r.status !== "completed" && r.status !== "dismissed");

  const filteredAlerts =
    activeTab === "all" || activeTab === "reminders"
      ? alerts
      : alerts.filter((a) => categorizeAlert(a) === activeTab);

  // --- merged "all" list ---
  type MergedItem =
    | { kind: "alert"; alert: VaultAlert; idx: number }
    | { kind: "reminder"; reminder: Reminder };

  const mergedItems: MergedItem[] = (() => {
    if (activeTab === "reminders") return []; // handled separately
    if (activeTab !== "all") return []; // handled separately

    const items: MergedItem[] = [
      ...alerts.map((alert, idx) => ({ kind: "alert" as const, alert, idx })),
      ...activeReminders.map((reminder) => ({ kind: "reminder" as const, reminder })),
    ];
    items.sort((a, b) => sortPriority(a) - sortPriority(b));
    return items;
  })();

  // What to render
  const showMerged = activeTab === "all";
  const showRemindersOnly = activeTab === "reminders";
  const showAlertsOnly = !showMerged && !showRemindersOnly;

  const isEmpty = showMerged
    ? mergedItems.length === 0
    : showRemindersOnly
      ? activeReminders.length === 0
      : filteredAlerts.length === 0;

  return (
    <div className="min-h-screen bg-background">
      <div className="max-w-2xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-display font-bold text-foreground">
              Notifications
            </h1>
            <p className="text-sm text-muted-foreground mt-0.5">
              Alerts, reminders, and updates from your vault
            </p>
          </div>
          <button
            onClick={fetchData}
            disabled={isLoading}
            className="p-2 rounded-lg border border-border hover:bg-white transition-colors disabled:opacity-50"
          >
            <RefreshCw
              className={`w-4 h-4 text-muted-foreground ${isLoading ? "animate-spin" : ""}`}
            />
          </button>
        </div>

        {/* Filter Tabs */}
        <div className="flex gap-2 mb-6 overflow-x-auto">
          {FILTER_TABS.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`px-4 py-1.5 text-sm font-medium rounded-full transition-all duration-200 whitespace-nowrap ${
                activeTab === tab.key
                  ? "gradient-gold text-white shadow-sm"
                  : "bg-white border border-border text-muted-foreground hover:text-foreground hover:border-primary/30"
              }`}
            >
              {tab.label}
              {tab.key === "reminders" && activeReminders.length > 0 && (
                <span className="ml-1.5 inline-flex items-center justify-center w-5 h-5 text-[10px] font-bold rounded-full bg-white/20">
                  {activeReminders.length}
                </span>
              )}
            </button>
          ))}
        </div>

        {/* Content */}
        {isLoading ? (
          <div className="space-y-3">
            {[0, 1, 2, 3].map(i => (
              <InlineRowSkeleton key={i} />
            ))}
          </div>
        ) : error ? (
          <div className="bg-white border border-border rounded-xl p-6 text-center">
            <AlertTriangle className="w-8 h-8 text-secondary mx-auto mb-3" />
            <p className="text-sm text-foreground font-medium">{error}</p>
            <button
              onClick={fetchData}
              className="mt-3 text-sm text-primary hover:text-primary/80 font-medium transition-colors"
            >
              Try again
            </button>
          </div>
        ) : isEmpty ? (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-col items-center justify-center py-20"
          >
            <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mb-4">
              {showRemindersOnly ? (
                <Clock className="w-8 h-8 text-primary" />
              ) : (
                <Sparkles className="w-8 h-8 text-primary" />
              )}
            </div>
            <h2 className="text-lg font-display font-semibold text-foreground">
              {showRemindersOnly ? "No reminders yet" : "You're all caught up"}
            </h2>
            <p className="text-sm text-muted-foreground mt-1 text-center max-w-xs">
              {showRemindersOnly
                ? "Ask Clarity AI to set one — try \"remind me to upload Form 16 tomorrow\""
                : "No new notifications right now"}
            </p>
          </motion.div>
        ) : (
          <div className="space-y-3">
            <AnimatePresence mode="popLayout">
              {/* Merged "all" view */}
              {showMerged &&
                mergedItems.map((item, idx) =>
                  item.kind === "alert" ? (
                    <AlertCard key={`alert-${item.alert.type}-${item.idx}`} alert={item.alert} idx={idx} />
                  ) : (
                    <ReminderCard
                      key={`reminder-${item.reminder.id}`}
                      reminder={item.reminder}
                      idx={idx}
                      actionLoading={actionLoading}
                      onSnooze={handleSnooze}
                      onComplete={handleComplete}
                      onDismiss={handleDismiss}
                    />
                  ),
                )}

              {/* Alerts-only tabs (alerts, documents, markets) */}
              {showAlertsOnly &&
                filteredAlerts.map((alert, idx) => (
                  <AlertCard key={`${alert.type}-${idx}`} alert={alert} idx={idx} />
                ))}

              {/* Reminders-only tab */}
              {showRemindersOnly &&
                activeReminders.map((reminder, idx) => (
                  <ReminderCard
                    key={reminder.id}
                    reminder={reminder}
                    idx={idx}
                    actionLoading={actionLoading}
                    onSnooze={handleSnooze}
                    onComplete={handleComplete}
                    onDismiss={handleDismiss}
                  />
                ))}
            </AnimatePresence>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Alert Card (unchanged from original) ─────────────────────────────

function AlertCard({ alert, idx }: { alert: VaultAlert; idx: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ delay: idx * 0.04 }}
      className={`bg-white border border-border rounded-xl p-4 border-l-4 ${severityBorderColor(
        alert.severity,
      )} hover:shadow-sm transition-shadow`}
    >
      <div className="flex gap-3">
        <div className="flex-shrink-0 mt-0.5">
          {severityIcon(alert.severity)}
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-semibold text-foreground">
            {alert.title}
          </h3>
          <p className="text-sm text-muted-foreground mt-0.5 leading-relaxed">
            {alert.message}
          </p>
          {alert.actionLabel && (
            <button className="mt-2 text-xs font-medium text-primary hover:text-primary/80 transition-colors">
              {alert.actionLabel}
            </button>
          )}
        </div>
        <div className="flex-shrink-0">
          <span className="text-xs text-muted-foreground capitalize">
            {alert.severity}
          </span>
        </div>
      </div>
    </motion.div>
  );
}

// ── Reminder Card ────────────────────────────────────────────────────

function ReminderCard({
  reminder,
  idx,
  actionLoading,
  onSnooze,
  onComplete,
  onDismiss,
}: {
  reminder: Reminder;
  idx: number;
  actionLoading: string | null;
  onSnooze: (id: string) => void;
  onComplete: (id: string) => void;
  onDismiss: (id: string) => void;
}) {
  const { text: dueText, isOverdue } = formatDueDate(reminder.dueAt);
  const border = reminderBorderColor(reminder, isOverdue);
  const busy = actionLoading === reminder.id;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ delay: idx * 0.04 }}
      className={`bg-white border border-border rounded-xl p-4 border-l-4 ${border} hover:shadow-sm transition-shadow`}
    >
      <div className="flex gap-3">
        <div className="flex-shrink-0 mt-0.5">
          <Clock className={`w-5 h-5 ${isOverdue ? "text-red-500" : "text-amber-500"}`} />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="text-sm font-semibold text-foreground">
              {reminder.title}
            </h3>
            {reminder.documentType && (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-primary/10 text-primary">
                {reminder.documentType}
              </span>
            )}
          </div>
          <p className="text-sm text-muted-foreground mt-0.5 leading-relaxed">
            {reminder.message}
          </p>
          <p
            className={`text-xs font-medium mt-1.5 ${
              isOverdue ? "text-red-600" : "text-muted-foreground"
            }`}
          >
            {dueText}
          </p>

          {/* Action buttons */}
          <div className="flex gap-2 mt-3">
            <button
              onClick={() => onSnooze(reminder.id)}
              disabled={busy}
              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg text-xs font-medium bg-amber-50 text-amber-700 hover:bg-amber-100 border border-amber-200 transition-colors disabled:opacity-50"
            >
              <AlarmClockOff className="w-3.5 h-3.5" />
              Snooze
            </button>
            <button
              onClick={() => onComplete(reminder.id)}
              disabled={busy}
              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg text-xs font-medium bg-green-50 text-green-700 hover:bg-green-100 border border-green-200 transition-colors disabled:opacity-50"
            >
              <Check className="w-3.5 h-3.5" />
              Done
            </button>
            <button
              onClick={() => onDismiss(reminder.id)}
              disabled={busy}
              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg text-xs font-medium bg-gray-50 text-gray-600 hover:bg-gray-100 border border-gray-200 transition-colors disabled:opacity-50"
            >
              <X className="w-3.5 h-3.5" />
              Dismiss
            </button>
          </div>
        </div>
        <div className="flex-shrink-0">
          <span
            className={`text-xs capitalize ${
              isOverdue
                ? "text-red-600 font-medium"
                : reminder.status === "snoozed"
                  ? "text-blue-500"
                  : "text-amber-500"
            }`}
          >
            {isOverdue ? "overdue" : reminder.status}
          </span>
        </div>
      </div>
    </motion.div>
  );
}
