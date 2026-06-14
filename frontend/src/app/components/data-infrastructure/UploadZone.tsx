import { useCallback, useRef, useState } from "react";
import { motion } from "motion/react";
import { Upload, AlertCircle } from "lucide-react";

const MAX_FILE_SIZE = 25 * 1024 * 1024;
const ACCEPTED_TYPES = [
    "application/pdf", "image/png", "image/jpeg", "image/jpg", "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
];
const ACCEPTED_EXTENSIONS = ".pdf,.jpg,.jpeg,.png,.csv,.xlsx,.docx";

interface UploadZoneProps {
    onFileSelect?: (file: File) => void;
    onFilesSelect?: (files: File[]) => void;
    multiple?: boolean;
    error?: string | null;
    compact?: boolean;
}

function formatFileSize(bytes: number) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function UploadZone({ onFileSelect, onFilesSelect, multiple = false, error, compact }: UploadZoneProps) {
    const [isDragOver, setIsDragOver] = useState(false);
    const [validationError, setValidationError] = useState<string | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const validateFile = useCallback((file: File): string | null => {
        if (file.size > MAX_FILE_SIZE) {
            return `${file.name} is too large (${formatFileSize(file.size)}). Max 25 MB.`;
        }
        if (!ACCEPTED_TYPES.includes(file.type) && !file.name.match(/\.(pdf|jpg|jpeg|png|csv|xlsx|docx)$/i)) {
            return `${file.name}: unsupported type.`;
        }
        return null;
    }, []);

    const handleFiles = useCallback(
        (files: FileList | File[]) => {
            setValidationError(null);
            const fileArray = Array.from(files);

            for (const file of fileArray) {
                const err = validateFile(file);
                if (err) {
                    setValidationError(err);
                    return;
                }
            }

            if (multiple) {
                onFilesSelect?.(fileArray);
            } else {
                const file = fileArray[0];
                if (file) onFileSelect?.(file);
            }
        },
        [multiple, onFileSelect, onFilesSelect, validateFile]
    );

    const onDragOver = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setIsDragOver(true);
    }, []);

    const onDragLeave = useCallback(() => setIsDragOver(false), []);

    const onDrop = useCallback(
        (e: React.DragEvent) => {
            e.preventDefault();
            setIsDragOver(false);
            if (e.dataTransfer.files?.length) handleFiles(e.dataTransfer.files);
        },
        [handleFiles]
    );

    const onInputChange = useCallback(
        (e: React.ChangeEvent<HTMLInputElement>) => {
            if (e.target.files?.length) handleFiles(e.target.files);
            e.target.value = "";
        },
        [handleFiles]
    );

    const displayError = error || validationError;

    return (
        <div className="space-y-3">
            <motion.div
                onDragOver={onDragOver}
                onDragLeave={onDragLeave}
                onDrop={onDrop}
                onClick={() => fileInputRef.current?.click()}
                whileTap={{ scale: 0.995 }}
                className={`cursor-pointer rounded-xl border-2 border-dashed transition-all duration-200 ${compact ? "p-4" : "p-8"
                    } ${isDragOver
                        ? "border-primary bg-primary/8"
                        : "border-border bg-card hover:border-border-hover hover:bg-surface-2"
                    }`}
            >
                <div className="flex flex-col items-center text-center">
                    <div
                        className={`flex items-center justify-center rounded-xl border ${isDragOver
                                ? "border-primary/30 bg-primary/10"
                                : "border-border bg-surface-2"
                            } ${compact ? "h-10 w-10 mb-2.5" : "h-12 w-12 mb-3"}`}
                    >
                        <Upload
                            className={`${compact ? "h-4 w-4" : "h-5 w-5"} ${isDragOver ? "text-primary" : "text-muted-foreground"
                                } transition-colors`}
                        />
                    </div>

                    <p className={`font-medium text-foreground ${compact ? "text-sm" : "text-sm"}`}>
                        {isDragOver
                            ? `Drop ${multiple ? "files" : "file"} here`
                            : `Drop ${multiple ? "files" : "a file"} or click to browse`}
                    </p>
                    <p className={`mt-1 text-muted-foreground ${compact ? "text-xs" : "text-xs"}`}>
                        PDF, JPG, PNG, CSV, XLSX, DOCX — up to 25 MB
                    </p>
                </div>

                <input
                    ref={fileInputRef}
                    type="file"
                    accept={ACCEPTED_EXTENSIONS}
                    multiple={multiple}
                    onChange={onInputChange}
                    className="hidden"
                />
            </motion.div>

            {displayError && (
                <motion.div
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-start gap-2 rounded-xl border border-loss/15 bg-loss/5 p-3"
                >
                    <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0 text-loss" />
                    <p className="text-sm text-loss/80">{displayError}</p>
                </motion.div>
            )}
        </div>
    );
}
