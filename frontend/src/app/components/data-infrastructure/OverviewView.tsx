import { useMemo } from 'react';
import { useNavigate } from 'react-router';
import { motion } from 'motion/react';
import {
    FileText,
    FolderOpen,
    CheckCircle2,
    Clock,
    Upload,
    ChevronRight,
    Landmark,
    TrendingUp,
    Receipt,
    Shield,
    CreditCard,
    FileSpreadsheet,
    Briefcase,
    Heart,
    Home,
    IndianRupee,
    Lock,
    ArrowRight,
    BarChart3,
} from 'lucide-react';
import type { VaultStats, VaultCollection, VaultDocument } from '../../../lib/api';

interface NetWorthData {
  netWorth: number;
  totalAssets: number;
  totalLiabilities: number;
  bankBalances: number;
  mutualFunds: number;
  stocks: number;
  fixedDeposits: number;
  otherAssets: number;
}

interface OverviewViewProps {
    onNavigateToCollections: () => void;
    onOpenUpload?: () => void;
    stats: VaultStats | null;
    collections: VaultCollection[];
    documents: VaultDocument[];
    netWorth?: NetWorthData | null;
}

function fmtINR(n: number) {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(n);
}

function fmtINRCompact(n: number) {
  if (n >= 10000000) return `${(n / 10000000).toFixed(2)} Cr`;
  if (n >= 100000) return `${(n / 100000).toFixed(1)}L`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return fmtINR(n);
}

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

const COLLECTION_ICONS: Record<string, typeof FileText> = {
    banking: Landmark,
    'bank statement': Landmark,
    investments: TrendingUp,
    portfolio: TrendingUp,
    tax: Receipt,
    'tax documents': Receipt,
    insurance: Shield,
    identity: CreditCard,
    'identity & kyc': CreditCard,
    'loans & emis': Home,
    loans: Home,
};

/* Category border colors — bold left-border per collection (matches CollectionsView Stitch) */
const COLLECTION_BORDER_COLORS: Record<string, string> = {
    banking: '#3B82F6',
    'bank statement': '#3B82F6',
    investments: '#16A34A',
    portfolio: '#16A34A',
    tax: '#F59E0B',
    'tax documents': '#F59E0B',
    insurance: '#8B6FB0',
    identity: '#8C8279',
    'identity & kyc': '#8C8279',
    'loans & emis': '#B85C38',
    loans: '#B85C38',
};

const COLLECTION_ICON_COLORS: Record<string, { bg: string; fg: string }> = {
    banking: { bg: 'rgba(59,130,246,0.08)', fg: '#2563EB' },
    'bank statement': { bg: 'rgba(59,130,246,0.08)', fg: '#2563EB' },
    investments: { bg: 'rgba(22,163,74,0.08)', fg: '#16A34A' },
    portfolio: { bg: 'rgba(22,163,74,0.08)', fg: '#16A34A' },
    tax: { bg: 'rgba(245,158,11,0.08)', fg: '#D97706' },
    'tax documents': { bg: 'rgba(245,158,11,0.08)', fg: '#D97706' },
    insurance: { bg: 'rgba(139,111,176,0.08)', fg: '#7C3AED' },
    identity: { bg: 'rgba(140,130,121,0.08)', fg: '#57534E' },
    'identity & kyc': { bg: 'rgba(140,130,121,0.08)', fg: '#57534E' },
    'loans & emis': { bg: 'rgba(184,92,56,0.08)', fg: '#B85C38' },
    loans: { bg: 'rgba(184,92,56,0.08)', fg: '#B85C38' },
};

function getCollectionIcon(name: string) {
    const key = name.toLowerCase();
    return COLLECTION_ICONS[key] || FolderOpen;
}

function getCollectionBorderColor(name: string): string {
    const key = name.toLowerCase();
    return COLLECTION_BORDER_COLORS[key] || '#8C8279';
}

function getCollectionIconColors(name: string): { bg: string; fg: string } {
    const key = name.toLowerCase();
    return COLLECTION_ICON_COLORS[key] || { bg: 'rgba(140,130,121,0.08)', fg: '#57534E' };
}

function formatDate(dateStr?: string): string {
    if (!dateStr) return '';
    try {
        return new Date(dateStr).toLocaleDateString('en-IN', {
            day: 'numeric',
            month: 'short',
        });
    } catch {
        return '';
    }
}

function timeAgo(dateStr?: string): string {
    if (!dateStr) return '';
    const seconds = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
    if (seconds < 60) return 'Just now';
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;
    return formatDate(dateStr);
}

const DOC_TYPE_ICONS: Record<string, typeof FileText> = {
    bank_statement: Landmark,
    salary_slip: IndianRupee,
    credit_card_statement: CreditCard,
    form_16: Receipt,
    tax_return: FileSpreadsheet,
    investment_proof: Briefcase,
    rent_receipt: Home,
    insurance_policy: Shield,
    cams_statement: TrendingUp,
    demat_statement: TrendingUp,
    broker_contract_note: FileSpreadsheet,
    loan_sanction: Home,
    health_insurance: Heart,
};

function getDocIcon(type?: string) {
    if (!type) return FileText;
    return DOC_TYPE_ICONS[type] || FileText;
}

function getDocIconColors(type?: string): { bg: string; fg: string } {
    if (!type) return { bg: 'rgba(140,130,121,0.08)', fg: '#57534E' };
    if (type.includes('bank') || type.includes('salary') || type.includes('credit_card'))
        return { bg: 'rgba(59,130,246,0.08)', fg: '#2563EB' };
    if (type.includes('tax') || type.includes('form_16') || type.includes('rent'))
        return { bg: 'rgba(245,158,11,0.08)', fg: '#D97706' };
    if (type.includes('insurance') || type.includes('health'))
        return { bg: 'rgba(139,111,176,0.08)', fg: '#7C3AED' };
    if (type.includes('cams') || type.includes('demat') || type.includes('broker') || type.includes('investment'))
        return { bg: 'rgba(22,163,74,0.08)', fg: '#16A34A' };
    if (type.includes('loan'))
        return { bg: 'rgba(184,92,56,0.08)', fg: '#B85C38' };
    return { bg: 'rgba(140,130,121,0.08)', fg: '#57534E' };
}

/* Status badge — matches Stitch design from CollectionsView */
function StatusBadge({ status }: { status: string }) {
    if (status === 'completed') {
        return (
            <span
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-tight"
                style={{ backgroundColor: 'rgba(170,208,174,0.3)', color: '#2C4E34' }}
            >
                Verified
            </span>
        );
    }
    if (status === 'failed' || status === 'rejected') {
        return (
            <span
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-tight"
                style={{ backgroundColor: 'rgba(255,218,214,0.5)', color: '#93000A' }}
            >
                Failed
            </span>
        );
    }
    return (
        <span
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-tight"
            style={{ backgroundColor: 'rgba(255,222,163,0.4)', color: '#594313' }}
        >
            Processing
        </span>
    );
}

const EMPTY_STATE_HIGHLIGHTS = [
    {
        title: 'AI Filing',
        description: 'Classifies every upload into the right vault collection without manual sorting.',
    },
    {
        title: 'Field Extraction',
        description: 'Pulls out issuer names, dates, tax figures, and account details into usable data.',
    },
    {
        title: 'Vault Security',
        description: 'Protected by your vault PIN, encrypted at rest, and built for sensitive records.',
    },
];

const EMPTY_STATE_UPLOADS = [
    { icon: Receipt, label: 'Form 16', tone: { bg: 'rgba(245,158,11,0.12)', fg: '#D97706' } },
    { icon: Landmark, label: 'Bank Statement', tone: { bg: 'rgba(59,130,246,0.12)', fg: '#2563EB' } },
    { icon: Shield, label: 'Insurance Policy', tone: { bg: 'rgba(139,111,176,0.12)', fg: '#7C3AED' } },
    { icon: FileText, label: 'ITR Return', tone: { bg: 'rgba(140,130,121,0.12)', fg: '#57534E' } },
    { icon: BarChart3, label: 'Investment Proof', tone: { bg: 'rgba(22,163,74,0.12)', fg: '#15803D' } },
];

const EMPTY_STATE_FLOW = [
    { step: '01', title: 'Upload', description: 'Drop in a PDF or image from your phone, files, or camera.' },
    { step: '02', title: 'Extract', description: 'Clarity reads the document and pulls the key financial fields.' },
    { step: '03', title: 'Use', description: 'Your records become searchable across vault, tax, and AI workflows.' },
];

export function OverviewView({
    onNavigateToCollections,
    onOpenUpload,
    stats,
    collections,
    documents,
    netWorth,
}: OverviewViewProps) {
    const navigate = useNavigate();
    const { totalDocuments, completedCount, processingCount, collectionData } = useMemo(() => {
        // Deduplicate by fileHash
        const deduped = new Map<string, VaultDocument>();
        const noHash: VaultDocument[] = [];
        for (const doc of documents) {
            if (doc.fileHash) {
                const existing = deduped.get(doc.fileHash);
                if (!existing || (doc.createdAt && existing.createdAt && doc.createdAt > existing.createdAt)) {
                    deduped.set(doc.fileHash, doc);
                }
            } else {
                noHash.push(doc);
            }
        }
        const uniqueDocs = [...deduped.values(), ...noHash];

        const total = uniqueDocs.length;
        const completed = uniqueDocs.filter((d) => d.parseStatus === 'completed').length;
        const processing = uniqueDocs.filter((d) =>
            d.parseStatus === 'pending' || d.parseStatus === 'classifying' || d.parseStatus === 'extracting' || d.parseStatus === 'embedding'
        ).length;

        const collCounts: Record<string, number> = {};
        for (const doc of uniqueDocs) {
            if (doc.collectionId) {
                collCounts[doc.collectionId] = (collCounts[doc.collectionId] || 0) + 1;
            }
        }
        const collData = collections
            .map((c) => ({ ...c, docCount: collCounts[c.id] || 0 }))
            .filter((c) => c.docCount > 0)
            .sort((a, b) => b.docCount - a.docCount);

        return {
            totalDocuments: total,
            completedCount: completed,
            processingCount: processing,
            collectionData: collData,
        };
    }, [stats, collections, documents]);

    const isEmpty = totalDocuments === 0;

    const investments = (netWorth?.mutualFunds ?? 0) + (netWorth?.stocks ?? 0) + (netWorth?.fixedDeposits ?? 0) + (netWorth?.otherAssets ?? 0);
    const savings = netWorth?.bankBalances ?? 0;
    const loans = netWorth?.totalLiabilities ?? 0;

    const hasNetWorth = !!(netWorth && netWorth.netWorth > 0);
    const portfolioValue = hasNetWorth ? netWorth.netWorth : 0;

    // Determine tax planning progress for CTA
    return (
        <div className={`pt-2 px-4 pb-24 w-full mx-auto ${isEmpty ? 'max-w-[1100px]' : 'max-w-[460px]'}`}>
            {/* ═══ Empty State ═══ */}
            {isEmpty && (
                <motion.div
                    initial={{ opacity: 0, y: 16 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
                    className="flex flex-col min-h-[65vh] pt-4"
                >
                    <div
                        className="relative overflow-hidden rounded-[28px] border shadow-[0_20px_60px_rgba(28,25,23,0.08)]"
                        style={{
                            background: 'linear-gradient(180deg, #FFFDFC 0%, #F8F3EA 100%)',
                            borderColor: 'rgba(200,169,111,0.18)',
                        }}
                    >
                        <div
                            className="absolute inset-0 opacity-[0.04]"
                            style={{
                                backgroundImage: 'radial-gradient(circle at 1px 1px, #C8A96F 1px, transparent 0)',
                                backgroundSize: '18px 18px',
                            }}
                        />

                        <div className="relative p-6 sm:p-7">
                            <div className="grid gap-6 lg:grid-cols-[1.2fr_0.9fr] lg:items-center">
                                <div className="text-center lg:text-left">
                                    <div
                                        className="inline-flex items-center gap-2 rounded-full px-3 py-1 text-[10px] font-bold uppercase tracking-[0.24em] mb-4"
                                        style={{ backgroundColor: 'rgba(200,169,111,0.12)', color: '#9A6B2F' }}
                                    >
                                        <Lock className="w-3.5 h-3.5" />
                                        Private Document Vault
                                    </div>

                                    <h2
                                        className="text-[2rem] sm:text-[2.35rem] font-bold leading-[1.05] mb-3"
                                        style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
                                    >
                                        Bring order to every financial paper you keep losing.
                                    </h2>
                                    <p
                                        className="text-[15px] leading-7 max-w-[33rem] mx-auto lg:mx-0"
                                        style={{ color: 'rgba(28,25,23,0.64)' }}
                                    >
                                        Start with one upload. Clarity will extract the key details, file it into the right category,
                                        and make it instantly useful across your vault, tax planner, and Clarity AI.
                                    </p>

                                    <div className="grid gap-3 mt-6 sm:grid-cols-3">
                                        {EMPTY_STATE_HIGHLIGHTS.map((item) => (
                                            <div
                                                key={item.title}
                                                className="rounded-2xl border p-4 text-left"
                                                style={{
                                                    backgroundColor: 'rgba(255,255,255,0.76)',
                                                    borderColor: 'rgba(200,169,111,0.14)',
                                                }}
                                            >
                                                <p className="text-[11px] font-bold uppercase tracking-[0.16em] mb-2" style={{ color: '#9A6B2F' }}>
                                                    {item.title}
                                                </p>
                                                <p className="text-[13px] leading-6" style={{ color: '#574E45' }}>
                                                    {item.description}
                                                </p>
                                            </div>
                                        ))}
                                    </div>
                                </div>

                                <div className="relative flex items-center justify-center py-2">
                                    <div
                                        className="absolute inset-x-6 inset-y-10 rounded-[26px] blur-3xl"
                                        style={{ background: 'radial-gradient(circle, rgba(200,169,111,0.22) 0%, transparent 68%)' }}
                                    />
                                    <div
                                        className="relative w-full max-w-[19rem] rounded-[30px] border p-5"
                                        style={{
                                            background: 'linear-gradient(160deg, rgba(255,255,255,0.9) 0%, rgba(245,240,232,0.96) 100%)',
                                            borderColor: 'rgba(200,169,111,0.24)',
                                        }}
                                    >
                                        <div className="flex items-center justify-between mb-5">
                                            <div>
                                                <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: '#9A6B2F' }}>
                                                    First Upload
                                                </p>
                                                <p className="text-sm mt-1" style={{ color: '#6B6259' }}>
                                                    Your vault starts working from document one.
                                                </p>
                                            </div>
                                            <div
                                                className="w-11 h-11 rounded-2xl flex items-center justify-center"
                                                style={{ backgroundColor: 'rgba(200,169,111,0.14)' }}
                                            >
                                                <Upload className="w-5 h-5" style={{ color: '#C8A96F' }} />
                                            </div>
                                        </div>

                                        <div
                                            className="rounded-[24px] border p-5"
                                            style={{
                                                background: 'linear-gradient(145deg, rgba(250,248,245,0.98) 0%, rgba(244,236,223,0.94) 100%)',
                                                borderColor: 'rgba(200,169,111,0.18)',
                                            }}
                                        >
                                            <div className="relative w-full aspect-square rounded-[24px] overflow-hidden">
                                                <div
                                                    className="absolute inset-0"
                                                    style={{ background: 'linear-gradient(135deg, rgba(200,169,111,0.18) 0%, rgba(184,92,56,0.08) 100%)' }}
                                                />
                                                <div
                                                    className="absolute inset-[12%] rounded-[26px]"
                                                    style={{ border: '2px solid rgba(200,169,111,0.24)' }}
                                                />
                                                <div
                                                    className="absolute inset-[24%] rounded-[22px] rotate-6"
                                                    style={{ border: '2px solid rgba(200,169,111,0.35)' }}
                                                />
                                                <div
                                                    className="absolute inset-[34%] rounded-full flex items-center justify-center"
                                                    style={{ border: '1.5px solid rgba(200,169,111,0.5)' }}
                                                >
                                                    <div
                                                        className="w-[56%] h-[56%] rounded-full flex items-center justify-center"
                                                        style={{
                                                            background: 'linear-gradient(135deg, rgba(200,169,111,0.22) 0%, rgba(255,255,255,0.96) 100%)',
                                                            border: '3px solid rgba(200,169,111,0.22)',
                                                        }}
                                                    >
                                                        <Lock className="w-11 h-11" style={{ color: '#C8A96F' }} strokeWidth={1.6} />
                                                    </div>
                                                </div>
                                            </div>
                                        </div>

                                        <div className="grid grid-cols-3 gap-2.5 mt-4">
                                            {[
                                                { label: 'Auto-sort', value: 'Yes' },
                                                { label: 'Structured', value: 'Fields' },
                                                { label: 'Secure', value: 'PIN' },
                                            ].map((item) => (
                                                <div
                                                    key={item.label}
                                                    className="rounded-2xl px-3 py-3 text-center"
                                                    style={{ backgroundColor: 'rgba(255,255,255,0.72)', border: '1px solid rgba(200,169,111,0.12)' }}
                                                >
                                                    <p className="text-[10px] uppercase tracking-[0.14em] font-bold" style={{ color: '#94897A' }}>
                                                        {item.label}
                                                    </p>
                                                    <p className="text-sm font-semibold mt-1" style={{ color: '#2C4E34' }}>
                                                        {item.value}
                                                    </p>
                                                </div>
                                            ))}
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <div className="grid gap-4 mt-7">
                                <div
                                    className="rounded-[24px] border p-5"
                                    style={{ backgroundColor: 'rgba(255,255,255,0.78)', borderColor: 'rgba(200,169,111,0.14)' }}
                                >
                                    <p
                                        className="text-[10px] font-bold uppercase tracking-[0.22em] mb-4"
                                        style={{ color: '#9A6B2F' }}
                                    >
                                        Start With Any Of These
                                    </p>
                                    <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-5">
                                        {EMPTY_STATE_UPLOADS.map(({ icon: Icon, label, tone }) => (
                                            <div
                                                key={label}
                                                className="flex items-center gap-3 rounded-2xl px-4 py-3"
                                                style={{ backgroundColor: '#FAF8F5', border: '1px solid #E8E0D4' }}
                                            >
                                                <div
                                                    className="w-10 h-10 rounded-2xl flex items-center justify-center shrink-0"
                                                    style={{ backgroundColor: tone.bg }}
                                                >
                                                    <Icon className="w-4.5 h-4.5" style={{ color: tone.fg }} />
                                                </div>
                                                <div className="min-w-0">
                                                    <p className="text-sm font-semibold truncate" style={{ color: '#1C1917' }}>{label}</p>
                                                    <p className="text-[11px]" style={{ color: '#8C8279' }}>Accepted now</p>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>

                                <div className="grid gap-4 lg:grid-cols-[1.3fr_0.9fr]">
                                    <div
                                        className="rounded-[24px] border p-5"
                                        style={{ backgroundColor: 'rgba(255,255,255,0.78)', borderColor: 'rgba(200,169,111,0.14)' }}
                                    >
                                        <p className="text-[10px] font-bold uppercase tracking-[0.22em] mb-4" style={{ color: '#9A6B2F' }}>
                                            How Stitch Should Feel
                                        </p>
                                        <div className="grid gap-3 sm:grid-cols-3">
                                            {EMPTY_STATE_FLOW.map((item) => (
                                                <div
                                                    key={item.step}
                                                    className="rounded-2xl p-4"
                                                    style={{ backgroundColor: '#F9F5EE', border: '1px solid rgba(200,169,111,0.12)' }}
                                                >
                                                    <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: '#C8A96F' }}>
                                                        {item.step}
                                                    </p>
                                                    <p className="text-base font-semibold mt-2" style={{ color: '#1C1917' }}>
                                                        {item.title}
                                                    </p>
                                                    <p className="text-[13px] leading-6 mt-1" style={{ color: '#6B6259' }}>
                                                        {item.description}
                                                    </p>
                                                </div>
                                            ))}
                                        </div>
                                    </div>

                                    <div
                                        className="rounded-[24px] border p-5 flex flex-col justify-between"
                                        style={{
                                            background: 'linear-gradient(160deg, rgba(44,78,52,0.96) 0%, rgba(68,102,75,0.96) 100%)',
                                            borderColor: 'rgba(44,78,52,0.18)',
                                        }}
                                    >
                                        <div>
                                            <p className="text-[10px] font-bold uppercase tracking-[0.22em]" style={{ color: 'rgba(255,255,255,0.68)' }}>
                                                Ready To Start
                                            </p>
                                            <p
                                                className="text-[1.55rem] leading-tight font-bold mt-3"
                                                style={{ fontFamily: "'Playfair Display', serif", color: '#FFF8ED' }}
                                            >
                                                Build your financial paper trail once, then reuse it everywhere.
                                            </p>
                                            <p className="text-sm leading-6 mt-3" style={{ color: 'rgba(255,248,237,0.74)' }}>
                                                Upload a document, or ask Clarity AI what to start with if you are not sure which record matters most.
                                            </p>
                                        </div>

                                        <div className="mt-6 space-y-3">
                                            {onOpenUpload && (
                                                <button
                                                    onClick={onOpenUpload}
                                                    className="w-full h-14 flex items-center justify-center gap-2 rounded-2xl text-[15px] font-bold text-white active:scale-[0.98] transition-all hover:opacity-95"
                                                    style={{
                                                        background: 'linear-gradient(135deg, #C8A96F 0%, #B85C38 100%)',
                                                        boxShadow: '0 14px 30px rgba(16,24,16,0.18)',
                                                    }}
                                                >
                                                    Upload Your First Document
                                                    <ArrowRight className="w-4 h-4" />
                                                </button>
                                            )}
                                            <button
                                                onClick={onNavigateToCollections}
                                                className="w-full h-12 rounded-2xl border text-sm font-semibold transition-colors hover:bg-white/8"
                                                style={{ borderColor: 'rgba(255,248,237,0.18)', color: '#FFF8ED' }}
                                            >
                                                Explore Vault Structure
                                            </button>
                                            <p className="text-[11px] text-center" style={{ color: 'rgba(255,248,237,0.62)' }}>
                                                End-to-end encrypted and stored with financial-document privacy in mind.
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </motion.div>
            )}

            {!isEmpty && (
                <>
                    {/* ─── Portfolio Valuation Hero ─────────────────────── */}
                    <motion.div
                        initial={{ opacity: 0, y: 16 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.5, delay: 0.05, ease: [0.16, 1, 0.3, 1] }}
                        className="relative overflow-hidden rounded-3xl p-7 mb-6"
                        style={{
                            background: 'linear-gradient(145deg, #ffffff 0%, #faf5ee 100%)',
                            border: `1px solid ${T.outline}`,
                            boxShadow: '0 8px 32px rgba(115,91,40,0.06)',
                        }}
                    >
                        <p className="text-[10px] font-bold uppercase tracking-[0.2em] mb-1" style={{ color: T.onSurfaceVariant }}>
                            Portfolio Valuation
                        </p>
                        <div className="flex items-baseline gap-2 mb-2">
                            <span className="text-4xl font-bold tracking-tight" style={{ fontFamily: "'Newsreader', 'Playfair Display', serif", color: T.onSurface }}>
                                {hasNetWorth ? `\u20b9${fmtINRCompact(portfolioValue)}` : '\u20b9--'}
                            </span>
                        </div>
                        {hasNetWorth && (
                            <div className="flex items-center gap-1.5 mb-5">
                                <TrendingUp className="w-4 h-4" style={{ color: T.sage }} />
                                <span className="text-xs font-bold" style={{ color: T.sage }}>Vault-derived estimate</span>
                            </div>
                        )}
                        {!hasNetWorth && (
                            <p className="text-xs mb-5" style={{ color: T.onSurfaceVariant }}>
                                Upload documents to see your net worth
                            </p>
                        )}

                        {/* Asset bar */}
                        {hasNetWorth && (
                            <div className="space-y-3">
                                <div className="flex h-2.5 w-full rounded-full overflow-hidden" style={{ backgroundColor: 'rgba(208,197,181,0.3)' }}>
                                    {investments > 0 && <div className="h-full" style={{ width: `${Math.round((investments / (investments + savings + loans)) * 100)}%`, backgroundColor: T.sage }} />}
                                    {savings > 0 && <div className="h-full" style={{ width: `${Math.round((savings / (investments + savings + loans)) * 100)}%`, backgroundColor: T.gold }} />}
                                    {loans > 0 && <div className="h-full" style={{ width: `${Math.round((loans / (investments + savings + loans)) * 100)}%`, backgroundColor: T.terracotta }} />}
                                </div>
                                <div className="flex justify-between text-[10px] font-bold uppercase tracking-wider">
                                    <span style={{ color: T.sage }}>{`\u20b9${fmtINRCompact(investments)}`}</span>
                                    <span style={{ color: T.gold }}>{`\u20b9${fmtINRCompact(savings)}`}</span>
                                    <span style={{ color: T.terracotta }}>{`\u20b9${fmtINRCompact(loans)}`}</span>
                                </div>
                            </div>
                        )}

                        <button
                            onClick={() => navigate('/app/portfolio-valuation')}
                            className="mt-5 w-full py-3 rounded-2xl text-sm font-bold flex items-center justify-center gap-2"
                            style={{ backgroundColor: T.primaryContainer, color: '#fff' }}
                        >
                            View Detailed Report <ArrowRight className="w-4 h-4" />
                        </button>
                    </motion.div>

                    {/* ═══ Vault Health Card — cream bg, jaali dot pattern, serif numbers, gold bottom border ═══ */}
                    <motion.div
                        initial={{ opacity: 0, y: 12 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.3 }}
                        className="rounded-xl p-6 mt-4 mb-5 relative overflow-hidden"
                        style={{
                            background: '#F5F0E8',
                            borderBottom: '4px solid #C8A96F',
                            boxShadow: '0 1px 3px rgba(0,0,0,0.06)',
                            backgroundImage: 'radial-gradient(circle at 2px 2px, rgba(200,169,110,0.06) 1px, transparent 0)',
                            backgroundSize: '12px 12px',
                        }}
                    >
                        <div className="flex items-center justify-between">
                            <div>
                                <p
                                    className="text-[10px] uppercase font-bold mb-1"
                                    style={{ letterSpacing: '0.15em', color: '#78716C' }}
                                >
                                    Your Vault
                                </p>
                                <p
                                    className="text-3xl font-bold"
                                    style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
                                >
                                    {totalDocuments} <span className="text-sm font-medium" style={{ color: '#78716C' }}>documents</span>
                                </p>
                            </div>
                            {processingCount > 0 && (
                                <div className="text-right">
                                    <p
                                        className="text-lg font-bold"
                                        style={{ fontFamily: "'Playfair Display', serif", color: '#C8A96F' }}
                                    >
                                        {processingCount}
                                    </p>
                                    <p className="text-[10px] uppercase font-bold" style={{ letterSpacing: '0.1em', color: '#C8A96F' }}>
                                        Processing
                                    </p>
                                </div>
                            )}
                        </div>
                    </motion.div>

                    {/* ═══ Collections — white cards with colored left border ═══ */}
                    {collectionData.length > 0 && (
                        <motion.section
                            initial={{ opacity: 0, y: 12 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ duration: 0.3, delay: 0.05 }}
                            className="mb-5"
                        >
                            <div
                                className="flex items-center justify-between pb-2 mb-3"
                                style={{ borderBottom: '1px solid rgba(200,169,111,0.25)' }}
                            >
                                <h3
                                    className="text-xs font-bold uppercase"
                                    style={{ letterSpacing: '0.2em', color: '#4D463A' }}
                                >
                                    Collections
                                </h3>
                                <button
                                    onClick={onNavigateToCollections}
                                    className="text-xs font-bold transition-colors duration-200 flex items-center gap-0.5 cursor-pointer"
                                    style={{ color: '#C8A96F' }}
                                >
                                    View all
                                    <ChevronRight className="h-3.5 w-3.5" />
                                </button>
                            </div>
                            <div className="grid grid-cols-2 gap-3">
                                {collectionData.slice(0, 6).map((col, i) => {
                                    const Icon = getCollectionIcon(col.name);
                                    const borderColor = getCollectionBorderColor(col.name);
                                    const iconColors = getCollectionIconColors(col.name);
                                    return (
                                        <motion.button
                                            key={col.id}
                                            initial={{ opacity: 0, scale: 0.97 }}
                                            animate={{ opacity: 1, scale: 1 }}
                                            transition={{ duration: 0.25, delay: 0.08 + i * 0.04 }}
                                            onClick={onNavigateToCollections}
                                            className="text-left rounded-xl overflow-hidden hover:shadow-md transition-all duration-200 relative flex items-center gap-3"
                                            style={{
                                                backgroundColor: '#FFFFFF',
                                                border: '1px solid rgba(200,169,111,0.08)',
                                                borderLeft: `4px solid ${borderColor}`,
                                                boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
                                                padding: '14px 12px',
                                            }}
                                        >
                                            <div
                                                className="w-10 h-10 rounded-full flex items-center justify-center shrink-0"
                                                style={{ backgroundColor: iconColors.bg }}
                                            >
                                                <Icon className="h-4.5 w-4.5" style={{ color: iconColors.fg }} />
                                            </div>
                                            <div className="min-w-0">
                                                <p className="font-bold text-sm truncate" style={{ color: '#1C1917' }}>
                                                    {col.name}
                                                </p>
                                                <p className="text-[11px] font-medium" style={{ color: '#78716C' }}>
                                                    {col.docCount} doc{col.docCount !== 1 ? 's' : ''}
                                                </p>
                                            </div>
                                        </motion.button>
                                    );
                                })}
                            </div>
                        </motion.section>
                    )}

                </>
            )}
        </div>
    );
}
