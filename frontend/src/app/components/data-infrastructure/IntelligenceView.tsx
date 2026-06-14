import { useState, useEffect, useCallback, Component, type ReactNode } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  ShieldAlert,
  Calendar,
  Target,
  Receipt,
  PieChart,
  Users,
  GitCompareArrows,
  FileUp,
  ChevronRight,
  AlertTriangle,
  AlertCircle,
  CheckCircle2,
  Clock,
  ArrowUpRight,
  ArrowDownRight,
  Loader2,
  X,
} from 'lucide-react';
import { getCurrentUser } from '../../../lib/auth';
import {
  getClarityAIAnomalies,
  getClarityAICalendar,
  getClarityAIGoals,
  getClarityAIITRPrefill,
  getClarityAIExpenses,
  getClarityAISmartRequests,
  getClarityAICompareYears,
  getClarityAIFamilyFinance,
  getVaultInsights,
  getVaultAlerts,
} from '../../../lib/api';

// --- Panel Error Boundary ---
interface PanelErrorBoundaryProps {
  children: ReactNode;
  panelName?: string;
}

interface PanelErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

class PanelErrorBoundary extends Component<PanelErrorBoundaryProps, PanelErrorBoundaryState> {
  constructor(props: PanelErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): PanelErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    console.warn(`PanelErrorBoundary caught error in ${this.props.panelName || 'panel'}:`, error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center py-6 text-center">
          <AlertTriangle className="w-8 h-8 text-warn mb-2" />
          <p className="text-sm font-medium text-foreground">Something went wrong</p>
          <p className="text-xs text-muted-foreground mt-1 mb-3">
            This panel encountered an error.
          </p>
          <button
            onClick={() => this.setState({ hasError: false, error: null })}
            className="px-3 py-1.5 rounded-lg bg-surface-2 border border-border text-xs font-medium text-foreground hover:bg-surface-3 transition-colors"
          >
            Try Again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

/** Safely coerce a value to an array. Returns [] if the value is not an array. */
function safeArray<T>(value: unknown): T[] {
  return Array.isArray(value) ? value : [];
}

type ActivePanel = null | 'anomalies' | 'calendar' | 'goals' | 'itr' | 'expenses' | 'smart_requests' | 'compare' | 'family';

const ACTIONS = [
  { id: 'anomalies' as const, icon: ShieldAlert, label: 'Anomaly Scan', desc: 'Find mismatches', color: 'text-warn', bg: 'bg-warn/10', border: 'border-warn/15' },
  { id: 'calendar' as const, icon: Calendar, label: 'Calendar', desc: 'Upcoming dates', color: 'text-cyan-400', bg: 'bg-cyan-500/10', border: 'border-cyan-500/15' },
  { id: 'goals' as const, icon: Target, label: 'Goals', desc: 'Track progress', color: 'text-violet-400', bg: 'bg-violet-500/10', border: 'border-violet-500/15' },
  { id: 'itr' as const, icon: Receipt, label: 'ITR Pre-fill', desc: 'Filing readiness', color: 'text-blue-400', bg: 'bg-blue-500/10', border: 'border-blue-500/15' },
  { id: 'expenses' as const, icon: PieChart, label: 'Expenses', desc: 'Spending breakdown', color: 'text-pink-400', bg: 'bg-pink-500/10', border: 'border-pink-500/15' },
  { id: 'smart_requests' as const, icon: FileUp, label: 'Upload Next', desc: 'Smart suggestions', color: 'text-primary', bg: 'bg-primary/10', border: 'border-primary/15' },
];

function fmtINR(n: number) {
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(n);
}

function SeverityBadge({ severity }: { severity: string }) {
  const colors = severity === 'critical'
    ? 'bg-loss/10 text-loss border-loss/20'
    : severity === 'warning'
    ? 'bg-warn/10 text-warn border-warn/20'
    : 'bg-blue-500/10 text-blue-400 border-blue-500/20';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border ${colors}`}>
      {severity}
    </span>
  );
}

export function IntelligenceView() {
  const [activePanel, setActivePanel] = useState<ActivePanel>(null);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  // Net worth + alerts from vault APIs
  const [insights, setInsights] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [insightsLoading, setInsightsLoading] = useState(true);

  useEffect(() => {
    const user = getCurrentUser();
    if (!user?.id) { setInsightsLoading(false); return; }
    Promise.allSettled([
      getVaultInsights(user.id),
      getVaultAlerts(user.id),
    ]).then(([insRes, alertRes]) => {
      if (insRes.status === 'fulfilled') setInsights(insRes.value);
      if (alertRes.status === 'fulfilled') setAlerts(safeArray(alertRes.value?.alerts));
      setInsightsLoading(false);
    });
  }, []);

  // Year comparison
  const [compareFy1, setCompareFy1] = useState('2023-24');
  const [compareFy2, setCompareFy2] = useState('2024-25');

  const fetchData = useCallback(async (panel: ActivePanel) => {
    const user = getCurrentUser();
    if (!user?.id || !panel) return;

    setLoading(true);
    setError(null);
    setData(null);

    try {
      let result: any;
      switch (panel) {
        case 'anomalies':
          result = await getClarityAIAnomalies(user.id);
          break;
        case 'calendar':
          result = await getClarityAICalendar(user.id);
          break;
        case 'goals':
          result = await getClarityAIGoals(user.id);
          break;
        case 'itr':
          result = await getClarityAIITRPrefill(user.id);
          break;
        case 'expenses':
          result = await getClarityAIExpenses(user.id);
          break;
        case 'smart_requests':
          result = await getClarityAISmartRequests(user.id);
          break;
        case 'compare':
          result = await getClarityAICompareYears(user.id, compareFy1, compareFy2);
          break;
        case 'family':
          result = await getClarityAIFamilyFinance(user.id);
          break;
      }
      setData(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load data');
    } finally {
      setLoading(false);
    }
  }, [compareFy1, compareFy2]);

  const handleActionClick = (id: ActivePanel) => {
    if (activePanel === id) {
      setActivePanel(null);
      setData(null);
    } else {
      setActivePanel(id);
      if (id !== 'compare') {
        fetchData(id);
      }
    }
  };

  // Financial health score derived from real sub-scores
  const taxScore = insights?.taxReadiness?.score ?? 0;
  const insurancePolicyCount = insights?.insurance?.policyCount ?? 0;
  const insuranceCoverageScore = insurancePolicyCount > 0 ? Math.min(100, insurancePolicyCount * 25) : 0;
  const totalAssets = insights?.netWorth?.totalAssets ?? 0;
  const investmentDiversityScore = totalAssets > 0
    ? Math.min(100, Math.round(
        (Object.entries({
          mutualFunds: insights?.netWorth?.mutualFunds ?? 0,
          stocks: insights?.netWorth?.stocks ?? 0,
          bankBalances: insights?.netWorth?.bankBalances ?? 0,
          fixedDeposits: insights?.netWorth?.fixedDeposits ?? 0,
          otherAssets: insights?.netWorth?.otherAssets ?? 0,
        }).filter(([, v]) => v > 0).length / 5) * 100
      ))
    : 0;
  const healthScore = insights
    ? Math.round((taxScore * 0.4) + (insuranceCoverageScore * 0.3) + (investmentDiversityScore * 0.3))
    : null;

  // ITR data from real taxReadiness
  const uploadedTypes = safeArray<string>(insights?.taxReadiness?.uploadedDocTypes);
  const missingTypes = safeArray<string>(insights?.taxReadiness?.missingDocTypes);
  const itrReady = uploadedTypes.length;
  const itrTotal = uploadedTypes.length + missingTypes.length || 0;
  const itrItems = [
    ...uploadedTypes.map((t: string) => ({ label: t.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()), status: 'ready' })),
    ...missingTypes.map((t: string) => ({ label: t.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()), status: 'pending' })),
  ];

  // Cashflow from real data
  const cashflow = insights?.cashflow;
  const hasCashflow = cashflow?.hasData === true;
  const cashflowSurplus = hasCashflow ? (cashflow.totalCredits - cashflow.totalDebits) : null;

  return (
    <div className="pt-4 px-5 pb-24 space-y-6 max-w-[460px] mx-auto">
      {/* ═══ Net Worth Hero — Stitch: cream bg, left gold border, jaali pattern ═══ */}
      <section
        className="relative rounded-xl p-6 overflow-hidden border-l-4"
        style={{ backgroundColor: '#F8F3EB', borderLeftColor: '#C8A96E' }}
      >
        {/* Jaali dot pattern */}
        <div className="absolute inset-0 opacity-[0.05]" style={{
          backgroundImage: 'radial-gradient(#735b28 0.5px, transparent 0.5px)',
          backgroundSize: '12px 12px',
        }} />
        <div className="relative z-10">
          <p className="text-[10px] uppercase tracking-[0.15em] font-bold text-muted-foreground/70 mb-1">Your Net Worth</p>
          <div className="flex items-baseline gap-2 mb-3">
            <h2 className="text-3xl font-extrabold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
              {insights?.net_worth != null ? `₹${fmtINR(insights.net_worth)}` : '₹--'}
            </h2>
            {insights?.net_worth_change != null && (
              <span
                className="inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full"
                style={{
                  backgroundColor: insights.net_worth_change >= 0 ? '#C5ECC9' : '#FFDAD6',
                  color: insights.net_worth_change >= 0 ? '#2C4E34' : '#93000A',
                }}
              >
                {insights.net_worth_change >= 0 ? <ArrowUpRight className="w-3.5 h-3.5" /> : <ArrowDownRight className="w-3.5 h-3.5" />}
                ₹{fmtINR(Math.abs(insights.net_worth_change))}
              </span>
            )}
          </div>
          <p className="text-xs text-foreground/40 font-medium italic">Estimated from synced vault holdings</p>
        </div>
      </section>

      {/* ═══ Financial Health Score — Stitch: circular ring + mini progress bars ═══ */}
      <section className="bg-white p-5 rounded-xl border border-border/10">
        <div className="flex items-center gap-6">
          {/* Circular Progress */}
          <div className="relative w-24 h-24 flex items-center justify-center shrink-0">
            <svg className="w-full h-full transform -rotate-90" viewBox="0 0 96 96">
              <circle cx="48" cy="48" r="42" fill="transparent" stroke="#ECE8E0" strokeWidth="6" />
              <motion.circle
                cx="48" cy="48" r="42" fill="transparent"
                stroke="#C8A96E"
                strokeWidth="6"
                strokeLinecap="round"
                initial={{ strokeDasharray: '0 263.8' }}
                animate={{ strokeDasharray: `${((healthScore ?? 0) / 100) * 263.8} ${263.8 - ((healthScore ?? 0) / 100) * 263.8}` }}
                transition={{ duration: 1.2, ease: [0.16, 1, 0.3, 1] }}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-xl font-bold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
                {healthScore ?? '--'}
              </span>
              <span className="text-[10px] text-foreground/50 font-medium">/ 100</span>
            </div>
          </div>
          {/* Mini Progress Bars */}
          <div className="flex-1 space-y-3">
            <div className="space-y-1">
              <div className="flex justify-between text-[11px] font-semibold text-foreground/70">
                <span>Tax Readiness</span>
                <span>{taxScore}%</span>
              </div>
              <div className="h-1 rounded-full overflow-hidden" style={{ backgroundColor: '#ECE8E0' }}>
                <motion.div
                  className="h-full rounded-full"
                  style={{ backgroundColor: '#C8A96E' }}
                  initial={{ width: 0 }}
                  animate={{ width: `${taxScore}%` }}
                  transition={{ duration: 0.8 }}
                />
              </div>
            </div>
            <div className="space-y-1">
              <div className="flex justify-between text-[11px] font-semibold text-foreground/70">
                <span>Insurance Coverage</span>
                <span>{insuranceCoverageScore}%</span>
              </div>
              <div className="h-1 rounded-full overflow-hidden" style={{ backgroundColor: '#ECE8E0' }}>
                <motion.div
                  className="h-full rounded-full"
                  style={{ backgroundColor: '#91B696' }}
                  initial={{ width: 0 }}
                  animate={{ width: `${insuranceCoverageScore}%` }}
                  transition={{ duration: 0.8, delay: 0.1 }}
                />
              </div>
            </div>
            <div className="space-y-1">
              <div className="flex justify-between text-[11px] font-semibold text-foreground/70">
                <span>Investment Diversity</span>
                <span>{investmentDiversityScore}%</span>
              </div>
              <div className="h-1 rounded-full overflow-hidden" style={{ backgroundColor: '#ECE8E0' }}>
                <motion.div
                  className="h-full rounded-full"
                  style={{ backgroundColor: '#FF946C' }}
                  initial={{ width: 0 }}
                  animate={{ width: `${investmentDiversityScore}%` }}
                  transition={{ duration: 0.8, delay: 0.2 }}
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ═══ Alerts & Reminders — Stitch: left colored border, material icons ═══ */}
      <section className="space-y-4">
        <h3 className="text-[11px] uppercase tracking-widest font-bold text-foreground/50 px-1">
          ALERTS & REMINDERS
        </h3>
        <div className="space-y-3">
          {alerts.length > 0 ? alerts.slice(0, 4).map((alert: any, i: number) => {
            const borderColor = alert.severity === 'critical' ? '#9A4523'
              : alert.severity === 'warning' ? '#C8A96E'
              : '#44664B';
            const iconColor = alert.severity === 'critical' ? 'text-secondary'
              : alert.severity === 'warning' ? 'text-primary'
              : 'text-accent';
            return (
              <div
                key={i}
                className="flex items-start gap-3 p-4 rounded-xl border-l-2"
                style={{ backgroundColor: '#F8F3EB', borderLeftColor: borderColor }}
              >
                {alert.severity === 'critical' ? <Calendar className={`w-5 h-5 ${iconColor} shrink-0 mt-0.5`} /> :
                 alert.severity === 'warning' ? <Clock className={`w-5 h-5 ${iconColor} shrink-0 mt-0.5`} /> :
                 <Target className={`w-5 h-5 ${iconColor} shrink-0 mt-0.5`} />}
                <div className="flex-1">
                  <p className="text-sm font-semibold text-foreground">{alert.title}</p>
                  <a
                    href="#"
                    className="text-xs font-bold uppercase tracking-wide mt-1 inline-block"
                    style={{ color: '#C8A96E' }}
                    onClick={(e) => e.preventDefault()}
                  >
                    View
                  </a>
                </div>
              </div>
            );
          }) : (
            <div className="flex items-center justify-center py-6 text-center">
              <p className="text-xs text-foreground/40 font-medium">
                {insightsLoading ? 'Loading alerts...' : 'No alerts. Upload documents to get personalized reminders.'}
              </p>
            </div>
          )}
        </div>
      </section>

      {/* ═══ ITR Readiness — Stitch: segmented bar + checklist ═══ */}
      <section className="bg-white p-6 rounded-xl border border-border/10">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-bold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
            ITR Readiness
          </h3>
          <span className="text-[11px] font-bold text-foreground/40 uppercase tracking-tighter">AY {new Date().getFullYear()}-{String(new Date().getFullYear() + 1).slice(-2)}</span>
        </div>
        {itrTotal > 0 ? (
          <>
            {/* Segmented progress bar */}
            <div className="flex gap-1.5 h-3 mb-3">
              {Array.from({ length: itrTotal }).map((_, i) => (
                <div
                  key={i}
                  className="flex-1 rounded-sm"
                  style={{
                    backgroundColor: i < itrReady ? '#91B696' : 'white',
                    border: i < itrReady ? 'none' : '1px solid #9A4523',
                  }}
                />
              ))}
            </div>
            {/* Checklist items */}
            <div className="space-y-2 mb-4">
              {itrItems.map((item: any, i: number) => (
                <div key={i} className="flex items-center justify-between text-[11px] font-medium text-foreground/60">
                  <div className="flex items-center gap-1.5">
                    {item.status === 'ready' ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-accent" style={{ fill: '#44664B', color: 'white' }} />
                    ) : (
                      <AlertCircle className="w-3.5 h-3.5 text-secondary" />
                    )}
                    <span>{item.label}</span>
                  </div>
                  <span className={item.status === 'ready' ? 'text-accent' : 'text-secondary'}>
                    {item.status === 'ready' ? 'Verified' : 'Pending'}
                  </span>
                </div>
              ))}
            </div>
            <p className="text-xs text-foreground/50 font-medium">
              {itrReady} of {itrTotal} essential documents ready for filing.
            </p>
          </>
        ) : (
          <p className="text-xs text-foreground/40 font-medium py-4 text-center">
            Upload tax documents to track ITR readiness.
          </p>
        )}
      </section>

      {/* ═══ Cashflow Analysis ═══ */}
      <section className="rounded-xl p-6 relative overflow-hidden" style={{ backgroundColor: '#F8F3EB' }}>
        <div className="flex justify-between items-start mb-4">
          <div>
            <h3 className="text-xs uppercase tracking-widest font-bold text-foreground/50 mb-1">CASHFLOW ANALYSIS</h3>
            <p className="text-lg font-bold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
              Income vs Expenses
            </p>
          </div>
          {hasCashflow && (
            <div className="text-right">
              {cashflow.period && <p className="text-[10px] font-bold text-foreground/40 uppercase">{cashflow.period}</p>}
              <p className="text-sm font-bold" style={{ fontFamily: 'var(--font-display)', color: cashflowSurplus! >= 0 ? '#44664B' : '#9A4523' }}>
                {cashflowSurplus! >= 0 ? '+' : '-'}₹{fmtINR(Math.abs(cashflowSurplus!))}
              </p>
            </div>
          )}
        </div>
        {hasCashflow ? (
          <div className="space-y-3">
            <div className="flex justify-between text-[11px] font-semibold text-foreground/70">
              <span>Total Income</span>
              <span>₹{fmtINR(cashflow.totalCredits)}</span>
            </div>
            <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: '#ECE8E0' }}>
              <motion.div className="h-full rounded-full" style={{ backgroundColor: '#44664B' }} initial={{ width: 0 }} animate={{ width: '100%' }} transition={{ duration: 0.8 }} />
            </div>
            <div className="flex justify-between text-[11px] font-semibold text-foreground/70">
              <span>Total Expenses</span>
              <span>₹{fmtINR(cashflow.totalDebits)}</span>
            </div>
            <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: '#ECE8E0' }}>
              <motion.div
                className="h-full rounded-full"
                style={{ backgroundColor: '#9A4523' }}
                initial={{ width: 0 }}
                animate={{ width: cashflow.totalCredits > 0 ? `${(cashflow.totalDebits / cashflow.totalCredits) * 100}%` : '0%' }}
                transition={{ duration: 0.8, delay: 0.1 }}
              />
            </div>
            {cashflow.savingsRate > 0 && (
              <p className="text-xs text-foreground/50 font-medium">Savings rate: {Math.round(cashflow.savingsRate)}%</p>
            )}
          </div>
        ) : (
          <div className="flex items-center justify-center py-8 text-center">
            <p className="text-xs text-foreground/40 font-medium">
              Upload bank statements to see your cashflow analysis.
            </p>
          </div>
        )}
      </section>

      {/* ═══ Generate Tax Report CTA — Stitch: full width gradient button ═══ */}
      <div className="pb-4 pt-2">
        <button
          className="w-full py-4 font-bold rounded-xl shadow-lg flex items-center justify-center gap-3 text-white"
          style={{
            background: 'linear-gradient(to right, #735B28, #C8A96E)',
            boxShadow: '0 4px 14px rgba(200, 169, 110, 0.2)',
          }}
        >
          <Receipt className="w-5 h-5" />
          Generate Tax Report
        </button>
      </div>

      {/* ═══ Intelligence Tools Grid — kept for tool access ═══ */}
      <div>
        <p className="text-[11px] uppercase tracking-widest font-bold text-foreground/50 px-1 mb-3">
          Intelligence Tools
        </p>
        <div className="grid grid-cols-3 gap-2.5">
          {ACTIONS.map((action, i) => {
            const Icon = action.icon;
            const isActive = activePanel === action.id;
            return (
              <motion.button
                key={action.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: i * 0.04 }}
                whileTap={{ scale: 0.97 }}
                onClick={() => handleActionClick(action.id)}
                className={`flex flex-col items-center gap-2 p-3.5 rounded-xl border transition-all text-center ${
                  isActive
                    ? 'border-primary/30 bg-primary-muted'
                    : 'bg-white border-border/60 hover:border-primary/20'
                }`}
              >
                <div className={`w-10 h-10 rounded-full ${action.bg} flex items-center justify-center`}>
                  <Icon className={`w-4.5 h-4.5 ${action.color}`} />
                </div>
                <div>
                  <p className="text-[11px] font-semibold text-foreground">{action.label}</p>
                  <p className="text-[9px] text-muted-foreground mt-0.5">{action.desc}</p>
                </div>
              </motion.button>
            );
          })}
        </div>
      </div>

      {/* Year Comparison Controls */}
      <div className="rounded-xl border border-border/60 bg-white p-4">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-8 h-8 rounded-full bg-amber-400/10 flex items-center justify-center">
            <GitCompareArrows className="w-4 h-4 text-amber-500" />
          </div>
          <p className="text-sm font-semibold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>Year Comparison</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={compareFy1}
            onChange={(e) => setCompareFy1(e.target.value)}
            className="flex-1 rounded-lg border border-border/60 px-2.5 py-2 text-xs text-foreground focus:outline-none focus:border-primary bg-surface-1"
          >
            {['2020-21', '2021-22', '2022-23', '2023-24', '2024-25'].map((fy) => (
              <option key={fy} value={fy}>FY {fy}</option>
            ))}
          </select>
          <span className="text-[10px] font-semibold text-muted-foreground">vs</span>
          <select
            value={compareFy2}
            onChange={(e) => setCompareFy2(e.target.value)}
            className="flex-1 rounded-lg border border-border/60 px-2.5 py-2 text-xs text-foreground focus:outline-none focus:border-primary bg-surface-1"
          >
            {['2021-22', '2022-23', '2023-24', '2024-25', '2025-26'].map((fy) => (
              <option key={fy} value={fy}>FY {fy}</option>
            ))}
          </select>
          <motion.button
            whileTap={{ scale: 0.96 }}
            onClick={() => { setActivePanel('compare'); fetchData('compare'); }}
            className="px-4 py-2 rounded-full text-xs font-semibold text-white"
            style={{ background: 'linear-gradient(135deg, #C8A96E, #B89B5E)' }}
          >
            Compare
          </motion.button>
        </div>
      </div>

      {/* Results Panel */}
      <AnimatePresence mode="wait">
        {activePanel && (
          <motion.div
            key={activePanel}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.3 }}
            className="rounded-xl border border-border/60 bg-white overflow-hidden"
          >
            {/* Panel header */}
            <div className="flex items-center justify-between px-4 py-3.5 border-b border-border/40">
              <p className="text-sm font-semibold text-foreground capitalize" style={{ fontFamily: 'var(--font-display)' }}>
                {activePanel.replace('_', ' ')}
              </p>
              <button
                onClick={() => { setActivePanel(null); setData(null); }}
                className="w-7 h-7 rounded-full hover:bg-surface-1 flex items-center justify-center transition-colors"
              >
                <X className="w-3.5 h-3.5 text-muted-foreground" />
              </button>
            </div>

            {/* Content */}
            <div className="p-4">
              {loading ? (
                <div className="flex flex-col items-center justify-center py-10">
                  <Loader2 className="w-6 h-6 text-primary animate-spin" />
                  <span className="text-xs text-muted-foreground mt-2">Analyzing your documents...</span>
                </div>
              ) : error ? (
                <div className="text-sm text-loss text-center py-6">{error}</div>
              ) : data ? (
                <ResultsRenderer panel={activePanel} data={data} />
              ) : null}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// Renders the appropriate view for each panel type
function ResultsRenderer({ panel, data }: { panel: ActivePanel; data: any }) {
  let content: ReactNode = null;
  switch (panel) {
    case 'anomalies':
      content = <AnomaliesPanel data={data} />;
      break;
    case 'calendar':
      content = <CalendarPanel data={data} />;
      break;
    case 'goals':
      content = <GoalsPanel data={data} />;
      break;
    case 'itr':
      content = <ITRPanel data={data} />;
      break;
    case 'expenses':
      content = <ExpensesPanel data={data} />;
      break;
    case 'smart_requests':
      content = <SmartRequestsPanel data={data} />;
      break;
    case 'compare':
      content = <ComparePanel data={data} />;
      break;
    case 'family':
      content = <FamilyPanel data={data} />;
      break;
    default:
      return null;
  }
  return (
    <PanelErrorBoundary panelName={panel ?? undefined}>
      {content}
    </PanelErrorBoundary>
  );
}

function AnomaliesPanel({ data }: { data: any }) {
  const anomalies = safeArray(data?.anomalies);
  if (anomalies.length === 0) {
    return (
      <div className="flex flex-col items-center py-6">
        <CheckCircle2 className="w-8 h-8 text-primary mb-2" />
        <p className="text-sm font-medium text-foreground">No anomalies found</p>
        <p className="text-xs text-muted-foreground mt-1">Your documents look consistent</p>
      </div>
    );
  }
  return (
    <div className="space-y-3">
      {anomalies.map((a: any, i: number) => (
        <div key={i} className="rounded-lg border border-border p-3 space-y-1.5">
          <div className="flex items-center justify-between">
            <p className="text-[13px] font-semibold text-foreground">{a.title}</p>
            <SeverityBadge severity={a.severity} />
          </div>
          <p className="text-xs text-muted-foreground leading-relaxed">{a.detail}</p>
        </div>
      ))}
    </div>
  );
}

function CalendarPanel({ data }: { data: any }) {
  const sections = [
    { label: 'Overdue', items: safeArray(data?.overdue), color: 'border-l-loss' },
    { label: 'Next 30 Days', items: safeArray(data?.next30Days), color: 'border-l-warn' },
    { label: 'Next 90 Days', items: safeArray(data?.next90Days), color: 'border-l-blue-400' },
    { label: 'Later', items: safeArray(data?.later), color: 'border-l-muted-foreground' },
  ].filter((s) => s.items.length > 0);

  if (sections.length === 0) {
    return <p className="text-sm text-muted-foreground text-center py-6">No upcoming events found</p>;
  }

  return (
    <div className="space-y-4">
      {sections.map((section) => (
        <div key={section.label}>
          <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-widest mb-2">
            {section.label}
          </p>
          <div className="space-y-2">
            {section.items.map((item: any, i: number) => (
              <div key={i} className={`rounded-lg border border-border border-l-2 ${section.color} p-2.5 flex items-center justify-between`}>
                <div>
                  <p className="text-[13px] font-medium text-foreground">{item.title}</p>
                  <p className="text-[11px] text-muted-foreground">{item.date}</p>
                </div>
                {item.amount > 0 && (
                  <p className="text-xs font-semibold text-foreground tabular-nums">
                    {'\u20B9'}{fmtINR(item.amount)}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function GoalsPanel({ data }: { data: any }) {
  const goals = safeArray(data?.goals);
  const score = data?.overallScore || 0;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <div className="relative w-14 h-14">
          <svg viewBox="0 0 36 36" className="w-14 h-14 -rotate-90">
            <circle cx="18" cy="18" r="15.5" fill="none" stroke="currentColor" strokeWidth="3" className="text-surface-3" />
            <circle
              cx="18" cy="18" r="15.5" fill="none" stroke="currentColor" strokeWidth="3"
              className="text-primary"
              strokeDasharray={`${score} ${100 - score}`}
              strokeLinecap="round"
            />
          </svg>
          <span className="absolute inset-0 flex items-center justify-center text-sm font-bold text-foreground">
            {score}
          </span>
        </div>
        <div>
          <p className="text-sm font-semibold text-foreground">Overall Score</p>
          <p className="text-xs text-muted-foreground">
            {data?.goalsCompleted || 0}/{data?.totalGoals || 0} goals completed
          </p>
        </div>
      </div>

      <div className="space-y-3">
        {goals.map((g: any, i: number) => (
          <div key={i} className="rounded-lg border border-border p-3">
            <div className="flex items-center justify-between mb-2">
              <p className="text-[13px] font-medium text-foreground">{g.name}</p>
              <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                g.status === 'completed' ? 'bg-primary/10 text-primary' :
                g.status === 'on_track' ? 'bg-blue-500/10 text-blue-400' :
                'bg-warn/10 text-warn'
              }`}>
                {g.status === 'completed' ? 'Done' : g.status === 'on_track' ? 'On Track' : 'Needs Work'}
              </span>
            </div>
            <div className="w-full h-2 rounded-full bg-surface-3 overflow-hidden">
              <motion.div
                className={`h-full rounded-full ${
                  g.status === 'completed' ? 'bg-primary' : g.progressPct > 50 ? 'bg-blue-400' : 'bg-warn'
                }`}
                initial={{ width: 0 }}
                animate={{ width: `${Math.min(g.progressPct, 100)}%` }}
                transition={{ duration: 0.8, delay: i * 0.1, ease: [0.16, 1, 0.3, 1] }}
              />
            </div>
            <div className="flex items-center justify-between mt-1.5">
              <p className="text-[11px] text-muted-foreground tabular-nums">
                {'\u20B9'}{fmtINR(g.current)} / {'\u20B9'}{fmtINR(g.target)}
              </p>
              <p className="text-[11px] font-medium text-foreground tabular-nums">{g.progressPct}%</p>
            </div>
            {g.suggestion && (
              <p className="text-[11px] text-muted-foreground mt-1.5 leading-relaxed">{g.suggestion}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function ITRPanel({ data }: { data: any }) {
  const schedules = safeArray(data?.schedules);
  const score = data?.readinessScore || 0;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 p-3 rounded-lg bg-surface-2 border border-border">
        <div className={`text-2xl font-bold tabular-nums ${
          score >= 70 ? 'text-primary' : score >= 40 ? 'text-warn' : 'text-loss'
        }`}>
          {score}%
        </div>
        <div>
          <p className="text-sm font-semibold text-foreground">ITR Readiness</p>
          <p className="text-xs text-muted-foreground">
            {data?.schedulesReady || 0}/{data?.totalSchedules || 0} schedules ready
          </p>
        </div>
      </div>

      <div className="space-y-2">
        {schedules.map((s: any, i: number) => (
          <div key={i} className="flex items-center gap-3 p-2.5 rounded-lg border border-border">
            <div className={`w-6 h-6 rounded-full flex items-center justify-center ${
              s.status === 'ready' ? 'bg-primary/10' : s.status === 'partial' ? 'bg-warn/10' : 'bg-loss/10'
            }`}>
              {s.status === 'ready' ? (
                <CheckCircle2 className="w-3.5 h-3.5 text-primary" />
              ) : s.status === 'partial' ? (
                <Clock className="w-3.5 h-3.5 text-warn" />
              ) : (
                <AlertTriangle className="w-3.5 h-3.5 text-loss" />
              )}
            </div>
            <div className="flex-1">
              <p className="text-[13px] font-medium text-foreground">{s.schedule}</p>
              <p className="text-[11px] text-muted-foreground">{s.source}</p>
            </div>
            {s.amount != null && s.amount > 0 && (
              <p className="text-xs font-semibold text-foreground tabular-nums">
                {'\u20B9'}{fmtINR(s.amount || s.total || 0)}
              </p>
            )}
          </div>
        ))}
      </div>

      {data?.estimatedTotalIncome > 0 && (
        <div className="grid grid-cols-3 gap-2 pt-2">
          <div className="rounded-lg bg-surface-2 border border-border p-2.5 text-center">
            <p className="text-[10px] text-muted-foreground">Income</p>
            <p className="text-sm font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.estimatedTotalIncome)}</p>
          </div>
          <div className="rounded-lg bg-surface-2 border border-border p-2.5 text-center">
            <p className="text-[10px] text-muted-foreground">TDS</p>
            <p className="text-sm font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.estimatedTotalTds || 0)}</p>
          </div>
          <div className="rounded-lg bg-surface-2 border border-border p-2.5 text-center">
            <p className="text-[10px] text-muted-foreground">Deductions</p>
            <p className="text-sm font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.estimatedTotalDeductions || 0)}</p>
          </div>
        </div>
      )}
    </div>
  );
}

function ExpensesPanel({ data }: { data: any }) {
  const breakdown = safeArray(data?.breakdown);
  if (!data?.hasData) {
    return (
      <div className="text-center py-6">
        <PieChart className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
        <p className="text-sm text-muted-foreground">No expense data available</p>
        <p className="text-xs text-muted-foreground mt-1">Upload bank or credit card statements</p>
      </div>
    );
  }

  const CATEGORY_COLORS: Record<string, string> = {
    rent: 'bg-blue-400', emi: 'bg-cyan-400', insurance: 'bg-violet-400',
    investments: 'bg-primary', utilities: 'bg-amber-400', groceries: 'bg-lime-400',
    food: 'bg-orange-400', transport: 'bg-teal-400', shopping: 'bg-pink-400',
    medical: 'bg-red-400', education: 'bg-indigo-400', entertainment: 'bg-fuchsia-400',
    recharge: 'bg-sky-400', transfer: 'bg-slate-400', other: 'bg-muted-foreground',
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-xs text-muted-foreground">Total spending</p>
        <p className="text-sm font-bold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.totalSpending)}</p>
      </div>
      <div className="space-y-2">
        {breakdown.slice(0, 8).map((item: any, i: number) => (
          <div key={i} className="space-y-1">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className={`w-2.5 h-2.5 rounded-full ${CATEGORY_COLORS[item.category] || 'bg-muted-foreground'}`} />
                <p className="text-[13px] text-foreground capitalize">{item.category}</p>
              </div>
              <div className="flex items-center gap-2">
                <p className="text-xs text-muted-foreground tabular-nums">{item.percentage}%</p>
                <p className="text-xs font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(item.amount)}</p>
              </div>
            </div>
            <div className="w-full h-1.5 rounded-full bg-surface-3 overflow-hidden">
              <motion.div
                className={`h-full rounded-full ${CATEGORY_COLORS[item.category] || 'bg-muted-foreground'}`}
                initial={{ width: 0 }}
                animate={{ width: `${item.percentage}%` }}
                transition={{ duration: 0.6, delay: i * 0.05 }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function SmartRequestsPanel({ data }: { data: any }) {
  const suggestions = safeArray(data?.suggestions);
  if (suggestions.length === 0) {
    return (
      <div className="flex flex-col items-center py-6">
        <CheckCircle2 className="w-8 h-8 text-primary mb-2" />
        <p className="text-sm font-medium text-foreground">All caught up!</p>
        <p className="text-xs text-muted-foreground mt-1">Your vault has all key documents</p>
      </div>
    );
  }

  const PRIORITY_COLORS: Record<string, string> = {
    critical: 'border-l-loss',
    high: 'border-l-warn',
    medium: 'border-l-blue-400',
    low: 'border-l-muted-foreground',
  };

  return (
    <div className="space-y-2.5">
      {suggestions.map((s: any, i: number) => (
        <div
          key={i}
          className={`rounded-lg border border-border border-l-2 ${PRIORITY_COLORS[s.priority] || ''} p-3 space-y-1`}
        >
          <div className="flex items-center justify-between">
            <p className="text-[13px] font-semibold text-foreground">
              {s.documentType?.replace(/_/g, ' ')}
            </p>
            <SeverityBadge severity={s.priority} />
          </div>
          <p className="text-xs text-muted-foreground leading-relaxed">{s.reason}</p>
          {s.howToGet && (
            <p className="text-[11px] text-primary font-medium">{s.howToGet}</p>
          )}
        </div>
      ))}
    </div>
  );
}

function ComparePanel({ data }: { data: any }) {
  if (!data?.years) {
    return <p className="text-sm text-muted-foreground text-center py-6">Select two years and click Compare</p>;
  }

  const years = safeArray(data.years);
  const rows = [
    { label: 'Total Income', v1: data.income?.[years[0]], v2: data.income?.[years[1]], growth: data.income?.growth },
    { label: 'Salary', v1: data.salary?.[years[0]], v2: data.salary?.[years[1]], growth: data.salary?.growth },
    { label: 'Capital Gains', v1: data.capitalGains?.[years[0]], v2: data.capitalGains?.[years[1]] },
    { label: 'TDS', v1: data.tds?.[years[0]], v2: data.tds?.[years[1]] },
    { label: 'Section 80C', v1: data.section80C?.[years[0]], v2: data.section80C?.[years[1]], growth: data.section80C?.growth },
  ];

  return (
    <div className="space-y-4">
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border">
              <th className="text-left py-2 text-muted-foreground font-medium"></th>
              <th className="text-right py-2 text-muted-foreground font-medium">FY {years[0]}</th>
              <th className="text-right py-2 text-muted-foreground font-medium">FY {years[1]}</th>
              <th className="text-right py-2 text-muted-foreground font-medium">Change</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} className="border-b border-border/50">
                <td className="py-2.5 text-foreground font-medium">{row.label}</td>
                <td className="py-2.5 text-right text-foreground tabular-nums">
                  {row.v1 != null ? `\u20B9${fmtINR(row.v1)}` : '-'}
                </td>
                <td className="py-2.5 text-right text-foreground tabular-nums">
                  {row.v2 != null ? `\u20B9${fmtINR(row.v2)}` : '-'}
                </td>
                <td className="py-2.5 text-right">
                  {row.growth != null ? (
                    <span className={`inline-flex items-center gap-0.5 font-semibold ${
                      row.growth >= 0 ? 'text-primary' : 'text-loss'
                    }`}>
                      {row.growth >= 0 ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                      {Math.abs(row.growth)}%
                    </span>
                  ) : '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {safeArray(data.insights).length > 0 && (
        <div className="space-y-2 pt-2">
          <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-widest">Insights</p>
          {safeArray<string>(data.insights).map((insight: string, i: number) => (
            <div key={i} className="flex gap-2 text-xs text-muted-foreground leading-relaxed">
              <ChevronRight className="w-3 h-3 text-primary shrink-0 mt-0.5" />
              <span>{insight}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function FamilyPanel({ data }: { data: any }) {
  const members = data?.members || {};
  const memberNames = Object.keys(members);

  if (memberNames.length === 0) {
    return (
      <div className="text-center py-6">
        <Users className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
        <p className="text-sm text-muted-foreground">No family data found</p>
        <p className="text-xs text-muted-foreground mt-1">Tag documents with 'spouse', 'parent', etc.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-2">
        <div className="rounded-lg bg-surface-2 border border-border p-2.5 text-center">
          <p className="text-[10px] text-muted-foreground">Family Income</p>
          <p className="text-sm font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.totalFamilyIncome || 0)}</p>
        </div>
        <div className="rounded-lg bg-surface-2 border border-border p-2.5 text-center">
          <p className="text-[10px] text-muted-foreground">Life Cover</p>
          <p className="text-sm font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.totalLifeCover || 0)}</p>
        </div>
        <div className="rounded-lg bg-surface-2 border border-border p-2.5 text-center">
          <p className="text-[10px] text-muted-foreground">Health Cover</p>
          <p className="text-sm font-semibold text-foreground tabular-nums">{'\u20B9'}{fmtINR(data.totalHealthCover || 0)}</p>
        </div>
      </div>

      {memberNames.map((name) => {
        const m = members[name];
        return (
          <div key={name} className="rounded-lg border border-border p-3">
            <p className="text-sm font-semibold text-foreground capitalize mb-2">{name}</p>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <p className="text-muted-foreground">Documents</p>
                <p className="font-medium text-foreground">{m.documents}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Income</p>
                <p className="font-medium text-foreground tabular-nums">{'\u20B9'}{fmtINR(m.income || 0)}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Life Cover</p>
                <p className="font-medium text-foreground tabular-nums">{'\u20B9'}{fmtINR(m.insurance_life || 0)}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Investments</p>
                <p className="font-medium text-foreground tabular-nums">{'\u20B9'}{fmtINR(m.investments || 0)}</p>
              </div>
            </div>
          </div>
        );
      })}

      {safeArray(data.insights).length > 0 && (
        <div className="space-y-1.5">
          {safeArray<string>(data.insights).map((insight: string, i: number) => (
            <div key={i} className="flex gap-2 text-xs text-muted-foreground leading-relaxed">
              <ChevronRight className="w-3 h-3 text-primary shrink-0 mt-0.5" />
              <span>{insight}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
