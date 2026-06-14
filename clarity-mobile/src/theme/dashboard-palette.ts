// ─────────────────────────────────────────────────────────────────────────
// Stitch "The Curator" dashboard palette
//
// Material Design 3 tri-color system used exclusively in the dashboard
// screen (app/(app)/(tabs)/index.tsx). Frozen byte-for-byte from the
// frontend source of truth:
//
//   frontend/src/app/pages/Home.tsx, lines 53-68
//
// This palette intentionally coexists with — but does NOT map to — the
// main Clarity design tokens in ./tokens.ts. It defines its own
// primary/secondary/tertiary tri-color harmony (dark brown / pine /
// rust) which is distinct from Clarity's monochromatic gold palette.
//
// DO NOT use outside of the dashboard screen.
// DO NOT add these values to global tokens.ts.
// DO NOT auto-replace with colors.* — any shift breaks visual parity
//        with the frontend dashboard.
//
// The one divergence from the frontend source is the single-channel
// typo fix on `gold` (#c8a96f → #c8a96e); both are visually identical.
// ─────────────────────────────────────────────────────────────────────────

export const dashboardPalette = {
  // Primary — warm dark brown
  //   Semantically "on-primary-container" in Material 3 (i.e. the color
  //   that sits ON TOP of the primaryContainer gold fill). Used for
  //   iconography, accents, and small-text emphasis.
  primary: "#735b28",

  // Primary container — Clarity signature gold
  //   Value matches colors.primary in tokens.ts (case-insensitive).
  //   Used for filled buttons ("View Detailed Report"), profile avatar
  //   border, and primary CTA surfaces.
  primaryContainer: "#c8a96e",

  // Secondary — deep pine green
  //   Used for the "Markets" quick-action icon. Clarity's standard
  //   secondary is terracotta #B85C38, so this is NOT a drop-in swap.
  secondary: "#44664b",

  // Secondary container — pale mint
  //   Paired with secondary for secondary-level surfaces.
  secondaryContainer: "#c5ecc9",

  // Tertiary — deep rust / burnt sienna
  //   Used for the "Clarity AI" quick-action icon.
  tertiary: "#9a4523",

  // Tertiary container — coral salmon
  //   Paired with tertiary for tertiary-level surfaces.
  tertiaryContainer: "#fb9168",

  // Surface — warm off-white
  //   Dashboard screen background. Differs by 5 channels from Clarity's
  //   colors.background #FAF8F5 (both are imperceptibly warm creams).
  surface: "#fff8f5",

  // SurfaceLowest — pure white
  //   Elevated cards (market cards, alert cards, empty-state CTAs).
  surfaceLowest: "#ffffff",

  // OnSurface — near-black warm text color
  //   Mirrors Clarity's colors.foreground #1C1917 with a 2-channel
  //   warmth shift.
  onSurface: "#1e1b19",

  // OnSurfaceVariant — muted warm grey
  //   Secondary text (greeting label, alert message, section sub-titles).
  //   Drifts from Clarity's colors.mutedForeground #78716C.
  onSurfaceVariant: "#7f7668",

  // Outline — warm neutral border
  //   Card borders, dashed upload CTA. Drifts from Clarity's
  //   colors.border #E8E0D4.
  outline: "#d0c5b5",

  // Gold — Clarity signature gold (typo fix)
  //   Frontend Home.tsx line 65 uses "#c8a96f" (a 1-channel drift from
  //   canonical Clarity primary #c8a96e). The typo is imperceptible to
  //   the eye but creates a false mismatch vs. colors.primary. This
  //   palette corrects the typo; the frontend should be updated to
  //   match in a separate pass.
  gold: "#c8a96e",

  // Sage — dashboard-specific sage green
  //   Used for positive deltas, "Markets" label accents, investments
  //   asset-bar slice. Drifts from Clarity's colors.accent #6B8F71
  //   (#6b8e6d vs #6b8f71 — same hue family, different shade).
  sage: "#6b8e6d",

  // Terracotta — dashboard-specific terracotta
  //   Used for notification dot, loans asset-bar slice, critical alert
  //   accents. Drifts from Clarity's colors.secondary #B85C38.
  terracotta: "#b35a44",
} as const;

export type DashboardPalette = typeof dashboardPalette;

// ─── Alert-row color triples (moved out of index.tsx) ─────────────────
//
// Mirror of frontend Home.tsx lines 81-85 (ALERT_COLORS). The `warning`
// background uses the rgba(200,169,111,*) variant (with the 111 typo)
// — this typo is present in BOTH mobile and frontend. Leaving as-is
// here so the dashboard stays byte-equivalent to the frontend. A joint
// fix (flip `111` → `110` in both codebases) is tracked as a follow-up.
// ─────────────────────────────────────────────────────────────────────

export const dashboardAlertColors: Record<
  "critical" | "warning" | "info",
  { border: string; icon: string; bg: string }
> = {
  critical: {
    border: dashboardPalette.terracotta,
    icon: dashboardPalette.terracotta,
    bg: "rgba(179,90,68,0.08)",
  },
  warning: {
    border: dashboardPalette.gold,
    icon: dashboardPalette.gold,
    // NOTE: `111` typo — present in frontend source too. Do not fix
    // unilaterally.
    bg: "rgba(200,169,111,0.08)",
  },
  info: {
    border: dashboardPalette.sage,
    icon: dashboardPalette.sage,
    bg: "rgba(107,142,109,0.08)",
  },
};
