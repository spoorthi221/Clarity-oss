import { motion } from "motion/react";
import {
    Landmark,
    TrendingUp,
    Receipt,
    Shield,
    CreditCard,
    Home,
    FolderOpen,
    ChevronRight,
} from "lucide-react";

interface CollectionCardData {
    id: string;
    icon: typeof Landmark;
    label: string;
    description: string;
    colorClasses: { bg: string; border: string; text: string; countBg: string };
    docCount: number;
}

interface CollectionGridProps {
    documentsByType: Record<string, number>;
    onUploadToCollection: (collectionType: string) => void;
}

export function CollectionGrid({ documentsByType, onUploadToCollection }: CollectionGridProps) {
    const collections: CollectionCardData[] = [
        {
            id: "bank_statement",
            icon: Landmark,
            label: "Banking",
            description: "Statements, salary slips, credit cards",
            colorClasses: { bg: "bg-blue-500/10", border: "border-blue-500/15", text: "text-blue-400", countBg: "bg-blue-500/10 text-blue-400" },
            docCount:
                (documentsByType["bank_statement"] || 0) +
                (documentsByType["salary_slip"] || 0) +
                (documentsByType["credit_card_statement"] || 0),
        },
        {
            id: "portfolio",
            icon: TrendingUp,
            label: "Investments",
            description: "Demat, mutual funds, trade notes",
            colorClasses: { bg: "bg-primary/10", border: "border-primary/15", text: "text-primary", countBg: "bg-primary/10 text-primary" },
            docCount:
                (documentsByType["cams_statement"] || 0) +
                (documentsByType["demat_statement"] || 0) +
                (documentsByType["broker_contract_note"] || 0),
        },
        {
            id: "tax",
            icon: Receipt,
            label: "Tax",
            description: "Form 16, ITR, investment proofs",
            colorClasses: { bg: "bg-warn/10", border: "border-warn/15", text: "text-warn", countBg: "bg-warn/10 text-warn" },
            docCount:
                (documentsByType["tax_return"] || 0) +
                (documentsByType["form_16"] || 0) +
                (documentsByType["investment_proof"] || 0) +
                (documentsByType["rent_receipt"] || 0),
        },
        {
            id: "insurance",
            icon: Shield,
            label: "Insurance",
            description: "Health, life, motor policies",
            colorClasses: { bg: "bg-violet-500/10", border: "border-violet-500/15", text: "text-violet-400", countBg: "bg-violet-500/10 text-violet-400" },
            docCount:
                (documentsByType["insurance_policy"] || 0),
        },
        {
            id: "identity",
            icon: CreditCard,
            label: "Identity",
            description: "KYC, PAN, Aadhaar",
            colorClasses: { bg: "bg-pink-500/10", border: "border-pink-500/15", text: "text-pink-400", countBg: "bg-pink-500/10 text-pink-400" },
            docCount:
                (documentsByType["generic"] || 0),
        },
        {
            id: "loans",
            icon: Home,
            label: "Loans",
            description: "Home loan, personal, vehicle",
            colorClasses: { bg: "bg-cyan-500/10", border: "border-cyan-500/15", text: "text-cyan-400", countBg: "bg-cyan-500/10 text-cyan-400" },
            docCount:
                (documentsByType["loan_sanction"] || 0),
        },
    ];

    const visibleCollections = collections.filter((c, i) => i < 4 || c.docCount > 0);

    return (
        <motion.section
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.05 }}
        >
            <div className="flex items-center gap-2 mb-3">
                <FolderOpen className="h-4 w-4 text-muted-foreground" />
                <h2 className="text-sm font-semibold text-foreground">Collections</h2>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
                {visibleCollections.map((col, i) => {
                    const Icon = col.icon;
                    return (
                        <motion.button
                            key={col.id}
                            initial={{ opacity: 0, scale: 0.97 }}
                            animate={{ opacity: 1, scale: 1 }}
                            transition={{ duration: 0.25, delay: 0.08 + i * 0.04 }}
                            className="text-left rounded-xl border border-border bg-card p-3.5 hover:bg-surface-2 hover:border-border-hover transition-all duration-200 group"
                            onClick={() => onUploadToCollection(col.id)}
                        >
                            <div className="flex items-start justify-between mb-2.5">
                                <div
                                    className={`flex items-center justify-center h-9 w-9 rounded-lg border ${col.colorClasses.bg} ${col.colorClasses.border}`}
                                >
                                    <Icon className={`h-4 w-4 ${col.colorClasses.text}`} />
                                </div>
                                {col.docCount > 0 && (
                                    <span
                                        className={`text-[11px] font-medium px-1.5 py-0.5 rounded-md ${col.colorClasses.countBg}`}
                                    >
                                        {col.docCount}
                                    </span>
                                )}
                            </div>

                            <p className="text-sm font-medium text-foreground mb-0.5">{col.label}</p>
                            <p className="text-[11px] text-muted-foreground leading-relaxed">{col.description}</p>

                            <ChevronRight
                                className="h-3.5 w-3.5 text-muted-foreground mt-2 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                            />
                        </motion.button>
                    );
                })}
            </div>
        </motion.section>
    );
}
