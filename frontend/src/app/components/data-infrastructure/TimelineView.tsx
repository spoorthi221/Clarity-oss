import { useState, useMemo } from 'react';
import { motion } from 'motion/react';
import {
    FileText,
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
    ChevronDown,
    AlertTriangle,
    Calendar,
} from 'lucide-react';
import type { VaultDocument } from '../../../lib/api';

interface TimelineViewProps {
    documents: VaultDocument[];
    onSelectDocument: (docId: string) => void;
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

function getDocColorClasses(type?: string): { bg: string; border: string; text: string } {
    const fallback = { bg: 'bg-muted-foreground/10', border: 'border-muted-foreground/15', text: 'text-muted-foreground' };
    if (!type) return fallback;
    if (type.includes('bank') || type.includes('salary') || type.includes('credit_card'))
        return { bg: 'bg-blue-500/10', border: 'border-blue-500/15', text: 'text-blue-400' };
    if (type.includes('tax') || type.includes('form_16') || type.includes('rent'))
        return { bg: 'bg-warn/10', border: 'border-warn/15', text: 'text-warn' };
    if (type.includes('insurance') || type.includes('health'))
        return { bg: 'bg-violet-500/10', border: 'border-violet-500/15', text: 'text-violet-400' };
    if (type.includes('cams') || type.includes('demat') || type.includes('broker') || type.includes('investment'))
        return { bg: 'bg-primary/10', border: 'border-primary/15', text: 'text-primary' };
    if (type.includes('loan'))
        return { bg: 'bg-cyan-500/10', border: 'border-cyan-500/15', text: 'text-cyan-400' };
    return fallback;
}

const MONTH_NAMES = [
    'April', 'May', 'June', 'July', 'August', 'September',
    'October', 'November', 'December', 'January', 'February', 'March',
];

const FY_MONTH_INDICES = [3, 4, 5, 6, 7, 8, 9, 10, 11, 0, 1, 2];

interface MissingHint {
    month: number;
    message: string;
    docType: string;
}

const MISSING_HINTS: MissingHint[] = [
    { month: 5, message: 'Form 16 expected', docType: 'form_16' },
    { month: 6, message: 'Form 16 expected', docType: 'form_16' },
    { month: 2, message: 'Capital gains statement expected', docType: 'capital_gains' },
];

function buildFYOptions(): string[] {
    const now = new Date();
    const currentYear = now.getFullYear();
    const currentMonth = now.getMonth();
    const fyStartYear = currentMonth < 3 ? currentYear - 1 : currentYear;
    const options: string[] = [];
    for (let i = 2; i >= 0; i--) {
        const start = fyStartYear - i;
        const endShort = String(start + 1).slice(-2);
        options.push(`${start}-${endShort}`);
    }
    return options;
}

function getDocDate(doc: VaultDocument): Date | null {
    const dateStr = doc.createdAt || doc.updatedAt;
    if (!dateStr) return null;
    try {
        return new Date(dateStr);
    } catch {
        return null;
    }
}

function docDisplayName(doc: VaultDocument): string {
    const name = doc.fileName || doc.summary || 'Untitled';
    return name.length > 28 ? name.slice(0, 26) + '...' : name;
}

export function TimelineView({ documents, onSelectDocument }: TimelineViewProps) {
    const fyOptions = useMemo(() => buildFYOptions(), []);
    const [selectedFY, setSelectedFY] = useState(fyOptions[fyOptions.length - 1]);
    const [fyDropdownOpen, setFyDropdownOpen] = useState(false);

    const { fyStart, fyEnd } = useMemo(() => {
        const startYear = parseInt(selectedFY.split('-')[0], 10);
        return {
            fyStart: new Date(startYear, 3, 1),
            fyEnd: new Date(startYear + 1, 2, 31, 23, 59, 59),
        };
    }, [selectedFY]);

    const docsByMonth = useMemo(() => {
        const map = new Map<number, VaultDocument[]>();
        for (const doc of documents) {
            if (doc.parseStatus === 'rejected' || doc.parseStatus === 'failed') continue;
            const date = getDocDate(doc);
            if (!date || date < fyStart || date > fyEnd) continue;
            const month = date.getMonth();
            if (!map.has(month)) map.set(month, []);
            map.get(month)!.push(doc);
        }
        return map;
    }, [documents, fyStart, fyEnd]);

    const now = new Date();
    const currentCalendarMonth = now.getMonth();
    const isCurrentFY = now >= fyStart && now <= fyEnd;

    const existingDocTypes = useMemo(() => {
        const types = new Set<string>();
        for (const docs of docsByMonth.values()) {
            for (const doc of docs) {
                if (doc.documentType) types.add(doc.documentType);
            }
        }
        return types;
    }, [docsByMonth]);

    const totalDocsInFY = useMemo(() => {
        let count = 0;
        for (const docs of docsByMonth.values()) count += docs.length;
        return count;
    }, [docsByMonth]);

    return (
        <div className="pt-4 px-5 pb-24 w-full max-w-[460px] mx-auto animate-in fade-in slide-in-from-bottom-2 duration-300">
            {/* FY Selector */}
            <div className="flex items-center justify-between mb-5">
                <div className="flex items-center gap-2">
                    <Calendar className="h-4 w-4 text-muted-foreground" />
                    <span className="text-xs text-muted-foreground">Financial Year</span>
                </div>
                <div className="relative">
                    <button
                        onClick={() => setFyDropdownOpen(!fyDropdownOpen)}
                        className="flex items-center gap-1.5 bg-surface-2 border border-border rounded-lg py-1.5 px-3 text-sm font-medium text-foreground hover:bg-surface-3 transition-colors"
                    >
                        FY {selectedFY}
                        <ChevronDown className={`h-3.5 w-3.5 text-muted-foreground transition-transform ${fyDropdownOpen ? 'rotate-180' : ''}`} />
                    </button>
                    {fyDropdownOpen && (
                        <div className="absolute right-0 top-full mt-1 bg-card border border-border-hover rounded-lg shadow-xl z-50 overflow-hidden min-w-[120px]">
                            {fyOptions.map((fy) => (
                                <button
                                    key={fy}
                                    onClick={() => {
                                        setSelectedFY(fy);
                                        setFyDropdownOpen(false);
                                    }}
                                    className={`w-full text-left px-3 py-2 text-sm transition-colors ${
                                        fy === selectedFY
                                            ? 'bg-surface-3 text-foreground'
                                            : 'text-soft hover:bg-surface-2 hover:text-foreground'
                                    }`}
                                >
                                    FY {fy}
                                </button>
                            ))}
                        </div>
                    )}
                </div>
            </div>

            {/* Summary */}
            <div className="mb-5 text-xs text-muted-foreground">
                {totalDocsInFY} document{totalDocsInFY !== 1 ? 's' : ''} in FY {selectedFY}
            </div>

            {/* Timeline */}
            <div className="relative">
                {/* Vertical line */}
                <div className="absolute left-[18px] top-2 bottom-2 w-px bg-border" />

                {FY_MONTH_INDICES.map((monthIdx, i) => {
                    const monthDocs = docsByMonth.get(monthIdx) || [];
                    const isCurrentMonth = isCurrentFY && monthIdx === currentCalendarMonth;
                    const calendarYear = monthIdx >= 3
                        ? parseInt(selectedFY.split('-')[0], 10)
                        : parseInt(selectedFY.split('-')[0], 10) + 1;

                    const hints = MISSING_HINTS.filter(
                        (h) => h.month === monthIdx && !existingDocTypes.has(h.docType)
                    );
                    const monthDate = new Date(calendarYear, monthIdx, 1);
                    const showHints = hints.length > 0 && monthDate <= now;

                    return (
                        <motion.div
                            key={`${monthIdx}-${calendarYear}`}
                            initial={{ opacity: 0, y: 12 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: i * 0.03, duration: 0.25 }}
                            className="relative pl-10 pb-5 last:pb-0"
                        >
                            {/* Month marker dot */}
                            <div className="absolute left-[14px] top-[6px] z-10">
                                {isCurrentMonth ? (
                                    <div className="relative">
                                        <div className="h-[10px] w-[10px] rounded-full bg-primary" />
                                        <div className="absolute inset-0 h-[10px] w-[10px] rounded-full bg-primary animate-ping opacity-40" />
                                    </div>
                                ) : monthDocs.length > 0 ? (
                                    <div className="h-[10px] w-[10px] rounded-full bg-surface-3 border-2 border-background" />
                                ) : (
                                    <div className="h-[6px] w-[6px] rounded-full bg-border mt-0.5 ml-0.5" />
                                )}
                            </div>

                            {/* Month label */}
                            <div className="flex items-center gap-2 mb-2">
                                <span className={`text-xs font-semibold tracking-wide ${
                                    isCurrentMonth ? 'text-primary' : monthDocs.length > 0 ? 'text-soft' : 'text-muted-foreground'
                                }`}>
                                    {MONTH_NAMES[i]} {calendarYear}
                                </span>
                                {isCurrentMonth && (
                                    <span className="text-[10px] font-medium text-primary/70 bg-primary/10 border border-primary/15 rounded-full px-2 py-0.5">
                                        Now
                                    </span>
                                )}
                                {monthDocs.length > 0 && (
                                    <span className="text-[10px] text-muted-foreground">
                                        {monthDocs.length}
                                    </span>
                                )}
                            </div>

                            {/* Document cards */}
                            {monthDocs.length > 0 && (
                                <div className="space-y-1.5">
                                    {monthDocs.map((doc, docIdx) => {
                                        const DocIcon = getDocIcon(doc.documentType);
                                        const docColors = getDocColorClasses(doc.documentType);
                                        return (
                                            <motion.button
                                                key={doc.id}
                                                initial={{ opacity: 0, x: -8 }}
                                                animate={{ opacity: 1, x: 0 }}
                                                transition={{ delay: i * 0.03 + docIdx * 0.05, duration: 0.2 }}
                                                onClick={() => onSelectDocument(doc.id)}
                                                className="w-full flex items-center gap-2.5 bg-card border border-border rounded-lg p-2.5 hover:bg-surface-2 hover:border-border-hover transition-all text-left group"
                                            >
                                                <div
                                                    className={`flex-shrink-0 flex items-center justify-center h-8 w-8 rounded-md border ${docColors.bg} ${docColors.border}`}
                                                >
                                                    <DocIcon className={`h-3.5 w-3.5 ${docColors.text}`} />
                                                </div>
                                                <div className="flex-1 min-w-0">
                                                    <p className="text-[13px] font-medium text-foreground truncate group-hover:text-foreground transition-colors">
                                                        {docDisplayName(doc)}
                                                    </p>
                                                    <p className="text-[10px] text-muted-foreground truncate mt-0.5">
                                                        {doc.documentType?.replace(/_/g, ' ') || 'Document'}
                                                    </p>
                                                </div>
                                            </motion.button>
                                        );
                                    })}
                                </div>
                            )}

                            {/* Missing document hints */}
                            {showHints && monthDocs.length === 0 && (
                                <div className="space-y-1">
                                    {hints.map((hint) => (
                                        <div
                                            key={hint.docType}
                                            className="flex items-center gap-2 py-1.5 px-2.5 rounded-md border border-dashed border-warn/15 bg-warn/5"
                                        >
                                            <AlertTriangle className="h-3 w-3 text-warn/50 flex-shrink-0" />
                                            <span className="text-[11px] text-warn/60">{hint.message}</span>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </motion.div>
                    );
                })}
            </div>
        </div>
    );
}
