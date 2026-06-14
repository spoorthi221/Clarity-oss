import { motion } from "motion/react";
import {
    FileText,
    CheckCircle2,
    Loader2,
    XCircle,
    AlertCircle,
    Trash2,
    Clock,
} from "lucide-react";
import type { VaultDocument } from "../../../lib/api";

interface DocumentCardProps {
    doc: VaultDocument;
    index: number;
    onDelete?: (docId: string) => void;
}

function formatFileSize(bytes: number) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function timeAgo(dateStr?: string) {
    if (!dateStr) return "";
    const seconds = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
    if (seconds < 60) return "Just now";
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    return `${Math.floor(seconds / 86400)}d ago`;
}

function getTypeColorClasses(type?: string): { bg: string; border: string; text: string } {
    if (type?.includes("bank"))
        return { bg: "bg-primary-muted", border: "border-primary/15", text: "text-primary" };
    if (type?.includes("portfolio") || type?.includes("demat") || type?.includes("cams"))
        return { bg: "bg-blue-50", border: "border-blue-200/60", text: "text-blue-600" };
    if (type?.includes("tax") || type?.includes("form_16"))
        return { bg: "bg-amber-50", border: "border-amber-200/60", text: "text-amber-700" };
    return { bg: "bg-violet-50", border: "border-violet-200/60", text: "text-violet-600" };
}

function StatusChip({ status }: { status: string }) {
    switch (status) {
        case "completed":
        case "processed":
            return (
                <div className="flex items-center gap-1 rounded-full border border-gain/15 bg-accent-muted px-2 py-0.5">
                    <CheckCircle2 className="h-3 w-3 text-gain" />
                    <span className="text-[10px] font-semibold text-gain">Done</span>
                </div>
            );
        case "classifying":
        case "extracting":
        case "pending":
        case "processing":
            return (
                <div className="flex items-center gap-1 rounded-full border border-primary/15 bg-primary-muted px-2 py-0.5">
                    <Loader2 className="h-3 w-3 animate-spin text-primary" />
                    <span className="text-[10px] font-semibold text-primary">Processing</span>
                </div>
            );
        case "rejected":
            return (
                <div className="flex items-center gap-1 rounded-full border border-warn/15 bg-primary-muted px-2 py-0.5">
                    <XCircle className="h-3 w-3 text-warn" />
                    <span className="text-[10px] font-semibold text-warn">Rejected</span>
                </div>
            );
        case "failed":
            return (
                <div className="flex items-center gap-1 rounded-full border border-loss/15 bg-negative-muted px-2 py-0.5">
                    <AlertCircle className="h-3 w-3 text-loss" />
                    <span className="text-[10px] font-semibold text-loss">Failed</span>
                </div>
            );
        default:
            return null;
    }
}

export function DocumentCard({ doc, index, onDelete }: DocumentCardProps) {
    const typeColors = getTypeColorClasses(doc.documentType);

    return (
        <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: index * 0.04 }}
            className="group flex items-center gap-3 rounded-xl border border-border bg-white px-3.5 py-3 hover:shadow-md hover:border-border-hover transition-all duration-200"
        >
            {/* Type icon in colored circle */}
            <div
                className={`flex-shrink-0 flex items-center justify-center h-9 w-9 rounded-full border ${typeColors.bg} ${typeColors.border}`}
            >
                <FileText className={`h-4 w-4 ${typeColors.text}`} />
            </div>

            {/* Info */}
            <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground truncate">{doc.fileName}</p>
                <div className="flex items-center gap-2 mt-0.5">
                    <span className="text-[11px] text-muted-foreground">
                        {doc.documentType?.replace(/_/g, " ") || "Processing..."}
                    </span>
                    <span className="text-[11px] text-muted-foreground">·</span>
                    <span className="text-[11px] text-muted-foreground">{formatFileSize(doc.fileSize)}</span>
                </div>
            </div>

            {/* Status + time + delete */}
            <div className="flex items-center gap-2.5 flex-shrink-0">
                <StatusChip status={doc.parseStatus} />

                <div className="flex items-center gap-1 text-[11px] text-muted-foreground">
                    <Clock className="h-3 w-3" />
                    {timeAgo(doc.createdAt)}
                </div>

                {onDelete && (
                    <button
                        onClick={(e) => {
                            e.stopPropagation();
                            onDelete(doc.id);
                        }}
                        className="opacity-0 group-hover:opacity-100 p-1 rounded-lg hover:bg-negative-muted text-muted-foreground hover:text-loss transition-all duration-200"
                    >
                        <Trash2 className="h-3.5 w-3.5" />
                    </button>
                )}
            </div>
        </motion.div>
    );
}
