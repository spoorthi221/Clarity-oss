import { Easing } from "react-native-reanimated";

/**
 * Easing curves — mirrors the CSS cubic-bezier values in
 * frontend/src/styles/theme.css (--ease-out-expo, --ease-in-out,
 * --ease-spring).
 *
 * Imported from react-native-reanimated (NOT react-native): Reanimated 4
 * requires easing functions passed to withTiming to be worklets. The RN
 * Easing implementation is not workletized and throws
 * `ReanimatedError: The easing function is not a worklet` at runtime.
 * Reanimated re-exports Easing with the same bezier(x1,y1,x2,y2) API and
 * the resulting curves are worklet-safe.
 *
 * Lives in its own file because Easing.bezier factories cannot be frozen
 * by `as const` alongside the primitive token values in ./tokens.ts.
 */
export const easing = {
  standard: Easing.bezier(0.16, 1, 0.3, 1),
  inOut: Easing.bezier(0.4, 0, 0.2, 1),
  spring: Easing.bezier(0.34, 1.56, 0.64, 1),
};

export type EasingName = keyof typeof easing;
