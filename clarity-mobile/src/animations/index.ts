// ─── Clarity Mobile — Animations Barrel ────────────────────────────────
//   Single import point for the app's animation system.
//
//   Prefer:
//     import { useFadeIn, useSlideUp, PRESETS } from '@/src/animations';
//
//   Or via the theme barrel (re-exported there for convenience):
//     import { useFadeIn } from '@/theme';
// ────────────────────────────────────────────────────────────────────────

export { PRESETS } from "./presets";
export type { Presets } from "./presets";

export {
  useFadeIn,
  useSlideUp,
  useStaggeredEntrance,
  usePressScale,
  useSkeletonToContent,
  useFocusBorder,
  useCountUp,
} from "./hooks";
