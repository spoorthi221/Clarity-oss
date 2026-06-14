import { motion } from "motion/react";
import { Activity, Upload, FileText } from "lucide-react";
import type { VaultDocument } from "../../../lib/api";
import { DocumentCard } from "./DocumentCard";

interface RecentActivityProps {
    documents: VaultDocument[];
    loaded: boolean;
    onDelete?: (docId: string) => void;
}

export function RecentActivity({ documents, loaded, onDelete }: RecentActivityProps) {
    return (
        <motion.section
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.15 }}
            className="rounded-2xl border border-border bg-card p-5"
        >
            <div className="flex items-center gap-2.5 mb-4">
                <div className="flex items-center justify-center h-8 w-8 rounded-lg border border-accent/20 bg-accent/8">
                    <Activity className="h-4 w-4 text-accent" />
                </div>
                <div>
                    <h2 className="text-base font-semibold text-foreground">Recent Activity</h2>
                    <p className="text-[11px] text-muted-foreground">{documents.length} document{documents.length !== 1 ? "s" : ""} in vault</p>
                </div>
            </div>

            <div className="space-y-1.5">
                {loaded && documents.length === 0 && (
                    <div className="rounded-xl border border-dashed border-border bg-surface-1 p-8 text-center">
                        <div className="flex items-center justify-center h-12 w-12 rounded-2xl border border-border bg-surface-2 mx-auto mb-3">
                            <Upload className="h-5 w-5 text-muted-foreground" />
                        </div>
                        <p className="text-sm font-medium text-soft">No documents yet</p>
                        <p className="mt-1 text-xs text-muted-foreground">Upload your first financial document to get started</p>
                    </div>
                )}

                {!loaded && (
                    <div className="space-y-2">
                        {[1, 2, 3].map((i) => (
                            <div key={i} className="flex items-center gap-3 rounded-xl bg-surface-1 px-3.5 py-3 animate-pulse">
                                <div className="h-9 w-9 rounded-lg bg-surface-2" />
                                <div className="flex-1 space-y-2">
                                    <div className="h-3.5 w-32 rounded bg-surface-2" />
                                    <div className="h-2.5 w-24 rounded bg-surface-1" />
                                </div>
                            </div>
                        ))}
                    </div>
                )}

                {documents.map((doc, index) => (
                    <DocumentCard key={doc.id} doc={doc} index={index} onDelete={onDelete} />
                ))}
            </div>
        </motion.section>
    );
}
