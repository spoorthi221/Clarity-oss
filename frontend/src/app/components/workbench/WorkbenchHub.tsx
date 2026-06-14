import { useMemo } from "react";
import {
  FileText,
  Table2,
  PieChart,
  Receipt,
  Loader2,
  AlertCircle,
  ChevronRight,
  Clock,
  Brain,
  Search,
  Check,
  Download,
  Eye,
} from "lucide-react";
import { motion } from "motion/react";
import type { WorkflowDefinition, WorkflowSession } from "../../../lib/api";
import { generateWorkflowOutput, getApiUrl } from "../../../lib/api";
import { getCurrentUser } from "../../../lib/auth";
import { WorkflowCard } from "./WorkflowCard";

const WORKFLOW_PREVIEWS = [
  {
    id: "research_to_report",
    icon: FileText,
    title: "Equity Research Report",
    desc: "Deep analysis of NSE/BSE stocks with financials, valuation, and risks.",
    time: "15-30 min",
    outputs: "PDF \u00B7 Word",
    borderColor: "#6B8F71",
    iconBg: "rgba(107,143,113,0.1)",
    iconColor: "#6B8F71",
  },
  {
    id: "spreadsheet_analysis",
    icon: Table2,
    title: "Financial Model / DCF",
    desc: "Build comp tables and DCF models from NSE/BSE data.",
    time: "20-40 min",
    outputs: "Excel",
    borderColor: "#C8A96F",
    iconBg: "rgba(200,169,111,0.1)",
    iconColor: "#C8A96F",
  },
  {
    id: "portfolio_analysis",
    icon: PieChart,
    title: "Portfolio Analysis",
    desc: "Analyze allocation, risk, and returns from your vault documents.",
    time: "10-20 min",
    outputs: "PDF \u00B7 Excel",
    borderColor: "#B85C38",
    iconBg: "rgba(184,92,56,0.1)",
    iconColor: "#B85C38",
  },
  {
    id: "tax_planning",
    icon: Receipt,
    title: "Tax Planning Report",
    desc: "Generate tax optimization strategies from your financial documents.",
    time: "10-15 min",
    outputs: "PDF",
    borderColor: "#F59E0B",
    iconBg: "rgba(245,158,11,0.08)",
    iconColor: "#F59E0B",
  },
];

function formatTimeAgo(dateStr: string): string {
  try {
    const diff = Date.now() - new Date(dateStr).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return "Just now";
    if (mins < 60) return `Started ${mins} min ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `Started ${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    return `Started ${days}d ago`;
  } catch {
    return "";
  }
}

function formatCompletedDate(dateStr: string): string {
  try {
    const d = new Date(dateStr);
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  } catch {
    return "";
  }
}

interface WorkbenchHubProps {
  workflows: WorkflowDefinition[];
  loading: boolean;
  error: string | null;
  onSelectWorkflow: (id: string) => void;
  onRetry: () => void;
  activeSession?: WorkflowSession | null;
  completedSessions?: WorkflowSession[];
  onContinueSession?: (session: WorkflowSession) => void;
}

export function WorkbenchHub({
  workflows,
  loading,
  error,
  onSelectWorkflow,
  onRetry,
  activeSession,
  completedSessions = [],
  onContinueSession,
}: WorkbenchHubProps) {
  const hasBackend = !error && !loading && workflows.length > 0;

  // Compute progress for the active session banner
  const activeProgress = useMemo(() => {
    if (!activeSession) return { pct: 0, completedCount: 0, totalCount: 0 };
    const totalCount = activeSession.step_states.length;
    if (totalCount === 0) return { pct: 0, completedCount: 0, totalCount: 0 };
    const completedCount = activeSession.step_states.filter((s) => s.status === "completed").length;
    const pct = Math.round((completedCount / totalCount) * 100);
    return { pct, completedCount, totalCount };
  }, [activeSession]);

  const showActiveBanner =
    activeSession &&
    activeSession.status !== "completed" &&
    activeSession.status !== "failed";

  // Only show latest 3 completed sessions
  const recentCompleted = completedSessions.slice(0, 3);

  const handleDownload = async (session: WorkflowSession) => {
    const user = getCurrentUser();
    if (!user?.id) return;
    try {
      const result = await generateWorkflowOutput(user.id, session.id, "pdf");
      if (result.download_url && typeof result.download_url === "string") {
        const base = getApiUrl();
        const url = result.download_url.startsWith("http")
          ? result.download_url
          : `${base}${result.download_url}`;
        window.open(url, "_blank");
      }
    } catch {
      // silently fail for download
    }
  };

  return (
    <div className="space-y-7">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="flex justify-between items-start"
      >
        <div>
          <h1
            className="text-3xl font-bold tracking-tight"
            style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
          >
            Research Lab
          </h1>
          <p className="text-sm font-medium mt-1" style={{ color: '#78716C' }}>
            AI-powered financial research workflows
          </p>
        </div>
        <div
          className="w-10 h-10 flex items-center justify-center rounded-xl shrink-0"
          style={{ backgroundColor: 'rgba(200,169,110,0.08)', border: '1px solid rgba(200,169,110,0.15)' }}
        >
          <Brain className="w-5 h-5" style={{ color: '#C8A96E' }} />
        </div>
      </motion.div>

      {/* ── Active Workflow Banner ── */}
      {showActiveBanner && (
        <motion.div
          initial={{ opacity: 0, y: -6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
          className="rounded-2xl p-4 relative overflow-hidden"
          style={{
            backgroundColor: '#FFFFFF',
            border: '1.5px solid #C8A96E',
            boxShadow: '0 2px 12px rgba(200,169,110,0.10)',
          }}
        >
          {/* Subtle accent gradient along top */}
          <div
            className="absolute top-0 left-0 right-0 h-0.5"
            style={{ background: 'linear-gradient(90deg, #C8A96F, #B89A5E, #C8A96F)' }}
          />

          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2 min-w-0">
              <div
                className="w-2 h-2 rounded-full flex-shrink-0 animate-pulse"
                style={{ backgroundColor: '#C8A96E' }}
              />
              <h3
                className="text-sm font-bold truncate"
                style={{ color: '#1C1917' }}
              >
                {activeSession.company_name || activeSession.ticker
                  ? `Equity Research: ${activeSession.company_name || activeSession.ticker}`
                  : `Workflow in Progress`}
              </h3>
            </div>
            <span className="text-[10px] font-semibold uppercase flex-shrink-0 ml-2" style={{ color: '#A8A29E', letterSpacing: '0.05em' }}>
              {formatTimeAgo(activeSession.created_at)}
              {activeSession.estimated_remaining_minutes ? ` · ~${activeSession.estimated_remaining_minutes}m remaining` : ''}
            </span>
          </div>

          {/* Current step status */}
          {(() => {
            const runningStep = activeSession.step_states.find(s => s.status === "running");
            const stepLabel = runningStep
              ? runningStep.step_id.replace(/_/g, " ").replace(/\b\w/g, (c: string) => c.toUpperCase())
              : null;
            return stepLabel ? (
              <p className="text-xs italic mb-2" style={{ color: '#78716C' }}>
                {`Analyzing ${stepLabel.toLowerCase()}...`}
              </p>
            ) : null;
          })()}

          {/* Progress bar */}
          <div className="mb-3">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-semibold" style={{ color: '#C8A96E' }}>
                {activeProgress.pct}%
              </span>
              <span className="text-[10px]" style={{ color: '#A8A29E' }}>
                Step {activeProgress.completedCount} of {activeProgress.totalCount}
              </span>
            </div>
            <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: '#F5F0E8' }}>
              <motion.div
                className="h-full rounded-full"
                style={{ background: 'linear-gradient(90deg, #C8A96F, #B89A5E)' }}
                initial={{ width: 0 }}
                animate={{ width: `${activeProgress.pct}%` }}
                transition={{ duration: 0.7, ease: "easeOut" }}
              />
            </div>
          </div>

          {/* Mini step indicators */}
          <div className="flex gap-1.5 mb-3 overflow-x-auto">
            {activeSession.step_states.map((stepState) => {
              const isDone = stepState.status === "completed";
              const isRunning = stepState.status === "running";
              return (
                <div
                  key={stepState.step_id}
                  className="flex items-center gap-1 px-2 py-1 rounded-md text-[10px] font-medium flex-shrink-0"
                  style={{
                    backgroundColor: isDone
                      ? 'rgba(107,143,113,0.08)'
                      : isRunning
                        ? 'rgba(200,169,110,0.08)'
                        : '#F5F0E8',
                    color: isDone
                      ? '#6B8F71'
                      : isRunning
                        ? '#C8A96E'
                        : '#A8A29E',
                  }}
                >
                  {isDone ? (
                    <Check className="w-2.5 h-2.5" />
                  ) : isRunning ? (
                    <Loader2 className="w-2.5 h-2.5 animate-spin" />
                  ) : (
                    <div className="w-2.5 h-2.5 rounded-full" style={{ border: '1px solid #D4D4D4' }} />
                  )}
                  {stepState.step_id.replace(/_/g, " ").split(" ")[0].toUpperCase()}
                </div>
              );
            })}
          </div>

          {/* View Progress button */}
          <button
            onClick={() => onContinueSession?.(activeSession)}
            className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-semibold transition-opacity hover:opacity-90"
            style={{
              backgroundColor: 'rgba(200,169,110,0.08)',
              border: '1px solid rgba(200,169,110,0.2)',
              color: '#C8A96E',
            }}
          >
            <Eye className="w-3.5 h-3.5" />
            View Progress
          </button>
        </motion.div>
      )}

      {/* Loading */}
      {loading && (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-6 h-6 animate-spin" style={{ color: '#C8A96F' }} />
        </div>
      )}

      {/* Error banner */}
      {error && !loading && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex items-center gap-3 p-3.5 rounded-xl"
          style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
        >
          <AlertCircle className="w-4 h-4 shrink-0" style={{ color: '#d97706' }} />
          <p className="text-xs flex-1" style={{ color: '#78716C' }}>
            Couldn't connect to server. Showing available workflows.
          </p>
          <button
            onClick={onRetry}
            className="text-xs font-bold transition-colors"
            style={{ color: '#C8A96F' }}
          >
            Retry
          </button>
        </motion.div>
      )}

      {/* Stock Research quick-access card */}
      {!loading && (
        <motion.button
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, delay: 0.05 }}
          onClick={() => onSelectWorkflow("__stock_research__")}
          className="w-full flex items-center gap-4 p-4 rounded-xl shadow-sm hover:shadow-md transition-shadow text-left"
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid #E8E0D4',
            borderLeftWidth: 4,
            borderLeftColor: '#4F7CAC',
          }}
        >
          <div
            className="w-12 h-12 rounded-lg flex items-center justify-center shrink-0"
            style={{ backgroundColor: 'rgba(79,124,172,0.1)' }}
          >
            <Search className="w-6 h-6" style={{ color: '#4F7CAC' }} />
          </div>
          <div className="flex-1 min-w-0">
            <h4 className="text-sm font-bold" style={{ color: '#1C1917' }}>
              Stock Research
            </h4>
            <p className="text-xs mt-0.5" style={{ color: '#78716C' }}>
              Search NSE/BSE stocks, view fundamentals, insider trades, and charts.
            </p>
          </div>
          <ChevronRight className="w-5 h-5 shrink-0" style={{ color: '#D4D4D4' }} />
        </motion.button>
      )}

      {/* Backend workflows (when available) */}
      {hasBackend && (
        <div>
          <h3
            className="text-sm font-bold uppercase tracking-widest mb-4"
            style={{ color: '#78716C' }}
          >
            Start New Research
          </h3>
          <div className="space-y-3">
            {workflows.map((wf, i) => (
              <motion.div
                key={wf.id}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25, delay: 0.1 + i * 0.08 }}
              >
                <WorkflowCard workflow={wf} onSelect={onSelectWorkflow} />
              </motion.div>
            ))}
          </div>
        </div>
      )}

      {/* Static workflow previews (when backend unavailable or empty) */}
      {!loading && !hasBackend && (
        <div>
          <h3
            className="text-sm font-bold uppercase tracking-widest mb-4"
            style={{ color: '#78716C' }}
          >
            Start New Research
          </h3>
          <div className="space-y-3">
            {WORKFLOW_PREVIEWS.map((wf, i) => {
              const Icon = wf.icon;
              return (
                <motion.button
                  key={wf.id}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.25, delay: 0.1 + i * 0.08 }}
                  onClick={() => onSelectWorkflow(wf.id)}
                  className="w-full flex items-center gap-4 p-4 rounded-xl shadow-sm hover:shadow-md transition-shadow text-left group"
                  style={{
                    backgroundColor: '#FFFFFF',
                    borderWidth: '1px',
                    borderStyle: 'solid',
                    borderColor: '#E8E0D4',
                    borderLeftWidth: 4,
                    borderLeftColor: wf.borderColor,
                  }}
                >
                  <div
                    className="w-12 h-12 rounded-lg flex items-center justify-center shrink-0"
                    style={{ backgroundColor: wf.iconBg }}
                  >
                    <Icon className="w-6 h-6" style={{ color: wf.iconColor }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <h4 className="text-sm font-bold" style={{ color: '#1C1917' }}>
                      {wf.title}
                    </h4>
                    <p className="text-xs mt-0.5 mb-2" style={{ color: '#78716C' }}>
                      {wf.desc}
                    </p>
                    <div className="flex gap-2">
                      <span
                        className="text-[10px] px-2 py-0.5 rounded"
                        style={{ backgroundColor: '#F8F7F6', border: '1px solid #E8E0D4', color: '#78716C' }}
                      >
                        {wf.time}
                      </span>
                      <span
                        className="text-[10px] px-2 py-0.5 rounded"
                        style={{ backgroundColor: '#F8F7F6', border: '1px solid #E8E0D4', color: '#78716C' }}
                      >
                        {wf.outputs}
                      </span>
                    </div>
                  </div>
                  <ChevronRight
                    className="w-5 h-5 shrink-0 transition-colors"
                    style={{ color: '#D4D4D4' }}
                  />
                </motion.button>
              );
            })}
          </div>
        </div>
      )}

      {/* ── Past Reports Section ── */}
      {recentCompleted.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.2 }}
        >
          <div className="flex items-center justify-between mb-4">
            <h3
              className="text-sm font-bold uppercase tracking-widest"
              style={{ color: '#78716C' }}
            >
              Past Reports
            </h3>
            {completedSessions.length > 3 && (
              <button
                className="text-xs font-semibold transition-colors"
                style={{ color: '#C8A96E' }}
              >
                View All
              </button>
            )}
          </div>

          <div className="space-y-2.5">
            {recentCompleted.map((session, i) => (
              <motion.div
                key={session.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2, delay: 0.25 + i * 0.06 }}
                className="flex items-center gap-3 p-3.5 rounded-xl"
                style={{
                  backgroundColor: '#FFFFFF',
                  border: '1px solid #E8E0D4',
                }}
              >
                <div
                  className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
                  style={{ backgroundColor: 'rgba(107,143,113,0.08)' }}
                >
                  <Check className="w-4 h-4" style={{ color: '#6B8F71' }} />
                </div>

                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold truncate" style={{ color: '#1C1917' }}>
                    {session.company_name || session.ticker
                      ? `Research: ${session.company_name || session.ticker}`
                      : `Workflow ${session.workflow_id.replace(/_/g, " ")}`}
                  </p>
                  <div className="flex items-center gap-2 mt-0.5">
                    {session.ticker && (
                      <span
                        className="text-[10px] font-semibold px-1.5 py-0.5 rounded"
                        style={{ backgroundColor: '#F5F0E8', color: '#78716C' }}
                      >
                        {session.ticker}
                      </span>
                    )}
                    <span className="text-[10px]" style={{ color: '#A8A29E' }}>
                      {formatCompletedDate(session.updated_at)}
                    </span>
                  </div>
                </div>

                <button
                  onClick={() => handleDownload(session)}
                  className="w-8 h-8 flex items-center justify-center rounded-lg flex-shrink-0 transition-colors hover:opacity-80"
                  style={{
                    backgroundColor: 'rgba(200,169,110,0.08)',
                    border: '1px solid rgba(200,169,110,0.2)',
                  }}
                  title="Download report"
                >
                  <Download className="w-3.5 h-3.5" style={{ color: '#C8A96E' }} />
                </button>
              </motion.div>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  );
}
