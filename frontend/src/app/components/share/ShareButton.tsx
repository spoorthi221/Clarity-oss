import { useState } from "react";
import { ShareDialog } from "./ShareDialog";

interface ShareButtonProps {
  cardType: "tax_readiness" | "net_worth" | "financial_health";
  label?: string;
  className?: string;
}

export function ShareButton({ cardType, label = "Share", className = "" }: ShareButtonProps) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-indigo-500 to-purple-600 text-white text-sm font-medium hover:opacity-90 transition-opacity ${className}`}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
          <polyline points="16 6 12 2 8 6" />
          <line x1="12" y1="2" x2="12" y2="15" />
        </svg>
        {label}
      </button>
      {open && <ShareDialog cardType={cardType} onClose={() => setOpen(false)} />}
    </>
  );
}
