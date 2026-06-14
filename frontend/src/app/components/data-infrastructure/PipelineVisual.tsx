import { motion } from "motion/react";
import {
    Upload,
    Sparkles,
    CheckCircle2,
    FileUp,
    ArrowRight,
} from "lucide-react";

const stages = [
    {
        id: "upload",
        icon: Upload,
        title: "Upload",
        desc: "Drop PDFs, scans, or images",
        colorClasses: { bg: "bg-primary/10", border: "border-primary/15", text: "text-primary" },
    },
    {
        id: "extract",
        icon: Sparkles,
        title: "Extract",
        desc: "OCR + Docling parsing",
        colorClasses: { bg: "bg-accent/10", border: "border-accent/15", text: "text-accent" },
    },
    {
        id: "review",
        icon: CheckCircle2,
        title: "Validate",
        desc: "Quality checks & flags",
        colorClasses: { bg: "bg-warn/10", border: "border-warn/15", text: "text-warn" },
    },
    {
        id: "save",
        icon: FileUp,
        title: "Store",
        desc: "Structured vault records",
        colorClasses: { bg: "bg-secondary/10", border: "border-secondary/15", text: "text-secondary" },
    },
];

export function PipelineVisual() {
    return (
        <motion.section
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            className="rounded-2xl border border-border bg-card p-5"
        >
            <div className="flex items-center justify-between mb-5">
                <div>
                    <h2 className="text-base font-semibold text-foreground">Processing Pipeline</h2>
                    <p className="text-[11px] text-muted-foreground mt-0.5">How your documents are processed</p>
                </div>
                <div className="rounded-full border border-border bg-surface-2 px-2.5 py-1 text-[10px] font-medium text-muted-foreground">
                    Powered by Docling
                </div>
            </div>

            {/* Desktop: horizontal */}
            <div className="hidden md:flex items-center gap-2">
                {stages.map((stage, i) => {
                    const Icon = stage.icon;
                    return (
                        <div key={stage.id} className="contents">
                            <motion.div
                                initial={{ opacity: 0, y: 12 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ duration: 0.3, delay: 0.25 + i * 0.08 }}
                                className="flex-1 group rounded-xl border border-border bg-card p-4 hover:bg-surface-2 hover:border-border-hover transition-all duration-200"
                            >
                                <div
                                    className={`flex items-center justify-center h-10 w-10 rounded-xl border mb-3 ${stage.colorClasses.bg} ${stage.colorClasses.border}`}
                                >
                                    <Icon className={`h-4.5 w-4.5 ${stage.colorClasses.text}`} />
                                </div>
                                <p className="text-sm font-semibold text-foreground">{stage.title}</p>
                                <p className="mt-1 text-[11px] text-muted-foreground leading-relaxed">{stage.desc}</p>
                            </motion.div>

                            {i < stages.length - 1 && (
                                <ArrowRight className="h-4 w-4 text-muted-foreground flex-shrink-0" />
                            )}
                        </div>
                    );
                })}
            </div>

            {/* Mobile: vertical */}
            <div className="md:hidden space-y-2">
                {stages.map((stage, i) => {
                    const Icon = stage.icon;
                    return (
                        <motion.div
                            key={stage.id}
                            initial={{ opacity: 0, x: -12 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ duration: 0.3, delay: 0.25 + i * 0.06 }}
                            className="flex items-center gap-3 rounded-xl border border-border bg-card p-3"
                        >
                            <div
                                className={`flex items-center justify-center h-9 w-9 rounded-lg border flex-shrink-0 ${stage.colorClasses.bg} ${stage.colorClasses.border}`}
                            >
                                <Icon className={`h-4 w-4 ${stage.colorClasses.text}`} />
                            </div>
                            <div className="flex-1 min-w-0">
                                <p className="text-sm font-semibold text-foreground">{stage.title}</p>
                                <p className="text-[11px] text-muted-foreground">{stage.desc}</p>
                            </div>
                            <div className="flex items-center justify-center h-5 w-5 rounded-full border border-border bg-surface-2 text-[10px] font-semibold text-muted-foreground flex-shrink-0">
                                {i + 1}
                            </div>
                        </motion.div>
                    );
                })}
            </div>
        </motion.section>
    );
}
