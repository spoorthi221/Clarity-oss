import React from 'react';
import type { VaultDocument } from '../../../lib/api';

interface SectionDetailViewProps {
    document: VaultDocument | null;
    sectionTitle: string;
    onBack: () => void;
    onEditItemInfo: () => void;
}

const LABEL_MAP: Record<string, string> = {
    documentType: 'Document type',
    summary: 'Summary',
    tags: 'Tags',
    fileName: 'File name',
    parseStatus: 'Status',
    brand: 'Brand',
    model: 'Model',
    serialNumber: 'Serial number',
    serial_number: 'Serial number',
    category: 'Category',
    itemName: 'Item name',
    purchaseDate: 'Purchase date',
    purchase_date: 'Purchase date',
    pricePaid: 'Price paid',
    price_paid: 'Price paid',
    purchasedFrom: 'Purchased from',
    purchased_from: 'Purchased from',
    store: 'Store',
    notes: 'Notes',
};

function toLabel(key: string): string {
    return LABEL_MAP[key] || key.replace(/([A-Z])/g, ' $1').replace(/^./, (s) => s.toUpperCase()).replace(/_/g, ' ');
}

function formatValue(val: unknown): string {
    if (val == null || val === '') return '—';
    if (typeof val === 'string') return val;
    if (typeof val === 'number') return String(val);
    if (typeof val === 'boolean') return val ? 'Yes' : 'No';
    if (Array.isArray(val)) return val.join(', ');
    if (val instanceof Date) return val.toLocaleDateString();
    return String(val);
}

function formatFileSize(bytes: number) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(s: string | undefined): string {
    if (!s) return '—';
    try {
        const d = new Date(s);
        return isNaN(d.getTime()) ? s : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
    } catch {
        return s;
    }
}

export function SectionDetailView({ document: doc, sectionTitle, onBack, onEditItemInfo }: SectionDetailViewProps) {
    const sd = (doc?.structuredData as Record<string, unknown>) || {};
    const itemName = doc?.fileName || doc?.summary || (sd.itemName as string) || 'Item';

    const essentialFromDoc = (): [string, string][] => {
        const rows: [string, string][] = [];
        if (doc?.documentType) rows.push(['Document type', doc.documentType]);
        if (doc?.summary) rows.push(['Summary', doc.summary]);
        if (doc?.tags?.length) rows.push(['Tags', doc.tags.join(', ')]);
        if (doc?.fileName) rows.push(['File name', doc.fileName]);
        if (doc?.parseStatus) rows.push(['Status', doc.parseStatus === 'completed' ? 'Complete' : doc.parseStatus === 'failed' || doc.parseStatus === 'rejected' ? 'Incomplete' : doc.parseStatus]);
        return rows;
    };

    const getSectionRows = (): [string, string][] => {
        if (sectionTitle === 'Essential Info') return essentialFromDoc();
        if (sectionTitle === 'Key Details') return Object.keys(sd).length ? Object.entries(sd).map(([k, v]) => [toLabel(k), formatValue(v)]) : [];
        return Object.entries(sd).map(([k, v]) => [toLabel(k), formatValue(v)]);
    };

    const sectionRows = getSectionRows();
    const isFileSection = sectionTitle === 'File' || sectionTitle === 'Documents';
    const hasData = sectionRows.length > 0 || isFileSection;

    return (
        <div className="w-full max-w-[430px] mx-auto animate-in fade-in slide-in-from-bottom-2 duration-300">
            <div className="flex items-center justify-between p-3.5 px-5 border-b border-border bg-background sticky top-[61px] z-50">
                <button
                    onClick={onBack}
                    className="w-[34px] h-[34px] rounded-[9px] bg-surface-2 border border-border grid place-items-center text-soft hover:border-primary hover:text-primary transition-all shrink-0"
                >
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3"><path d="m15 18-6-6 6-6" /></svg>
                </button>
                <span className="text-[0.92rem] font-bold text-foreground truncate max-w-[220px]">{sectionTitle}</span>
                <button
                    onClick={onEditItemInfo}
                    className="w-[34px] h-[34px] rounded-[9px] bg-surface-2 border border-border grid place-items-center text-soft hover:border-primary hover:text-primary transition-all shrink-0"
                >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M12 5v14M5 12h14" /></svg>
                </button>
            </div>

            <div className="pt-5 px-5 pb-24">
                <div className="flex items-center gap-3.5 bg-surface-2 border border-border rounded-[24px] p-5 mb-3.5">
                    <div className="w-[52px] h-[52px] rounded-[14px] bg-primary/10 border border-primary/20 grid place-items-center text-primary shrink-0">
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" /><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" /></svg>
                    </div>
                    <div>
                        <h2 className="text-[1.1rem] font-extrabold text-foreground mb-1">{sectionTitle}</h2>
                        <p className="text-[0.77rem] text-soft leading-[1.5]">
                            {isFileSection
                                ? `File and upload info for this document.`
                                : `Details for ${itemName} — ${sectionTitle.toLowerCase()}.`}
                        </p>
                    </div>
                </div>

                {isFileSection && doc && (
                    <div className="mb-4">
                        <div className="flex items-center gap-2 text-[0.67rem] font-bold tracking-[0.09em] uppercase text-muted-foreground mb-2.5">
                            Attached document
                            <div className="flex-1 h-[1px] bg-border" />
                        </div>
                        <div className="flex items-center gap-3 bg-surface-2 border border-border rounded-[16px] p-3 px-3.5">
                            <div className="w-[38px] h-[38px] rounded-[9px] bg-primary/10 grid place-items-center text-primary shrink-0">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /></svg>
                            </div>
                            <div className="flex-1 min-w-0">
                                <div className="text-[0.84rem] font-bold text-foreground mb-[2px] truncate">{doc.fileName}</div>
                                <div className="text-[0.71rem] text-muted-foreground truncate">
                                    {doc.fileType?.toUpperCase?.() || 'File'} · {formatFileSize(doc.fileSize)} · Added {formatDate(doc.createdAt)}
                                </div>
                            </div>
                        </div>
                    </div>
                )}

                {!isFileSection && (
                    <div className="bg-surface-2 border border-border rounded-[20px] p-5">
                        <div className="flex items-start gap-[7px] mb-1">
                            <div className="w-[3px] h-[18px] bg-primary rounded-[2px] mt-[1px] shrink-0" />
                            <div className="text-[0.95rem] font-bold text-foreground">
                                {sectionTitle === 'Essential Info' ? 'Document info' : sectionTitle}
                            </div>
                        </div>
                        {!hasData || sectionRows.length === 0 ? (
                            <p className="text-[0.8rem] text-muted-foreground mt-3">No structured data for this section yet. Upload a document or add details to see them here.</p>
                        ) : (
                            <div className="flex flex-col gap-0 mt-3">
                                {sectionRows.map(([label, value], i) => (
                                    <div
                                        key={label}
                                        className={`flex justify-between items-center py-3.5 ${i < sectionRows.length - 1 ? 'border-b border-border' : ''}`}
                                    >
                                        <div>
                                            <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">{label}</div>
                                            <div className="text-[0.9rem] font-semibold text-foreground">{value}</div>
                                        </div>
                                        <button className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer">
                                            <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                        </button>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                )}

                {isFileSection && (
                    <button className="w-full mt-4 p-[14px] rounded-[16px] bg-transparent border border-border text-soft font-bold text-[0.88rem] flex items-center justify-center gap-2 hover:border-primary hover:text-primary transition-colors">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="17 8 12 3 7 8" /><line x1="12" y1="3" x2="12" y2="15" /></svg>
                        Upload another document
                    </button>
                )}
            </div>
        </div>
    );
}
