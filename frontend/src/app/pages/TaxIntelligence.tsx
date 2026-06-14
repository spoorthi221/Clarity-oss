import { useState, useEffect, useMemo, useCallback } from "react";
import { useNavigate } from "react-router";
import { motion, AnimatePresence } from "motion/react";
import {
  Upload,
  CheckCircle2,
  Circle,
  ChevronRight,
  ChevronLeft,
  ChevronDown,
  FileText,
  Receipt,
  Landmark,
  TrendingUp,
  Shield,
  IndianRupee,
  Home,
  Briefcase,
  AlertTriangle,
  Sparkles,
  Loader2,
  PiggyBank,
  MessageCircle,
  Check,
  XCircle,
  Target,
  RefreshCw,
  CalendarClock,
  ShieldCheck,
  Building2,
  Award,
} from "lucide-react";
import { getCurrentUser } from "../../lib/auth";
import {
  getVaultIntelligence,
  getVaultInsights,
  listDocuments,
  type VaultDocument,
} from "../../lib/api";
import { UploadModal } from "../components/data-infrastructure/UploadModal";
import { VaultPinGate } from "../components/data-infrastructure/VaultPinGate";
import { SEBIDisclaimer } from "../components/ui/SEBIDisclaimer";
import {
  CardSkeleton,
  CircularScore,
  DeductionBar,
  DOC_GROUPS,
  FY_OPTIONS,
  FullReport,
  GlassCard,
  REQUIRED_DOCS,
  SectionLabel,
  STEPS,
  StepHero,
  StepNav,
  StepperBar,
  TaxStep,
  fmtINR,
  incomeIcon,
} from "./TaxIntelligence/shared";


// =============================================================================
// STEP 1: Upload Documents
// =============================================================================

function StepUpload({ documents, onOpenUpload, onContinue }: {
  documents: VaultDocument[];
  onOpenUpload: () => void;
  onContinue: () => void;
}) {
  const docTypeMap = useMemo(() => {
    const map = new Map<string, VaultDocument>();
    for (const doc of documents) {
      if (doc.documentType && !map.has(doc.documentType)) map.set(doc.documentType, doc);
    }
    return map;
  }, [documents]);

  const uploadedTypes = useMemo(
    () => new Set(Array.from(docTypeMap.keys())),
    [docTypeMap],
  );
  const uploadedCount = REQUIRED_DOCS.filter((d) => docTypeMap.has(d.type)).length;
  const missingCount = REQUIRED_DOCS.length - uploadedCount;
  const nextMissing = REQUIRED_DOCS.find((d) => !uploadedTypes.has(d.type));
  const groupedDocs = useMemo(
    () =>
      DOC_GROUPS.map((group) => {
        const docs = REQUIRED_DOCS.filter((doc) => group.types.includes(doc.type));
        return {
          ...group,
          docs,
          complete: docs.filter((doc) => uploadedTypes.has(doc.type)).length,
        };
      }),
    [uploadedTypes],
  );

  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.3 }}>
      <StepHero title="Gather Your Documents" subtitle="Upload your Indian tax documents. AI extracts everything automatically." icon={Upload} />

      <div
        className="rounded-[28px] border p-5 mb-5 overflow-hidden relative"
        style={{
          background: "linear-gradient(160deg, rgba(255,255,255,0.92) 0%, rgba(245,240,232,0.94) 100%)",
          borderColor: "rgba(200,169,111,0.16)",
        }}
      >
        <div
          className="absolute inset-0 opacity-[0.04]"
          style={{
            backgroundImage: "radial-gradient(circle at 1px 1px, #C8A96F 1px, transparent 0)",
            backgroundSize: "18px 18px",
          }}
        />

        <div className="relative space-y-5">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.22em]" style={{ color: "#9A6B2F" }}>
                Readiness Snapshot
              </p>
              <p
                className="text-[1.65rem] font-bold mt-2 leading-tight"
                style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
              >
                Start with salary and TDS records, then layer in every deduction proof.
              </p>
              <p className="text-sm mt-2 max-w-[34rem] leading-6" style={{ color: "#6B6259" }}>
                The planner becomes materially better once the core tax pack is in place. Treat this screen like a guided checklist, not a dumping ground.
              </p>
            </div>

            <div
              className="rounded-[24px] px-5 py-4 min-w-[11rem]"
              style={{ background: "linear-gradient(135deg, rgba(200,169,111,0.14) 0%, rgba(44,78,52,0.08) 100%)" }}
            >
              <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: "#9A6B2F" }}>
                Completion
              </p>
              <p className="text-[2rem] font-bold mt-1" style={{ fontFamily: "'Playfair Display', serif", color: uploadedCount === REQUIRED_DOCS.length ? "#2C4E34" : "#C8A96F" }}>
                {Math.round((uploadedCount / REQUIRED_DOCS.length) * 100)}%
              </p>
              <p className="text-xs" style={{ color: "#6B6259" }}>
                {uploadedCount} of {REQUIRED_DOCS.length} document types in vault
              </p>
            </div>
          </div>

          <div className="w-full h-2.5 rounded-full overflow-hidden" style={{ backgroundColor: "#E8E0D4" }}>
            <motion.div
              className="h-full rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${(uploadedCount / REQUIRED_DOCS.length) * 100}%` }}
              transition={{ duration: 0.6, ease: "easeOut" }}
              style={{ background: uploadedCount === REQUIRED_DOCS.length ? "#2C4E34" : "linear-gradient(90deg, #C8A96F 0%, #B85C38 100%)" }}
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            {[
              {
                label: "Uploaded",
                value: `${uploadedCount}`,
                detail: "records already matched to tax types",
                color: "#2C4E34",
              },
              {
                label: "Still Needed",
                value: `${missingCount}`,
                detail: "documents left for complete coverage",
                color: "#B85C38",
              },
              {
                label: "Next Best Upload",
                value: nextMissing?.label || "All set",
                detail: nextMissing ? nextMissing.description : "every priority record is already present",
                color: "#9A6B2F",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-2xl border px-4 py-4"
                style={{ backgroundColor: "#FFFFFF", borderColor: "rgba(200,169,111,0.14)" }}
              >
                <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: "#94897A" }}>
                  {item.label}
                </p>
                <p className="text-lg font-semibold mt-2" style={{ color: item.color }}>
                  {item.value}
                </p>
                <p className="text-[12px] leading-5 mt-1" style={{ color: "#6B6259" }}>
                  {item.detail}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="space-y-4 mb-2">
        {groupedDocs.map((group, groupIndex) => {
          const GroupIcon = group.icon;
          return (
            <div
              key={group.title}
              className="rounded-[26px] border p-4 sm:p-5"
              style={{ backgroundColor: "#FFFDFC", borderColor: "rgba(200,169,111,0.14)" }}
            >
              <div className="flex items-start justify-between gap-4 mb-4">
                <div className="flex items-start gap-3">
                  <div
                    className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0"
                    style={{ backgroundColor: group.bg }}
                  >
                    <GroupIcon className="w-5 h-5" style={{ color: group.accent }} />
                  </div>
                  <div>
                    <p className="text-lg font-semibold" style={{ color: "#1C1917" }}>{group.title}</p>
                    <p className="text-[13px] leading-6 max-w-[34rem]" style={{ color: "#6B6259" }}>{group.subtitle}</p>
                  </div>
                </div>
                <div
                  className="rounded-full px-3 py-1 text-[11px] font-bold shrink-0"
                  style={{ backgroundColor: group.bg, color: group.accent }}
                >
                  {group.complete}/{group.docs.length} done
                </div>
              </div>

              <div className="grid grid-cols-1 gap-2.5">
                {group.docs.map((reqDoc, docIndex) => {
                  const uploaded = docTypeMap.get(reqDoc.type);
                  const Icon = reqDoc.icon;
                  const isPriority = groupIndex === 0 && docIndex < 2;
                  return (
                    <motion.div
                      key={reqDoc.type}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.2, delay: (groupIndex * 0.04) + (docIndex * 0.03) }}
                      className="flex items-center gap-3 rounded-2xl px-4 py-3 transition-all hover:shadow-sm"
                      style={{
                        backgroundColor: uploaded ? "rgba(44,78,52,0.03)" : "#FFFFFF",
                        border: `1px solid ${uploaded ? "rgba(44,78,52,0.14)" : "#E8E0D4"}`,
                      }}
                    >
                      <div
                        className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0"
                        style={{ backgroundColor: uploaded ? "rgba(44,78,52,0.08)" : group.bg }}
                      >
                        <Icon className="w-4.5 h-4.5" style={{ color: uploaded ? "#2C4E34" : group.accent }} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <p className="text-sm font-semibold truncate" style={{ color: "#1C1917" }}>{reqDoc.label}</p>
                          {isPriority && !uploaded && (
                            <span
                              className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.12em]"
                              style={{ backgroundColor: "rgba(200,169,111,0.12)", color: "#9A6B2F" }}
                            >
                              Priority
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] leading-5" style={{ color: "#9A948C" }}>{reqDoc.description}</p>
                      </div>
                      {uploaded ? (
                        <div className="flex items-center gap-2 shrink-0">
                          <span className="text-[11px] font-semibold" style={{ color: "#2C4E34" }}>In vault</span>
                          <CheckCircle2 className="w-5 h-5" style={{ color: "#2C4E34" }} />
                        </div>
                      ) : (
                        <button
                          onClick={onOpenUpload}
                          className="shrink-0 flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-[11px] font-bold transition-all hover:shadow-sm"
                          style={{ backgroundColor: group.bg, color: group.accent, border: `1px solid ${group.accent}33` }}
                        >
                          <Upload className="w-3 h-3" />
                          Upload
                        </button>
                      )}
                    </motion.div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      <div
        className="rounded-2xl border px-4 py-4 mb-2"
        style={{ backgroundColor: "rgba(255,255,255,0.76)", borderColor: "rgba(200,169,111,0.14)" }}
      >
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-2xl flex items-center justify-center shrink-0" style={{ backgroundColor: "rgba(200,169,111,0.12)" }}>
            <Award className="w-4.5 h-4.5" style={{ color: "#C8A96F" }} />
          </div>
          <div>
            <p className="text-sm font-semibold" style={{ color: "#1C1917" }}>Recommended order</p>
            <p className="text-[13px] leading-6 mt-1" style={{ color: "#6B6259" }}>
              Upload Form 16, Form 26AS, and salary slips first. Those three usually unlock the clearest income and TDS picture.
            </p>
          </div>
        </div>
      </div>

      <StepNav onNext={onContinue} nextDisabled={documents.length === 0} showBack={false} />
      {documents.length === 0 && (
        <p className="text-[11px] text-center mt-3" style={{ color: "#9A948C" }}>Upload at least one document to continue</p>
      )}
    </motion.div>
  );
}

// =============================================================================
// STEP 2: AI Extraction
// =============================================================================

function StepExtraction({ documents, onContinue, onBack }: {
  documents: VaultDocument[];
  onContinue: () => void;
  onBack: () => void;
}) {
  const { completed, processing, failed, pct } = useMemo(() => {
    const comp = documents.filter((d) => d.parseStatus === "completed").length;
    const proc = documents.filter((d) => ["pending", "classifying", "extracting", "embedding"].includes(d.parseStatus || "")).length;
    const fail = documents.filter((d) => ["failed", "rejected"].includes(d.parseStatus || "")).length;
    return { completed: comp, processing: proc, failed: fail, total: documents.length, pct: documents.length > 0 ? Math.round((comp / documents.length) * 100) : 0 };
  }, [documents]);

  const allDone = processing === 0;

  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.3 }}>
      <StepHero
        title="Extracting Your Data"
        subtitle={allDone ? "All documents have been processed." : "AI is reading and extracting data from your documents..."}
        icon={Sparkles}
      />

      {/* Circular progress */}
      <div className="flex justify-center mb-6">
        <CircularScore score={pct} size={120} />
      </div>

      {/* Stats */}
      <div className="flex items-center justify-center gap-6 mb-6">
        <div className="flex items-center gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: "#2C4E34" }} />
          <span className="text-xs font-medium" style={{ color: "#4D463A" }}>{completed} extracted</span>
        </div>
        {processing > 0 && (
          <div className="flex items-center gap-1.5">
            <div className="w-2.5 h-2.5 rounded-full animate-pulse" style={{ backgroundColor: "#C8A96F" }} />
            <span className="text-xs font-medium" style={{ color: "#4D463A" }}>{processing} processing</span>
          </div>
        )}
        {failed > 0 && (
          <div className="flex items-center gap-1.5">
            <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: "#DC6B5A" }} />
            <span className="text-xs font-medium" style={{ color: "#DC6B5A" }}>{failed} failed</span>
          </div>
        )}
      </div>

      {/* Document list */}
      <div className="space-y-2 mb-2">
        {documents.map((doc, i) => (
          <motion.div
            key={doc.id}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, delay: i * 0.03 }}
            className="flex items-center gap-3 rounded-xl px-4 py-3"
            style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}
          >
            <div className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: "#F5F0E8" }}>
              <FileText className="w-4 h-4" style={{ color: "#9A948C" }} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold truncate" style={{ color: "#1C1917" }}>{doc.fileName || "Untitled"}</p>
              <p className="text-[10px]" style={{ color: "#9A948C" }}>{doc.documentType?.replace(/_/g, " ") || "Document"}</p>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {doc.parseStatus === "completed" ? (
                <CheckCircle2 className="w-4 h-4" style={{ color: "#2C4E34" }} />
              ) : doc.parseStatus === "failed" || doc.parseStatus === "rejected" ? (
                <XCircle className="w-4 h-4" style={{ color: "#DC6B5A" }} />
              ) : (
                <Loader2 className="w-4 h-4 animate-spin" style={{ color: "#C8A96F" }} />
              )}
              <span className="text-[10px] font-bold uppercase tracking-tight" style={{
                color: doc.parseStatus === "completed" ? "#2C4E34" : doc.parseStatus === "failed" || doc.parseStatus === "rejected" ? "#DC6B5A" : "#C8A96F"
              }}>
                {doc.parseStatus === "completed" ? "Extracted" : doc.parseStatus === "failed" || doc.parseStatus === "rejected" ? "Failed" : doc.parseStatus === "extracting" ? "Extracting..." : "Pending"}
              </span>
            </div>
          </motion.div>
        ))}
      </div>

      <StepNav onBack={onBack} onNext={onContinue} nextLabel={allDone ? "Continue" : "Continue Anyway"} />
    </motion.div>
  );
}

// =============================================================================
// STEP 3: Deductions & Income
// =============================================================================

function StepDeductions({ onContinue, onBack }: { onContinue: () => void; onBack: () => void }) {
  const [loading, setLoading] = useState(true);
  const [incomeData, setIncomeData] = useState<any>(null);
  const [deductionData, setDeductionData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const user = getCurrentUser();
    if (!user?.id) return;
    setLoading(true);
    Promise.allSettled([
      getVaultIntelligence(user.id, "income"),
      getVaultIntelligence(user.id, "deductions"),
    ]).then(([incRes, dedRes]) => {
      if (incRes.status === "fulfilled") setIncomeData(incRes.value);
      if (dedRes.status === "fulfilled") setDeductionData(dedRes.value);
      if (incRes.status === "rejected" && dedRes.status === "rejected") setError("Could not load tax data.");
    }).finally(() => setLoading(false));
  }, []);

  const incomeSources = incomeData?.data?.sources || incomeData?.data?.income_sources || [];
  const totalIncome = incomeData?.data?.total_income || incomeData?.data?.totalIncome || 0;
  const deductions = deductionData?.data?.deductions || [];

  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.3 }}>
      <StepHero title="Your Financial Picture" subtitle="Income breakdown and deduction utilization from your documents." icon={IndianRupee} />

      {loading ? (
        <div className="space-y-3">{[1, 2, 3].map((i) => <CardSkeleton key={i} />)}</div>
      ) : error ? (
        <div className="rounded-xl p-6 text-center" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
          <AlertTriangle className="w-10 h-10 mx-auto mb-3" style={{ color: "#D97706" }} />
          <p className="text-sm font-semibold mb-1" style={{ color: "#1C1917" }}>{error}</p>
          <p className="text-xs" style={{ color: "#9A948C" }}>Upload more documents to see your financial picture.</p>
        </div>
      ) : (
        <>
          {/* Income hero */}
          <div
            className="rounded-2xl p-5 mb-5 relative overflow-hidden"
            style={{
              background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 50%, #A88D4E 100%)",
              boxShadow: "0 4px 16px rgba(200,169,111,0.3)",
            }}
          >
            <div className="absolute inset-0 opacity-[0.06]" style={{ backgroundImage: "radial-gradient(circle at 2px 2px, #fff 1px, transparent 0)", backgroundSize: "14px 14px" }} />
            <div className="relative">
              <p className="text-[10px] font-bold uppercase tracking-widest text-white/70 mb-1">Total Income</p>
              <p className="text-3xl font-bold text-white" style={{ fontFamily: "'Playfair Display', serif" }}>
                {totalIncome > 0 ? `\u20B9${fmtINR(totalIncome)}` : "\u2014"}
              </p>
              {incomeSources.length > 0 && (
                <div className="flex flex-wrap gap-2 mt-3">
                  {incomeSources.slice(0, 4).map((src: any, i: number) => (
                    <span key={i} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[10px] font-bold" style={{ backgroundColor: "rgba(255,255,255,0.2)", color: "white" }}>
                      {src.source || src.category || "Other"}{src.amount ? `: \u20B9${fmtINR(src.amount)}` : ""}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Deductions */}
          <div className="mb-2">
            <p className="text-[10px] font-bold uppercase tracking-widest mb-3 px-0.5" style={{ color: "#4D463A" }}>Tax Deductions</p>
            {deductions.length > 0 ? (
              <div className="space-y-2.5">
                {deductions.map((ded: any, i: number) => (
                  <DeductionBar key={i} label={ded.label || ded.section || "Deduction"} section={ded.section || ""} utilized={ded.utilized || ded.claimed || 0} limit={ded.limit || ded.maximum || 150000} />
                ))}
              </div>
            ) : (
              <div className="rounded-xl p-5 text-center" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
                <p className="text-xs" style={{ color: "#9A948C" }}>No deduction data yet. Upload Form 16, investment proofs, and rent receipts.</p>
              </div>
            )}
          </div>
        </>
      )}

      <StepNav onBack={onBack} onNext={onContinue} />
    </motion.div>
  );
}

// =============================================================================
// STEP 4: Optimization
// =============================================================================

function StepOptimization({ onContinue, onBack, onAskClarityAI }: { onContinue: () => void; onBack: () => void; onAskClarityAI: () => void }) {
  const [loading, setLoading] = useState(true);
  const [deductionData, setDeductionData] = useState<any>(null);

  useEffect(() => {
    const user = getCurrentUser();
    if (!user?.id) return;
    getVaultIntelligence(user.id, "deductions").then(setDeductionData).catch(() => { }).finally(() => setLoading(false));
  }, []);

  const deductions = deductionData?.data?.deductions || [];

  const suggestions = useMemo(() => {
    const items: Array<{ section: string; label: string; current: number; limit: number; gap: number; suggestion: string; icon: typeof PiggyBank }> = [];
    const suggestionMap: Record<string, { suggestion: string; icon: typeof PiggyBank }> = {
      "80C": { suggestion: "Invest in PPF, ELSS, or pay LIC premiums to utilize remaining limit.", icon: PiggyBank },
      "80D": { suggestion: "Consider increasing health insurance coverage for self or parents.", icon: Shield },
      "24(b)": { suggestion: "Home loan interest deduction available up to the limit.", icon: Home },
      "80CCD": { suggestion: "Invest in NPS for additional tax benefit beyond 80C.", icon: TrendingUp },
      "80TTA": { suggestion: "Savings account interest up to the limit is deductible.", icon: Landmark },
    };
    for (const ded of deductions) {
      const utilized = ded.utilized || ded.claimed || 0;
      const limit = ded.limit || ded.maximum || 0;
      const gap = limit - utilized;
      if (gap > 0 && limit > 0) {
        const section = ded.section || "";
        const mapEntry = Object.entries(suggestionMap).find(([key]) => section.includes(key));
        items.push({ section, label: ded.label || section, current: utilized, limit, gap, suggestion: mapEntry?.[1].suggestion || `You can save more under ${section}.`, icon: mapEntry?.[1].icon || PiggyBank });
      }
    }
    if (items.length === 0) {
      items.push({ section: "General", label: "Tax Optimization", current: 0, limit: 0, gap: 0, suggestion: "Upload more documents to get personalized suggestions.", icon: Sparkles });
    }
    return items;
  }, [deductions]);

  const totalSavings = suggestions.reduce((sum, s) => sum + s.gap, 0);

  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.3 }}>
      <StepHero title="Maximize Your Savings" subtitle="Opportunities to reduce your tax liability." icon={Target} />

      {loading ? (
        <div className="space-y-3">{[1, 2].map((i) => <CardSkeleton key={i} />)}</div>
      ) : (
        <>
          {/* Savings banner */}
          {totalSavings > 0 && (
            <div className="rounded-2xl p-5 mb-5 relative overflow-hidden" style={{ background: "linear-gradient(135deg, rgba(44,78,52,0.06), rgba(44,78,52,0.02))", border: "1px solid rgba(44,78,52,0.15)" }}>
              <div className="flex items-center gap-4">
                <div className="w-14 h-14 rounded-xl flex items-center justify-center shrink-0" style={{ backgroundColor: "rgba(44,78,52,0.1)" }}>
                  <Target className="w-7 h-7" style={{ color: "#2C4E34" }} />
                </div>
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "#2C4E34" }}>Potential Savings</p>
                  <p className="text-2xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: "#2C4E34" }}>{`\u20B9${fmtINR(totalSavings)}`}</p>
                  <p className="text-xs" style={{ color: "#4D463A" }}>in unused deduction limits</p>
                </div>
              </div>
            </div>
          )}

          {/* Suggestion cards */}
          <div className="space-y-2.5 mb-5">
            {suggestions.map((s, i) => {
              const Icon = s.icon;
              return (
                <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, delay: i * 0.05 }}
                  className="rounded-xl p-4 transition-all hover:shadow-sm" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4", borderLeft: "3px solid #C8A96F" }}>
                  <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 mt-0.5" style={{ backgroundColor: "#F5F0E8" }}>
                      <Icon className="w-4 h-4" style={{ color: "#C8A96F" }} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between mb-1">
                        <p className="text-sm font-bold" style={{ color: "#1C1917" }}>{s.label}</p>
                        {s.gap > 0 && <span className="text-xs font-bold" style={{ color: "#2C4E34" }}>+{fmtINR(s.gap)}</span>}
                      </div>
                      <p className="text-xs leading-relaxed" style={{ color: "#78716C" }}>{s.suggestion}</p>
                      {s.gap > 0 && <p className="text-[10px] mt-1.5" style={{ color: "#B8B0A4" }}>Current: {fmtINR(s.current)} / Limit: {fmtINR(s.limit)}</p>}
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </div>

          {/* Ask Clarity AI */}
          <button onClick={onAskClarityAI} className="w-full flex items-center justify-center gap-2 rounded-xl p-3.5 mb-2 transition-all hover:shadow-sm"
            style={{ backgroundColor: "rgba(200,169,111,0.08)", border: "1px solid rgba(200,169,111,0.2)", color: "#4D463A" }}>
            <MessageCircle className="w-4 h-4" style={{ color: "#C8A96F" }} />
            <span className="text-xs font-bold">Ask Clarity AI for personalized advice</span>
          </button>
        </>
      )}

      <StepNav onBack={onBack} onNext={onContinue} nextLabel="View Report" />
    </motion.div>
  );
}

// =============================================================================
// STEP 5: Full Report Dashboard
// =============================================================================

function StepReport({ onBack, onAskClarityAI }: { onBack: () => void; onAskClarityAI: () => void }) {
  const [loading, setLoading] = useState(true);
  const [report, setReport] = useState<FullReport | null>(null);
  const [fy, setFy] = useState("2024-25");
  const [fyOpen, setFyOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchReport = useCallback(async () => {
    const user = getCurrentUser();
    if (!user?.id) return;
    setLoading(true);
    setError(null);
    try {
      const raw = (await getVaultIntelligence(user.id, "full-report", fy)) as any;
      setReport((raw.report ?? raw) as FullReport);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load report");
    } finally {
      setLoading(false);
    }
  }, [fy]);

  useEffect(() => { fetchReport(); }, [fetchReport]);

  // Derived data
  const taxReadiness = report?.taxReadiness as Record<string, unknown> | undefined;
  const readinessScore = (taxReadiness?.score as number) ?? 0;
  const uploaded = (taxReadiness?.uploaded ?? taxReadiness?.uploadedDocTypes ?? []) as string[];
  const missingRaw = (taxReadiness?.missingDocuments ?? taxReadiness?.missingDocTypes ?? taxReadiness?.missing ?? []) as any[];
  const missingDocs = missingRaw.map((m: any) => typeof m === "string" ? { type: m, label: m.replace(/_/g, " ") } : m);
  const incomeSources = report?.incomeAggregation?.sources ?? [];
  const totalIncome = report?.incomeAggregation?.totalIncome ?? 0;
  const tdsRecon = report?.tdsReconciliation as Record<string, unknown> | undefined;
  const tdsForm16 = (tdsRecon?.totalForm16 ?? tdsRecon?.form16Tds ?? 0) as number;
  const tdsForm26 = (tdsRecon?.totalForm26as ?? tdsRecon?.form26asTotalTds ?? 0) as number;
  const tdsGap = (tdsRecon?.gap ?? tdsRecon?.discrepancy ?? tdsForm16 - tdsForm26) as number;
  const tdsEntries = (tdsRecon?.entries ?? tdsRecon?.mismatches ?? tdsRecon?.form26asDeductors ?? []) as any[];
  const deductionSummary = report?.deductionSummary as Record<string, unknown> | undefined;
  const deductions = (deductionSummary?.deductions ?? deductionSummary?.deductionItems ?? []) as any[];
  const sectionSummaries: any[] = [];
  if (deductionSummary?.section80C) { const s = deductionSummary.section80C as any; sectionSummaries.push({ section: "80C", label: "Investments & EPF", utilized: s.utilized ?? 0, limit: s.limit ?? 150000 }); }
  if (deductionSummary?.section80D) { const s = deductionSummary.section80D as any; sectionSummaries.push({ section: "80D", label: "Health Insurance", utilized: s.utilized ?? 0, limit: s.limit ?? 25000 }); }
  if (deductionSummary?.section24b) { const s = deductionSummary.section24b as any; sectionSummaries.push({ section: "24(b)", label: "Home Loan Interest", utilized: s.utilized ?? 0, limit: s.limit ?? 200000 }); }
  const mappedDeductions = deductions.length > 0 ? deductions.map((d: any) => ({ section: d.section ?? "", label: d.label ?? d.type ?? "", utilized: d.utilized ?? d.amount ?? 0, limit: d.limit ?? 0 })) : [];
  const effectiveDeductions = sectionSummaries.length > 0 ? sectionSummaries : mappedDeductions.length > 0 ? mappedDeductions : [
    { section: "80C", label: "Investments & EPF", utilized: 0, limit: 150000 },
    { section: "80D", label: "Health Insurance", utilized: 0, limit: 25000 },
    { section: "24(b)", label: "Home Loan Interest", utilized: 0, limit: 200000 },
  ];
  const deadlines = report?.upcomingDeadlines ?? [];
  const effectiveDeadlines = deadlines.length > 0 ? deadlines : [
    { title: "ITR Filing Deadline", date: "2025-07-31", description: "Last date to file ITR without penalty" },
    { title: "Advance Tax - Q1", date: "2025-06-15", description: "First installment (15%)" },
    { title: "Advance Tax - Q2", date: "2025-09-15", description: "Second installment (45% cumulative)" },
    { title: "Advance Tax - Q3", date: "2025-12-15", description: "Third installment (75% cumulative)" },
    { title: "Advance Tax - Q4", date: "2026-03-15", description: "Final installment (100%)" },
  ];

  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.3 }}>
      {/* Header with FY selector */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>Tax Report</h2>
          <p className="text-sm" style={{ color: "#78716C" }}>Complete ITR intelligence dashboard</p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={fetchReport} className="w-8 h-8 rounded-lg flex items-center justify-center transition-all hover:opacity-70" style={{ backgroundColor: "#F5F0E8" }}>
            <RefreshCw className="w-3.5 h-3.5" style={{ color: "#78716C" }} />
          </button>
          <div className="relative">
            <button onClick={() => setFyOpen(!fyOpen)} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition-all" style={{ backgroundColor: "#F5F0E8", color: "#4D463A", border: "1px solid #E8E0D4" }}>
              FY {fy}
              <ChevronDown className={`w-3.5 h-3.5 transition-transform ${fyOpen ? "rotate-180" : ""}`} />
            </button>
            <AnimatePresence>
              {fyOpen && (
                <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }}
                  className="absolute right-0 top-full mt-1 z-50 rounded-xl overflow-hidden" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4", boxShadow: "0 8px 24px rgba(0,0,0,0.12)" }}>
                  {FY_OPTIONS.map((opt) => (
                    <button key={opt} onClick={() => { setFy(opt); setFyOpen(false); }}
                      className={`block w-full px-4 py-2.5 text-xs text-left transition-colors hover:bg-surface-2 ${opt === fy ? "font-bold" : ""}`}
                      style={{ color: opt === fy ? "#C8A96F" : "#4D463A" }}>
                      FY {opt}
                    </button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl p-5 flex items-start gap-3 mb-5" style={{ backgroundColor: "rgba(220,107,90,0.06)", border: "1px solid rgba(220,107,90,0.2)" }}>
          <XCircle className="w-5 h-5 shrink-0 mt-0.5" style={{ color: "#DC6B5A" }} />
          <div className="flex-1"><p className="text-sm font-medium" style={{ color: "#1C1917" }}>Failed to load report</p><p className="text-xs mt-1" style={{ color: "#78716C" }}>{error}</p></div>
        </div>
      )}

      {loading ? (
        <div className="space-y-4">{[1, 2, 3, 4].map((i) => <CardSkeleton key={i} />)}</div>
      ) : (
        <div className="space-y-4">
          {/* Tax Readiness */}
          <GlassCard accent="gold" delay={0}>
            <SectionLabel icon={ShieldCheck} label="Tax Readiness" />
            <div className="flex items-center gap-6">
              <CircularScore score={readinessScore} size={130} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium mb-2" style={{ color: "#1C1917" }}>
                  {readinessScore >= 70 ? "Your ITR is nearly ready to file" : readinessScore >= 40 ? "Upload more documents to improve" : "Upload key tax documents to start"}
                </p>
                <div className="space-y-1.5">
                  {uploaded.length > 0 && (
                    <div className="flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 shrink-0" style={{ color: "#2C4E34" }} />
                      <span className="text-xs" style={{ color: "#78716C" }}>{uploaded.length} doc{uploaded.length !== 1 ? "s" : ""} uploaded</span>
                    </div>
                  )}
                  {missingDocs.length > 0 && (
                    <div className="flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" style={{ color: "#D97706" }} />
                      <span className="text-xs" style={{ color: "#78716C" }}>{missingDocs.length} doc{missingDocs.length !== 1 ? "s" : ""} missing</span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </GlassCard>

          {/* Income */}
          <GlassCard accent="sage" delay={0.1}>
            <SectionLabel icon={IndianRupee} label="Income Summary" />
            {incomeSources.length > 0 ? (
              <>
                <div className="space-y-3 mb-4">
                  {incomeSources.map((src, i) => {
                    const Icon = incomeIcon(src.source || src.category || "");
                    const amt = src.amount ?? 0;
                    const pct = totalIncome > 0 ? (amt / totalIncome) * 100 : 0;
                    return (
                      <motion.div key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 + i * 0.05 }} className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: "rgba(44,78,52,0.06)" }}>
                          <Icon className="w-4 h-4" style={{ color: "#2C4E34" }} />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-xs font-medium truncate" style={{ color: "#1C1917" }}>{src.source || src.category || "Other"}</span>
                            <span className="text-xs font-bold tabular-nums" style={{ color: "#1C1917" }}>{fmtINR(amt)}</span>
                          </div>
                          <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: "#F5F0E8" }}>
                            <motion.div className="h-full rounded-full" initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.6, delay: 0.2 + i * 0.05 }} style={{ backgroundColor: "#2C4E34" }} />
                          </div>
                        </div>
                      </motion.div>
                    );
                  })}
                </div>
                <div className="flex items-center justify-between pt-3" style={{ borderTop: "1px solid #E8E0D4" }}>
                  <span className="text-xs font-medium" style={{ color: "#9A948C" }}>Total Income</span>
                  <span className="text-sm font-bold tabular-nums" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>{fmtINR(totalIncome)}</span>
                </div>
              </>
            ) : (
              <p className="text-xs" style={{ color: "#9A948C" }}>Upload income documents to see breakdown.</p>
            )}
          </GlassCard>

          {/* TDS Reconciliation */}
          <GlassCard accent="gold" delay={0.2}>
            <SectionLabel icon={FileText} label="TDS Reconciliation" />
            {tdsForm16 > 0 || tdsForm26 > 0 ? (
              <>
                <div className="grid grid-cols-3 gap-3 mb-4">
                  {[{ label: "Form 16", value: tdsForm16, bg: "rgba(200,169,111,0.08)" }, { label: "Form 26AS", value: tdsForm26, bg: "rgba(44,78,52,0.06)" }, { label: "Gap", value: tdsGap, bg: Math.abs(tdsGap) > 0 ? "rgba(220,107,90,0.06)" : "rgba(44,78,52,0.06)" }].map((item) => (
                    <div key={item.label} className="rounded-xl p-3 text-center" style={{ backgroundColor: item.bg }}>
                      <p className="text-[10px] mb-1" style={{ color: "#9A948C" }}>{item.label}</p>
                      <p className="text-sm font-bold tabular-nums" style={{ color: item.label === "Gap" && Math.abs(item.value) > 0 ? "#DC6B5A" : "#1C1917" }}>
                        {item.label === "Gap" && item.value === 0 ? "Match" : fmtINR(item.value)}
                      </p>
                    </div>
                  ))}
                </div>
                {tdsEntries.length > 0 && (
                  <div className="space-y-2">
                    {tdsEntries.map((entry: any, i: number) => {
                      const entryGap = entry.gap ?? (entry.form16Amount ?? 0) - (entry.form26asAmount ?? 0);
                      const hasMismatch = Math.abs(entryGap) > 0;
                      return (
                        <div key={i} className="flex items-center justify-between px-3 py-2 rounded-lg" style={{ backgroundColor: "#FAF8F5" }}>
                          <div className="flex items-center gap-2 min-w-0">
                            {hasMismatch ? <AlertTriangle className="w-3.5 h-3.5 shrink-0" style={{ color: "#D97706" }} /> : <CheckCircle2 className="w-3.5 h-3.5 shrink-0" style={{ color: "#2C4E34" }} />}
                            <span className="text-xs truncate" style={{ color: "#1C1917" }}>{entry.source || entry.deductor || `Entry ${i + 1}`}</span>
                          </div>
                          <span className="text-xs font-bold tabular-nums shrink-0" style={{ color: hasMismatch ? "#DC6B5A" : "#2C4E34" }}>
                            {hasMismatch ? `${entryGap > 0 ? "+" : ""}${fmtINR(entryGap)}` : "OK"}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </>
            ) : (
              <p className="text-xs" style={{ color: "#9A948C" }}>Upload Form 16 and Form 26AS to reconcile TDS.</p>
            )}
          </GlassCard>

          {/* Deductions */}
          <GlassCard accent="sage" delay={0.3}>
            <SectionLabel icon={PiggyBank} label="Deductions Tracker" />
            <div className="space-y-2.5">
              {effectiveDeductions.map((d: any, i: number) => (
                <DeductionBar key={i} section={d.section ?? ""} label={d.label ?? ""} utilized={d.utilized ?? 0} limit={d.limit ?? 0} />
              ))}
            </div>
          </GlassCard>

          {/* Deadlines */}
          <GlassCard accent="warn" delay={0.4}>
            <SectionLabel icon={CalendarClock} label="Upcoming Deadlines" />
            <div className="relative">
              <div className="absolute left-[11px] top-2 bottom-2 w-px" style={{ backgroundColor: "#E8E0D4" }} />
              <div className="space-y-4">
                {effectiveDeadlines.map((dl, i) => {
                  const dateObj = dl.date ? new Date(dl.date) : null;
                  const now = new Date();
                  const isPast = dateObj ? dateObj < now : false;
                  const daysLeft = dl.daysLeft ?? (dateObj ? Math.ceil((dateObj.getTime() - now.getTime()) / 86400000) : null);
                  const isUrgent = daysLeft !== null && daysLeft >= 0 && daysLeft <= 30;
                  return (
                    <div key={i} className="flex items-start gap-3 pl-1">
                      <div className="w-[14px] h-[14px] rounded-full border-2 shrink-0 mt-0.5 relative z-10" style={{
                        borderColor: isPast ? "#C8A96F" : isUrgent ? "#D97706" : "#B8B0A4",
                        backgroundColor: isPast ? "rgba(200,169,111,0.15)" : isUrgent ? "rgba(217,119,6,0.15)" : "#FAF8F5",
                      }} />
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-xs font-bold" style={{ color: "#1C1917" }}>{dl.title}</span>
                          {daysLeft !== null && daysLeft >= 0 && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded-md font-bold" style={{
                              backgroundColor: isUrgent ? "rgba(217,119,6,0.1)" : "#F5F0E8",
                              color: isUrgent ? "#D97706" : "#9A948C",
                            }}>
                              {daysLeft === 0 ? "Today" : `${daysLeft}d left`}
                            </span>
                          )}
                          {isPast && <span className="text-[10px] px-1.5 py-0.5 rounded-md font-bold" style={{ backgroundColor: "rgba(200,169,111,0.1)", color: "#C8A96F" }}>Passed</span>}
                        </div>
                        <p className="text-[11px] mt-0.5" style={{ color: "#9A948C" }}>{dl.description}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </GlassCard>

          {/* Missing docs */}
          {missingDocs.length > 0 && (
            <GlassCard accent="red" delay={0.5}>
              <SectionLabel icon={AlertTriangle} label="Missing Documents" />
              <div className="space-y-2">
                {missingDocs.map((doc: any, i: number) => (
                  <div key={i} className="flex items-center justify-between p-3 rounded-xl" style={{ backgroundColor: "#FAF8F5", border: "1px solid #E8E0D4" }}>
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: "rgba(220,107,90,0.08)" }}>
                        <FileText className="w-4 h-4" style={{ color: "#DC6B5A" }} />
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-medium truncate" style={{ color: "#1C1917" }}>{doc.label || doc.type}</p>
                        {doc.reason && <p className="text-[10px] truncate" style={{ color: "#9A948C" }}>{doc.reason}</p>}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </GlassCard>
          )}

          {/* CTAs */}
          <div className="space-y-2.5 pt-2">
            <button onClick={onAskClarityAI} className="w-full flex items-center justify-center gap-2 h-12 rounded-xl text-sm font-bold transition-all hover:shadow-sm"
              style={{ backgroundColor: "rgba(200,169,111,0.08)", color: "#4D463A", border: "1px solid rgba(200,169,111,0.2)" }}>
              <MessageCircle className="w-4 h-4" style={{ color: "#C8A96F" }} />
              Ask Clarity AI about my taxes
            </button>
          </div>

          {/* SEBI Disclaimer — Required by SEBI RA Regulations 2014 */}
          <SEBIDisclaimer variant="banner" className="mt-2" />
        </div>
      )}

      <StepNav onBack={onBack} showBack={true} />
    </motion.div>
  );
}

// =============================================================================
// MAIN COMPONENT
// =============================================================================

export function TaxIntelligence() {
  const navigate = useNavigate();
  const user = getCurrentUser();
  const [vaultUnlocked, setVaultUnlocked] = useState(() => {
    return !!sessionStorage.getItem("clarity_vault_token");
  });

  const [documents, setDocuments] = useState<VaultDocument[]>([]);
  const [docsLoading, setDocsLoading] = useState(true);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);

  // Fetch documents
  useEffect(() => {
    if (!user?.id || !vaultUnlocked) {
      setDocsLoading(false);
      return;
    }
    setDocsLoading(true);
    listDocuments(user.id).then((res) => setDocuments(res.documents || [])).catch(() => { }).finally(() => setDocsLoading(false));
  }, [user?.id, vaultUnlocked]);

  useEffect(() => {
    const handleVaultLocked = () => {
      setVaultUnlocked(false);
      setUploadModalOpen(false);
    };

    window.addEventListener("clarity:vault-locked", handleVaultLocked);
    return () => window.removeEventListener("clarity:vault-locked", handleVaultLocked);
  }, []);

  // Auto-detect starting step
  const autoStep = useMemo((): TaxStep => {
    if (documents.length === 0) return 1;
    const hasProcessing = documents.some((d) => ["pending", "classifying", "extracting", "embedding"].includes(d.parseStatus || ""));
    if (hasProcessing) return 2;
    const hasCompleted = documents.some((d) => d.parseStatus === "completed");
    if (hasCompleted) return 3;
    return 1;
  }, [documents]);

  const [currentStep, setCurrentStep] = useState<TaxStep | null>(null);
  const [completedSteps, setCompletedSteps] = useState<Set<number>>(new Set());

  // Initialize step after docs load
  useEffect(() => {
    if (!docsLoading && currentStep === null) {
      setCurrentStep(autoStep);
      const s = new Set<number>();
      for (let i = 1; i < autoStep; i++) s.add(i);
      setCompletedSteps(s);
    }
  }, [docsLoading, autoStep, currentStep]);

  const goTo = useCallback((step: TaxStep) => {
    setCompletedSteps((cs) => {
      const next = new Set(cs);
      for (let i = 1; i < step; i++) next.add(i);
      return next;
    });
    setCurrentStep(step);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  const goNext = useCallback(() => {
    if (currentStep && currentStep < 5) goTo((currentStep + 1) as TaxStep);
  }, [currentStep, goTo]);

  const goBack = useCallback(() => {
    if (currentStep && currentStep > 1) goTo((currentStep - 1) as TaxStep);
  }, [currentStep, goTo]);

  const handleAskClarityAI = useCallback(() => navigate("/app/ai-chat"), [navigate]);

  // Refresh docs after upload
  const refreshDocs = useCallback(() => {
    if (!user?.id || !vaultUnlocked) return;
    listDocuments(user.id).then((res) => setDocuments(res.documents || [])).catch(() => { });
  }, [user?.id, vaultUnlocked]);

  if (!vaultUnlocked) {
    return (
      <div style={{ color: "#1C1917", backgroundColor: "#FAF8F5" }}>
        <VaultPinGate
          onUnlocked={() => {
            setVaultUnlocked(true);
            setDocsLoading(true);
          }}
        />
      </div>
    );
  }

  if (docsLoading || currentStep === null) {
    return (
      <div className="flex items-center justify-center py-32">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="w-8 h-8 animate-spin" style={{ color: "#C8A96F" }} />
          <p className="text-sm font-medium" style={{ color: "#78716C" }}>Loading your tax planner...</p>
        </div>
      </div>
    );
  }

  return (
    <div className={`pt-2 pb-24 w-full mx-auto ${currentStep === 1 ? "max-w-[760px]" : "max-w-[520px]"}`}>
      <StepperBar currentStep={currentStep} completedSteps={completedSteps} onStepClick={goTo} />

      <AnimatePresence mode="wait">
        <div key={currentStep}>
          {currentStep === 1 && <StepUpload documents={documents} onOpenUpload={() => setUploadModalOpen(true)} onContinue={goNext} />}
          {currentStep === 2 && <StepExtraction documents={documents} onContinue={goNext} onBack={goBack} />}
          {currentStep === 3 && <StepDeductions onContinue={goNext} onBack={goBack} />}
          {currentStep === 4 && <StepOptimization onContinue={goNext} onBack={goBack} onAskClarityAI={handleAskClarityAI} />}
          {currentStep === 5 && <StepReport onBack={goBack} onAskClarityAI={handleAskClarityAI} />}
        </div>
      </AnimatePresence>

      <UploadModal
        isOpen={uploadModalOpen}
        onClose={() => { setUploadModalOpen(false); refreshDocs(); }}
      />
    </div>
  );
}
