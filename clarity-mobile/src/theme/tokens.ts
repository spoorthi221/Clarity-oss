import { ViewStyle } from "react-native";

// ─── Colors ──────────────────────────────────────────────────────────────
//   Mirrors frontend/src/styles/theme.css :root exactly (light mode only).
//   Web-only tokens (sidebar, scrollbar, prose, selection) are intentionally
//   omitted. Glow colors are stored as plain color strings and applied
//   per-component via shadowColor when needed.
// ─────────────────────────────────────────────────────────────────────────
export const colors = {
  // Base
  background: "#FAF8F5",
  foreground: "#1C1917",

  // Card
  card: "#FFFFFF",
  cardBorder: "#E8E0D4",
  cardForeground: "#1C1917",

  // Layered surfaces
  surface1: "#F5F0E8",
  surface2: "#EDE6D9",
  surface3: "#E8E0D4",

  // Primary — Gold
  primary: "#C8A96E",
  primaryPressed: "#B89A5E",
  primaryMuted: "#F5EFE0",
  primaryGlow: "rgba(200,169,110,0.15)",
  primaryForeground: "#FFFFFF",

  // Secondary — Terracotta
  secondary: "#B85C38",
  secondaryPressed: "#A34E2D",
  secondaryMuted: "#FBF0EB",
  secondaryGlow: "rgba(184,92,56,0.15)",
  secondaryForeground: "#FFFFFF",

  // Accent — Sage
  accent: "#6B8F71",
  accentMuted: "#EDF3EE",
  accentGlow: "rgba(107,143,113,0.15)",
  accentForeground: "#FFFFFF",

  // Error / Destructive (frontend --negative / --destructive)
  error: "#DC6B5A",
  errorMuted: "#FDF0EE",
  errorGlow: "rgba(220,107,90,0.12)",
  errorForeground: "#FFFFFF",
  destructive: "#DC6B5A",
  destructiveForeground: "#FFFFFF",

  // Text hierarchy
  muted: "#F5F0E8",
  mutedForeground: "#78716C",
  soft: "#A8A29E",
  // Warm reading color for chat content — used by user message bubbles
  // and the markdown body in AI bubbles (ChatWidgets). Distinct from
  // `foreground` (#1C1917, near-black) which is for headings and high-
  // emphasis surfaces; `chatText` is intentionally softer so long reads
  // feel comfortable on the cream/white bubble backgrounds.
  chatText: "#4D463A",
  // Markdown body / table-cell text color used inside AI message bubbles.
  // Slightly cooler/darker than `chatText` to give markdown copy its own
  // semantic weight without competing with user-bubble text. Mirrors the
  // frontend's web body color so the two surfaces read identically.
  markdownBody: "#3D3830",
  // Inline-code text color — dark gold that sits comfortably on the
  // gold-tint code background (`primaryTint12`). Kept separate from the
  // `chart*` palette because that family is reserved for data viz, not
  // typography.
  codeText: "#735B28",

  // Borders & inputs
  border: "#E8E0D4",
  borderHover: "#D4C9B8",
  inputBackground: "#FFFFFF",
  switchBackground: "#D4C9B8",
  focusBorder: "rgba(200,169,110,0.4)",

  // Popover
  popover: "#FFFFFF",
  popoverForeground: "#1C1917",

  // Financial
  gain: "#6B8F71",
  loss: "#DC6B5A",
  warn: "#C8A96E",
  info: "#6B8F71",

  // Charts
  chart1: "#C8A96E",
  chart2: "#6B8F71",
  chart3: "#B85C38",
  chart4: "#DC6B5A",
  chart5: "#8B7355",

  // ── Tint variants — brand color at fixed opacities ────────────
  //   Canonical transparent overlays derived from primary/secondary/
  //   accent hex. Use when applying a colored background overlay that
  //   should blend with the page surface rather than sit opaque on it.
  //   Frontend equivalents: Tailwind `bg-<color>/<opacity>` utilities.
  primaryTint08: "rgba(200,169,110,0.08)",
  primaryTint12: "rgba(200,169,110,0.12)",
  primaryTint20: "rgba(200,169,110,0.20)",
  primaryTint25: "rgba(200,169,110,0.25)",
  secondaryTint08: "rgba(184,92,56,0.08)",
  secondaryTint20: "rgba(184,92,56,0.20)",
  accentTint08: "rgba(107,143,113,0.08)",
  accentTint20: "rgba(107,143,113,0.20)",

  // ── Scrims — translucent overlays ─────────────────────────────
  //   Used for glass/frosted headers that layer over the page bg
  //   without backdrop-filter (RN has no native backdrop-filter).
  scrimLight: "rgba(255,255,255,0.92)",
  scrimBackground: "rgba(250,248,245,0.92)",

  // Skeleton shimmer highlight — UI only, not a semantic color token.
  //   Used by AppSkeleton's perpetual highlight sweep. Translucent white
  //   at 50% so the parent's surface2 base bleeds through and the sweep
  //   reads as a soft light catching the placeholder shape.
  //   No semantic equivalent exists — the scrim* tokens above are 92%
  //   opacity (frosted overlays), which is wrong for a sweep highlight.
  skeletonHighlight: "rgba(255,255,255,0.5)",

  // Legacy aliases — kept so Phase 4/5 migrations stay mechanical.
  inverseText: "#FFFFFF",
  mutedSoft: "#A8A29E",
  success: "#6B8F71",
  warning: "#C8A96E",
  danger: "#DC6B5A",
} as const;

// ─── Spacing ────────────────────────────────────────────────────────────
export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  x2l: 32,
  x3l: 40,
} as const;

// ─── Border Radius ──────────────────────────────────────────────────────
export const radii = {
  sm: 8,
  md: 10,
  lg: 14,
  xl: 18,
  x2l: 24,
  x3l: 32,
  pill: 9999,
  default: 14,
} as const;

// ─── Shadows ────────────────────────────────────────────────────────────
//   Warm brown tint (#2B2112) fits the cream palette better than pure black.
//   Glow effects from theme.css are color tokens only (see primaryGlow etc.)
//   and do not map 1-to-1 to RN shadows — apply per-component if needed.
// ────────────────────────────────────────────────────────────────────────
export const shadows: Record<"sm" | "md" | "lg", ViewStyle> = {
  sm: {
    shadowColor: "#2B2112",
    shadowOpacity: 0.08,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
  },
  md: {
    shadowColor: "#2B2112",
    shadowOpacity: 0.12,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 4,
  },
  lg: {
    shadowColor: "#2B2112",
    shadowOpacity: 0.16,
    shadowRadius: 18,
    shadowOffset: { width: 0, height: 8 },
    elevation: 8,
  },
};

// ─── Animation ──────────────────────────────────────────────────────────
//   Durations only. Easing lives in ./easing.ts — Easing.bezier factories
//   are incompatible with `as const`.
// ────────────────────────────────────────────────────────────────────────
export const animation = {
  duration: {
    fast: 100,
    base: 180,
    slow: 300,
  },
} as const;

// ─── Legacy `motion` export ─────────────────────────────────────────────
//   Preserved until callers are migrated. New code should use
//   `animation.duration.*` from tokens and `easing.*` from '@/theme'.
// ────────────────────────────────────────────────────────────────────────
export const motion = {
  fast: animation.duration.fast,
  base: animation.duration.base,
  slow: animation.duration.slow,
  easing: {
    standard: "cubic-bezier(0.16, 1, 0.3, 1)",
    emphasized: "cubic-bezier(0.2, 0, 0, 1)",
  },
} as const;

// ─── Grouped namespace (Phase 3 gold-standard entry point) ─────────────
export const tokens = {
  colors,
  spacing,
  borderRadius: radii,
  radii,
  shadows,
  animation,
} as const;

export type Tokens = typeof tokens;
