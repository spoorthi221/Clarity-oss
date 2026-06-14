import { useCallback, useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
    X,
    FileUp,
    FileText,
    CheckCircle2,
    Loader2,
    AlertCircle,
    XCircle,
    Camera,
    Image,
    CloudUpload,
    Shield,
    Landmark,
    Plus,
    ArrowRight,
    Upload,
    BarChart3,
    FileSearch,
    Calculator,
} from "lucide-react";
import {
    uploadDocumentsToVault,
    getDocument,
    type VaultDocument,
} from "../../../lib/api";
import { getCurrentUser } from "../../../lib/auth";
import { UploadZone } from "./UploadZone";
import { getDestinationForDocumentType } from "./documentTaxonomy";

// --- Next Step Suggestions ---
// Maps uploaded document types to contextual next actions.
// Based on backend RELATIONSHIP_RULES in document_pipeline_service.py

type NextStepSuggestion = {
    icon: React.ElementType;
    title: string;
    description: string;
    action: "upload" | "navigate";
    // For "upload" action: resets to idle with a hint
    uploadHint?: string;
    // For "navigate" action: route path
    path?: string;
    color: string;
    bg: string;
};

function getNextSteps(docTypes: string[]): NextStepSuggestion[] {
    const steps: NextStepSuggestion[] = [];
    const types = new Set(docTypes.map(t => t?.toLowerCase()));

    // Form 16 uploaded → suggest Form 26AS for TDS reconciliation
    if (types.has("form_16") && !types.has("form_26as")) {
        steps.push({
            icon: Upload,
            title: "Upload Form 26AS",
            description: "Reconcile your TDS — cross-check employer deductions with IT department records.",
            action: "upload",
            uploadHint: "form_26as",
            color: "#b35a44",
            bg: "rgba(179, 90, 68, 0.08)",
        });
    }

    // Form 26AS uploaded → suggest Form 16 if missing, or go to Tax Planner
    if (types.has("form_26as") && !types.has("form_16")) {
        steps.push({
            icon: Upload,
            title: "Upload Form 16",
            description: "Add your employer TDS certificate to complete TDS reconciliation.",
            action: "upload",
            uploadHint: "form_16",
            color: "#b35a44",
            bg: "rgba(179, 90, 68, 0.08)",
        });
    }

    // Both Form 16 + Form 26AS → go to Tax Planner to see reconciliation
    if (types.has("form_16") && types.has("form_26as")) {
        steps.push({
            icon: Calculator,
            title: "View TDS Reconciliation",
            description: "Your Form 16 and 26AS are ready — see if your TDS matches up.",
            action: "navigate",
            path: "/app/tax-intelligence",
            color: "#6b8e6d",
            bg: "rgba(107, 142, 109, 0.08)",
        });
    }

    // Any tax-related doc → suggest Tax Planner
    const taxDocs = ["form_16", "form_16a", "form_26as", "capital_gains_statement", "salary_slip", "investment_proof", "home_loan_interest_certificate"];
    if (taxDocs.some(t => types.has(t)) && !steps.some(s => s.path === "/app/tax-intelligence")) {
        steps.push({
            icon: Calculator,
            title: "Check Tax Readiness",
            description: "See your ITR filing score and what documents are still missing.",
            action: "navigate",
            path: "/app/tax-intelligence",
            color: "#c8a96f",
            bg: "rgba(200, 169, 111, 0.08)",
        });
    }

    // CAMS / CAS / Demat uploaded → suggest capital gains statement
    if ((types.has("cams_statement") || types.has("cas_statement") || types.has("demat_statement")) && !types.has("capital_gains_statement")) {
        steps.push({
            icon: Upload,
            title: "Upload Capital Gains Statement",
            description: "Complete your investment picture — needed for Schedule CG in ITR.",
            action: "upload",
            uploadHint: "capital_gains_statement",
            color: "#b35a44",
            bg: "rgba(179, 90, 68, 0.08)",
        });
    }

    // Insurance policy uploaded → view vault insights
    if (types.has("insurance_policy")) {
        steps.push({
            icon: FileSearch,
            title: "View Coverage Summary",
            description: "Check if your life and health cover is adequate.",
            action: "navigate",
            path: "/app/data-edge",
            color: "#6b8e6d",
            bg: "rgba(107, 142, 109, 0.08)",
        });
    }

    // Bank statement → suggest viewing cashflow
    if (types.has("bank_statement")) {
        steps.push({
            icon: BarChart3,
            title: "View Cashflow Analysis",
            description: "See your monthly income vs expenses from bank data.",
            action: "navigate",
            path: "/app/data-edge",
            color: "#6b8e6d",
            bg: "rgba(107, 142, 109, 0.08)",
        });
    }

    // Fallback: always suggest uploading another doc if we have < 2 suggestions
    if (steps.length === 0) {
        steps.push({
            icon: Calculator,
            title: "Check Tax Readiness",
            description: "See your ITR filing score and what's still missing.",
            action: "navigate",
            path: "/app/tax-intelligence",
            color: "#c8a96f",
            bg: "rgba(200, 169, 111, 0.08)",
        });
    }

    // Max 2 suggestions to keep it clean
    return steps.slice(0, 2);
}

type UploadStep = "idle" | "uploading" | "classifying" | "extracting" | "completed" | "rejected" | "failed";

interface UploadModalProps {
    isOpen: boolean;
    onClose: () => void;
    collectionHint?: string;
    onUploadComplete?: () => void;
    onNavigate?: (path: string) => void;
}

const MAX_FILE_SIZE = 25 * 1024 * 1024;
const ACCEPTED_TYPES = [
    "application/pdf", "image/png", "image/jpeg", "image/jpg", "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
];

function formatFileSize(bytes: number) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

type UploadResult = {
    fileName: string;
    docId?: string;
    status: "success" | "duplicate" | "error" | "rejected";
    message?: string;
};

// Pipeline step config
const PIPELINE_STEPS = [
    { key: "uploading", label: "Deduplication Check", activeLabel: "Checking for duplicates...", doneLabel: "No duplicates found" },
    { key: "classifying", label: "Classification", activeLabel: "Classifying document...", doneLabel: "Document classified" },
    { key: "extracting", label: "Data Extraction", activeLabel: "Extracting fields...", doneLabel: "Extraction complete" },
    { key: "completed", label: "Smart Filing", activeLabel: "Embedding & categorizing...", doneLabel: "Filed in vault" },
] as const;

const STEP_ORDER: UploadStep[] = ["uploading", "classifying", "extracting", "completed"];

export function UploadModal({ isOpen, onClose, collectionHint, onUploadComplete, onNavigate }: UploadModalProps) {
    const [uploadStep, setUploadStep] = useState<UploadStep>("idle");
    const [uploadProgress, setUploadProgress] = useState(0);
    const [uploadError, setUploadError] = useState<string | null>(null);
    const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
    const [uploadResults, setUploadResults] = useState<UploadResult[]>([]);
    const [processedDocs, setProcessedDocs] = useState<VaultDocument[]>([]);
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const pendingDocIdsRef = useRef<Set<string>>(new Set());
    const fileInputRef = useRef<HTMLInputElement>(null);
    const photoInputRef = useRef<HTMLInputElement>(null);

    useEffect(() => {
        if (isOpen) {
            setUploadStep("idle");
            setUploadProgress(0);
            setUploadError(null);
            setSelectedFiles([]);
            setUploadResults([]);
            setProcessedDocs([]);
            pendingDocIdsRef.current.clear();
        } else {
            if (pollRef.current) clearInterval(pollRef.current);
        }
    }, [isOpen]);

    useEffect(() => {
        return () => { if (pollRef.current) clearInterval(pollRef.current); };
    }, []);

    const pollCountRef = useRef(0);
    const MAX_POLL_ATTEMPTS = 60;

    const startPoll = useCallback(
        (userId: string, docIds: string[]) => {
            if (pollRef.current) clearInterval(pollRef.current);
            pendingDocIdsRef.current = new Set(docIds);
            pollCountRef.current = 0;

            pollRef.current = setInterval(async () => {
                pollCountRef.current += 1;

                if (pollCountRef.current > MAX_POLL_ATTEMPTS) {
                    if (pollRef.current) clearInterval(pollRef.current);
                    const remaining = Array.from(pendingDocIdsRef.current);
                    if (remaining.length > 0) {
                        setUploadResults((prev) =>
                            prev.map((r) =>
                                r.docId && remaining.includes(r.docId)
                                    ? {
                                        ...r,
                                        status: "error" as const,
                                        message: "Processing is taking longer than expected. Check back in a few minutes.",
                                    }
                                    : r
                            )
                        );
                        pendingDocIdsRef.current.clear();
                    }
                    setUploadStep("completed");
                    onUploadComplete?.();
                    return;
                }

                const pending = Array.from(pendingDocIdsRef.current);
                if (pending.length === 0) {
                    if (pollRef.current) clearInterval(pollRef.current);
                    return;
                }

                for (const docId of pending) {
                    try {
                        const res = await getDocument(userId, docId);
                        const doc = res.document;
                        const status = doc.parseStatus;

                        if (status === "classifying") setUploadStep("classifying");
                        else if (status === "extracting") setUploadStep("extracting");
                        else if (status === "completed" || status === "rejected" || status === "failed") {
                            pendingDocIdsRef.current.delete(docId);
                            if (status === "completed") {
                                setProcessedDocs((prev) =>
                                    prev.some((d) => d.id === doc.id) ? prev : [...prev, doc]
                                );
                            } else {
                                setUploadResults((prev) =>
                                    prev.map((r) =>
                                        r.docId === docId
                                            ? {
                                                ...r,
                                                status: status === "rejected" ? "rejected" : "error",
                                                message: doc.rejectionReason || (status === "rejected"
                                                    ? "This doesn't appear to be a financial document."
                                                    : "Processing failed."),
                                            }
                                            : r
                                    )
                                );
                            }
                        }
                    } catch (err: unknown) {
                        const msg = err instanceof Error ? err.message : "";
                        const is404 = msg.includes("404") || msg.toLowerCase().includes("not found");
                        if (is404) {
                            // Document was deleted by backend (rejected or failed classification)
                            pendingDocIdsRef.current.delete(docId);
                            setUploadResults((prev) =>
                                prev.map((r) =>
                                    r.docId === docId
                                        ? {
                                            ...r,
                                            status: "rejected" as const,
                                            message: "This document was not accepted. Only financial, tax, and identity documents can be stored in the vault.",
                                        }
                                        : r
                                )
                            );
                        }
                        // else: transient network error, keep polling
                    }
                }

                if (pendingDocIdsRef.current.size === 0) {
                    if (pollRef.current) clearInterval(pollRef.current);
                    setUploadStep("completed");
                    onUploadComplete?.();
                }
            }, 2000);
        },
        [onUploadComplete]
    );

    const validateFile = useCallback((file: File): string | null => {
        if (file.size > MAX_FILE_SIZE) return `File too large (${formatFileSize(file.size)}). Maximum is 25 MB.`;
        if (!ACCEPTED_TYPES.includes(file.type) && !file.name.match(/\.(pdf|jpg|jpeg|png|csv|xlsx|docx)$/i))
            return `Unsupported file type.`;
        return null;
    }, []);

    const handleUpload = useCallback(
        async (files: File[]) => {
            const user = getCurrentUser();
            if (!user) { setUploadError("Please log in to upload."); return; }

            for (const file of files) {
                const err = validateFile(file);
                if (err) { setUploadError(err); return; }
            }

            setSelectedFiles(files);
            setUploadError(null);
            setUploadStep("uploading");
            setUploadProgress(0);

            try {
                setUploadProgress(30);
                const res = await uploadDocumentsToVault(user.id, files);
                setUploadProgress(80);

                const results: UploadResult[] = [];
                const docIdsToTrack: string[] = [];

                if (res.documents) {
                    for (const r of res.documents) {
                        if (r.docId && r.status === "processing") {
                            results.push({ fileName: r.fileName, docId: r.docId, status: "success" });
                            docIdsToTrack.push(r.docId);
                        } else {
                            results.push({ fileName: r.fileName, status: "error", message: r.reason || r.message });
                        }
                    }
                }

                if (res.duplicates) {
                    for (const d of res.duplicates) {
                        results.push({ fileName: d.fileName, status: "duplicate", message: d.message || "Already in vault" });
                    }
                }

                setUploadResults(results);

                if (docIdsToTrack.length > 0) {
                    setUploadStep("classifying");
                    startPoll(user.id, docIdsToTrack);
                } else if (results.length > 0) {
                    setUploadStep("completed");
                } else {
                    setUploadStep("failed");
                    setUploadError("No files were uploaded.");
                }
            } catch (error: unknown) {
                setUploadStep("failed");
                setUploadError(error instanceof Error ? error.message : "Upload failed.");
            }
        },
        [validateFile, startPoll, onUploadComplete]
    );

    const handleFileInput = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
        const files = Array.from(e.target.files || []);
        if (files.length > 0) handleUpload(files);
        e.target.value = "";
    }, [handleUpload]);

    const resetUpload = useCallback(() => {
        setUploadStep("idle");
        setUploadError(null);
        setSelectedFiles([]);
        setUploadResults([]);
        setProcessedDocs([]);
        pendingDocIdsRef.current.clear();
    }, []);

    if (!isOpen) return null;

    const isProcessing = uploadStep === "uploading" || uploadStep === "classifying" || uploadStep === "extracting";
    const currentStepIdx = STEP_ORDER.indexOf(uploadStep);

    // Get classified doc type from processed docs
    const classifiedType = processedDocs[0]?.documentType?.replace(/_/g, " ");
    const classifiedDestination = getDestinationForDocumentType(processedDocs[0]?.documentType);
    const successCount = processedDocs.length;
    const duplicateCount = uploadResults.filter((r) => r.status === "duplicate").length;
    const rejectedCount = uploadResults.filter((r) => r.status === "rejected").length;
    const errorCount = uploadResults.filter((r) => r.status === "error").length;
    const allRejectedOrFailed = successCount === 0 && (rejectedCount > 0 || errorCount > 0);

    // Extract some fields for the mini preview during extraction
    const extractedFields: { label: string; value: string }[] = [];
    if (processedDocs[0]?.structuredData) {
        const sd = processedDocs[0].structuredData as Record<string, unknown>;
        let count = 0;
        for (const [key, val] of Object.entries(sd)) {
            if (val == null || val === '' || typeof val === 'object') continue;
            if (['type', 'extractedText', 'rawText', 'embeddingId'].includes(key)) continue;
            if (count >= 2) break;
            const label = key.replace(/([A-Z])/g, ' $1').replace(/^./, s => s.toUpperCase()).replace(/_/g, ' ').trim();
            extractedFields.push({ label, value: String(val) });
            count++;
        }
    }

    return (
        <AnimatePresence>
            {/* Backdrop */}
            <motion.div
                key="backdrop"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={onClose}
                className="fixed inset-0 z-[100] bg-black/40 backdrop-blur-sm"
            />

            {/* Dialog — Stitch full-page style */}
            <motion.div
                key="dialog"
                initial={{ opacity: 0, y: 24 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 24 }}
                transition={{ type: "spring", duration: 0.4 }}
                className="fixed inset-0 z-[100] flex items-end md:items-center justify-center p-0 md:p-4"
            >
                <div className="relative w-full max-w-lg rounded-t-2xl md:rounded-2xl bg-background shadow-xl max-h-[92vh] flex flex-col overflow-hidden" style={{ backgroundColor: '#FAF8F5' }}>
                    {/* Header — Stitch nav style */}
                    <div className="flex items-center justify-between px-6 py-4 border-b border-primary/10 shrink-0" style={{ backgroundColor: 'rgba(250, 248, 245, 0.8)', backdropFilter: 'blur(12px)' }}>
                        <div className="w-10" />
                        <h1 className="text-xl font-bold" style={{ fontFamily: 'var(--font-display)' }}>
                            Upload Document
                        </h1>
                        <button
                            onClick={onClose}
                            className="w-10 h-10 flex items-center justify-center rounded-full hover:bg-primary/5 transition-colors"
                        >
                            <X className="h-5 w-5 text-foreground" />
                        </button>
                    </div>

                    {/* Content */}
                    <div className="flex-1 overflow-y-auto px-6 py-6 space-y-6">

                        {/* Hidden file inputs */}
                        <input ref={fileInputRef} type="file" accept=".pdf,.jpg,.jpeg,.png,.csv,.xlsx,.docx" multiple className="hidden" onChange={handleFileInput} />
                        <input ref={photoInputRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={handleFileInput} />

                        {/* === IDLE STATE — Upload Zone === */}
                        {uploadStep === "idle" && (
                            <div className="space-y-4">
                                {/* Drag & Drop Zone — Stitch design */}
                                <div
                                    onClick={() => fileInputRef.current?.click()}
                                    className="flex flex-col items-center justify-center gap-5 rounded-xl border-2 border-dashed border-primary/40 px-8 py-10 cursor-pointer transition-all hover:border-primary/60"
                                    style={{ backgroundColor: '#F5F0E8' }}
                                >
                                    <div className="p-4 rounded-full" style={{ backgroundColor: 'rgba(200, 169, 111, 0.1)' }}>
                                        <CloudUpload className="w-12 h-12 text-primary" />
                                    </div>
                                    <div className="text-center space-y-1">
                                        <p className="text-lg font-bold text-foreground">Drag & drop or tap to upload</p>
                                        <p className="text-sm text-muted-foreground">Supports PDF, JPG, PNG — Max 25MB</p>
                                    </div>
                                    <div className="flex gap-4 w-full max-w-sm" onClick={(e) => e.stopPropagation()}>
                                        <button
                                            onClick={() => photoInputRef.current?.click()}
                                            className="flex-1 flex items-center justify-center gap-2 rounded-full h-11 border border-primary/30 text-foreground text-sm font-semibold hover:bg-primary/5 transition-colors"
                                            style={{ backgroundColor: '#FAF8F5' }}
                                        >
                                            <Camera className="w-4 h-4 text-primary" />
                                            Camera
                                        </button>
                                        <button
                                            onClick={() => fileInputRef.current?.click()}
                                            className="flex-1 flex items-center justify-center gap-2 rounded-full h-11 border border-primary/30 text-foreground text-sm font-semibold hover:bg-primary/5 transition-colors"
                                            style={{ backgroundColor: '#FAF8F5' }}
                                        >
                                            <Image className="w-4 h-4 text-primary" />
                                            Gallery
                                        </button>
                                    </div>
                                </div>

                                {/* Choose from Files button */}
                                <button
                                    onClick={() => fileInputRef.current?.click()}
                                    className="w-full flex items-center justify-center rounded-xl h-12 border-2 border-primary text-primary font-bold hover:bg-primary hover:text-white transition-all"
                                >
                                    Choose from Files
                                </button>

                                {/* Error */}
                                {uploadError && (
                                    <motion.div
                                        initial={{ opacity: 0, y: -4 }}
                                        animate={{ opacity: 1, y: 0 }}
                                        className="flex items-start gap-2 rounded-xl border border-loss/15 bg-loss/5 p-3"
                                    >
                                        <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0 text-loss" />
                                        <p className="text-sm text-loss/80">{uploadError}</p>
                                    </motion.div>
                                )}
                            </div>
                        )}

                        {/* === PROCESSING STATE === */}
                        {isProcessing && (
                            <div className="space-y-6">
                                {/* Document Preview Card */}
                                {selectedFiles.length > 0 && selectedFiles.map((file, i) => {
                                    const result = uploadResults.find((r) => r.fileName === file.name);
                                    const isCompleted = processedDocs.some((d) => d.fileName === file.name);
                                    return (
                                        <div key={i} className="bg-white p-4 rounded-xl shadow-sm border border-primary/10 flex items-center justify-between">
                                            <div className="flex items-center gap-4 min-w-0">
                                                <div className="w-12 h-12 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: 'rgba(200, 169, 111, 0.2)' }}>
                                                    <FileText className="w-5 h-5 text-primary" />
                                                </div>
                                                <div className="min-w-0">
                                                    <h4 className="font-bold text-sm text-foreground truncate">{file.name}</h4>
                                                    <p className="text-xs text-muted-foreground font-medium">
                                                        {formatFileSize(file.size)} •{' '}
                                                        {isCompleted ? (
                                                            <span className="text-accent">Done!</span>
                                                        ) : result?.status === "duplicate" ? (
                                                            <span className="text-primary">Duplicate</span>
                                                        ) : result?.status === "error" || result?.status === "rejected" ? (
                                                            <span className="text-loss">{result.status === "rejected" ? "Rejected" : "Failed"}</span>
                                                        ) : (
                                                            <span className="text-primary italic">Processing...</span>
                                                        )}
                                                    </p>
                                                </div>
                                            </div>
                                            {!isCompleted && result?.status !== "error" && result?.status !== "rejected" && result?.status !== "duplicate" && (
                                                <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin shrink-0" />
                                            )}
                                            {isCompleted && (
                                                <CheckCircle2 className="w-6 h-6 text-accent shrink-0" />
                                            )}
                                        </div>
                                    );
                                })}

                                {/* AI Processing Pipeline — Vertical Timeline (Stitch) */}
                                <div className="space-y-5">
                                    <h2 className="text-2xl font-bold" style={{ fontFamily: 'var(--font-display)' }}>
                                        AI Processing Pipeline
                                    </h2>

                                    <div className="relative">
                                        {/* Vertical line */}
                                        <div className="absolute left-[18px] top-4 bottom-4 w-[2px]">
                                            {PIPELINE_STEPS.map((_, i) => {
                                                const isDone = i < currentStepIdx;
                                                const isActive = i === currentStepIdx;
                                                const isLast = i === PIPELINE_STEPS.length - 1;
                                                return (
                                                    <div
                                                        key={i}
                                                        className="h-1/4"
                                                        style={{
                                                            backgroundColor: isDone ? '#6B8F71'
                                                                : isActive ? 'linear-gradient(to bottom, #6B8F71, #C8A96E)'
                                                                : undefined,
                                                            background: isActive
                                                                ? 'linear-gradient(to bottom, #6B8F71, #C8A96E, #e2e8f0)'
                                                                : isDone ? '#6B8F71' : undefined,
                                                            borderLeft: !isDone && !isActive ? '2px dashed #d1d5db' : undefined,
                                                        }}
                                                    />
                                                );
                                            })}
                                        </div>

                                        {/* Steps */}
                                        <div className="space-y-7 relative">
                                            {PIPELINE_STEPS.map((step, i) => {
                                                const isDone = i < currentStepIdx;
                                                const isActive = i === currentStepIdx;
                                                const isPending = i > currentStepIdx;

                                                return (
                                                    <div key={step.key} className="flex gap-5 pl-0.5">
                                                        {/* Circle */}
                                                        <div className={`z-10 w-9 h-9 rounded-full flex items-center justify-center shrink-0 ring-4 ring-[#FAF8F5]`}
                                                            style={{
                                                                backgroundColor: isDone ? '#6B8F71' : isActive ? 'white' : 'white',
                                                                borderWidth: isActive ? '2px' : isPending ? '2px' : 0,
                                                                borderStyle: 'solid',
                                                                borderColor: isActive ? '#C8A96E' : isPending ? '#e2e8f0' : 'transparent',
                                                                boxShadow: '0 0 0 4px #FAF8F5',
                                                            }}
                                                        >
                                                            {isDone ? (
                                                                <CheckCircle2 className="w-4 h-4 text-white" />
                                                            ) : isActive ? (
                                                                <Loader2 className="w-4 h-4 text-primary animate-spin" />
                                                            ) : (
                                                                <div className="w-2 h-2 rounded-full bg-gray-300" />
                                                            )}
                                                        </div>

                                                        {/* Content */}
                                                        <div className="flex-1 pt-1 space-y-2.5">
                                                            <div>
                                                                <div className="flex items-center gap-2 mb-0.5">
                                                                    <h3 className={`font-bold ${isPending ? 'text-gray-400' : 'text-foreground'}`}>
                                                                        {step.label}
                                                                    </h3>
                                                                    {/* Show classified type badge on classification step */}
                                                                    {i === 1 && isDone && classifiedType && (
                                                                        <span className="px-2 py-0.5 bg-primary/20 text-primary text-[10px] font-bold rounded-full uppercase tracking-wider">
                                                                            {classifiedType}
                                                                        </span>
                                                                    )}
                                                                </div>
                                                                <p className={`text-sm ${isPending ? 'text-gray-400 italic' : isDone ? 'font-medium' : 'text-primary font-medium italic'}`}
                                                                    style={isDone ? { color: '#6B8F71' } : undefined}
                                                                >
                                                                    {isDone ? step.doneLabel
                                                                        : isActive ? step.activeLabel
                                                                        : step.activeLabel}
                                                                </p>
                                                                {/* Filed under info for classification */}
                                                                {i === 1 && isDone && classifiedDestination && (
                                                                    <p className="text-sm text-muted-foreground">
                                                                        Filed under: <span className="text-foreground font-medium">{classifiedDestination.collectionName} / {classifiedDestination.folderName}</span>
                                                                    </p>
                                                                )}
                                                            </div>

                                                            {/* Progress bar for extraction step when active */}
                                                            {i === 2 && isActive && (
                                                                <div className="space-y-2">
                                                                    <div className="space-y-1">
                                                                        <div className="flex justify-between text-[11px] font-bold uppercase tracking-tight text-muted-foreground">
                                                                            <span>Progress</span>
                                                                            <span>75%</span>
                                                                        </div>
                                                                        <div className="w-full h-1.5 bg-gray-200 rounded-full overflow-hidden">
                                                                            <motion.div
                                                                                className="h-full bg-primary rounded-full"
                                                                                initial={{ width: "20%" }}
                                                                                animate={{ width: "75%" }}
                                                                                transition={{ duration: 2, ease: "easeInOut" }}
                                                                            />
                                                                        </div>
                                                                    </div>

                                                                    {/* Mini preview card */}
                                                                    {extractedFields.length > 0 && (
                                                                        <div className="p-3 rounded-lg border border-primary/10 space-y-2" style={{ backgroundColor: '#F5F0E8' }}>
                                                                            {extractedFields.map((f, j) => (
                                                                                <div key={j} className="flex items-center justify-between text-xs">
                                                                                    <span className="text-muted-foreground uppercase tracking-wider font-bold">{f.label}</span>
                                                                                    <span className="font-mono text-foreground flex items-center gap-1">
                                                                                        {f.value}
                                                                                        <CheckCircle2 className="w-3.5 h-3.5 text-accent" />
                                                                                    </span>
                                                                                </div>
                                                                            ))}
                                                                        </div>
                                                                    )}
                                                                </div>
                                                            )}

                                                            {/* Upload progress for first step when active */}
                                                            {i === 0 && isActive && (
                                                                <div className="w-full h-1.5 bg-gray-200 rounded-full overflow-hidden">
                                                                    <motion.div
                                                                        className="h-full rounded-full"
                                                                        style={{ backgroundColor: '#6B8F71' }}
                                                                        initial={{ width: 0 }}
                                                                        animate={{ width: `${uploadProgress}%` }}
                                                                        transition={{ duration: 0.3 }}
                                                                    />
                                                                </div>
                                                            )}
                                                        </div>
                                                    </div>
                                                );
                                            })}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        )}

                        {/* === COMPLETED STATE === */}
                        {uploadStep === "completed" && (
                            <div className="space-y-5">

                                {/* --- REJECTION VIEW --- */}
                                {allRejectedOrFailed ? (
                                    <>
                                        <div className="flex flex-col items-center text-center pt-2 pb-1">
                                            <div
                                                className="w-16 h-16 rounded-full flex items-center justify-center mb-4"
                                                style={{ backgroundColor: "rgba(184,92,56,0.08)" }}
                                            >
                                                <AlertCircle className="w-8 h-8" style={{ color: "#B85C38" }} />
                                            </div>
                                            <p
                                                className="text-xl font-bold leading-tight"
                                                style={{ fontFamily: 'var(--font-display)', color: "#1C1917" }}
                                            >
                                                Not a supported document
                                            </p>
                                            <p className="text-sm mt-2 leading-relaxed max-w-[22rem]" style={{ color: "#6B6259" }}>
                                                Clarity's vault is designed for financial, tax, and identity documents only.
                                            </p>
                                        </div>

                                        {/* Rejected file cards */}
                                        {uploadResults.filter((r) => r.status === "rejected" || r.status === "error").map((r, i) => (
                                            <div
                                                key={i}
                                                className="flex items-center gap-3 p-3.5 rounded-2xl border"
                                                style={{ backgroundColor: "rgba(184,92,56,0.04)", borderColor: "rgba(184,92,56,0.12)" }}
                                            >
                                                <div
                                                    className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
                                                    style={{ backgroundColor: "rgba(184,92,56,0.08)" }}
                                                >
                                                    <FileText className="w-5 h-5" style={{ color: "#B85C38" }} />
                                                </div>
                                                <div className="min-w-0 flex-1">
                                                    <p className="text-sm font-semibold truncate" style={{ color: "#1C1917" }}>{r.fileName}</p>
                                                    <p className="text-xs mt-0.5" style={{ color: "#94897A" }}>Not accepted</p>
                                                </div>
                                            </div>
                                        ))}

                                        {/* What to upload instead */}
                                        <div
                                            className="rounded-2xl border p-4"
                                            style={{ backgroundColor: "rgba(244,236,223,0.5)", borderColor: "rgba(200,169,111,0.14)" }}
                                        >
                                            <p className="text-[10px] font-bold uppercase tracking-[0.18em] mb-3" style={{ color: "#94897A" }}>
                                                Try uploading
                                            </p>
                                            <div className="grid grid-cols-2 gap-2">
                                                {[
                                                    { icon: Landmark, label: "Bank Statement" },
                                                    { icon: FileText, label: "Form 16 / 26AS" },
                                                    { icon: Shield, label: "Insurance Policy" },
                                                    { icon: BarChart3, label: "Investment Proof" },
                                                ].map((item, i) => (
                                                    <div
                                                        key={i}
                                                        className="flex items-center gap-2.5 px-3 py-2.5 rounded-xl"
                                                        style={{ backgroundColor: "rgba(255,255,255,0.8)" }}
                                                    >
                                                        <item.icon className="w-4 h-4 shrink-0" style={{ color: "#9A6B2F" }} />
                                                        <span className="text-xs font-medium" style={{ color: "#6B6259" }}>{item.label}</span>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>

                                        {/* Upload Another (primary for rejection) */}
                                        <button
                                            onClick={resetUpload}
                                            className="w-full flex items-center justify-center gap-2 rounded-2xl h-14 text-sm font-bold text-white shadow-sm hover:opacity-90 transition-opacity"
                                            style={{ background: 'linear-gradient(135deg, #C8A96E, #B89B5E)' }}
                                        >
                                            <Plus className="w-5 h-5" />
                                            Try Another Document
                                        </button>

                                        <button
                                            onClick={onClose}
                                            className="w-full flex items-center justify-center gap-2 rounded-2xl h-12 text-sm font-medium transition-colors hover:bg-black/[0.03]"
                                            style={{ color: "#94897A" }}
                                        >
                                            Close
                                        </button>
                                    </>
                                ) : (
                                    /* --- SUCCESS VIEW --- */
                                    <>
                                        <div
                                            className="relative overflow-hidden rounded-[28px] border p-5"
                                            style={{
                                                background: "linear-gradient(155deg, rgba(255,255,255,0.94) 0%, rgba(244,236,223,0.96) 100%)",
                                                borderColor: "rgba(200,169,111,0.18)",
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
                                                    <div className="min-w-0">
                                                        <div
                                                            className="inline-flex items-center gap-2 rounded-full px-3 py-1 text-[10px] font-bold uppercase tracking-[0.22em]"
                                                            style={{ backgroundColor: "rgba(44,78,52,0.08)", color: "#2C4E34" }}
                                                        >
                                                            <CheckCircle2 className="w-3.5 h-3.5" />
                                                            Upload Complete
                                                        </div>
                                                        <p
                                                            className="text-[1.75rem] font-bold leading-tight mt-3"
                                                            style={{ fontFamily: 'var(--font-display)', color: "#1C1917" }}
                                                        >
                                                            Your document is now in the vault and ready for the next workflow.
                                                        </p>
                                                        <p className="text-sm mt-2 leading-6 max-w-[28rem]" style={{ color: "#6B6259" }}>
                                                            Clarity finished filing the upload and can now use it across document search, tax readiness, and follow-up suggestions.
                                                        </p>
                                                    </div>

                                                    <div className="flex items-center gap-3 shrink-0">
                                                        <div
                                                            className="w-14 h-14 rounded-full flex items-center justify-center"
                                                            style={{ backgroundColor: 'rgba(107, 143, 113, 0.12)' }}
                                                        >
                                                            <CheckCircle2 className="h-7 w-7 text-accent" />
                                                        </div>
                                                    </div>
                                                </div>

                                                <div className="grid gap-3 sm:grid-cols-3">
                                                    <div className="rounded-2xl border px-4 py-4" style={{ backgroundColor: "#FFFFFF", borderColor: "rgba(200,169,111,0.14)" }}>
                                                        <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: "#94897A" }}>Uploaded</p>
                                                        <p className="text-lg font-semibold mt-2" style={{ color: "#2C4E34" }}>{successCount}</p>
                                                        <p className="text-[12px] mt-1" style={{ color: "#6B6259" }}>documents successfully processed</p>
                                                    </div>
                                                    <div className="rounded-2xl border px-4 py-4" style={{ backgroundColor: "#FFFFFF", borderColor: "rgba(200,169,111,0.14)" }}>
                                                        <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: "#94897A" }}>Filed Under</p>
                                                        <p className="text-base font-semibold mt-2" style={{ color: "#9A6B2F" }}>
                                                            {classifiedDestination ? `${classifiedDestination.collectionName} / ${classifiedDestination.folderName}` : "Vault"}
                                                        </p>
                                                        <p className="text-[12px] mt-1" style={{ color: "#6B6259" }}>destination chosen by the classifier</p>
                                                    </div>
                                                    <div className="rounded-2xl border px-4 py-4" style={{ backgroundColor: "#FFFFFF", borderColor: "rgba(200,169,111,0.14)" }}>
                                                        <p className="text-[10px] font-bold uppercase tracking-[0.18em]" style={{ color: "#94897A" }}>Document Type</p>
                                                        <p className="text-base font-semibold mt-2" style={{ color: "#B85C38" }}>
                                                            {classifiedType || "Financial document"}
                                                        </p>
                                                        <p className="text-[12px] mt-1" style={{ color: "#6B6259" }}>ready for downstream tax and vault workflows</p>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>

                                        {/* Processed docs cards */}
                                        {processedDocs.length > 0 && (
                                            <div className="space-y-3">
                                                {processedDocs.map((doc) => {
                                                    const destination = getDestinationForDocumentType(doc.documentType);
                                                    const structuredFieldCount = Object.entries((doc.structuredData || {}) as Record<string, unknown>).filter(([key, val]) => {
                                                        if (val == null || val === '' || typeof val === 'object') return false;
                                                        return !['type', 'extractedText', 'rawText', 'embeddingId'].includes(key);
                                                    }).length;

                                                    return (
                                                    <div key={doc.id} className="flex items-center justify-between p-4 bg-white rounded-[22px] shadow-sm border" style={{ borderColor: 'rgba(200,169,111,0.14)' }}>
                                                        <div className="flex items-center gap-4 min-w-0">
                                                            <div className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0" style={{ backgroundColor: 'rgba(107, 143, 113, 0.1)' }}>
                                                                <FileText className="w-5 h-5 text-accent" />
                                                            </div>
                                                            <div className="min-w-0">
                                                                <p className="text-sm font-bold text-foreground truncate">{doc.fileName}</p>
                                                                {doc.documentType && (
                                                                    <p className="text-[11px] text-muted-foreground">
                                                                        {doc.documentType.replace(/_/g, " ")}
                                                                        {doc.financialYear && ` · FY ${doc.financialYear}`}
                                                                    </p>
                                                                )}
                                                                {destination && (
                                                                    <p className="text-[11px] mt-1" style={{ color: '#6B6259' }}>
                                                                        Filed under {destination.collectionName} / {destination.folderName}
                                                                    </p>
                                                                )}
                                                            </div>
                                                        </div>
                                                        <div className="flex flex-col items-end gap-2 shrink-0">
                                                            {structuredFieldCount > 0 && (
                                                                <span
                                                                    className="inline-flex items-center rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.12em]"
                                                                    style={{ backgroundColor: 'rgba(200,169,111,0.12)', color: '#9A6B2F' }}
                                                                >
                                                                    {structuredFieldCount} fields
                                                                </span>
                                                            )}
                                                            <CheckCircle2 className="w-5 h-5 text-accent shrink-0" />
                                                        </div>
                                                    </div>
                                                    );
                                                })}
                                            </div>
                                        )}

                                        {/* Next step suggestions */}
                                        {processedDocs.length > 0 && (() => {
                                            const docTypes = processedDocs.map(d => d.documentType).filter(Boolean) as string[];
                                            const nextSteps = getNextSteps(docTypes);
                                            if (nextSteps.length === 0) return null;
                                            return (
                                                <motion.div
                                                    initial={{ opacity: 0, y: 8 }}
                                                    animate={{ opacity: 1, y: 0 }}
                                                    transition={{ delay: 0.3 }}
                                                    className="space-y-3 rounded-[26px] border p-4"
                                                    style={{ backgroundColor: 'rgba(255,255,255,0.74)', borderColor: 'rgba(200,169,111,0.14)' }}
                                                >
                                                    <p className="text-[10px] uppercase tracking-[0.2em] font-extrabold" style={{ color: '#94897a' }}>
                                                        Suggested next step
                                                    </p>
                                                    {nextSteps.map((step, i) => {
                                                        const Icon = step.icon;
                                                        return (
                                                            <button
                                                                key={i}
                                                                onClick={() => {
                                                                    if (step.action === "navigate" && step.path) {
                                                                        onClose();
                                                                        onNavigate?.(step.path);
                                                                    } else if (step.action === "upload") {
                                                                        resetUpload();
                                                                    }
                                                                }}
                                                                className="w-full flex items-center gap-4 p-4 rounded-xl border transition-all hover:shadow-md active:scale-[0.98] text-left"
                                                                style={{
                                                                    backgroundColor: step.bg,
                                                                    borderColor: `${step.color}20`,
                                                                }}
                                                            >
                                                                <div
                                                                    className="w-10 h-10 rounded-full flex items-center justify-center shrink-0"
                                                                    style={{ backgroundColor: `${step.color}15` }}
                                                                >
                                                                    <Icon className="w-5 h-5" style={{ color: step.color }} />
                                                                </div>
                                                                <div className="flex-1 min-w-0">
                                                                    <p className="text-sm font-bold" style={{ color: step.color }}>
                                                                        {step.title}
                                                                    </p>
                                                                    <p className="text-xs text-muted-foreground mt-0.5 leading-relaxed">
                                                                        {step.description}
                                                                    </p>
                                                                </div>
                                                                <ArrowRight className="w-4 h-4 shrink-0" style={{ color: step.color }} />
                                                            </button>
                                                        );
                                                    })}
                                                </motion.div>
                                            );
                                        })()}

                                        {/* Duplicate warnings (only in success view) */}
                                        {duplicateCount > 0 && (
                                            <div className="rounded-xl border border-warn/15 bg-primary-muted p-3">
                                                <p className="text-xs font-medium text-warn mb-1.5">Duplicates skipped</p>
                                                {uploadResults.filter((r) => r.status === "duplicate").map((r, i) => (
                                                    <div key={i}>
                                                        <p className="text-xs text-warn/80 font-medium">{r.fileName}</p>
                                                        {r.message && <p className="text-[11px] text-muted-foreground mt-0.5">{r.message}</p>}
                                                    </div>
                                                ))}
                                            </div>
                                        )}

                                        {/* Done button */}
                                        <button
                                            onClick={onClose}
                                            className="w-full flex items-center justify-center gap-2 rounded-2xl h-14 text-sm font-bold text-white shadow-sm hover:opacity-90 transition-opacity"
                                            style={{ background: 'linear-gradient(135deg, #C8A96E, #B89B5E)' }}
                                        >
                                            Done
                                        </button>

                                        {/* Upload Another */}
                                        <button
                                            onClick={resetUpload}
                                            className="w-full flex items-center justify-center gap-2 rounded-2xl h-14 border-2 border-primary text-primary font-bold hover:bg-primary/5 transition-all"
                                        >
                                            <Plus className="w-5 h-5" />
                                            Upload Another Document
                                        </button>
                                    </>
                                )}
                            </div>
                        )}

                        {/* === REJECTED STATE === */}
                        {uploadStep === "rejected" && (
                            <div className="space-y-4 text-center py-6">
                                <XCircle className="mx-auto h-12 w-12 text-warn" />
                                <div>
                                    <p className="text-xl font-bold" style={{ fontFamily: 'var(--font-display)' }}>Not a Supported Document</p>
                                    <p className="text-sm text-muted-foreground mt-2">Try uploading a financial document like a tax form, bank statement, or insurance policy.</p>
                                </div>
                                <button
                                    onClick={resetUpload}
                                    className="w-full rounded-xl h-14 text-sm font-bold text-white hover:opacity-90 transition-opacity"
                                    style={{ background: 'linear-gradient(135deg, #C8A96E, #B89B5E)' }}
                                >
                                    Try another file
                                </button>
                            </div>
                        )}

                        {/* === FAILED STATE === */}
                        {uploadStep === "failed" && (
                            <div className="space-y-4 text-center py-6">
                                <AlertCircle className="mx-auto h-12 w-12 text-loss" />
                                <div>
                                    <p className="text-xl font-bold" style={{ fontFamily: 'var(--font-display)' }}>Something Went Wrong</p>
                                    {uploadError && <p className="text-sm text-muted-foreground mt-2">{uploadError}</p>}
                                </div>
                                <button
                                    onClick={resetUpload}
                                    className="w-full rounded-xl h-14 text-sm font-bold text-white hover:opacity-90 transition-opacity"
                                    style={{ background: 'linear-gradient(135deg, #C8A96E, #B89B5E)' }}
                                >
                                    Try again
                                </button>
                            </div>
                        )}
                    </div>
                </div>
            </motion.div>
        </AnimatePresence>
    );
}
