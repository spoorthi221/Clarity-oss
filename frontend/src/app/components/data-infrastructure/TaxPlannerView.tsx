import { useState, useEffect, useMemo, useCallback } from 'react';
import { motion } from 'motion/react';
import {
  Upload,
  CheckCircle2,
  Circle,
  ChevronRight,
  ChevronLeft,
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
  ArrowRight,
  Loader2,
  PiggyBank,
  MessageCircle,
  Clock,
  Check,
  XCircle,
  Target,
  RefreshCw,
} from 'lucide-react';
import { getCurrentUser } from '../../../lib/auth';
import { getVaultInsights, getVaultIntelligence } from '../../../lib/api';
import type { VaultDocument } from '../../../lib/api';

// ─── Types ────────────────────────────────────────────────────────────────────

interface TaxPlannerViewProps {
  documents: VaultDocument[];
  onOpenUpload: () => void;
  onNavigateToClarityAI: () => void;
}

type TaxStep = 1 | 2 | 3 | 4 | 5;

interface RequiredDoc {
  type: string;
  label: string;
  icon: typeof FileText;
  priority: number;
  description: string;
}

// ─── Constants ────────────────────────────────────────────────────────────────

const STEPS = [
  { num: 1 as const, label: 'Upload', shortLabel: 'Upload' },
  { num: 2 as const, label: 'Extraction', shortLabel: 'Extract' },
  { num: 3 as const, label: 'Deductions', shortLabel: 'Deductions' },
  { num: 4 as const, label: 'Optimize', shortLabel: 'Optimize' },
  { num: 5 as const, label: 'Summary', shortLabel: 'Summary' },
];

const REQUIRED_DOCS: RequiredDoc[] = [
  { type: 'form_16', label: 'Form 16', icon: Receipt, priority: 1, description: 'Employer TDS certificate' },
  { type: 'form_26as', label: 'Form 26AS', icon: FileText, priority: 2, description: 'Annual TDS statement' },
  { type: 'bank_statement', label: 'Bank Statement', icon: Landmark, priority: 3, description: 'Savings/current account' },
  { type: 'salary_slip', label: 'Salary Slips', icon: IndianRupee, priority: 4, description: 'Monthly payslip' },
  { type: 'investment_proof', label: 'Investment Proofs', icon: TrendingUp, priority: 5, description: '80C — PPF, ELSS, LIC etc.' },
  { type: 'rent_receipt', label: 'Rent Receipts', icon: Home, priority: 6, description: 'HRA exemption proof' },
  { type: 'capital_gains_statement', label: 'Capital Gains', icon: Briefcase, priority: 7, description: 'Equity/MF gains statement' },
  { type: 'home_loan_interest_certificate', label: 'Home Loan Certificate', icon: Home, priority: 8, description: 'Section 24(b) deduction' },
  { type: 'health_insurance', label: 'Health Insurance', icon: Shield, priority: 9, description: 'Section 80D premium receipt' },
  { type: 'form_16a', label: 'Form 16A', icon: Receipt, priority: 10, description: 'TDS on non-salary income' },
];

function fmtINR(n: number) {
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(n);
}

// ─── Stepper Bar ──────────────────────────────────────────────────────────────

function StepperBar({
  currentStep,
  completedSteps,
  onStepClick,
}: {
  currentStep: TaxStep;
  completedSteps: Set<number>;
  onStepClick: (step: TaxStep) => void;
}) {
  return (
    <div className="w-full mb-6">
      {/* Desktop stepper */}
      <div className="hidden sm:flex items-center justify-between relative px-2">
        {/* Connecting line */}
        <div
          className="absolute top-4 left-8 right-8 h-[2px]"
          style={{ backgroundColor: '#E8E0D4' }}
        />
        {STEPS.map((step) => {
          const isActive = currentStep === step.num;
          const isCompleted = completedSteps.has(step.num);
          const isClickable = isCompleted || step.num <= currentStep;

          return (
            <button
              key={step.num}
              onClick={() => isClickable && onStepClick(step.num)}
              className="relative flex flex-col items-center gap-1.5 z-10"
              style={{ cursor: isClickable ? 'pointer' : 'default' }}
              disabled={!isClickable}
            >
              <div
                className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-all duration-200"
                style={{
                  backgroundColor: isCompleted
                    ? '#2C4E34'
                    : isActive
                      ? '#C8A96F'
                      : '#FFFFFF',
                  border: isCompleted || isActive ? 'none' : '2px solid #E8E0D4',
                  color: isCompleted || isActive ? '#FFFFFF' : '#78716C',
                }}
              >
                {isCompleted ? <Check className="w-3.5 h-3.5" /> : step.num}
              </div>
              <span
                className="text-[10px] font-semibold uppercase tracking-wider"
                style={{ color: isActive ? '#C8A96F' : isCompleted ? '#2C4E34' : '#78716C' }}
              >
                {step.label}
              </span>
            </button>
          );
        })}
      </div>

      {/* Mobile stepper — compact pill */}
      <div className="flex sm:hidden items-center gap-1.5 px-1">
        {STEPS.map((step) => {
          const isActive = currentStep === step.num;
          const isCompleted = completedSteps.has(step.num);
          return (
            <div key={step.num} className="flex-1 flex flex-col items-center gap-1">
              <div
                className="w-full h-1.5 rounded-full transition-all duration-300"
                style={{
                  backgroundColor: isCompleted
                    ? '#2C4E34'
                    : isActive
                      ? '#C8A96F'
                      : '#E8E0D4',
                }}
              />
              <span
                className="text-[9px] font-semibold uppercase tracking-wide"
                style={{ color: isActive ? '#C8A96F' : isCompleted ? '#2C4E34' : '#9A948C' }}
              >
                {step.shortLabel}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ─── Step 1: Upload Documents ─────────────────────────────────────────────────

function StepUpload({
  documents,
  onOpenUpload,
  onContinue,
}: {
  documents: VaultDocument[];
  onOpenUpload: () => void;
  onContinue: () => void;
}) {
  const docTypeMap = useMemo(() => {
    const map = new Map<string, VaultDocument>();
    for (const doc of documents) {
      if (doc.documentType && !map.has(doc.documentType)) {
        map.set(doc.documentType, doc);
      }
    }
    return map;
  }, [documents]);

  const uploadedCount = REQUIRED_DOCS.filter((d) => docTypeMap.has(d.type)).length;

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.25 }}
    >
      <div className="text-center mb-5">
        <h2
          className="text-lg font-bold mb-1"
          style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
        >
          Upload Tax Documents
        </h2>
        <p className="text-xs" style={{ color: '#78716C' }}>
          Upload your financial documents. We'll extract everything automatically.
        </p>
      </div>

      {/* Progress indicator */}
      <div
        className="flex items-center justify-between rounded-xl p-3 mb-4"
        style={{ backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}
      >
        <span className="text-xs font-semibold" style={{ color: '#4D463A' }}>
          {uploadedCount} of {REQUIRED_DOCS.length} document types uploaded
        </span>
        <div className="flex items-center gap-1.5">
          <div className="w-24 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: '#E8E0D4' }}>
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{
                width: `${(uploadedCount / REQUIRED_DOCS.length) * 100}%`,
                backgroundColor: uploadedCount === REQUIRED_DOCS.length ? '#2C4E34' : '#C8A96F',
              }}
            />
          </div>
        </div>
      </div>

      {/* Document checklist */}
      <div className="space-y-2 mb-5">
        {REQUIRED_DOCS.map((reqDoc, i) => {
          const uploaded = docTypeMap.get(reqDoc.type);
          const Icon = reqDoc.icon;
          return (
            <motion.div
              key={reqDoc.type}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2, delay: i * 0.03 }}
              className="flex items-center gap-3 rounded-xl px-3.5 py-3"
              style={{
                backgroundColor: '#FFFFFF',
                border: `1px solid ${uploaded ? 'rgba(44,78,52,0.2)' : '#E8E0D4'}`,
                boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
              }}
            >
              <div
                className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0"
                style={{
                  backgroundColor: uploaded ? 'rgba(44,78,52,0.08)' : '#F5F0E8',
                }}
              >
                <Icon className="w-4 h-4" style={{ color: uploaded ? '#2C4E34' : '#78716C' }} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold truncate" style={{ color: '#1C1917' }}>
                  {reqDoc.label}
                </p>
                <p className="text-[11px]" style={{ color: '#78716C' }}>{reqDoc.description}</p>
              </div>
              {uploaded ? (
                <CheckCircle2 className="w-5 h-5 shrink-0" style={{ color: '#2C4E34' }} />
              ) : (
                <button
                  onClick={onOpenUpload}
                  className="shrink-0 flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold transition-all hover:opacity-80"
                  style={{
                    backgroundColor: '#F5F0E8',
                    color: '#C8A96F',
                    border: '1px solid rgba(200,169,111,0.3)',
                  }}
                >
                  <Upload className="w-3 h-3" />
                  Upload
                </button>
              )}
            </motion.div>
          );
        })}
      </div>

      {/* Continue button */}
      <div className="flex items-center gap-3">
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={onContinue}
          disabled={documents.length === 0}
          className="flex-1 flex items-center justify-center gap-2 h-11 rounded-xl text-sm font-semibold text-white transition-all disabled:opacity-40"
          style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
        >
          Continue
          <ChevronRight className="w-4 h-4" />
        </motion.button>
      </div>
      {documents.length === 0 && (
        <p className="text-[11px] text-center mt-2" style={{ color: '#78716C' }}>
          Upload at least one document to continue
        </p>
      )}
    </motion.div>
  );
}

// ─── Step 2: AI Extraction Status ─────────────────────────────────────────────

function StepExtraction({
  documents,
  onContinue,
  onBack,
}: {
  documents: VaultDocument[];
  onContinue: () => void;
  onBack: () => void;
}) {
  const { completed, processing, failed, total, pct } = useMemo(() => {
    const comp = documents.filter((d) => d.parseStatus === 'completed').length;
    const proc = documents.filter((d) =>
      ['pending', 'classifying', 'extracting', 'embedding'].includes(d.parseStatus || '')
    ).length;
    const fail = documents.filter((d) => ['failed', 'rejected'].includes(d.parseStatus || '')).length;
    return {
      completed: comp,
      processing: proc,
      failed: fail,
      total: documents.length,
      pct: documents.length > 0 ? Math.round((comp / documents.length) * 100) : 0,
    };
  }, [documents]);

  const allDone = processing === 0;

  const statusColor = (status?: string) => {
    if (status === 'completed') return '#2C4E34';
    if (status === 'failed' || status === 'rejected') return '#93000A';
    return '#C8A96F';
  };

  const statusLabel = (status?: string) => {
    if (status === 'completed') return 'Extracted';
    if (status === 'failed' || status === 'rejected') return 'Failed';
    if (status === 'extracting') return 'Extracting...';
    if (status === 'classifying') return 'Classifying...';
    return 'Pending';
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.25 }}
    >
      <div className="text-center mb-5">
        <h2
          className="text-lg font-bold mb-1"
          style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
        >
          AI Extraction
        </h2>
        <p className="text-xs" style={{ color: '#78716C' }}>
          {allDone
            ? 'All documents have been processed.'
            : 'Our AI is extracting data from your documents...'}
        </p>
      </div>

      {/* Overall progress */}
      <div
        className="rounded-xl p-4 mb-4"
        style={{ backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}
      >
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-bold uppercase tracking-wider" style={{ color: '#4D463A' }}>
            Progress
          </span>
          <span
            className="text-sm font-bold"
            style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
          >
            {pct}%
          </span>
        </div>
        <div className="w-full h-2 rounded-full overflow-hidden" style={{ backgroundColor: '#E8E0D4' }}>
          <motion.div
            className="h-full rounded-full"
            initial={{ width: 0 }}
            animate={{ width: `${pct}%` }}
            transition={{ duration: 0.6, ease: 'easeOut' }}
            style={{ backgroundColor: pct === 100 ? '#2C4E34' : '#C8A96F' }}
          />
        </div>
        <div className="flex items-center gap-4 mt-2.5 text-[11px] font-medium" style={{ color: '#78716C' }}>
          <span>{completed} extracted</span>
          {processing > 0 && <span>{processing} processing</span>}
          {failed > 0 && <span style={{ color: '#93000A' }}>{failed} failed</span>}
        </div>
      </div>

      {/* Document list */}
      <div className="space-y-2 mb-5">
        {documents.map((doc, i) => (
          <motion.div
            key={doc.id}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, delay: i * 0.03 }}
            className="flex items-center gap-3 rounded-xl px-3.5 py-2.5"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #E8E0D4',
              boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
            }}
          >
            <div
              className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
              style={{ backgroundColor: '#F5F0E8' }}
            >
              <FileText className="w-3.5 h-3.5" style={{ color: '#78716C' }} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold truncate" style={{ color: '#1C1917' }}>
                {doc.fileName || 'Untitled'}
              </p>
              <p className="text-[10px]" style={{ color: '#78716C' }}>
                {doc.documentType?.replace(/_/g, ' ') || 'Document'}
              </p>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {doc.parseStatus === 'completed' ? (
                <CheckCircle2 className="w-4 h-4" style={{ color: '#2C4E34' }} />
              ) : doc.parseStatus === 'failed' || doc.parseStatus === 'rejected' ? (
                <XCircle className="w-4 h-4" style={{ color: '#93000A' }} />
              ) : (
                <Loader2 className="w-4 h-4 animate-spin" style={{ color: '#C8A96F' }} />
              )}
              <span
                className="text-[10px] font-semibold uppercase tracking-tight"
                style={{ color: statusColor(doc.parseStatus) }}
              >
                {statusLabel(doc.parseStatus)}
              </span>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Navigation */}
      <div className="flex items-center gap-3">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 h-11 px-4 rounded-xl text-sm font-semibold transition-all hover:opacity-80"
          style={{ backgroundColor: '#F5F0E8', color: '#4D463A', border: '1px solid #E8E0D4' }}
        >
          <ChevronLeft className="w-4 h-4" />
          Back
        </button>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={onContinue}
          className="flex-1 flex items-center justify-center gap-2 h-11 rounded-xl text-sm font-semibold text-white transition-all"
          style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
        >
          {allDone ? 'Continue' : 'Continue Anyway'}
          <ChevronRight className="w-4 h-4" />
        </motion.button>
      </div>
    </motion.div>
  );
}

// ─── Step 3: Deductions & Income ──────────────────────────────────────────────

function DeductionBar({
  label,
  section,
  utilized,
  limit,
}: {
  label: string;
  section: string;
  utilized: number;
  limit: number;
}) {
  const pct = limit > 0 ? Math.min((utilized / limit) * 100, 100) : 0;
  const color = pct >= 90 ? '#2C4E34' : pct >= 40 ? '#D97706' : '#DC6B5A';

  return (
    <div
      className="rounded-xl p-3.5"
      style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4', boxShadow: '0 1px 3px rgba(0,0,0,0.04)' }}
    >
      <div className="flex items-center justify-between mb-1.5">
        <div>
          <p className="text-sm font-semibold" style={{ color: '#1C1917' }}>{label}</p>
          <p className="text-[10px] font-medium" style={{ color: '#78716C' }}>{section}</p>
        </div>
        <p className="text-sm font-bold" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
          {fmtINR(utilized)} <span className="text-[10px] font-normal" style={{ color: '#78716C' }}>/ {fmtINR(limit)}</span>
        </p>
      </div>
      <div className="w-full h-2 rounded-full overflow-hidden" style={{ backgroundColor: '#F5F0E8' }}>
        <motion.div
          className="h-full rounded-full"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.5, ease: 'easeOut' }}
          style={{ backgroundColor: color }}
        />
      </div>
      <p className="text-[10px] font-medium mt-1" style={{ color }}>
        {pct >= 90 ? 'Fully utilized' : pct >= 40 ? 'Partially utilized' : 'Room to save more'}
      </p>
    </div>
  );
}

function StepDeductions({
  onContinue,
  onBack,
}: {
  onContinue: () => void;
  onBack: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [incomeData, setIncomeData] = useState<any>(null);
  const [deductionData, setDeductionData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      const user = getCurrentUser();
      if (!user?.id) return;
      setLoading(true);
      try {
        const [incomeRes, dedRes] = await Promise.allSettled([
          getVaultIntelligence(user.id, 'income'),
          getVaultIntelligence(user.id, 'deductions'),
        ]);
        if (incomeRes.status === 'fulfilled') setIncomeData(incomeRes.value);
        if (dedRes.status === 'fulfilled') setDeductionData(dedRes.value);
        if (incomeRes.status === 'rejected' && dedRes.status === 'rejected') {
          setError('Could not load tax data. Please try again.');
        }
      } catch {
        setError('Failed to fetch tax data.');
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const incomeSources = incomeData?.data?.sources || incomeData?.data?.income_sources || [];
  const totalIncome = incomeData?.data?.total_income || incomeData?.data?.totalIncome || 0;
  const deductions = deductionData?.data?.deductions || [];

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.25 }}
    >
      <div className="text-center mb-5">
        <h2
          className="text-lg font-bold mb-1"
          style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
        >
          Deductions & Income
        </h2>
        <p className="text-xs" style={{ color: '#78716C' }}>
          Here's what we extracted from your documents.
        </p>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="rounded-xl p-4" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <div className="h-4 w-32 rounded shimmer mb-2" style={{ backgroundColor: '#F5F0E8' }} />
              <div className="h-3 w-20 rounded shimmer" style={{ backgroundColor: '#F5F0E8' }} />
            </div>
          ))}
        </div>
      ) : error ? (
        <div
          className="rounded-xl p-5 text-center mb-5"
          style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
        >
          <AlertTriangle className="w-8 h-8 mx-auto mb-2" style={{ color: '#D97706' }} />
          <p className="text-sm font-semibold mb-1" style={{ color: '#1C1917' }}>{error}</p>
          <p className="text-xs" style={{ color: '#78716C' }}>
            Upload more documents to see your deductions and income breakdown.
          </p>
        </div>
      ) : (
        <>
          {/* Income card */}
          <div
            className="rounded-xl p-4 mb-4 relative overflow-hidden"
            style={{
              backgroundColor: '#F5F0E8',
              borderBottom: '4px solid #C8A96F',
              backgroundImage: 'radial-gradient(circle at 2px 2px, rgba(200,169,110,0.06) 1px, transparent 0)',
              backgroundSize: '12px 12px',
            }}
          >
            <p className="text-[10px] font-bold uppercase tracking-wider mb-1" style={{ color: '#78716C' }}>
              Total Income
            </p>
            <p className="text-2xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
              {totalIncome > 0 ? `${fmtINR(totalIncome)}` : '—'}
            </p>
            {incomeSources.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-2.5">
                {incomeSources.slice(0, 4).map((src: any, i: number) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold"
                    style={{ backgroundColor: 'rgba(200,169,111,0.15)', color: '#4D463A' }}
                  >
                    {src.source || src.category || 'Other'}
                    {src.amount ? `: ${fmtINR(src.amount)}` : ''}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Deductions */}
          <div className="mb-5">
            <p
              className="text-[10px] font-bold uppercase tracking-wider mb-2.5 px-0.5"
              style={{ color: '#4D463A' }}
            >
              Tax Deductions
            </p>
            {deductions.length > 0 ? (
              <div className="space-y-2.5">
                {deductions.map((ded: any, i: number) => (
                  <DeductionBar
                    key={i}
                    label={ded.label || ded.section || 'Deduction'}
                    section={ded.section || ''}
                    utilized={ded.utilized || ded.claimed || 0}
                    limit={ded.limit || ded.maximum || 150000}
                  />
                ))}
              </div>
            ) : (
              <div
                className="rounded-xl p-4 text-center"
                style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
              >
                <p className="text-xs" style={{ color: '#78716C' }}>
                  No deduction data found yet. Upload Form 16, investment proofs, and rent receipts.
                </p>
              </div>
            )}
          </div>
        </>
      )}

      {/* Navigation */}
      <div className="flex items-center gap-3">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 h-11 px-4 rounded-xl text-sm font-semibold transition-all hover:opacity-80"
          style={{ backgroundColor: '#F5F0E8', color: '#4D463A', border: '1px solid #E8E0D4' }}
        >
          <ChevronLeft className="w-4 h-4" />
          Back
        </button>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={onContinue}
          className="flex-1 flex items-center justify-center gap-2 h-11 rounded-xl text-sm font-semibold text-white transition-all"
          style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
        >
          Continue
          <ChevronRight className="w-4 h-4" />
        </motion.button>
      </div>
    </motion.div>
  );
}

// ─── Step 4: Optimization Suggestions ─────────────────────────────────────────

function StepOptimization({
  onContinue,
  onBack,
  onNavigateToClarityAI,
}: {
  onContinue: () => void;
  onBack: () => void;
  onNavigateToClarityAI: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [deductionData, setDeductionData] = useState<any>(null);

  useEffect(() => {
    const fetchData = async () => {
      const user = getCurrentUser();
      if (!user?.id) return;
      try {
        const res = await getVaultIntelligence(user.id, 'deductions');
        setDeductionData(res);
      } catch {
        // ignore
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const deductions = deductionData?.data?.deductions || [];

  // Generate suggestions from deduction gaps
  const suggestions = useMemo(() => {
    const items: Array<{
      section: string;
      label: string;
      current: number;
      limit: number;
      gap: number;
      suggestion: string;
      icon: typeof PiggyBank;
    }> = [];

    const suggestionMap: Record<string, { suggestion: string; icon: typeof PiggyBank }> = {
      '80C': { suggestion: 'Invest in PPF, ELSS, or pay LIC premiums to utilize remaining limit.', icon: PiggyBank },
      '80D': { suggestion: 'Consider increasing health insurance coverage for self or parents.', icon: Shield },
      '24(b)': { suggestion: 'Home loan interest deduction available up to the limit.', icon: Home },
      '80CCD': { suggestion: 'Invest in NPS for additional tax benefit beyond 80C.', icon: TrendingUp },
      '80TTA': { suggestion: 'Savings account interest up to the limit is deductible.', icon: Landmark },
    };

    for (const ded of deductions) {
      const utilized = ded.utilized || ded.claimed || 0;
      const limit = ded.limit || ded.maximum || 0;
      const gap = limit - utilized;
      if (gap > 0 && limit > 0) {
        const section = ded.section || '';
        const mapEntry = Object.entries(suggestionMap).find(([key]) => section.includes(key));
        items.push({
          section,
          label: ded.label || section,
          current: utilized,
          limit,
          gap,
          suggestion: mapEntry?.[1].suggestion || `You can save more under ${section}.`,
          icon: mapEntry?.[1].icon || PiggyBank,
        });
      }
    }

    // Always show at least one general suggestion if no gaps found
    if (items.length === 0) {
      items.push({
        section: 'General',
        label: 'Tax Optimization',
        current: 0,
        limit: 0,
        gap: 0,
        suggestion: 'Upload more documents to get personalized optimization suggestions.',
        icon: Sparkles,
      });
    }

    return items;
  }, [deductions]);

  const totalSavings = suggestions.reduce((sum, s) => sum + s.gap, 0);

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.25 }}
    >
      <div className="text-center mb-5">
        <h2
          className="text-lg font-bold mb-1"
          style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
        >
          Optimization Suggestions
        </h2>
        <p className="text-xs" style={{ color: '#78716C' }}>
          Maximize your deductions and reduce tax liability.
        </p>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2].map((i) => (
            <div key={i} className="rounded-xl p-4" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <div className="h-4 w-40 rounded shimmer mb-2" style={{ backgroundColor: '#F5F0E8' }} />
              <div className="h-3 w-full rounded shimmer" style={{ backgroundColor: '#F5F0E8' }} />
            </div>
          ))}
        </div>
      ) : (
        <>
          {/* Potential savings banner */}
          {totalSavings > 0 && (
            <div
              className="rounded-xl p-4 mb-4 relative overflow-hidden"
              style={{ backgroundColor: 'rgba(44,78,52,0.06)', border: '1px solid rgba(44,78,52,0.15)' }}
            >
              <div className="flex items-center gap-3">
                <div
                  className="w-10 h-10 rounded-full flex items-center justify-center shrink-0"
                  style={{ backgroundColor: 'rgba(44,78,52,0.1)' }}
                >
                  <Target className="w-5 h-5" style={{ color: '#2C4E34' }} />
                </div>
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-wider" style={{ color: '#2C4E34' }}>
                    Potential Savings
                  </p>
                  <p className="text-xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: '#2C4E34' }}>
                    {fmtINR(totalSavings)}
                  </p>
                  <p className="text-[11px]" style={{ color: '#4D463A' }}>
                    in unused deduction limits
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Suggestion cards */}
          <div className="space-y-2.5 mb-5">
            {suggestions.map((s, i) => {
              const Icon = s.icon;
              return (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.2, delay: i * 0.05 }}
                  className="rounded-xl p-3.5"
                  style={{
                    backgroundColor: '#FFFFFF',
                    border: '1px solid #E8E0D4',
                    boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
                  }}
                >
                  <div className="flex items-start gap-3">
                    <div
                      className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
                      style={{ backgroundColor: '#F5F0E8' }}
                    >
                      <Icon className="w-4 h-4" style={{ color: '#C8A96F' }} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between mb-1">
                        <p className="text-sm font-semibold" style={{ color: '#1C1917' }}>{s.label}</p>
                        {s.gap > 0 && (
                          <span className="text-xs font-bold" style={{ color: '#2C4E34' }}>
                            +{fmtINR(s.gap)}
                          </span>
                        )}
                      </div>
                      <p className="text-xs leading-relaxed" style={{ color: '#78716C' }}>
                        {s.suggestion}
                      </p>
                      {s.gap > 0 && (
                        <p className="text-[10px] mt-1" style={{ color: '#9A948C' }}>
                          Current: {fmtINR(s.current)} / Limit: {fmtINR(s.limit)}
                        </p>
                      )}
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </div>

          {/* Ask Clarity AI */}
          <button
            onClick={onNavigateToClarityAI}
            className="w-full flex items-center justify-center gap-2 rounded-xl p-3 mb-4 transition-all hover:opacity-80"
            style={{ backgroundColor: '#F5F0E8', border: '1px solid rgba(200,169,111,0.3)', color: '#4D463A' }}
          >
            <MessageCircle className="w-4 h-4" style={{ color: '#C8A96F' }} />
            <span className="text-xs font-semibold">Ask Clarity AI about these suggestions</span>
          </button>
        </>
      )}

      {/* Navigation */}
      <div className="flex items-center gap-3">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 h-11 px-4 rounded-xl text-sm font-semibold transition-all hover:opacity-80"
          style={{ backgroundColor: '#F5F0E8', color: '#4D463A', border: '1px solid #E8E0D4' }}
        >
          <ChevronLeft className="w-4 h-4" />
          Back
        </button>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={onContinue}
          className="flex-1 flex items-center justify-center gap-2 h-11 rounded-xl text-sm font-semibold text-white transition-all"
          style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
        >
          View Summary
          <ChevronRight className="w-4 h-4" />
        </motion.button>
      </div>
    </motion.div>
  );
}

// ─── Step 5: Summary ──────────────────────────────────────────────────────────

function CircularScore({ score, size = 100 }: { score: number; size?: number }) {
  const radius = (size - 12) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const color = score >= 80 ? '#2C4E34' : score >= 50 ? '#D97706' : '#DC6B5A';

  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="#E8E0D4" strokeWidth={6} />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={6}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: offset }}
          transition={{ duration: 1, ease: 'easeOut' }}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span
          className="text-xl font-bold"
          style={{ fontFamily: "'Playfair Display', serif", color }}
        >
          {score}
        </span>
        <span className="text-[9px] font-semibold uppercase tracking-wider" style={{ color: '#78716C' }}>
          Score
        </span>
      </div>
    </div>
  );
}

function StepSummary({
  onBack,
  onNavigateToClarityAI,
}: {
  onBack: () => void;
  onNavigateToClarityAI: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [reportData, setReportData] = useState<any>(null);
  const [insightsData, setInsightsData] = useState<any>(null);

  useEffect(() => {
    const fetchData = async () => {
      const user = getCurrentUser();
      if (!user?.id) return;
      try {
        const [reportRes, insightsRes] = await Promise.allSettled([
          getVaultIntelligence(user.id, 'full-report'),
          getVaultInsights(user.id),
        ]);
        if (reportRes.status === 'fulfilled') setReportData(reportRes.value);
        if (insightsRes.status === 'fulfilled') setInsightsData(insightsRes.value);
      } catch {
        // ignore
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const taxScore = insightsData?.insights?.tax_readiness?.score
    || insightsData?.insights?.taxReadiness?.score
    || reportData?.data?.tax_readiness_score
    || 0;

  const tdsStatus = reportData?.data?.tds_reconciliation?.status || reportData?.data?.tdsReconciliation?.status || 'unknown';
  const missingDocs = reportData?.data?.missing_documents || reportData?.data?.missingDocuments || [];
  const totalIncome = reportData?.data?.total_income || reportData?.data?.totalIncome || 0;
  const totalDeductions = reportData?.data?.total_deductions || reportData?.data?.totalDeductions || 0;

  const checklistItems = [
    { label: 'Documents uploaded', done: true },
    { label: 'Data extracted by AI', done: true },
    { label: 'Income sources identified', done: totalIncome > 0 },
    { label: 'Deductions mapped', done: totalDeductions > 0 },
    { label: 'TDS reconciled', done: tdsStatus === 'matched' || tdsStatus === 'reconciled' },
    { label: 'All required docs present', done: missingDocs.length === 0 },
  ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.25 }}
    >
      <div className="text-center mb-5">
        <h2
          className="text-lg font-bold mb-1"
          style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
        >
          Tax Summary
        </h2>
        <p className="text-xs" style={{ color: '#78716C' }}>
          Your tax filing readiness at a glance.
        </p>
      </div>

      {loading ? (
        <div className="flex flex-col items-center py-8">
          <Loader2 className="w-8 h-8 animate-spin mb-3" style={{ color: '#C8A96F' }} />
          <p className="text-xs" style={{ color: '#78716C' }}>Generating your tax summary...</p>
        </div>
      ) : (
        <>
          {/* Score + key numbers */}
          <div
            className="rounded-xl p-5 mb-4 flex items-center gap-5 relative overflow-hidden"
            style={{
              backgroundColor: '#F5F0E8',
              borderBottom: '4px solid #C8A96F',
              backgroundImage: 'radial-gradient(circle at 2px 2px, rgba(200,169,110,0.06) 1px, transparent 0)',
              backgroundSize: '12px 12px',
            }}
          >
            <CircularScore score={Math.round(taxScore)} />
            <div className="flex-1 min-w-0">
              <p className="text-[10px] font-bold uppercase tracking-wider mb-2" style={{ color: '#78716C' }}>
                Tax Readiness
              </p>
              <div className="space-y-1.5">
                {totalIncome > 0 && (
                  <div className="flex items-center justify-between">
                    <span className="text-xs" style={{ color: '#78716C' }}>Total Income</span>
                    <span className="text-xs font-bold" style={{ color: '#1C1917' }}>{fmtINR(totalIncome)}</span>
                  </div>
                )}
                {totalDeductions > 0 && (
                  <div className="flex items-center justify-between">
                    <span className="text-xs" style={{ color: '#78716C' }}>Total Deductions</span>
                    <span className="text-xs font-bold" style={{ color: '#2C4E34' }}>{fmtINR(totalDeductions)}</span>
                  </div>
                )}
                <div className="flex items-center justify-between">
                  <span className="text-xs" style={{ color: '#78716C' }}>TDS Status</span>
                  <span
                    className="text-xs font-bold capitalize"
                    style={{ color: tdsStatus === 'matched' || tdsStatus === 'reconciled' ? '#2C4E34' : '#D97706' }}
                  >
                    {tdsStatus === 'unknown' ? 'Pending' : tdsStatus}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Filing checklist */}
          <div className="mb-4">
            <p
              className="text-[10px] font-bold uppercase tracking-wider mb-2.5 px-0.5"
              style={{ color: '#4D463A' }}
            >
              Filing Checklist
            </p>
            <div
              className="rounded-xl overflow-hidden"
              style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
            >
              {checklistItems.map((item, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 px-3.5 py-2.5"
                  style={{ borderBottom: i < checklistItems.length - 1 ? '1px solid #F5F0E8' : undefined }}
                >
                  {item.done ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0" style={{ color: '#2C4E34' }} />
                  ) : (
                    <Circle className="w-4 h-4 shrink-0" style={{ color: '#E8E0D4' }} />
                  )}
                  <span
                    className="text-xs font-medium"
                    style={{ color: item.done ? '#1C1917' : '#9A948C' }}
                  >
                    {item.label}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Missing docs warning */}
          {missingDocs.length > 0 && (
            <div
              className="rounded-xl p-3.5 mb-4"
              style={{ backgroundColor: 'rgba(217,119,6,0.06)', border: '1px solid rgba(217,119,6,0.2)' }}
            >
              <div className="flex items-center gap-2 mb-2">
                <AlertTriangle className="w-4 h-4" style={{ color: '#D97706' }} />
                <p className="text-xs font-semibold" style={{ color: '#D97706' }}>
                  {missingDocs.length} document{missingDocs.length !== 1 ? 's' : ''} still needed
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {missingDocs.slice(0, 5).map((doc: any, i: number) => (
                  <span
                    key={i}
                    className="inline-flex px-2 py-0.5 rounded text-[10px] font-medium"
                    style={{ backgroundColor: 'rgba(217,119,6,0.1)', color: '#92400E' }}
                  >
                    {doc.label || doc.type?.replace(/_/g, ' ') || 'Document'}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Action buttons */}
          <div className="space-y-2.5">
            <a
              href="/app/tax-intelligence"
              className="w-full flex items-center justify-center gap-2 h-11 rounded-xl text-sm font-semibold text-white transition-all hover:opacity-90"
              style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
            >
              View Full Report
              <ArrowRight className="w-4 h-4" />
            </a>
            <button
              onClick={onNavigateToClarityAI}
              className="w-full flex items-center justify-center gap-2 h-11 rounded-xl text-sm font-semibold transition-all hover:opacity-80"
              style={{ backgroundColor: '#F5F0E8', color: '#4D463A', border: '1px solid #E8E0D4' }}
            >
              <MessageCircle className="w-4 h-4" style={{ color: '#C8A96F' }} />
              Ask Clarity AI about my taxes
            </button>
          </div>
        </>
      )}

      {/* Back button */}
      <div className="flex items-center gap-3 mt-4">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 h-11 px-4 rounded-xl text-sm font-semibold transition-all hover:opacity-80"
          style={{ backgroundColor: '#F5F0E8', color: '#4D463A', border: '1px solid #E8E0D4' }}
        >
          <ChevronLeft className="w-4 h-4" />
          Back
        </button>
      </div>
    </motion.div>
  );
}

// ─── Main TaxPlannerView ──────────────────────────────────────────────────────

export function TaxPlannerView({ documents, onOpenUpload, onNavigateToClarityAI }: TaxPlannerViewProps) {
  // Auto-detect step based on vault state
  const autoStep = useMemo((): TaxStep => {
    if (documents.length === 0) return 1;
    const hasProcessing = documents.some((d) =>
      ['pending', 'classifying', 'extracting', 'embedding'].includes(d.parseStatus || '')
    );
    if (hasProcessing) return 2;
    const hasCompleted = documents.some((d) => d.parseStatus === 'completed');
    if (hasCompleted) return 3;
    return 1;
  }, [documents]);

  const [currentStep, setCurrentStep] = useState<TaxStep>(autoStep);
  const [completedSteps, setCompletedSteps] = useState<Set<number>>(() => {
    const s = new Set<number>();
    if (autoStep > 1) s.add(1);
    if (autoStep > 2) s.add(2);
    return s;
  });

  const goTo = useCallback((step: TaxStep) => {
    // Mark all steps before target as completed
    setCompletedSteps((cs) => {
      const next = new Set(cs);
      for (let i = 1; i < step; i++) next.add(i);
      return next;
    });
    setCurrentStep(step);
    window.scrollTo(0, 0);
  }, []);

  const goNext = useCallback(() => {
    if (currentStep < 5) goTo((currentStep + 1) as TaxStep);
  }, [currentStep, goTo]);

  const goBack = useCallback(() => {
    if (currentStep > 1) goTo((currentStep - 1) as TaxStep);
  }, [currentStep, goTo]);

  return (
    <div className="pt-2 px-4 pb-24 w-full max-w-[460px] mx-auto">
      <StepperBar
        currentStep={currentStep}
        completedSteps={completedSteps}
        onStepClick={goTo}
      />

      <div key={currentStep}>
        {currentStep === 1 && (
          <StepUpload
            documents={documents}
            onOpenUpload={onOpenUpload}
            onContinue={goNext}
          />
        )}
        {currentStep === 2 && (
          <StepExtraction
            documents={documents}
            onContinue={goNext}
            onBack={goBack}
          />
        )}
        {currentStep === 3 && (
          <StepDeductions
            onContinue={goNext}
            onBack={goBack}
          />
        )}
        {currentStep === 4 && (
          <StepOptimization
            onContinue={goNext}
            onBack={goBack}
            onNavigateToClarityAI={onNavigateToClarityAI}
          />
        )}
        {currentStep === 5 && (
          <StepSummary
            onBack={goBack}
            onNavigateToClarityAI={onNavigateToClarityAI}
          />
        )}
      </div>
    </div>
  );
}
