import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { Sparkles, TrendingUp, Plus, FileText, Shield, Layers } from "lucide-react";

interface VaultHeroProps {
    totalDocuments: number;
    totalFields: number;
    collectionsCount: number;
    onAddDocument: () => void;
}

export function VaultHero({ totalDocuments, totalFields, collectionsCount, onAddDocument }: VaultHeroProps) {
    const targetScore = Math.min(
        Math.round(
            (totalDocuments > 0 ? 20 : 0) +
            (totalFields > 0 ? Math.min(totalFields / 10, 40) : 0) +
            (collectionsCount > 0 ? Math.min(collectionsCount * 10, 25) : 0) +
            15
        ),
        100
    );

    const [score, setScore] = useState(0);

    useEffect(() => {
        const duration = 1200;
        const steps = 60;
        const increment = targetScore / steps;
        const stepDuration = duration / steps;
        let currentStep = 0;
        const timer = setInterval(() => {
            currentStep += 1;
            setScore(Math.min(Math.round(currentStep * increment), targetScore));
            if (currentStep >= steps) clearInterval(timer);
        }, stepDuration);
        return () => clearInterval(timer);
    }, [targetScore]);

    const radius = 58;
    const circumference = 2 * Math.PI * radius;
    const strokeDashoffset = circumference - (score / 100) * circumference;

    const stats = [
        { icon: FileText, label: "Documents", value: totalDocuments.toString() },
        { icon: Layers, label: "Fields extracted", value: totalFields.toString() },
        { icon: Shield, label: "Collections", value: collectionsCount.toString() },
    ];

    return (
        <motion.section
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: [0.25, 0.46, 0.45, 0.94] }}
            className="relative overflow-hidden rounded-3xl border border-border bg-card"
        >
            {/* Ambient gradients */}
            <div className="absolute inset-0 bg-gradient-to-br from-primary/8 via-transparent to-secondary/6" />

            <div className="relative p-6 md:p-8">
                <div className="flex flex-col lg:flex-row lg:items-center gap-6 lg:gap-10">
                    {/* Left: Text + CTA */}
                    <div className="flex-1 space-y-5">
                        <div className="flex flex-wrap items-center gap-2.5">
                            <div className="inline-flex items-center gap-1.5 rounded-full border border-primary/20 bg-primary/8 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.15em] text-primary-hover">
                                <Sparkles className="h-3 w-3" />
                                Document Vault
                            </div>
                            <div className="rounded-full border border-border bg-surface-2 px-2.5 py-1 text-[11px] font-medium text-soft">
                                Powered by Docling
                            </div>
                        </div>

                        <div>
                            <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-foreground leading-tight">
                                Your structured<br className="hidden sm:block" /> document vault
                            </h1>
                            <p className="mt-2 text-sm leading-relaxed text-soft max-w-md">
                                Upload financial documents — they're automatically classified, extracted, and stored as searchable structured records.
                            </p>
                        </div>

                        {/* Stats row */}
                        <div className="grid grid-cols-3 gap-3">
                            {stats.map((stat) => {
                                const Icon = stat.icon;
                                return (
                                    <div
                                        key={stat.label}
                                        className="rounded-xl border border-border bg-surface-1 px-3 py-3"
                                    >
                                        <div className="flex items-center gap-1.5 mb-1.5">
                                            <Icon className="h-3.5 w-3.5 text-muted-foreground" />
                                            <span className="text-[11px] text-muted-foreground font-medium">{stat.label}</span>
                                        </div>
                                        <p className="text-xl font-semibold text-foreground">{stat.value}</p>
                                    </div>
                                );
                            })}
                        </div>

                        {/* CTA */}
                        <button
                            onClick={onAddDocument}
                            className="group flex items-center gap-2.5 rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground shadow-lg hover:shadow-xl hover:-translate-y-0.5 active:translate-y-0 transition-all duration-200"
                        >
                            <Plus className="h-4 w-4 transition-transform group-hover:rotate-90 duration-300" />
                            Add Document
                        </button>
                    </div>

                    {/* Right: Score ring */}
                    <div className="flex-shrink-0 flex justify-center">
                        <div className="relative w-44 h-44 md:w-48 md:h-48">
                            <svg className="relative z-10 w-full h-full -rotate-90" viewBox="0 0 140 140">
                                <circle cx="70" cy="70" r={radius} fill="none" className="stroke-surface-2" strokeWidth="8" />
                                <defs>
                                    <linearGradient id="vaultScoreGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                        <stop offset="0%" stopColor="var(--primary)" />
                                        <stop offset="50%" stopColor="var(--accent)" />
                                        <stop offset="100%" stopColor="var(--secondary)" />
                                    </linearGradient>
                                </defs>
                                <circle
                                    cx="70" cy="70" r={radius}
                                    fill="none" stroke="url(#vaultScoreGrad)" strokeWidth="8"
                                    strokeDasharray={circumference} strokeDashoffset={strokeDashoffset}
                                    strokeLinecap="round"
                                    className="transition-[stroke-dashoffset] duration-[1200ms] ease-[cubic-bezier(0.4,0,0.2,1)]"
                                />
                            </svg>

                            <div className="absolute inset-0 flex flex-col items-center justify-center">
                                <span className="bg-gradient-to-br from-primary to-accent bg-clip-text text-4xl md:text-5xl font-bold text-transparent">
                                    {score}%
                                </span>
                                <span className="mt-1 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">
                                    Vault Score
                                </span>
                            </div>

                            {/* Insight badge */}
                            <div className="absolute -bottom-2 left-1/2 -translate-x-1/2 flex items-center gap-1.5 rounded-full border border-border bg-surface-1 px-3 py-1.5">
                                <TrendingUp className="h-3 w-3 text-primary" />
                                <span className="text-[11px] font-medium text-soft">
                                    {score >= 80 ? "Excellent" : score >= 50 ? "Growing" : "Getting started"}
                                </span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </motion.section>
    );
}
