// ─── Clarity Mobile — Animation Presets ────────────────────────────────
//   Single source of truth for every animation in the app.
//
//   ALL animations must reference these presets — no hardcoded
//   millisecond values, no inline easing curves, no ad-hoc scales.
//
//   Duration source: src/theme/tokens.ts → animation.duration
//   Easing source:   src/theme/easing.ts → easing
//
//   Brand: subtle, professional, fintech. Never bouncy except for
//   the single `success` preset (intentional delight on confirmations).
// ────────────────────────────────────────────────────────────────────────

import { animation } from "@/src/theme/tokens";
import { easing } from "@/src/theme/easing";

export const PRESETS = {
  // ── Screen-level entrance ────────────────────────────────────────
  //   Used by useSlideUp on the root header section of each screen.
  screenEntrance: {
    duration: animation.duration.slow, // 300ms
    easing: easing.standard,
  },

  // ── Content section entrance ─────────────────────────────────────
  //   Used by useFadeIn for body sections that follow the header.
  contentEntrance: {
    duration: animation.duration.base, // 180ms
    easing: easing.standard,
  },

  // ── List stagger ─────────────────────────────────────────────────
  //   useStaggeredEntrance enforces maxItems — items beyond the cap
  //   animate together to keep large lists snappy.
  stagger: {
    itemDelay: 50, // ms between each item
    maxItems: 8,
    duration: animation.duration.base, // 180ms
    easing: easing.standard,
  },

  // ── Press feedback ───────────────────────────────────────────────
  //   Subtle scale-down on press-in, scale-up on press-out.
  //   Buttons compress more than cards (cards are larger surfaces).
  press: {
    duration: animation.duration.fast, // 100ms
    easing: easing.inOut,
    buttonScale: 0.97,
    cardScale: 0.98,
  },

  // ── Tab bar icon active state ────────────────────────────────────
  tab: {
    duration: animation.duration.base, // 180ms
    easing: easing.standard,
    activeScale: 1.08,
  },

  // ── Numeric value transitions (count-up) ─────────────────────────
  //   Used by useCountUp on financial values. 300ms is intentional —
  //   short enough not to delay reading, long enough to register.
  valueChange: {
    duration: animation.duration.slow, // 300ms
    easing: easing.standard,
  },

  // ── Skeleton → content crossfade ─────────────────────────────────
  skeletonExit: {
    duration: animation.duration.base, // 180ms
    easing: easing.standard,
  },

  // ── Skeleton shimmer (continuous loop) ───────────────────────────
  //   The ONE place a hardcoded duration lives — shimmer is not an
  //   event, it's a perpetual loop. 1200ms matches industry shimmer
  //   conventions (Skeleton libraries default ~1000–1500ms).
  shimmer: {
    duration: 1200,
    easing: easing.inOut,
  },

  // ── Success delight (rare) ───────────────────────────────────────
  //   The ONLY preset that uses easing.spring. Reserved for:
  //   • success checkmark after async actions
  //   • upload-complete confirmation
  //   • onboarding-complete moment
  //   Do not use this preset anywhere else.
  success: {
    duration: animation.duration.base, // 180ms
    easing: easing.spring,
    scaleSequence: [0, 1.1, 1.0] as const,
  },

  // ── Inline error entrance ────────────────────────────────────────
  //   Slide-down + fade for form/validation errors.
  errorEntrance: {
    duration: animation.duration.base, // 180ms
    easing: easing.standard,
    offsetY: -8,
  },

  // ── Badge bump (e.g. alert count change) ─────────────────────────
  badgeBump: {
    duration: animation.duration.fast, // 100ms each leg
    easing: easing.inOut,
    scaleSequence: [1.0, 1.2, 1.0] as const,
  },
} as const;

export type Presets = typeof PRESETS;
