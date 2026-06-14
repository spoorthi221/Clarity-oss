import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { motion } from "motion/react";
import {
  TrendingUp,
  TrendingDown,
  ArrowRight,
  Upload,
  Sparkles,
  Shield,
  Calendar,
  AlertTriangle,
  Clock,
  CreditCard,
  Bell,
  BarChart3,
  FlaskConical,
  FileText,
  ChevronRight,
  MessageCircle,
  Landmark,
  BookOpen,
  Download,
  PenLine,
} from "lucide-react";
import { getCurrentUser } from "../../lib/auth";
import { InlineRowSkeleton, TextSkeleton, CardSkeleton } from "../components/LoadingSkeleton";

import {
  fetchMarketList,
  getVaultStats,
  getVaultAlerts,
  type MarketListResponse,
  type VaultAlert,
} from "../../lib/api";

/* ── Formatters ─────────────────────────────────────────────── */

function fmtINR(n: number) {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(n);
}

/* ── Design tokens (matches Stitch "The Curator" premium dashboard) ─── */

const T = {
  primary: "#735b28",
  primaryContainer: "#c8a96e",
  secondary: "#44664b",
  secondaryContainer: "#c5ecc9",
  tertiary: "#9a4523",
  tertiaryContainer: "#fb9168",
  surface: "#fff8f5",
  surfaceLowest: "#ffffff",
  onSurface: "#1e1b19",
  onSurfaceVariant: "#7f7668",
  outline: "#d0c5b5",
  gold: "#c8a96f",
  sage: "#6b8e6d",
  terracotta: "#b35a44",
} as const;

/* ── Alert config ─────────────────────────────────────────── */

const ALERT_ICONS: Record<string, typeof Shield> = {
  insurance: Shield,
  tax_deadline: Calendar,
  missing_doc: AlertTriangle,
  stale_data: Clock,
  loan: CreditCard,
  credit_card: CreditCard,
};

const ALERT_COLORS: Record<string, { border: string; icon: string; bg: string }> = {
  critical: { border: T.terracotta, icon: T.terracotta, bg: "rgba(179,90,68,0.08)" },
  warning: { border: T.gold, icon: T.gold, bg: "rgba(200,169,111,0.08)" },
  info: { border: T.sage, icon: T.sage, bg: "rgba(107,142,109,0.08)" },
};



/* ── Component ────────────────────────────────────────────── */

export function Home() {
  const navigate = useNavigate();
  const user = getCurrentUser();

  const [markets, setMarkets] = useState<MarketListResponse | null>(null);
  const [vaultCount, setVaultCount] = useState<number | null>(null);
  const [alerts, setAlerts] = useState<VaultAlert[]>([]);
  const [loading, setLoading] = useState(true);

  const displayName =
    user?.name?.split(" ")[0] || user?.email?.split("@")[0] || "there";

  useEffect(() => {
    const loads: Promise<void>[] = [
      fetchMarketList().then(setMarkets).catch(() => {}),
    ];
    if (user?.id) {
      loads.push(
        getVaultStats(user.id).then((res) => setVaultCount(res.stats.totalDocuments)).catch(() => {}),
        getVaultAlerts(user.id).then((res) => setAlerts(res.alerts || [])).catch(() => {}),
      );
    }
    Promise.all(loads).finally(() => setLoading(false));
  }, [user?.id]);

  const findIdx = (name: string) =>
    markets?.indices?.find(
      (i) =>
        i.name?.toUpperCase().includes(name.toUpperCase()) ||
        i.id?.toUpperCase().includes(name.toUpperCase())
    );
  const indices = [
    findIdx("NIFTY 50") || findIdx("NIFTY") || markets?.indices?.[0],
    findIdx("SENSEX") || markets?.indices?.[1],
    findIdx("BANKNIFTY") || findIdx("BANK NIFTY") || markets?.indices?.[2],
  ].filter(Boolean).slice(0, 3);

  return (
    <div className="pb-20" style={{ fontFamily: "'Manrope', sans-serif", backgroundColor: T.surface, minHeight: '100vh' }}>

      {/* ─── Mandala texture overlay ───────────────────────── */}
      <div
        className="fixed inset-0 pointer-events-none z-0"
        style={{
          background: `radial-gradient(ellipse at 50% 0%, rgba(200,169,111,0.06) 0%, transparent 60%)`,
        }}
      />

      {/* ─── Header ────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
        className="sticky top-0 z-30 px-6 py-4 flex items-center justify-between"
        style={{
          backgroundColor: 'rgba(255,248,245,0.85)',
          backdropFilter: 'blur(20px)',
          WebkitBackdropFilter: 'blur(20px)',
        }}
      >
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate("/app/profile")}
            className="w-11 h-11 rounded-full overflow-hidden border-2 shrink-0 p-0.5"
            style={{ borderColor: T.primaryContainer }}
            aria-label="Profile"
          >
            {user?.photoURL ? (
              <img src={user.photoURL} alt={displayName} className="w-full h-full object-cover rounded-full" />
            ) : (
              <div
                className="w-full h-full rounded-full flex items-center justify-center text-sm font-bold"
                style={{ backgroundColor: '#F5EFE0', color: T.primary }}
              >
                {(user?.name || user?.email || "U")[0].toUpperCase()}
              </div>
            )}
          </button>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-widest" style={{ color: T.onSurfaceVariant }}>
              Good {new Date().getHours() < 12 ? 'Morning' : new Date().getHours() < 17 ? 'Afternoon' : 'Evening'}
            </p>
            <h1 className="text-xl font-bold" style={{ fontFamily: "'Newsreader', 'Playfair Display', serif", color: T.onSurface }}>
              {displayName}
            </h1>
          </div>
        </div>
        <button
          onClick={() => navigate("/app/notifications")}
          className="relative w-10 h-10 flex items-center justify-center rounded-full"
          style={{ backgroundColor: 'rgba(200,169,111,0.08)' }}
          aria-label="Notifications"
        >
          <Bell className="w-5 h-5" style={{ color: T.onSurfaceVariant }} />
          {alerts.length > 0 && (
            <div className="absolute top-2 right-2 w-2.5 h-2.5 rounded-full border-2" style={{ backgroundColor: T.terracotta, borderColor: T.surface }} />
          )}
        </button>
      </motion.div>

      <div className="relative z-10 max-w-md mx-auto px-6 pt-5 space-y-7">



        {/* ─── What would you like to do? (2x2 grid) ─────── */}
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
        >
          <h2
            className="text-lg font-bold italic mb-4"
            style={{ fontFamily: "'Newsreader', 'Playfair Display', serif", color: T.onSurface }}
          >
            What would you like to do?
          </h2>
          <div className="grid grid-cols-2 gap-4">
            {[
              { icon: Upload, label: "Upload", path: "/app/data-edge", color: T.primary, bg: "rgba(200,169,111,0.15)" },
              { icon: Sparkles, label: "Ask Clarity AI", path: "/app/ai-chat", color: T.tertiary, bg: "rgba(154,69,35,0.1)" },
              { icon: BarChart3, label: "Markets", path: "/app/morning-brief", color: T.secondary, bg: "rgba(68,102,75,0.12)" },
              { icon: FileText, label: "Tax Planner", path: "/app/tax-intelligence", color: T.primary, bg: "rgba(200,169,111,0.12)" },
            ].map((action, i) => (
              <motion.button
                key={action.label}
                initial={{ opacity: 0, scale: 0.92 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.3, delay: 0.12 + i * 0.04 }}
                whileTap={{ scale: 0.96 }}
                onClick={() => navigate(action.path)}
                className="p-6 rounded-2xl flex flex-col items-center gap-3 text-center cursor-pointer"
                style={{
                  backgroundColor: '#f6f2ec',
                  border: '1px solid rgba(208,197,181,0.3)',
                }}
              >
                <div
                  className="w-14 h-14 rounded-full flex items-center justify-center"
                  style={{ backgroundColor: action.bg }}
                >
                  <action.icon className="w-6 h-6" style={{ color: action.color }} />
                </div>
                <span className="text-sm font-bold" style={{ color: T.onSurface }}>
                  {action.label}
                </span>
              </motion.button>
            ))}
          </div>
        </motion.section>

        {/* ─── Market Pulse ────────────────────────────────── */}
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.18 }}
        >
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-[10px] font-extrabold uppercase tracking-[0.2em]" style={{ color: T.onSurfaceVariant }}>
              Market Pulse
            </h2>
            <button onClick={() => navigate("/app/morning-brief")} className="text-[11px] font-bold cursor-pointer" style={{ color: T.primary }}>
              View All
            </button>
          </div>
          <div className="flex gap-3 overflow-x-auto pb-2 -mx-6 px-6" style={{ scrollbarWidth: 'none' }}>
            {loading ? (
              [1, 2, 3].map((i) => (
                <CardSkeleton
                  key={i}
                  className="min-w-[130px] h-[90px] p-3.5 shrink-0 space-y-2"
                  style={{
                    backgroundColor: T.surfaceLowest,
                    border: `1px solid ${T.outline}`,
                  }}
                >
                  <TextSkeleton height="h-2" className="w-14 mb-2" />
                  <TextSkeleton height="h-3" className="w-20 mb-2" />
                  <TextSkeleton height="h-4" className="w-12 rounded-full" />
                </CardSkeleton>
              ))
            ) : indices.length > 0 ? (
              indices.map((idx, i) => {
                if (!idx) return null;
                const up = idx.changePercent >= 0;
                return (
                  <motion.button
                    key={idx.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3, delay: 0.2 + i * 0.04 }}
                    onClick={() => navigate("/app/morning-brief")}
                    className="min-w-[130px] p-3.5 rounded-2xl text-left shrink-0"
                    style={{ backgroundColor: T.surfaceLowest, border: `1px solid ${T.outline}` }}
                  >
                    <p className="text-[10px] font-bold mb-1" style={{ color: T.onSurfaceVariant }}>{idx.name}</p>
                    <p className="text-sm font-bold" style={{ color: T.onSurface }}>{fmtINR(idx.value)}</p>
                    <span
                      className="inline-block mt-1.5 text-[10px] px-2 py-0.5 rounded-full font-bold"
                      style={{
                        backgroundColor: up ? 'rgba(107,142,109,0.1)' : 'rgba(179,90,68,0.1)',
                        color: up ? T.sage : T.terracotta,
                      }}
                    >
                      {up ? "+" : ""}{idx.changePercent.toFixed(2)}%
                    </span>
                  </motion.button>
                );
              })
            ) : null}
          </div>
        </motion.section>

        {/* ─── Curated for You ────────────────────────────── */}
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.22 }}
        >
          <h2
            className="text-lg font-bold italic mb-4"
            style={{ fontFamily: "'Newsreader', 'Playfair Display', serif", color: T.onSurface }}
          >
            Curated for You
          </h2>

          <div className="space-y-4">
            {/* Skeleton rows while loading */}
            {loading && (
              <>
                <InlineRowSkeleton />
                <InlineRowSkeleton />
              </>
            )}

            {/* Needs Attention alerts */}
            {!loading && alerts.slice(0, 2).map((alert, i) => {
              const Icon = ALERT_ICONS[alert.type] || AlertTriangle;
              const severity = alert.severity || "warning";
              const colors = ALERT_COLORS[severity] || ALERT_COLORS.warning;
              return (
                <motion.button
                  key={`${alert.type}-${i}`}
                  initial={{ opacity: 0, x: -6 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.3, delay: 0.24 + i * 0.05 }}
                  onClick={() => navigate(alert.relatedDocId ? `/app/data-edge?doc=${alert.relatedDocId}` : "/app/data-edge")}
                  className="w-full flex items-center gap-3 p-4 rounded-2xl text-left"
                  style={{
                    backgroundColor: T.surfaceLowest,
                    border: `1px solid ${T.outline}`,
                    borderLeftWidth: 3,
                    borderLeftColor: colors.border,
                  }}
                >
                  <div className="w-10 h-10 rounded-full flex items-center justify-center shrink-0" style={{ backgroundColor: colors.bg }}>
                    <Icon className="w-5 h-5" style={{ color: colors.icon }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-bold truncate" style={{ color: colors.icon }}>{alert.title}</p>
                    {alert.message && (
                      <p className="text-[11px] truncate" style={{ color: T.onSurfaceVariant }}>{alert.message}</p>
                    )}
                  </div>
                  <ChevronRight className="w-4 h-4 shrink-0" style={{ color: T.outline }} />
                </motion.button>
              );
            })}



          </div>
        </motion.section>

        {/* ─── Upload CTA (empty vault) ───────────────────── */}
        {!loading && (vaultCount == null || vaultCount === 0) && (
          <motion.button
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.38 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => navigate("/app/data-edge")}
            className="w-full p-6 rounded-2xl text-center"
            style={{ backgroundColor: T.surfaceLowest, border: `1px dashed ${T.outline}` }}
          >
            <div className="w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-3" style={{ backgroundColor: 'rgba(200,169,111,0.1)' }}>
              <Upload className="w-5 h-5" style={{ color: T.gold }} />
            </div>
            <p className="text-sm font-bold mb-1" style={{ color: T.onSurface }}>Upload your first document</p>
            <p className="text-xs max-w-xs mx-auto" style={{ color: T.onSurfaceVariant }}>
              ITR, bank statements, Form 16 — Clarity extracts and cross-references everything
            </p>
          </motion.button>
        )}
      </div>
    </div>
  );
}
