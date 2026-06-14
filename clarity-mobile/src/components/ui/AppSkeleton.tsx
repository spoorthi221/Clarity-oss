import { useEffect } from "react";
import { LayoutChangeEvent, StyleProp, StyleSheet, View, ViewStyle } from "react-native";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withTiming,
} from "react-native-reanimated";
import { colors, radii } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";

type AppSkeletonProps = {
  width?: number | `${number}%`;
  height?: number;
  borderRadius?: number;
  style?: StyleProp<ViewStyle>;
  // When false, renders a static skeleton with no shimmer animation.
  // Useful for reduced-motion contexts and snapshot testing.
  shimmer?: boolean;
};

export function AppSkeleton({
  width = "100%",
  height = 14,
  borderRadius,
  style,
  shimmer = true,
}: AppSkeletonProps) {
  // Perpetual shimmer sweep — same exception class as documented in
  // PRESETS.shimmer (continuous loop, not a discrete event).
  // A translucent white highlight (50% of container width) translates
  // from off-left to off-right; the parent's overflow: hidden clips it
  // to the skeleton's rounded shape.
  const progress = useSharedValue(0);
  const containerWidth = useSharedValue(0);

  useEffect(() => {
    if (!shimmer) return;
    progress.value = withRepeat(
      withTiming(1, {
        duration: PRESETS.shimmer.duration,
        easing: PRESETS.shimmer.easing,
      }),
      -1,
      false,
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shimmer]);

  const highlightStyle = useAnimatedStyle(() => {
    const w = containerWidth.value;
    if (w === 0) return { opacity: 0 };
    return {
      width: w * 0.5,
      transform: [{ translateX: -w * 0.5 + progress.value * w * 1.5 }],
    };
  });

  const onLayout = (e: LayoutChangeEvent) => {
    containerWidth.value = e.nativeEvent.layout.width;
  };

  return (
    <View
      style={[
        styles.base,
        {
          width,
          height,
          ...(borderRadius !== undefined && { borderRadius }),
        },
        style,
      ]}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      onLayout={onLayout}
    >
      {shimmer ? (
        <Animated.View style={[styles.highlight, highlightStyle]} pointerEvents="none" />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  base: {
    borderRadius: radii.md,
    backgroundColor: colors.surface2,
    opacity: 0.8,
    overflow: "hidden",
  },
  highlight: {
    position: "absolute",
    top: 0,
    bottom: 0,
    backgroundColor: colors.skeletonHighlight,
  },
});
