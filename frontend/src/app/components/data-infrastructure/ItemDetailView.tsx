import { useState } from 'react';
import {
    ArrowLeft,
    FileText,
    Trash2,
    Landmark,
    TrendingUp,
    Receipt,
    Shield,
    CreditCard,
    Home,
    IndianRupee,
    Heart,
    FileSpreadsheet,
    Briefcase,
    CheckCircle2,
    Loader2,
    MoreVertical,
    Share2,
    Sparkles,
    ChevronDown,
    ShieldCheck,
    FileSearch,
} from 'lucide-react';
import type { VaultDocument } from '../../../lib/api';
import { useClarityAIContext } from '../../contexts/ClarityAIContext';

function docDisplayName(doc: VaultDocument): string {
    return doc.fileName || doc.summary || 'Untitled';
}

function formatFileSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(dateStr?: string): string {
    if (!dateStr) return '--';
    try {
        const d = new Date(dateStr);
        const now = new Date();
        const diffMs = now.getTime() - d.getTime();
        const diffHrs = Math.floor(diffMs / (1000 * 60 * 60));
        if (diffHrs < 24) return `${diffHrs} hours ago`;
        const diffDays = Math.floor(diffHrs / 24);
        if (diffDays < 7) return `${diffDays} days ago`;
        return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
    } catch {
        return dateStr;
    }
}

function formatCurrency(val: unknown): string {
    if (val == null) return '--';
    const num = typeof val === 'string' ? parseFloat(val.replace(/[₹,\s]/g, '')) : Number(val);
    if (isNaN(num)) return String(val);
    return `₹${num.toLocaleString('en-IN')}`;
}

function formatKey(key: string): string {
    return key
        .replace(/([A-Z])/g, ' $1')
        .replace(/^./, (s) => s.toUpperCase())
        .replace(/_/g, ' ')
        .trim();
}

function isMonetaryKey(key: string): boolean {
    const lower = key.toLowerCase();
    return /amount|salary|balance|tds|income|premium|value|price|interest|deduction|credit|debit|tax|worth|cover|emi|loan|outstanding/.test(lower);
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

const HIDDEN_KEYS = new Set(['type', 'extractedText', 'rawText', 'embeddingId']);

interface ItemDetailViewProps {
    document: VaultDocument | null;
    documentId: string | null;
    collectionName?: string;
    onBack: () => void;
    onNavigateToSection: (sectionId: string) => void;
    onDeleteDocument?: (docId: string) => Promise<void>;
}

export function ItemDetailView({ document: doc, documentId, collectionName, onBack, onNavigateToSection, onDeleteDocument }: ItemDetailViewProps) {
    const [deleting, setDeleting] = useState(false);
    const [showRawText, setShowRawText] = useState(false);
    const { setContext } = useClarityAIContext();
    const loading = documentId && !doc;

    const handleDelete = async () => {
        if (!documentId || !onDeleteDocument) return;
        const docName = doc ? docDisplayName(doc) : 'this document';
        if (!window.confirm(`Delete "${docName}"? This cannot be undone.`)) return;
        setDeleting(true);
        try {
            await onDeleteDocument(documentId);
            onBack();
        } finally {
            setDeleting(false);
        }
    };

    /* ── Loading skeleton ── */
    if (loading) {
        return (
            <div className="mx-auto max-w-md min-h-screen flex flex-col" style={{ backgroundColor: '#FAF8F5' }}>
                <header className="sticky top-0 z-10 px-4 pt-6 pb-2 border-b" style={{ backgroundColor: 'rgba(250,248,245,0.8)', borderColor: 'rgba(200,169,111,0.2)' }}>
                    <div className="flex items-center justify-between mb-2">
                        <button onClick={onBack} className="size-10 rounded-full flex items-center justify-center hover:bg-[#F5F0E8] transition-colors">
                            <ArrowLeft className="w-5 h-5" style={{ color: '#1C1917' }} />
                        </button>
                    </div>
                    <div className="h-7 w-48 rounded bg-[#F5F0E8] animate-pulse" />
                    <div className="h-0.5 w-16 rounded-full mt-2" style={{ backgroundColor: '#C8A96F' }} />
                </header>
                <main className="flex-1 p-4 space-y-4">
                    <div className="rounded-xl p-4 border animate-pulse" style={{ backgroundColor: '#F5F0E8', borderColor: '#E8E0D4' }}>
                        <div className="h-5 w-32 rounded bg-[#E8E0D4]" />
                        <div className="h-3 w-48 rounded bg-[#E8E0D4] mt-2" />
                    </div>
                    {Array.from({ length: 5 }).map((_, i) => (
                        <div key={i} className="flex justify-between p-4 border-b animate-pulse" style={{ borderColor: '#E8E0D4' }}>
                            <div className="h-4 w-24 rounded bg-[#F5F0E8]" />
                            <div className="h-4 w-28 rounded bg-[#F5F0E8]" />
                        </div>
                    ))}
                </main>
            </div>
        );
    }

    /* ── Not found ── */
    if (!doc) {
        return (
            <div className="mx-auto max-w-md min-h-screen flex flex-col" style={{ backgroundColor: '#FAF8F5' }}>
                <header className="px-4 pt-6 pb-2">
                    <button onClick={onBack} className="size-10 rounded-full flex items-center justify-center hover:bg-[#F5F0E8] transition-colors">
                        <ArrowLeft className="w-5 h-5" style={{ color: '#1C1917' }} />
                    </button>
                </header>
                <div className="flex-1 flex items-center justify-center">
                    <p className="text-sm" style={{ color: '#78716C' }}>Document not found.</p>
                </div>
            </div>
        );
    }

    /* ── Data prep ── */
    const title = docDisplayName(doc);
    const docType = doc.documentType?.replace(/_/g, ' ') || 'Document';
    const displayTitle = doc.financialYear
        ? `${docType.split(' ').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')} — FY ${doc.financialYear}`
        : title;

    const sd = doc.structuredData as Record<string, unknown> | undefined;
    const keyFields: { label: string; value: string; isCurrency: boolean; rawKey: string }[] = [];
    if (sd) {
        for (const [key, val] of Object.entries(sd)) {
            if (HIDDEN_KEYS.has(key)) continue;
            if (val == null || val === '' || (Array.isArray(val) && val.length === 0)) continue;
            if (typeof val === 'object' && !Array.isArray(val)) continue;
            if (Array.isArray(val)) continue;
            const isCurrency = isMonetaryKey(key);
            const formatted = isCurrency ? formatCurrency(val) : String(val);
            keyFields.push({ label: formatKey(key), value: formatted, isCurrency, rawKey: key });
        }
    }

    // Confidence data
    const confidenceEntries = doc.extractionConfidence && typeof doc.extractionConfidence === 'object'
        ? Object.entries(doc.extractionConfidence as Record<string, number>)
        : [];
    const overallConfidence = confidenceEntries.length > 0
        ? Math.round(confidenceEntries.reduce((sum, [, v]) => sum + (v ?? 0), 0) / confidenceEntries.length * 100)
        : null;

    // Status info
    const isCompleted = doc.parseStatus === 'completed';
    const isFailed = doc.parseStatus === 'failed' || doc.parseStatus === 'rejected';
    const statusLabel = isCompleted ? 'Fully Extracted' : isFailed ? 'Extraction Failed' : 'Processing...';
    const statusColor = isCompleted ? '#6B8F71' : isFailed ? '#B85C38' : '#C8A96F';

    // For field confidence lookup
    const getFieldConfidence = (rawKey: string): number | null => {
        const entry = confidenceEntries.find(([k]) => k === rawKey || k.toLowerCase() === rawKey.toLowerCase());
        return entry ? Math.round((entry[1] ?? 0) * 100) : null;
    };

    // Is a "highlight" monetary field (show larger)
    const isHighlightField = (key: string): boolean => {
        const l = key.toLowerCase();
        return /total.*income|gross.*salary|net.*tax|total.*tax|total.*tds/.test(l);
    };

    return (
        <div className="relative mx-auto max-w-md min-h-screen flex flex-col" style={{ backgroundColor: '#FAF8F5' }}>
            {/* ═══ Sticky Header — Stitch: back, share, more_vert + serif title + gold underline ═══ */}
            <header
                className="sticky top-0 z-10 backdrop-blur-md px-4 pt-6 pb-2 border-b"
                style={{ backgroundColor: 'rgba(250,248,245,0.8)', borderColor: 'rgba(200,169,111,0.2)' }}
            >
                <div className="flex items-center justify-between mb-2">
                    <button
                        onClick={onBack}
                        className="size-10 rounded-full flex items-center justify-center hover:bg-[#F5F0E8] transition-colors"
                    >
                        <ArrowLeft className="w-5 h-5" style={{ color: '#1C1917' }} />
                    </button>
                    <div className="flex gap-2">
                        <button
                            onClick={async () => {
                                const text = `${docDisplayName(doc)} — ${doc.documentType || 'Document'}`;
                                try {
                                    if (navigator.share) {
                                        await navigator.share({ title: docDisplayName(doc), text });
                                    } else {
                                        await navigator.clipboard.writeText(text);
                                        alert('Document info copied to clipboard');
                                    }
                                } catch { /* user cancelled share */ }
                            }}
                            className="size-10 rounded-full flex items-center justify-center hover:bg-[#F5F0E8] transition-colors"
                        >
                            <Share2 className="w-5 h-5" style={{ color: '#1C1917' }} />
                        </button>
                        <button className="size-10 rounded-full flex items-center justify-center hover:bg-[#F5F0E8] transition-colors">
                            <MoreVertical className="w-5 h-5" style={{ color: '#1C1917' }} />
                        </button>
                    </div>
                </div>
                <h1
                    className="text-2xl font-bold px-1"
                    style={{ fontFamily: 'var(--font-display)', color: '#1C1917' }}
                >
                    {displayTitle}
                </h1>
                <div className="h-0.5 w-16 rounded-full mt-2" style={{ backgroundColor: '#C8A96F' }} />
            </header>

            {/* ═══ Main content — scrollable ═══ */}
            <main className="flex-1 overflow-y-auto pb-24">
                {/* ═══ Status Card — Stitch: cream bg, check icon, confidence ring ═══ */}
                <section className="p-4">
                    <div
                        className="rounded-xl p-4 border flex items-center justify-between"
                        style={{ backgroundColor: '#F5F0E8', borderColor: '#E8E0D4' }}
                    >
                        <div className="flex items-center gap-3">
                            <div
                                className="size-10 rounded-full flex items-center justify-center"
                                style={{ backgroundColor: `${statusColor}15` }}
                            >
                                {isCompleted ? (
                                    <CheckCircle2 className="w-5 h-5" style={{ color: statusColor }} />
                                ) : isFailed ? (
                                    <Trash2 className="w-5 h-5" style={{ color: statusColor }} />
                                ) : (
                                    <Loader2 className="w-5 h-5 animate-spin" style={{ color: statusColor }} />
                                )}
                            </div>
                            <div>
                                <h3 className="font-bold text-base" style={{ color: statusColor }}>{statusLabel}</h3>
                                <p className="text-[11px] uppercase tracking-wider" style={{ color: '#78716C' }}>
                                    Uploaded {formatDate(doc.createdAt)} · {formatFileSize(doc.fileSize)} · {doc.fileName?.split('.').pop()?.toUpperCase() || 'PDF'}
                                </p>
                            </div>
                        </div>
                        {/* Confidence ring */}
                        {overallConfidence !== null && (
                            <div className="relative size-12 flex items-center justify-center shrink-0">
                                <svg className="size-full -rotate-90" viewBox="0 0 36 36">
                                    <circle cx="18" cy="18" r="16" fill="none" stroke="#E8E0D4" strokeWidth="3" />
                                    <circle
                                        cx="18" cy="18" r="16" fill="none"
                                        stroke={overallConfidence >= 70 ? '#6B8F71' : overallConfidence >= 50 ? '#C8A96F' : '#B85C38'}
                                        strokeWidth="3"
                                        strokeDasharray="100"
                                        strokeDashoffset={100 - overallConfidence}
                                        strokeLinecap="round"
                                    />
                                </svg>
                                <span className="absolute text-[10px] font-bold" style={{ color: overallConfidence >= 70 ? '#6B8F71' : overallConfidence >= 50 ? '#C8A96F' : '#B85C38' }}>
                                    {overallConfidence}%
                                </span>
                            </div>
                        )}
                    </div>
                </section>

                {/* ═══ Rejection reason ═══ */}
                {doc.parseStatus === 'rejected' && doc.rejectionReason && (
                    <section className="px-4 pb-2">
                        <div className="rounded-xl border p-4" style={{ borderColor: 'rgba(184, 92, 56, 0.2)', backgroundColor: 'rgba(184, 92, 56, 0.05)' }}>
                            <p className="text-xs font-bold mb-1" style={{ color: '#B85C38' }}>Rejection reason</p>
                            <p className="text-sm leading-relaxed" style={{ color: 'rgba(184, 92, 56, 0.8)' }}>{doc.rejectionReason}</p>
                        </div>
                    </section>
                )}

                {/* ═══ Key Information — Stitch: white table rows with borders ═══ */}
                {keyFields.length > 0 && (
                    <section className="px-4 py-2">
                        <div className="flex items-center gap-2 mb-3">
                            <h2 className="text-[11px] font-bold tracking-[0.2em] uppercase" style={{ color: '#78716C' }}>
                                Key Information
                            </h2>
                            <div className="h-px flex-1" style={{ backgroundColor: 'rgba(200,169,111,0.1)' }} />
                        </div>
                        <div className="bg-white rounded-xl border overflow-hidden" style={{ borderColor: '#E8E0D4' }}>
                            {keyFields.map(({ label, value, isCurrency, rawKey }, idx) => {
                                const isHighlight = isHighlightField(rawKey);
                                const confPct = getFieldConfidence(rawKey);
                                const isEvenRow = idx % 2 === 1;

                                return (
                                    <div
                                        key={rawKey}
                                        className={`p-4 flex justify-between items-center ${idx < keyFields.length - 1 ? 'border-b' : ''}`}
                                        style={{
                                            borderColor: '#E8E0D4',
                                            backgroundColor: isHighlight ? 'rgba(200,169,111,0.05)' : isEvenRow ? 'rgba(250,248,245,0.3)' : 'transparent',
                                        }}
                                    >
                                        <span className="text-xs font-medium" style={{ color: '#78716C' }}>{label}</span>
                                        <div className="flex items-center gap-1">
                                            {isCurrency && isHighlight ? (
                                                <span
                                                    className="text-lg font-bold"
                                                    style={{ fontFamily: 'var(--font-display)', color: '#C8A96F' }}
                                                >
                                                    {value}
                                                </span>
                                            ) : isCurrency ? (
                                                <span
                                                    className="text-base font-semibold"
                                                    style={{ fontFamily: 'var(--font-display)', color: '#1C1917' }}
                                                >
                                                    {value}
                                                </span>
                                            ) : (
                                                <span className="font-bold text-sm" style={{ color: '#1C1917' }}>
                                                    {value}
                                                </span>
                                            )}
                                            {/* Verified icon for high-confidence fields */}
                                            {confPct !== null && confPct >= 90 && (
                                                <ShieldCheck className="w-4 h-4" style={{ color: '#6B8F71' }} />
                                            )}
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                    </section>
                )}

                {/* ═══ Extraction Confidence — Stitch: per-field progress bars ═══ */}
                {confidenceEntries.length > 0 && (
                    <section className="px-4 py-4">
                        <h2 className="text-[11px] font-bold tracking-[0.2em] uppercase mb-4" style={{ color: '#78716C' }}>
                            Extraction Confidence
                        </h2>
                        <div className="space-y-4 px-2">
                            {confidenceEntries.slice(0, 8).map(([field, score]) => {
                                const pct = Math.round((score ?? 0) * 100);
                                const barColor = pct >= 70 ? '#6B8F71' : pct >= 50 ? '#C8A96F' : '#B85C38';
                                return (
                                    <div key={field} className="space-y-1">
                                        <div className="flex justify-between text-[11px] font-bold uppercase" style={{ color: '#78716C' }}>
                                            <span>{formatKey(field)}</span>
                                            <span>{pct}%</span>
                                        </div>
                                        <div className="h-1.5 w-full rounded-full overflow-hidden" style={{ backgroundColor: '#E8E0D4' }}>
                                            <div
                                                className="h-full rounded-full transition-all duration-700"
                                                style={{ width: `${pct}%`, backgroundColor: barColor }}
                                            />
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                    </section>
                )}

                {/* ═══ Tags ═══ */}
                {doc.tags && doc.tags.length > 0 && (
                    <section className="px-4 py-2">
                        <div className="flex flex-wrap gap-2">
                            {doc.tags.map((tag) => (
                                <span
                                    key={tag}
                                    className="rounded-full px-3 py-1 text-[11px] font-bold tracking-wide"
                                    style={{ backgroundColor: 'rgba(200, 169, 111, 0.15)', color: '#735B28' }}
                                >
                                    {tag}
                                </span>
                            ))}
                        </div>
                    </section>
                )}

                {/* ═══ What You Can Do — Stitch: 2-col action cards with colored left borders ═══ */}
                {isCompleted && (
                    <section className="px-4 py-4">
                        <h2 className="text-[11px] font-bold tracking-[0.2em] uppercase mb-4" style={{ color: '#78716C' }}>
                            What you can do
                        </h2>
                        <div className="grid grid-cols-2 gap-3">
                            <button
                                className="flex flex-col text-left bg-white p-4 rounded-xl border shadow-sm active:scale-95 transition-transform"
                                style={{ borderColor: '#E8E0D4', borderLeftWidth: '3px', borderLeftColor: '#6B8F71' }}
                            >
                                <FileSearch className="w-5 h-5 mb-2" style={{ color: '#6B8F71' }} />
                                <p className="text-sm font-bold leading-tight mb-1" style={{ color: '#1C1917' }}>
                                    Cross-check with 26AS
                                </p>
                                <p className="text-[10px]" style={{ color: '#78716C' }}>Compare TDS amounts</p>
                            </button>
                            <button
                                onClick={() => {
                                    setContext({
                                        pageType: 'document',
                                        documentId: documentId || undefined,
                                        documentType: doc.documentType,
                                        extractedData: doc.structuredData as Record<string, unknown> | undefined,
                                        documentName: doc.fileName || doc.summary || undefined,
                                    });
                                    onNavigateToSection('clarity-ai');
                                }}
                                className="flex flex-col text-left bg-white p-4 rounded-xl border shadow-sm active:scale-95 transition-transform"
                                style={{ borderColor: '#E8E0D4', borderLeftWidth: '3px', borderLeftColor: '#C8A96F' }}
                            >
                                <Sparkles className="w-5 h-5 mb-2" style={{ color: '#C8A96F' }} />
                                <p className="text-sm font-bold leading-tight mb-1" style={{ color: '#1C1917' }}>
                                    Ask Clarity AI
                                </p>
                                <p className="text-[10px]" style={{ color: '#78716C' }}>Ask questions about this doc</p>
                            </button>
                        </div>
                    </section>
                )}

                {/* ═══ View Raw Text — Stitch: dashed border button ═══ */}
                {doc.summary && (
                    <section className="p-4 mb-6">
                        <button
                            onClick={() => setShowRawText(!showRawText)}
                            className="w-full flex items-center justify-center gap-2 py-3 rounded-lg border border-dashed text-sm font-medium transition-colors hover:bg-[#F5F0E8]"
                            style={{ borderColor: '#E8E0D4', color: '#78716C' }}
                        >
                            {showRawText ? 'Hide summary' : 'View document summary'}
                            <ChevronDown className={`w-4 h-4 transition-transform ${showRawText ? 'rotate-180' : ''}`} />
                        </button>
                        {showRawText && (
                            <div className="mt-3 p-4 rounded-xl text-sm leading-relaxed" style={{ backgroundColor: '#F5F0E8', color: '#78716C' }}>
                                {doc.summary}
                            </div>
                        )}
                    </section>
                )}

                {/* ═══ Delete (at the very bottom, subtle) ═══ */}
                {onDeleteDocument && (
                    <section className="px-4 pb-6">
                        <button
                            onClick={handleDelete}
                            disabled={deleting}
                            className="w-full flex items-center justify-center gap-2 py-3 rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                            style={{ color: '#B85C38' }}
                        >
                            <Trash2 className="w-4 h-4" />
                            {deleting ? 'Deleting...' : 'Delete Document'}
                        </button>
                    </section>
                )}
            </main>
        </div>
    );
}
