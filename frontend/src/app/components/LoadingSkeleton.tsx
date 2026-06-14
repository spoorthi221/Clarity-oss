import { FC } from "react";

// ─── Shared palette (matches app design tokens) ──────────────────────────────
const BG = "#F5F0E8";       // card/shimmer background
const BORDER = "#E8E0D4";   // border

// ─── Primitives ───────────────────────────────────────────────────────────────

interface SkeletonProps {
  height?: string;
  className?: string;
  children?: React.ReactNode;
  style?: React.CSSProperties;
}

/** A single pulsing card block */
export const CardSkeleton: FC<SkeletonProps> = ({ height = "", className = "", children, style }) => (
  <div
    className={`rounded-2xl ${height} ${className}`}
    style={{ backgroundColor: BG, border: `1px solid ${BORDER}`, ...style }}
  >
    {children}
  </div>
);

/** A short pulsing text line */
export const TextSkeleton: FC<SkeletonProps> = ({ height = "h-4", className = "" }) => (
  <div
    className={`rounded-lg ${height} ${className} shimmer`}
    style={{ backgroundColor: "rgba(200,169,111,0.25)" }}
  />
);

// ─── Composed layouts ─────────────────────────────────────────────────────────

/** A tall hero-card skeleton (e.g. Portfolio Valuation on Home) */
export const HeroSkeleton: FC<{ className?: string }> = ({ className = "" }) => (
  <div
    className={`w-full rounded-2xl p-5 ${className}`}
    style={{ backgroundColor: "#FFFFFF", border: `1px solid ${BORDER}` }}
  >
    {/* label */}
    <div className="h-2.5 w-24 rounded mb-2 shimmer" style={{ backgroundColor: BG }} />
    {/* value */}
    <div className="h-5 w-28 rounded-xl mb-2.5 shimmer" style={{ backgroundColor: BG }} />
    {/* subtitle */}
    <div className="h-2.5 w-32 rounded mb-3 shimmer" style={{ backgroundColor: BG }} />
    {/* bottom bar */}
    <div className="h-2 w-full rounded-full shimmer" style={{ backgroundColor: BG }} />
  </div>
);

/**
 * A single-row skeleton that looks like a list item:
 * [icon circle] [title line] [subtitle line]
 */
export const InlineRowSkeleton: FC<{ className?: string }> = ({ className = "" }) => (
  <div
    className={`w-full flex items-center gap-3 p-4 rounded-2xl ${className}`}
    style={{ backgroundColor: "#FFFFFF", border: `1px solid ${BORDER}` }}
  >
    {/* icon */}
    <div className="w-10 h-10 rounded-full shrink-0 shimmer" style={{ backgroundColor: BG }} />
    <div className="flex-1 space-y-1">
      <div className="h-3 w-3/4 rounded-lg shimmer" style={{ backgroundColor: BG }} />
      <div className="h-3 w-1/2 rounded-lg shimmer" style={{ backgroundColor: BG }} />
    </div>
  </div>
);

/** Full-page layout: one hero block + N sections of (label + card) */
export const PageSkeleton: FC<{ count?: number }> = ({ count = 3 }) => (
  <div className="space-y-6">
    <CardSkeleton height="h-24" />
    {Array.from({ length: count }).map((_, i) => (
      <div key={i} className="space-y-3">
        <TextSkeleton height="h-5" className="w-24" />
        <CardSkeleton height="h-32" />
      </div>
    ))}
  </div>
);

/** A responsive grid of pulsing cards */
export const GridSkeleton: FC<{ cols?: number; count?: number }> = ({ cols = 3, count = 6 }) => (
  <div className={`grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-${cols}`}>
    {Array.from({ length: count }).map((_, i) => (
      <CardSkeleton key={i} />
    ))}
  </div>
);
