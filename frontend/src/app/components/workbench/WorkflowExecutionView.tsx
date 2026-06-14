import { useState, useMemo, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  ArrowLeft,
  Check,
  Loader2,
  Play,
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Download,
  AlertTriangle,
  Clock,
  Eye,
} from "lucide-react";
import type {
  WorkflowDefinition,
  WorkflowSession,
  StepExecuteResponse,
} from "../../../lib/api";
import {
  executeWorkflowStep,
  generateWorkflowOutput,
  getApiUrl,
} from "../../../lib/api";
import { getCurrentUser } from "../../../lib/auth";
import { SEBIDisclaimer } from "../ui/SEBIDisclaimer";

interface WorkflowExecutionViewProps {
  workflow: WorkflowDefinition;
  session: WorkflowSession;
  onBack: () => void;
  onSessionUpdate: (session: WorkflowSession) => void;
}

export function WorkflowExecutionView({
  workflow,
  session,
  onBack,
  onSessionUpdate,
}: WorkflowExecutionViewProps) {
  const [executing, setExecuting] = useState(false);
  const [stepInputs, setStepInputs] = useState<Record<string, string | string[]>>({});
  const [expandedStep, setExpandedStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [execPhase, setExecPhase] = useState(0);
  const [logsOpen, setLogsOpen] = useState(false);
  const EXEC_PHASES = ["Analyzing context...", "Gathering data...", "Running models...", "Generating output..."];

  const currentStepIndex = session.current_step_index;
  const isCompleted = session.status === "completed";
  const isFailed = session.status === "failed";
  const totalSteps = workflow.steps.length;

  const progressPct = useMemo(() => {
    if (isCompleted) return 100;
    if (totalSteps === 0) return 0;
    const completed = session.step_states.filter(s => s.status === "completed").length;
    // When executing, count current step as partially done (50%)
    const partial = executing ? 0.5 : 0;
    return Math.round(((completed + partial) / totalSteps) * 100);
  }, [session.step_states, totalSteps, isCompleted, executing]);

  // Elapsed time during step execution
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    if (!executing) { setElapsedSec(0); return; }
    const interval = setInterval(() => setElapsedSec(s => s + 1), 1000);
    return () => clearInterval(interval);
  }, [executing]);

  const handleExecuteStep = async () => {
    const user = getCurrentUser();
    if (!user?.id) return;

    // Validate required inputs before executing
    const currentStep = workflow.steps[currentStepIndex];
    if (currentStep?.requires_input && currentStep.input_schema) {
      const missingFields = Object.entries(currentStep.input_schema).filter(
        ([key, schema]: [string, any]) => {
          const val = stepInputs[key];
          if (schema.type === "multiselect") return !val || (val as string[]).length === 0;
          return !val || (typeof val === "string" && val.trim() === "");
        },
      );
      if (missingFields.length > 0) {
        const labels = missingFields.map(([, s]: [string, any]) => s.label || "field").join(", ");
        setError(`Please fill in required fields: ${labels}`);
        return;
      }
    }

    setExecuting(true);
    setError(null);
    setExecPhase(0);
    const phaseInterval = setInterval(() => setExecPhase((p) => Math.min(p + 1, EXEC_PHASES.length - 1)), 6000);

    try {
      const currentStep = workflow.steps[currentStepIndex];
      let stepInput: { step_id: string; data: Record<string, any> } | undefined;

      if (currentStep?.requires_input && Object.keys(stepInputs).length > 0) {
        stepInput = { step_id: currentStep.id, data: { ...stepInputs } };
      }

      const result: StepExecuteResponse = await executeWorkflowStep(
        user.id,
        session.id,
        stepInput,
      );

      onSessionUpdate(result.session);
      setStepInputs({});
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Step execution failed";
      setError(
        msg.includes("timed out")
          ? "This step is taking longer than expected. The AI is still processing — please try again in a moment."
          : msg,
      );
    } finally {
      setExecuting(false);
      clearInterval(phaseInterval);
    }
  };

  const handleGenerate = async (format: string) => {
    const user = getCurrentUser();
    if (!user?.id) return;

    setGenerating(true);
    setError(null);
    try {
      const result = await generateWorkflowOutput(user.id, session.id, format);
      if (result.download_url && typeof result.download_url === "string") {
        const base = getApiUrl();
        const url = result.download_url.startsWith("http") ? result.download_url : `${base}${result.download_url}`;
        window.open(url, "_blank");
      } else if (result.status === "error") {
        setError(result.message);
      } else {
        setError(result.message || "Export not available for this format.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const getStepStatus = (idx: number) => {
    const state = session.step_states[idx];
    if (!state) return "pending";
    return state.status;
  };

  const renderInputFields = () => {
    const step = workflow.steps[currentStepIndex];
    if (!step?.requires_input || !step.input_schema) return null;

    return (
      <div className="space-y-3 mt-3 p-4 rounded-xl" style={{ backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}>
        {Object.entries(step.input_schema).map(([key, schema]: [string, any]) => {
          if (schema.type === "select") {
            return (
              <div key={key}>
                <label className="text-xs font-medium mb-1 block" style={{ color: '#1C1917' }}>
                  {schema.label}
                </label>
                <select
                  value={(stepInputs[key] as string) || ""}
                  onChange={(e) =>
                    setStepInputs((prev) => ({ ...prev, [key]: e.target.value }))
                  }
                  className="w-full px-3 py-2.5 rounded-xl text-sm outline-none transition-colors"
                  style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4', color: '#1C1917' }}
                >
                  <option value="">Select...</option>
                  {schema.options?.map((opt: string) => (
                    <option key={opt} value={opt}>{opt}</option>
                  ))}
                </select>
              </div>
            );
          }

          if (schema.type === "multiselect") {
            const selected = (stepInputs[key] as string[]) || [];
            return (
              <div key={key}>
                <label className="text-xs font-medium mb-1 block" style={{ color: '#1C1917' }}>
                  {schema.label}
                </label>
                <div className="flex flex-wrap gap-2 mt-1">
                  {schema.options?.map((opt: string) => {
                    const isSelected = selected.includes(opt);
                    return (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => {
                          setStepInputs((prev) => {
                            const current = (prev[key] as string[]) || [];
                            const next = isSelected
                              ? current.filter((v) => v !== opt)
                              : [...current, opt];
                            return { ...prev, [key]: next };
                          });
                        }}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors"
                        style={{
                          backgroundColor: isSelected ? 'rgba(200,169,110,0.12)' : '#FFFFFF',
                          border: isSelected ? '1.5px solid #C8A96E' : '1px solid #E8E0D4',
                          color: isSelected ? '#C8A96E' : '#78716C',
                        }}
                      >
                        {opt}
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          }

          return (
            <div key={key}>
              <label className="text-xs font-medium mb-1 block" style={{ color: '#1C1917' }}>
                {schema.label}
              </label>
              <input
                type="text"
                placeholder={schema.placeholder || ""}
                value={stepInputs[key] || ""}
                onChange={(e) =>
                  setStepInputs((prev) => ({ ...prev, [key]: e.target.value }))
                }
                className="w-full px-3 py-2.5 rounded-xl text-sm outline-none transition-colors"
                style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4', color: '#1C1917' }}
              />
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className="space-y-5">
      {/* ── Top Bar ── */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className="flex items-center justify-between"
      >
        <div className="flex items-center gap-3 min-w-0">
          <button
            onClick={onBack}
            className="w-10 h-10 flex items-center justify-center rounded-full transition-all flex-shrink-0"
            style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
          >
            <ArrowLeft className="w-5 h-5" style={{ color: '#1C1917' }} />
          </button>
          <h1
            className="text-lg font-semibold truncate"
            style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
          >
            {workflow.title}
          </h1>
        </div>
        <button
          onClick={onBack}
          className="text-sm font-medium flex-shrink-0"
          style={{ color: '#78716C' }}
        >
          Cancel
        </button>
      </motion.div>

      {/* ── Stock Header Card (conditional) ── */}
      {session.ticker && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.04, ease: [0.16, 1, 0.3, 1] }}
          className="rounded-2xl p-5 flex items-center justify-between"
          style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
        >
          <div className="min-w-0">
            <h2
              className="text-base font-bold truncate"
              style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
            >
              {session.company_name || session.ticker}
            </h2>
            <p className="text-[11px] mt-0.5" style={{ color: '#A8A29E' }}>
              <span className="font-semibold" style={{ color: '#78716C' }}>{session.ticker}</span>
              {" \u00B7 NSE"}
            </p>
            {session.started_at_display && (
              <p className="text-[10px] mt-1" style={{ color: '#A8A29E' }}>
                Research started at {session.started_at_display}
              </p>
            )}
          </div>
          {session.current_price != null && (
            <div className="text-right flex-shrink-0 ml-4">
              <p
                className="text-lg font-bold"
                style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
              >
                {"\u20B9"}{session.current_price.toLocaleString("en-IN")}
              </p>
              {session.price_change_pct != null && (
                <p
                  className="text-xs font-semibold"
                  style={{
                    color: session.price_change_pct >= 0 ? '#2E7D5B' : '#B85C38',
                  }}
                >
                  {session.price_change_pct >= 0 ? "+" : ""}
                  {session.price_change_pct.toFixed(2)}%
                </p>
              )}
            </div>
          )}
        </motion.div>
      )}

      {/* ── Circular Progress Ring ── */}
      {!isCompleted && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.06 }}
          className="rounded-2xl px-4 py-6 flex flex-col items-center"
          style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
        >
          {/* SVG Donut Ring */}
          <div className="relative w-32 h-32 mb-3">
            <svg viewBox="0 0 120 120" className="w-full h-full -rotate-90">
              {/* Background ring */}
              <circle
                cx="60" cy="60" r="52"
                fill="none"
                stroke="#F5F0E8"
                strokeWidth="10"
              />
              {/* Progress ring */}
              <motion.circle
                cx="60" cy="60" r="52"
                fill="none"
                stroke="url(#progressGradient)"
                strokeWidth="10"
                strokeLinecap="round"
                strokeDasharray={2 * Math.PI * 52}
                initial={{ strokeDashoffset: 2 * Math.PI * 52 }}
                animate={{ strokeDashoffset: 2 * Math.PI * 52 * (1 - progressPct / 100) }}
                transition={{ duration: 0.8, ease: "easeOut" }}
              />
              <defs>
                <linearGradient id="progressGradient" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#C8A96F" />
                  <stop offset="100%" stopColor="#B89A5E" />
                </linearGradient>
              </defs>
            </svg>
            {/* Center text */}
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span
                className="text-3xl font-bold"
                style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
              >
                {progressPct}%
              </span>
              <span className="text-[10px] font-semibold uppercase tracking-wider" style={{ color: '#78716C' }}>
                In Progress
              </span>
            </div>
          </div>

          {/* Status text below ring */}
          {executing && (
            <span className="text-xs font-medium" style={{ color: '#C8A96E' }}>
              {EXEC_PHASES[execPhase]}
              {elapsedSec > 5 && ` · ${elapsedSec}s`}
            </span>
          )}
          {session.estimated_remaining_minutes != null && session.estimated_remaining_minutes > 0 && (
            <span className="text-xs flex items-center gap-1 mt-1" style={{ color: '#78716C' }}>
              <Clock className="w-3 h-3" />
              ~{session.estimated_remaining_minutes} minutes remaining
            </span>
          )}
          {!executing && progressPct > 0 && progressPct < 100 && !session.estimated_remaining_minutes && (
            <span className="text-xs mt-1" style={{ color: '#78716C' }}>
              Step {currentStepIndex + 1} of {totalSteps}
            </span>
          )}
        </motion.div>
      )}

      {/* ── Workflow Pipeline section header ── */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.12, ease: [0.16, 1, 0.3, 1] }}
      >
        <p
          className="font-semibold mb-3"
          style={{
            color: '#78716C',
            fontSize: '10px',
            letterSpacing: '0.15em',
            textTransform: 'uppercase',
          }}
        >
          Workflow Pipeline
        </p>

        {/* ── Step Cards (timeline) ── */}
        <div className="space-y-0">
          {workflow.steps.map((step, idx) => {
            const status = getStepStatus(idx);
            const isCurrent = idx === currentStepIndex && !isCompleted && !isFailed;
            const hasOutput = session.outputs[step.id];
            const isExpanded = expandedStep === step.id;
            const stepState = session.step_states[idx];
            const isStepCompleted = status === "completed";
            const isRunning = status === "running";
            const isDraftReport = step.id === "draft_report";

            return (
              <motion.div
                key={step.id}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.15 + idx * 0.04 }}
                className="flex gap-3"
              >
                {/* Timeline dot + line */}
                <div className="flex flex-col items-center">
                  <div
                    className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0"
                    style={{
                      backgroundColor: isStepCompleted
                        ? 'rgba(107,143,113,0.12)'
                        : isCurrent
                          ? 'rgba(200,169,110,0.12)'
                          : '#F5F0E8',
                      border: isStepCompleted
                        ? '2px solid #6B8F71'
                        : isCurrent
                          ? '2px solid #C8A96E'
                          : '1px solid #E8E0D4',
                      color: isStepCompleted
                        ? '#6B8F71'
                        : isCurrent
                          ? '#C8A96E'
                          : '#78716C',
                    }}
                  >
                    {isStepCompleted ? (
                      <Check className="w-3.5 h-3.5" />
                    ) : isRunning ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : status === "failed" ? (
                      <AlertCircle className="w-3.5 h-3.5" style={{ color: '#B85C38' }} />
                    ) : (
                      idx + 1
                    )}
                  </div>
                  {idx < totalSteps - 1 && (
                    <div
                      className="w-px flex-1 min-h-[16px]"
                      style={{
                        background: isStepCompleted
                          ? 'linear-gradient(to bottom, #6B8F71, #E8E0D4)'
                          : '#E8E0D4',
                      }}
                    />
                  )}
                </div>

                {/* Step content card */}
                <div className="pb-3 flex-1 min-w-0">
                  <div
                    className={`rounded-xl transition-all ${isCurrent ? 'p-4' : hasOutput ? 'p-3 cursor-pointer' : 'p-3'}`}
                    style={{
                      backgroundColor: isCurrent ? '#FFFFFF' : hasOutput ? '#FAF8F5' : 'transparent',
                      border: isCurrent
                        ? '1.5px solid #C8A96E'
                        : hasOutput
                          ? '1px solid #E8E0D4'
                          : 'none',
                      boxShadow: isCurrent ? '0 2px 8px rgba(200,169,110,0.08)' : 'none',
                    }}
                    onClick={hasOutput && !isCurrent ? () => setExpandedStep(isExpanded ? null : step.id) : undefined}
                  >
                    <div className="flex items-center justify-between">
                      <p
                        className="text-sm font-semibold"
                        style={{
                          color: isStepCompleted || isCurrent ? '#1C1917' : '#78716C',
                        }}
                      >
                        {step.title}
                      </p>
                      <div className="flex items-center gap-2">
                        {isStepCompleted && (
                          <span
                            className="text-[10px] font-semibold px-2 py-0.5 rounded-full"
                            style={{
                              backgroundColor: 'rgba(107,143,113,0.1)',
                              color: '#6B8F71',
                            }}
                          >
                            Done
                          </span>
                        )}
                        {isStepCompleted && stepState?.started_at && stepState?.completed_at && (
                          <span
                            className="text-[10px] flex items-center gap-1"
                            style={{ color: '#A8A29E' }}
                          >
                            <Clock className="w-3 h-3" />
                            {formatDuration(stepState.started_at, stepState.completed_at)}
                          </span>
                        )}
                        {hasOutput && !isCurrent && (
                          isExpanded
                            ? <ChevronUp className="w-4 h-4" style={{ color: '#78716C' }} />
                            : <ChevronDown className="w-4 h-4" style={{ color: '#78716C' }} />
                        )}
                      </div>
                    </div>

                    {/* Completed step: mini stat cards */}
                    {isStepCompleted && stepState?.stats && stepState.stats.length > 0 && (
                      <div className="flex flex-wrap gap-2 mt-2.5">
                        {stepState.stats.map((stat, si) => (
                          <div
                            key={si}
                            className="rounded-lg px-3 py-1.5"
                            style={{ backgroundColor: '#F5F0E8' }}
                          >
                            <p style={{ color: '#78716C', fontSize: '10px' }}>{stat.label}</p>
                            <p
                              className="font-semibold"
                              style={{
                                color: '#1C1917',
                                fontSize: '13px',
                                fontFamily: "'Playfair Display', serif",
                              }}
                            >
                              {stat.value}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Pending / description */}
                    {!isStepCompleted && !isCurrent && (
                      <p className="text-xs mt-1 leading-relaxed" style={{ color: '#78716C' }}>
                        {step.description}
                      </p>
                    )}

                    {/* Current step description */}
                    {isCurrent && !executing && (
                      <p className="text-xs mt-1 leading-relaxed" style={{ color: '#78716C' }}>
                        {step.description}
                      </p>
                    )}

                    {/* Running draft_report: AI blockquote preview */}
                    {isCurrent && executing && isDraftReport && stepState?.preview_text && (
                      <div
                        className="mt-3 py-2.5 px-3.5 rounded-r-lg"
                        style={{
                          borderLeft: '3px solid #C8A96E',
                          backgroundColor: '#FAF8F5',
                        }}
                      >
                        <p className="text-xs italic leading-relaxed" style={{ color: '#78716C' }}>
                          {stepState.preview_text}
                        </p>
                      </div>
                    )}

                    {/* Input fields */}
                    {isCurrent && step.requires_input && renderInputFields()}

                    {/* Execute button */}
                    {isCurrent && (
                      <div className="mt-3">
                        <motion.button
                          whileHover={{ scale: 1.02 }}
                          whileTap={{ scale: 0.98 }}
                          onClick={handleExecuteStep}
                          disabled={executing}
                          className="px-5 py-2.5 rounded-xl text-sm font-semibold flex items-center gap-2 transition-opacity disabled:opacity-70 text-white"
                          style={{
                            background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)',
                            boxShadow: '0 2px 6px rgba(200,169,110,0.25)',
                          }}
                        >
                          {executing ? (
                            <>
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                              {EXEC_PHASES[execPhase]}
                            </>
                          ) : (
                            <>
                              <Play className="w-3.5 h-3.5" />
                              Run Step
                            </>
                          )}
                        </motion.button>
                      </div>
                    )}

                    {/* Expanded output */}
                    <AnimatePresence>
                      {isExpanded && hasOutput && (() => {
                        const outputText = typeof hasOutput === "object"
                          ? hasOutput.response || JSON.stringify(hasOutput, null, 2)
                          : String(hasOutput);
                        const isPlaceholder = outputText.includes("\u26a0\ufe0f AI AGENT UNAVAILABLE") || outputText.includes("[Placeholder]");
                        return (
                          <motion.div
                            initial={{ opacity: 0, height: 0 }}
                            animate={{ opacity: 1, height: "auto" }}
                            exit={{ opacity: 0, height: 0 }}
                            className="mt-3 p-3 rounded-lg overflow-hidden"
                            style={{ backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}
                          >
                            {isPlaceholder && (
                              <div
                                className="flex items-center gap-2 mb-2 px-2 py-1.5 rounded-lg"
                                style={{
                                  backgroundColor: 'rgba(200,169,110,0.1)',
                                  border: '1px solid rgba(200,169,110,0.2)',
                                }}
                              >
                                <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" style={{ color: '#C8A96E' }} />
                                <p className="text-[11px] font-medium" style={{ color: '#C8A96E' }}>
                                  Placeholder — AI agent was unavailable
                                </p>
                              </div>
                            )}
                            <p
                              className="text-xs whitespace-pre-wrap leading-relaxed"
                              style={{ color: '#1C1917' }}
                            >
                              {outputText.length > 500 ? outputText.slice(0, 500) + "..." : outputText}
                            </p>
                          </motion.div>
                        );
                      })()}
                    </AnimatePresence>

                    {/* Step error */}
                    {stepState?.error && (
                      <div
                        className="mt-2 p-2 rounded-lg"
                        style={{
                          backgroundColor: 'rgba(184,92,56,0.06)',
                          border: '1px solid rgba(184,92,56,0.15)',
                        }}
                      >
                        <p className="text-xs" style={{ color: '#B85C38' }}>{stepState.error}</p>
                      </div>
                    )}
                  </div>
                </div>
              </motion.div>
            );
          })}
        </div>
      </motion.div>

      {/* ── Error banner ── */}
      {error && (
        <div
          className="rounded-xl p-3 flex items-start gap-2"
          style={{
            backgroundColor: 'rgba(184,92,56,0.06)',
            border: '1px solid rgba(184,92,56,0.15)',
          }}
        >
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" style={{ color: '#B85C38' }} />
          <p className="text-xs" style={{ color: '#B85C38' }}>{error}</p>
        </div>
      )}

      {/* ── System Logs (collapsible) ── */}
      {session.logs && session.logs.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25 }}
        >
          <button
            onClick={() => setLogsOpen(!logsOpen)}
            className="flex items-center justify-between w-full mb-2"
          >
            <p
              className="font-semibold"
              style={{
                color: '#78716C',
                fontSize: '10px',
                letterSpacing: '0.15em',
                textTransform: 'uppercase',
              }}
            >
              System Logs
            </p>
            {logsOpen ? (
              <ChevronUp className="w-4 h-4" style={{ color: '#78716C' }} />
            ) : (
              <ChevronDown className="w-4 h-4" style={{ color: '#78716C' }} />
            )}
          </button>

          <AnimatePresence>
            {logsOpen && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="overflow-hidden"
              >
                <div
                  className="rounded-xl p-4 overflow-y-auto"
                  style={{
                    backgroundColor: '#1C1917',
                    maxHeight: '200px',
                  }}
                >
                  {session.logs.map((log, li) => (
                    <div key={li} className="flex gap-2" style={{ marginBottom: '2px' }}>
                      <span
                        style={{
                          color: '#6B8F71',
                          fontFamily: "'JetBrains Mono', monospace",
                          fontSize: '11px',
                          flexShrink: 0,
                        }}
                      >
                        {log.timestamp}
                      </span>
                      <span
                        style={{
                          color: log.level === 'error' ? '#B85C38' : '#A8A29E',
                          fontFamily: "'JetBrains Mono', monospace",
                          fontSize: '11px',
                        }}
                      >
                        {log.message}
                      </span>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>
      )}

      {/* ── View Partial Report CTA (sticky bottom) ── */}
      {!isCompleted && progressPct > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
          className="sticky bottom-4 z-10"
        >
          <motion.button
            whileHover={{ scale: 1.01 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => {
              const lastCompleted = [...session.step_states].reverse().find(s => s.status === "completed");
              if (lastCompleted) setExpandedStep(expandedStep ? null : lastCompleted.step_id);
            }}
            className="w-full flex items-center justify-center gap-2 py-3.5 rounded-2xl text-sm font-semibold text-white"
            style={{
              background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)',
              boxShadow: '0 4px 16px rgba(200,169,110,0.3)',
            }}
          >
            <Eye className="w-4 h-4" />
            View Partial Report
          </motion.button>
        </motion.div>
      )}

      {/* ── Completion + Export ── */}
      {isCompleted && (
        <motion.div
          initial={{ opacity: 0, y: 20, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
          className="rounded-2xl p-6 text-center"
          style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
        >
          <motion.div
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ delay: 0.2, type: "spring", stiffness: 300, damping: 20 }}
            className="w-14 h-14 rounded-full flex items-center justify-center mx-auto mb-3"
            style={{
              background: 'linear-gradient(135deg, rgba(107,143,113,0.15) 0%, rgba(107,143,113,0.05) 100%)',
              border: '2px solid #6B8F71',
            }}
          >
            <Check className="w-7 h-7" style={{ color: '#6B8F71' }} />
          </motion.div>
          <h3
            className="text-lg font-bold mb-1"
            style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
          >
            Workflow Complete
          </h3>
          <p className="text-xs mb-5" style={{ color: '#78716C' }}>
            All steps finished. Export your results below.
          </p>
          <div className="flex flex-wrap justify-center gap-2">
            {workflow.output_formats.map((fmt, i) => (
              <motion.button
                key={fmt}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.3 + i * 0.06 }}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                onClick={() => handleGenerate(fmt)}
                disabled={generating}
                className="px-5 py-2.5 rounded-xl text-sm font-semibold flex items-center gap-2 disabled:opacity-50 text-white"
                style={{
                  background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)',
                  boxShadow: '0 2px 6px rgba(200,169,110,0.25)',
                }}
              >
                <Download className="w-3.5 h-3.5" />
                {fmt.toUpperCase()}
              </motion.button>
            ))}
          </div>
          {/* SEBI Disclaimer — Required by SEBI RA Regulations 2014 */}
          <SEBIDisclaimer variant="inline" />
        </motion.div>
      )}
    </div>
  );
}

function formatDuration(start: string, end: string): string {
  try {
    const ms = new Date(end).getTime() - new Date(start).getTime();
    const secs = Math.round(ms / 1000);
    if (secs < 60) return `${secs}s`;
    const mins = Math.floor(secs / 60);
    const remainSecs = secs % 60;
    return remainSecs > 0 ? `${mins}m ${remainSecs}s` : `${mins}m`;
  } catch {
    return "";
  }
}
