// Single import point for all theme utilities.
// Prefer: import { tokens, typography, easing } from '@/theme';

export {
  tokens,
  colors,
  spacing,
  radii,
  shadows,
  animation,
  motion,
} from "./tokens";
export type { Tokens } from "./tokens";

export { typography, fontFamilies, fontWeights } from "./typography";

export { easing } from "./easing";
export type { EasingName } from "./easing";

export { dashboardPalette, dashboardAlertColors } from "./dashboard-palette";
export type { DashboardPalette } from "./dashboard-palette";

export { useAppFonts } from "./useAppFonts";

// Animation system — presets + UI-thread hooks. Lives outside src/theme/
// (it's a runtime concern, not a token concern) but re-exported here so
// consumers can pull motion + theme from a single barrel.
export * from "../animations";
