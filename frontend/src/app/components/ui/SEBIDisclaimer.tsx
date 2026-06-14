/**
 * SEBIDisclaimer — Required by SEBI RA Regulations 2014
 *
 * Must be visible on all pages that display research, market data, stock
 * details, morning briefs, tax intelligence outputs, and workbench outputs.
 */

import { Shield } from "lucide-react";

interface SEBIDisclaimerProps {
  /** Visual variant: "banner" for a prominent card, "inline" for a compact strip */
  variant?: "banner" | "inline";
  /** Extra className on the root element */
  className?: string;
}

export function SEBIDisclaimer({ variant = "inline", className = "" }: SEBIDisclaimerProps) {
  if (variant === "banner") {
    return (
      <div
        className={`rounded-xl p-4 ${className}`}
        style={{
          backgroundColor: "rgba(200,169,111,0.05)",
          border: "1px solid rgba(200,169,111,0.2)",
        }}
      >
        <div className="flex items-start gap-3">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
            style={{ backgroundColor: "rgba(200,169,111,0.1)" }}
          >
            <Shield className="w-4 h-4" style={{ color: "#C8A96F" }} />
          </div>
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider mb-1" style={{ color: "#C8A96F" }}>
              SEBI Disclaimer — RA Regulations 2014
            </p>
            <p className="text-[11px] leading-relaxed" style={{ color: "#78716C" }}>
              Clarity Technologies Private Limited is <strong style={{ color: "#1C1917" }}>NOT</strong> a SEBI‑registered
              Investment Adviser, Portfolio Manager, or Research Analyst. All content — including market data, stock
              analysis, research outputs, morning briefs, and tax intelligence — is provided solely for{" "}
              <strong style={{ color: "#1C1917" }}>educational and informational purposes</strong> and does{" "}
              <strong style={{ color: "#1C1917" }}>NOT</strong> constitute investment advice, a solicitation to buy or
              sell any security, or a recommendation of any financial instrument. Past performance is not indicative of
              future results. Consult a SEBI‑registered adviser before making any investment decision.
            </p>
          </div>
        </div>
      </div>
    );
  }

  // Default: inline / compact strip
  return (
    <div
      className={`flex items-start gap-2 px-3 py-2.5 rounded-lg ${className}`}
      style={{
        backgroundColor: "rgba(200,169,111,0.04)",
        border: "1px solid rgba(200,169,111,0.15)",
      }}
    >
      <Shield className="w-3 h-3 shrink-0 mt-[1px]" style={{ color: "#C8A96F" }} />
      <p className="text-[10px] leading-relaxed" style={{ color: "#A8A29E" }}>
        <span className="font-semibold" style={{ color: "#78716C" }}>SEBI Disclaimer (RA Regulations 2014):</span>{" "}
        Clarity is not a SEBI‑registered Investment Adviser or Research Analyst. All content is for informational
        purposes only and does not constitute investment advice. Please consult a SEBI‑registered professional before
        investing.
      </p>
    </div>
  );
}
