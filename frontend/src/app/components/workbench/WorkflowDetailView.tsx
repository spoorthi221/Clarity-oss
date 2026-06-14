import { motion } from "motion/react";
import {
  ArrowLeft,
  FileSearch,
  Table2,
  Calculator,
  Presentation,
  PieChart,
  Clock,
  Database,
  FileOutput,
  Play,
  Loader2,
  AlertCircle,
  X,
  type LucideIcon,
} from "lucide-react";
import type { WorkflowDefinition } from "../../../lib/api";

const ICON_MAP: Record<string, LucideIcon> = {
  FileSearch,
  Table2,
  Calculator,
  Presentation,
  PieChart,
};

interface WorkflowDetailViewProps {
  workflow: WorkflowDefinition;
  error: string | null;
  starting: boolean;
  onClearError: () => void;
  onBack: () => void;
  onStartWorkflow: (workflowId: string) => void;
}

export function WorkflowDetailView({
  workflow,
  error,
  starting,
  onClearError,
  onBack,
  onStartWorkflow,
}: WorkflowDetailViewProps) {
  const Icon = ICON_MAP[workflow.icon] || FileSearch;
  const isBeta = workflow.status === "beta";

  return (
    <div className="space-y-5">
      {/* Top bar */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className="flex items-center gap-3"
      >
        <button
          onClick={onBack}
          className="w-10 h-10 flex items-center justify-center bg-card border border-card-border rounded-full hover:border-border-hover transition-all"
        >
          <ArrowLeft className="w-5 h-5 text-foreground" />
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="text-lg font-semibold text-foreground truncate" style={{ fontFamily: "'Playfair Display', serif" }}>
            {workflow.title}
          </h1>
          <p className="text-xs text-muted-foreground">Workflow details</p>
        </div>
      </motion.div>

      {/* Hero card */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.06, ease: [0.16, 1, 0.3, 1] }}
        className="bg-card border border-card-border rounded-3xl p-6 relative overflow-hidden"
      >
        <div className="relative z-10">
          <div className="flex items-start gap-4 mb-4">
            <div
              className="w-14 h-14 rounded-2xl flex items-center justify-center flex-shrink-0 bg-primary-muted border border-primary"
            >
              <Icon className="w-7 h-7 text-primary" />
            </div>
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-1">
                <h2 className="text-lg font-semibold text-foreground" style={{ fontFamily: "'Playfair Display', serif" }}>
                  {workflow.title}
                </h2>
                {isBeta && (
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full border bg-secondary-muted text-secondary border-secondary">
                    Beta
                  </span>
                )}
              </div>
              <p className="text-sm text-muted-foreground leading-relaxed">
                {workflow.long_description}
              </p>
            </div>
          </div>

          {/* Meta row */}
          <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
            <span className="flex items-center gap-1.5 bg-surface-1 px-2.5 py-1.5 rounded-lg">
              <Clock className="w-3.5 h-3.5" />
              {workflow.estimated_duration}
            </span>
            <span className="flex items-center gap-1.5 bg-surface-1 px-2.5 py-1.5 rounded-lg">
              <Database className="w-3.5 h-3.5" />
              {workflow.data_sources.length} data sources
            </span>
            <span className="flex items-center gap-1.5 bg-surface-1 px-2.5 py-1.5 rounded-lg">
              <FileOutput className="w-3.5 h-3.5" />
              {workflow.output_formats.map((f) => f.toUpperCase()).join(", ")}
            </span>
          </div>
        </div>
      </motion.div>

      {/* Data sources */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.12, ease: [0.16, 1, 0.3, 1] }}
        className="bg-card border border-card-border rounded-2xl p-5"
      >
        <h3 className="text-xs font-semibold text-foreground uppercase tracking-wider mb-3" style={{ letterSpacing: '0.15em' }}>
          Data Sources
        </h3>
        <div className="flex flex-wrap gap-2">
          {workflow.data_sources.map((src) => (
            <span
              key={src}
              className="text-xs px-3 py-1.5 rounded-full bg-surface-1 border border-card-border text-muted-foreground"
            >
              {src}
            </span>
          ))}
        </div>
      </motion.div>

      {/* Steps */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.18, ease: [0.16, 1, 0.3, 1] }}
        className="bg-card border border-card-border rounded-2xl p-5"
      >
        <h3 className="text-xs font-semibold text-foreground uppercase tracking-wider mb-4" style={{ letterSpacing: '0.15em' }}>
          Workflow Steps
        </h3>
        <div className="space-y-0">
          {workflow.steps.map((step, idx) => (
            <div key={step.id} className="flex gap-3">
              {/* Timeline line + dot */}
              <div className="flex flex-col items-center">
                <div
                  className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold bg-primary-muted border-2 border-primary text-primary"
                >
                  {idx + 1}
                </div>
                {idx < workflow.steps.length - 1 && (
                  <div
                    className="w-px flex-1 min-h-[24px] bg-border"
                  />
                )}
              </div>

              {/* Content */}
              <div className="pb-5 flex-1">
                <p className="text-sm font-semibold text-foreground leading-tight">
                  {step.title}
                </p>
                <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
                  {step.description}
                </p>
                {step.requires_input && (
                  <span className="inline-block mt-1.5 text-[10px] font-semibold text-warn bg-surface-2 border border-border px-2 py-0.5 rounded-full">
                    Requires input
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Tags */}
      {workflow.tags.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {workflow.tags.map((tag) => (
            <span
              key={tag}
              className="text-[11px] px-2.5 py-1 rounded-full bg-card border border-card-border text-muted-foreground"
            >
              {tag}
            </span>
          ))}
        </div>
      )}

      {/* Error banner */}
      {error && (
        <div className="bg-card border border-card-border rounded-xl p-3 flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-loss flex-shrink-0 mt-0.5" />
          <p className="text-sm text-loss flex-1">{error}</p>
          <button
            type="button"
            onClick={onClearError}
            className="p-1 rounded hover:bg-surface-2 text-loss"
            aria-label="Dismiss"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Start button */}
      <motion.button
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.24, ease: [0.16, 1, 0.3, 1] }}
        whileHover={{ scale: 1.01 }}
        whileTap={{ scale: 0.98 }}
        type="button"
        onClick={() => onStartWorkflow(workflow.id)}
        disabled={starting}
        className="w-full py-3.5 rounded-2xl font-semibold flex items-center justify-center gap-2 hover:opacity-90 transition-opacity disabled:opacity-60 disabled:cursor-not-allowed text-white"
        style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)', boxShadow: '0 2px 8px rgba(200,169,110,0.3)' }}
      >
        {starting ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Starting…
          </>
        ) : (
          <>
            <Play className="w-4 h-4" />
            Start Workflow
          </>
        )}
      </motion.button>
    </div>
  );
}
