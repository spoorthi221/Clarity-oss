import { useState, useMemo, useEffect } from 'react';
import {
    Search,
    FileText,
    ChevronRight,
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
    AlertCircle,
    RefreshCw,
    X,
    BadgeCheck,
    Plus,
} from 'lucide-react';
import { reprocessFailedDocuments, type VaultCollection, type VaultDocument } from '../../../lib/api';
import { getCurrentUser } from '../../../lib/auth';

interface CollectionsViewProps {
    collections: VaultCollection[];
    documents: VaultDocument[];
    onNavigateToItemDetail: (itemId: string) => void;
}

function docDisplayName(doc: VaultDocument): string {
    return doc.fileName || doc.summary || 'Untitled';
}

function formatDate(dateStr?: string): string {
    if (!dateStr) return '';
    try {
        return new Date(dateStr).toLocaleDateString('en-IN', {
            day: 'numeric', month: 'short', year: 'numeric',
        });
    } catch {
        return '';
    }
}

function timeAgo(dateStr?: string): string {
    if (!dateStr) return '';
    try {
        const now = new Date();
        const d = new Date(dateStr);
        const diffMs = now.getTime() - d.getTime();
        const diffMin = Math.floor(diffMs / 60000);
        if (diffMin < 1) return 'Just now';
        if (diffMin < 60) return `${diffMin}m ago`;
        const diffHr = Math.floor(diffMin / 60);
        if (diffHr < 24) return `${diffHr}h ago`;
        const diffDay = Math.floor(diffHr / 24);
        if (diffDay === 1) return 'Yesterday';
        if (diffDay < 7) return `${diffDay}d ago`;
        return formatDate(dateStr);
    } catch {
        return '';
    }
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

/* Collection color mapping — border + icon colors */
const COLLECTION_COLORS: Record<string, {
    border: string;
    iconBg: string;
    iconColor: string;
    badgeBg: string;
    badgeText: string;
}> = {
    banking: {
        border: '#3B82F6',
        iconBg: 'rgba(59,130,246,0.08)',
        iconColor: '#2563EB',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
    'tax & itr': {
        border: '#F59E0B',
        iconBg: 'rgba(245,158,11,0.08)',
        iconColor: '#D97706',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
    tax: {
        border: '#F59E0B',
        iconBg: 'rgba(245,158,11,0.08)',
        iconColor: '#D97706',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
    investments: {
        border: '#16A34A',
        iconBg: 'rgba(22,163,74,0.08)',
        iconColor: '#16A34A',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
    insurance: {
        border: '#8B6FB0',
        iconBg: 'rgba(139,111,176,0.08)',
        iconColor: '#7C3AED',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
    'loans & emi': {
        border: '#B85C38',
        iconBg: 'rgba(184,92,56,0.08)',
        iconColor: '#B85C38',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
    identity: {
        border: '#8C8279',
        iconBg: 'rgba(140,130,121,0.08)',
        iconColor: '#57534E',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    },
};

function getCollectionColors(name: string) {
    const key = name.toLowerCase();
    for (const [k, v] of Object.entries(COLLECTION_COLORS)) {
        if (key.includes(k) || k.includes(key)) return v;
    }
    return {
        border: '#8C8279',
        iconBg: 'rgba(140,130,121,0.08)',
        iconColor: '#57534E',
        badgeBg: 'rgba(200,169,111,0.15)',
        badgeText: '#735B29',
    };
}

function getCollectionIcon(name: string) {
    const key = name.toLowerCase();
    if (key.includes('bank')) return Landmark;
    if (key.includes('tax') || key.includes('itr')) return Receipt;
    if (key.includes('invest')) return TrendingUp;
    if (key.includes('insurance')) return Shield;
    if (key.includes('loan') || key.includes('emi')) return CreditCard;
    if (key.includes('identity')) return BadgeCheck;
    return FileText;
}

/* Status badge — matches Stitch design */
function StatusBadge({ status }: { status: string }) {
    if (status === 'completed') {
        return (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-tight"
                style={{ backgroundColor: 'rgba(170,208,174,0.3)', color: '#2C4E34' }}>
                Extracted
            </span>
        );
    }
    if (status === 'failed' || status === 'rejected') {
        return (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-tight"
                style={{ backgroundColor: 'rgba(255,218,214,0.5)', color: '#93000A' }}>
                Failed
            </span>
        );
    }
    return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-tight"
            style={{ backgroundColor: 'rgba(255,222,163,0.4)', color: '#594313' }}>
            Processing
        </span>
    );
}

export function CollectionsView({
    collections,
    documents,
    onNavigateToItemDetail,
}: CollectionsViewProps) {
    const [activeChip, setActiveChip] = useState('All');
    const [searchInput, setSearchInput] = useState('');
    const [searchQuery, setSearchQuery] = useState('');
    const [showRejected, setShowRejected] = useState(false);

    // Debounce search
    useEffect(() => {
        const timer = setTimeout(() => setSearchQuery(searchInput), 300);
        return () => clearTimeout(timer);
    }, [searchInput]);

    const visibleDocuments = useMemo(() => {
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
        const all = [...deduped.values(), ...noHash];
        if (showRejected) return all;
        return all.filter((d) => d.parseStatus !== 'rejected' && d.parseStatus !== 'failed');
    }, [documents, showRejected]);

    const rejectedCount = useMemo(() =>
        documents.filter((d) => d.parseStatus === 'rejected' || d.parseStatus === 'failed').length,
        [documents]
    );

    const chips = useMemo(() => {
        const list: string[] = ['All'];
        for (const c of collections) {
            if (visibleDocuments.some((d) => d.collectionId === c.id)) list.push(c.name);
        }
        if (visibleDocuments.some((d) => !d.collectionId)) list.push('Unassigned');
        return list;
    }, [collections, visibleDocuments]);

    const filteredAndGrouped = useMemo(() => {
        const q = searchQuery.trim().toLowerCase();
        let filtered = visibleDocuments;
        if (activeChip !== 'All') {
            if (activeChip === 'Unassigned') {
                filtered = visibleDocuments.filter((d) => !d.collectionId);
            } else {
                const coll = collections.find((c) => c.name === activeChip);
                filtered = coll ? visibleDocuments.filter((d) => d.collectionId === coll.id) : visibleDocuments;
            }
        }
        if (q) {
            filtered = filtered.filter((d) => {
                const name = docDisplayName(d).toLowerCase();
                const type = (d.documentType || '').toLowerCase();
                const summary = (d.summary || '').toLowerCase();
                const fy = (d.financialYear || '').toLowerCase();
                const collName = collections.find((c) => c.id === d.collectionId)?.name?.toLowerCase() || '';
                return name.includes(q) || type.includes(q) || summary.includes(q) || collName.includes(q) || fy.includes(q);
            });
        }
        const groups: { name: string; collectionId: string | null; docs: VaultDocument[] }[] = [];
        const byColl: Record<string, VaultDocument[]> = {};
        for (const c of collections) byColl[c.id] = [];
        byColl['__unassigned__'] = [];
        for (const doc of filtered) {
            const key = doc.collectionId ?? '__unassigned__';
            if (!byColl[key]) byColl[key] = [];
            byColl[key].push(doc);
        }
        for (const c of collections) {
            if (byColl[c.id]?.length) groups.push({ name: c.name, collectionId: c.id, docs: byColl[c.id] });
        }
        if (byColl['__unassigned__']?.length) {
            groups.push({ name: 'Unassigned', collectionId: null, docs: byColl['__unassigned__'] });
        }
        return groups;
    }, [visibleDocuments, collections, activeChip, searchQuery]);

    const totalFiltered = filteredAndGrouped.reduce((sum, g) => sum + g.docs.length, 0);

    // Stats
    const totalDocs = visibleDocuments.length;
    const extractedCount = visibleDocuments.filter(d => d.parseStatus === 'completed').length;
    const extractedPct = totalDocs > 0 ? Math.round((extractedCount / totalDocs) * 100) : 0;

    return (
        <div className="pb-24 w-full max-w-2xl mx-auto">

            {/* ═══ Search Bar ═══ */}
            <div className="px-6 pt-5">
                <div className="relative">
                    <Search
                        className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5"
                        style={{ color: '#735B29' }}
                    />
                    <input
                        type="text"
                        placeholder="Search documents, entities, or dates..."
                        value={searchInput}
                        onChange={(e) => setSearchInput(e.target.value)}
                        className="w-full py-4 pl-12 pr-6 rounded-xl text-sm font-medium focus:outline-none focus:ring-2 transition-all"
                        style={{
                            backgroundColor: '#F5F0E8',
                            border: 'none',
                            color: '#1B1C1A',
                            caretColor: '#735B29',
                        }}
                    />
                    {searchInput && (
                        <button
                            onClick={() => setSearchInput('')}
                            className="absolute right-4 top-1/2 -translate-y-1/2 p-1 rounded-full hover:bg-white/60 transition-colors"
                        >
                            <X className="w-4 h-4" style={{ color: '#78716C' }} />
                        </button>
                    )}
                </div>
            </div>

            {/* ═══ Filter Chips ═══ */}
            <div className="px-6 pt-4">
                <div className="flex gap-3 overflow-x-auto pb-2" style={{ scrollbarWidth: 'none' }}>
                    {chips.map((chip) => {
                        const isActive = activeChip === chip;
                        return (
                            <button
                                key={chip}
                                onClick={() => setActiveChip(chip)}
                                className="whitespace-nowrap px-6 py-2.5 rounded-full text-sm font-bold transition-all active:scale-95"
                                style={{
                                    backgroundColor: isActive ? '#735B29' : '#EAE8E5',
                                    color: isActive ? '#FFFFFF' : '#1B1C1A',
                                    boxShadow: isActive ? '0 4px 12px rgba(115,91,41,0.25)' : 'none',
                                }}
                            >
                                {chip}
                            </button>
                        );
                    })}
                </div>
            </div>

            {/* ═══ Vault Summary Strip ═══ */}
            <div className="px-6 pt-5 pb-2">
                <div
                    className="flex items-center justify-center gap-3 py-3 px-6 rounded-full mx-auto w-fit"
                    style={{
                        backgroundColor: '#FFFFFF',
                        border: '1px solid rgba(208,197,181,0.2)',
                        boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
                    }}
                >
                    <span className="text-sm font-bold" style={{ color: '#1B1C1A' }}>
                        {totalDocs} docs
                    </span>
                    <span className="w-1 h-1 rounded-full" style={{ backgroundColor: '#C8A96F' }} />
                    <span className="text-sm font-bold" style={{ color: '#1B1C1A' }}>
                        {extractedPct}% extracted
                    </span>
                    <span className="w-1 h-1 rounded-full" style={{ backgroundColor: '#C8A96F' }} />
                    <span className="text-sm font-bold" style={{ color: '#1B1C1A' }}>
                        {collections.length} collections
                    </span>
                </div>
            </div>

            {/* ═══ Failed Documents Banner ═══ */}
            {rejectedCount > 0 && (
                <div className="px-6 pt-3">
                    <div
                        className="flex items-center justify-between px-4 py-3 rounded-xl"
                        style={{ backgroundColor: 'rgba(184,92,56,0.06)', border: '1px solid rgba(184,92,56,0.15)' }}
                    >
                        <div className="flex items-center gap-2.5">
                            <button
                                onClick={() => setShowRejected(!showRejected)}
                                className="relative h-5 w-9 rounded-full transition-colors duration-200"
                                style={{ backgroundColor: showRejected ? 'rgba(184,92,56,0.3)' : '#E8E0D4' }}
                            >
                                <div
                                    className="absolute top-0.5 h-4 w-4 rounded-full transition-all duration-200"
                                    style={{
                                        backgroundColor: showRejected ? '#B85C38' : '#78716C',
                                        left: showRejected ? '18px' : '2px',
                                    }}
                                />
                            </button>
                            <span className="text-xs font-semibold" style={{ color: '#B85C38' }}>
                                {rejectedCount} failed document{rejectedCount !== 1 ? 's' : ''}
                            </span>
                        </div>
                        <button
                            onClick={async () => {
                                const user = getCurrentUser();
                                if (!user) return;
                                try {
                                    const res = await reprocessFailedDocuments(user.id);
                                    if (res.requeued > 0) setTimeout(() => window.location.reload(), 1500);
                                } catch (e) {
                                    console.warn('Reprocess failed:', e);
                                }
                            }}
                            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-bold transition-colors"
                            style={{ backgroundColor: 'rgba(107,143,113,0.1)', color: '#6B8F71', border: '1px solid rgba(107,143,113,0.2)' }}
                        >
                            <RefreshCw className="w-3 h-3" />
                            Retry All
                        </button>
                    </div>
                </div>
            )}

            {/* ═══ Search Result Count ═══ */}
            {searchQuery && (
                <div className="px-6 pt-3">
                    <p className="text-xs font-medium" style={{ color: '#78716C' }}>
                        {totalFiltered} result{totalFiltered !== 1 ? 's' : ''} for "{searchQuery}"
                    </p>
                </div>
            )}

            {/* ═══ Document List — Grouped by Collection ═══ */}
            <div className="px-6 pt-4 space-y-10">
                {filteredAndGrouped.length === 0 ? (
                    <div className="text-center py-20">
                        <div
                            className="inline-flex items-center justify-center w-14 h-14 rounded-full mb-4"
                            style={{ backgroundColor: '#F5F0E8' }}
                        >
                            {searchQuery
                                ? <Search className="h-6 w-6" style={{ color: '#78716C' }} />
                                : <FileText className="h-6 w-6" style={{ color: '#78716C' }} />
                            }
                        </div>
                        <h3 className="text-sm font-bold mb-1" style={{ color: '#1B1C1A' }}>
                            {documents.length === 0 ? 'No documents yet' : searchQuery ? 'No documents match' : 'No results'}
                        </h3>
                        <p className="text-xs" style={{ color: '#78716C' }}>
                            {documents.length === 0
                                ? 'Upload documents to see them here.'
                                : searchQuery
                                ? 'Try a different search term or filter.'
                                : 'Try adjusting your filters.'}
                        </p>
                    </div>
                ) : (
                    filteredAndGrouped.map((group) => {
                        const colors = getCollectionColors(group.name);
                        return (
                            <div key={group.collectionId ?? '__unassigned__'}>
                                {/* Section Header */}
                                <div
                                    className="flex items-center justify-between pb-2 mb-4"
                                    style={{ borderBottom: '1px solid rgba(200,169,111,0.25)' }}
                                >
                                    <h2
                                        className="text-xs font-bold uppercase"
                                        style={{ letterSpacing: '0.2em', color: '#4D463A' }}
                                    >
                                        {group.name}
                                    </h2>
                                    <span
                                        className="px-3 py-1 rounded-full text-[10px] font-bold"
                                        style={{
                                            backgroundColor: colors.badgeBg,
                                            color: colors.badgeText,
                                        }}
                                    >
                                        {String(group.docs.length).padStart(2, '0')}
                                    </span>
                                </div>

                                {/* Document Rows */}
                                <div className="space-y-3">
                                    {group.docs.map((doc) => {
                                        const DocIcon = getDocIcon(doc.documentType);
                                        const collColors = getCollectionColors(group.name);
                                        const docType = doc.documentType?.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()) || group.name;
                                        const dateLabel = doc.financialYear
                                            ? `${docType} • FY ${doc.financialYear}`
                                            : doc.createdAt
                                            ? `${docType} • ${formatDate(doc.createdAt)}`
                                            : docType;

                                        return (
                                            <button
                                                key={doc.id}
                                                onClick={() => onNavigateToItemDetail(doc.id)}
                                                className="group w-full flex items-center bg-white rounded-xl overflow-hidden transition-all hover:shadow-md active:scale-[0.98]"
                                                style={{
                                                    boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
                                                    borderLeft: `4px solid ${collColors.border}`,
                                                }}
                                            >
                                                {/* Icon */}
                                                <div className="p-4">
                                                    <div
                                                        className="w-12 h-12 rounded-full flex items-center justify-center"
                                                        style={{ backgroundColor: collColors.iconBg }}
                                                    >
                                                        <DocIcon className="w-5 h-5" style={{ color: collColors.iconColor }} />
                                                    </div>
                                                </div>

                                                {/* Content */}
                                                <div className="flex-grow py-4 pr-4 min-w-0">
                                                    <div className="flex justify-between items-start gap-3">
                                                        <div className="min-w-0">
                                                            <h3 className="font-bold text-sm truncate" style={{ color: '#1B1C1A' }}>
                                                                {docDisplayName(doc)}
                                                            </h3>
                                                            <p
                                                                className="text-[11px] font-medium uppercase mt-0.5 truncate"
                                                                style={{ letterSpacing: '0.05em', color: '#4D463A' }}
                                                            >
                                                                {dateLabel}
                                                            </p>
                                                        </div>
                                                        <div className="flex items-center gap-3 shrink-0">
                                                            <StatusBadge status={doc.parseStatus} />
                                                            <ChevronRight
                                                                className="w-4 h-4 transition-transform group-hover:translate-x-0.5"
                                                                style={{ color: 'rgba(200,169,111,0.4)' }}
                                                            />
                                                        </div>
                                                    </div>
                                                </div>
                                            </button>
                                        );
                                    })}
                                </div>
                            </div>
                        );
                    })
                )}
            </div>
        </div>
    );
}
