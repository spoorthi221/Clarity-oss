// ─── Clarity Mobile — Animation Hooks ──────────────────────────────────
//   Reusable, UI-thread animation hooks consumed across every screen.
//
//   All animations:
//     • Run on the UI thread via Reanimated worklets
//     • Source duration/easing/scale values from PRESETS — never inline
//     • Are safe to call inside any React component
//
//   Hooks:
//     useFadeIn               — opacity 0 → 1
//     useSlideUp              — translateY offset → 0 with simultaneous fade
//     useStaggeredEntrance    — array of fade+slide styles for a list
//     usePressScale           — press-in / press-out scale feedback
//     useSkeletonToContent    — crossfade skeleton out as content fades in
//     useCountUp              — animate a SharedValue<number> from 0 → target
// ────────────────────────────────────────────────────────────────────────

import { useCallback, useEffect } from "react";
import {
  interpolateColor,
  useAnimatedStyle,
  useSharedValue,
  withDelay,
  withTiming,
  type SharedValue,
} from "react-native-reanimated";

import { colors } from "@/src/theme/tokens";
import { PRESETS } from "./presets";

// ── Internal helper ─────────────────────────────────────────────────────
//   Allocates one fade+translate slot for useStaggeredEntrance.
//   Must be a custom hook (calls useSharedValue/useAnimatedStyle).
function useStaggerSlot(initialTranslateY: number) {
  const opacity = useSharedValue(0);
  const translateY = useSharedValue(initialTranslateY);
  const style = useAnimatedStyle(() => ({
    opacity: opacity.value,
    transform: [{ translateY: translateY.value }],
  }));
  return { opacity, translateY, style };
}

const STAGGER_TRANSLATE_OFFSET = 8;

// ── 1. useFadeIn ────────────────────────────────────────────────────────
//   Fades opacity from 0 to 1 once on mount. Pair with <Animated.View>.
export function useFadeIn(options?: { delay?: number; duration?: number }) {
  const opacity = useSharedValue(0);
  const delay = options?.delay ?? 0;
  const duration = options?.duration ?? PRESETS.contentEntrance.duration;

  useEffect(() => {
    opacity.value = withDelay(
      delay,
      withTiming(1, { duration, easing: PRESETS.contentEntrance.easing }),
    );
    // Entrance fires once on mount — caller-provided delay/duration are
    // captured at first render. Re-running on prop change would replay
    // the animation, which is not what entrance hooks should do.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return useAnimatedStyle(() => ({ opacity: opacity.value }));
}

// ── 2. useSlideUp ───────────────────────────────────────────────────────
//   Slides from translateY=offset to 0 with simultaneous fade.
//   Default offset 24 — large enough to feel like a real entrance,
//   small enough to stay subtle.
export function useSlideUp(options?: {
  offset?: number;
  delay?: number;
  duration?: number;
}) {
  const offset = options?.offset ?? 24;
  const delay = options?.delay ?? 0;
  const duration = options?.duration ?? PRESETS.screenEntrance.duration;

  const opacity = useSharedValue(0);
  const translateY = useSharedValue(offset);

  useEffect(() => {
    opacity.value = withDelay(
      delay,
      withTiming(1, { duration, easing: PRESETS.screenEntrance.easing }),
    );
    translateY.value = withDelay(
      delay,
      withTiming(0, { duration, easing: PRESETS.screenEntrance.easing }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return useAnimatedStyle(() => ({
    opacity: opacity.value,
    transform: [{ translateY: translateY.value }],
  }));
}

// ── 3. useStaggeredEntrance ─────────────────────────────────────────────
//   Returns one animated style per item. Items 0..maxItems-1 stagger
//   normally (50ms apart). Items maxItems.. share the final slot's style
//   so they appear together with the last staggered item — prevents
//   long waits on big lists.
//
//   Always allocates exactly PRESETS.stagger.maxItems hook slots so
//   the React hook count is stable across renders (rules of hooks).
export function useStaggeredEntrance(
  count: number,
  options?: { baseDelay?: number },
) {
  const baseDelay = options?.baseDelay ?? 0;
  const { itemDelay, maxItems, duration, easing } = PRESETS.stagger;

  const slot0 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot1 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot2 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot3 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot4 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot5 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot6 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slot7 = useStaggerSlot(STAGGER_TRANSLATE_OFFSET);
  const slots = [slot0, slot1, slot2, slot3, slot4, slot5, slot6, slot7];

  useEffect(() => {
    const animatedCells = Math.min(Math.max(count, 0), maxItems);
    for (let i = 0; i < animatedCells; i++) {
      const d = baseDelay + i * itemDelay;
      slots[i].opacity.value = withDelay(
        d,
        withTiming(1, { duration, easing }),
      );
      slots[i].translateY.value = withDelay(
        d,
        withTiming(0, { duration, easing }),
      );
    }
    // Mount-only entrance — same reason as useFadeIn.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Map every requested item to a style. Items beyond the cap reuse the
  // final slot's style (animates with item 7).
  const safeCount = Math.max(count, 0);
  const result = new Array(safeCount);
  for (let i = 0; i < safeCount; i++) {
    result[i] = slots[Math.min(i, maxItems - 1)].style;
  }
  return result;
}

// ── 4. usePressScale ────────────────────────────────────────────────────
//   Returns animated style + Pressable handlers. Subtle scale-down on
//   press-in, scale-up on release. Default scale matches the button preset.
export function usePressScale(options?: { scale?: number }) {
  const targetScale = options?.scale ?? PRESETS.press.buttonScale;
  const scale = useSharedValue(1);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
  }));

  const onPressIn = useCallback(() => {
    scale.value = withTiming(targetScale, {
      duration: PRESETS.press.duration,
      easing: PRESETS.press.easing,
    });
  }, [scale, targetScale]);

  const onPressOut = useCallback(() => {
    scale.value = withTiming(1, {
      duration: PRESETS.press.duration,
      easing: PRESETS.press.easing,
    });
  }, [scale]);

  return { animatedStyle, onPressIn, onPressOut };
}

// ── 5. useSkeletonToContent ─────────────────────────────────────────────
//   Crossfades skeleton out and content in when isLoading flips.
//   Both opacities animate over the same duration so there is no flash
//   of empty space mid-transition.
export function useSkeletonToContent(isLoading: boolean) {
  const skeletonOpacity = useSharedValue(isLoading ? 1 : 0);
  const contentOpacity = useSharedValue(isLoading ? 0 : 1);

  useEffect(() => {
    skeletonOpacity.value = withTiming(isLoading ? 1 : 0, {
      duration: PRESETS.skeletonExit.duration,
      easing: PRESETS.skeletonExit.easing,
    });
    contentOpacity.value = withTiming(isLoading ? 0 : 1, {
      duration: PRESETS.skeletonExit.duration,
      easing: PRESETS.skeletonExit.easing,
    });
  }, [isLoading, skeletonOpacity, contentOpacity]);

  const skeletonStyle = useAnimatedStyle(() => ({
    opacity: skeletonOpacity.value,
  }));
  const contentStyle = useAnimatedStyle(() => ({
    opacity: contentOpacity.value,
  }));

  return { skeletonStyle, contentStyle };
}

// ── 6. useFocusBorder ───────────────────────────────────────────────────
//   Smoothly animates a wrapper's borderColor between the unfocused and
//   focused states when an input gains/loses focus. Reads color values
//   from theme tokens (colors.border ↔ colors.focusBorder).
//
//   Usage:
//     const emailBorderStyle = useFocusBorder(focusedInput === "email");
//     <Animated.View style={[styles.inputWrapper, emailBorderStyle]}>
//       <TextInput onFocus={...} onBlur={...} />
//     </Animated.View>
//
//   Duration sourced from PRESETS.press.duration (100ms — fast, focus
//   should feel near-instant but smooth). Easing from PRESETS.press.easing.
//   Runs entirely on the UI thread via useAnimatedStyle + withTiming +
//   interpolateColor.
export function useFocusBorder(isFocused: boolean) {
  const value = useSharedValue(isFocused ? 1 : 0);

  useEffect(() => {
    value.value = withTiming(isFocused ? 1 : 0, {
      duration: PRESETS.press.duration,
      easing: PRESETS.press.easing,
    });
  }, [isFocused, value]);

  return useAnimatedStyle(() => ({
    borderColor: interpolateColor(
      value.value,
      [0, 1],
      [colors.border, colors.focusBorder],
    ),
  }));
}

// ── 7. useCountUp ───────────────────────────────────────────────────────
//   Animates a numeric SharedValue from its current value to `target`.
//   On mount the start is 0 (entrance count-up). When target later
//   changes, the animation interpolates from the current value to the
//   new target — natural for live financial values.
//
//   Consumers read the SharedValue via useAnimatedProps (e.g. SVG text)
//   or useDerivedValue + setNativeProps for plain Text.
export function useCountUp(
  target: number,
  options?: { duration?: number; delay?: number },
): SharedValue<number> {
  const value = useSharedValue(0);
  const duration = options?.duration ?? PRESETS.valueChange.duration;
  const delay = options?.delay ?? 0;

  useEffect(() => {
    value.value = withDelay(
      delay,
      withTiming(target, {
        duration,
        easing: PRESETS.valueChange.easing,
      }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target]);

  return value;
}
