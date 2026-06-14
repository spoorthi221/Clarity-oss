import { useEffect, useState } from "react";
import { Pressable, StyleSheet, ViewStyle } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { WifiOff } from "lucide-react-native";
import Animated, {
  runOnJS,
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";
import { AppText } from "@/src/components/ui/AppText";
import { colors, spacing } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";

// Sufficient to slide a one-line banner clear of the safe-area top inset on
// the tallest devices (iPhone Pro Max status bar ≈ 59pt + banner ≈ 44pt).
const HIDDEN_OFFSET = -120;

type OfflineBannerProps = {
  visible: boolean;
  onRetry?: () => void;
  style?: ViewStyle;
};

/**
 * Top-mounted offline indicator. Mount this once at the root layout — it
 * stays out of layout flow when hidden (returns null), so it doesn't add
 * dead space at the top of every screen.
 *
 * Reactive to the `visible` prop: slides DOWN into position when `visible`
 * becomes true, slides UP and unmounts when it becomes false. We don't
 * use the existing `useSlideUp` animation hook because that one is
 * mount-only — it can't replay when a prop toggles. Bidirectional drive
 * via shared values + withTiming is the simplest correct pattern.
 */
export function OfflineBanner({ visible, onRetry, style }: OfflineBannerProps) {
  const insets = useSafeAreaInsets();

  // Mount synchronously when visibility flips on; unmount AFTER the exit
  // animation completes when it flips off. This keeps the banner out of
  // layout flow when fully hidden so screens don't render a dead gap at
  // the top.
  const [shouldRender, setShouldRender] = useState(visible);

  const translateY = useSharedValue(visible ? 0 : HIDDEN_OFFSET);
  const opacity = useSharedValue(visible ? 1 : 0);

  useEffect(() => {
    const config = {
      duration: PRESETS.contentEntrance.duration,
      easing: PRESETS.contentEntrance.easing,
    };
    if (visible) {
      setShouldRender(true);
      translateY.value = withTiming(0, config);
      opacity.value = withTiming(1, config);
    } else {
      translateY.value = withTiming(HIDDEN_OFFSET, config, (finished) => {
        if (finished) {
          runOnJS(setShouldRender)(false);
        }
      });
      opacity.value = withTiming(0, config);
    }
  }, [visible, translateY, opacity]);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ translateY: translateY.value }],
    opacity: opacity.value,
  }));

  if (!shouldRender) return null;

  return (
    <Animated.View
      accessible
      accessibilityRole="alert"
      accessibilityLabel="No internet connection"
      accessibilityLiveRegion="assertive"
      pointerEvents={visible ? "auto" : "none"}
      style={[
        styles.banner,
        { paddingTop: spacing.sm + insets.top },
        animatedStyle,
        style,
      ]}
    >
      <WifiOff size={16} color={colors.error} />
      <AppText variant="bodySm" color="error" style={styles.text}>
        No internet connection
      </AppText>
      {onRetry ? (
        <Pressable
          onPress={onRetry}
          accessibilityRole="button"
          accessibilityLabel="Retry"
          accessibilityHint="Checks for an internet connection"
          hitSlop={8}
          style={({ pressed }) => [styles.retry, pressed && styles.retryPressed]}
        >
          <AppText variant="button" color="primary">
            Retry
          </AppText>
        </Pressable>
      ) : null}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: colors.foreground,
    paddingHorizontal: spacing.lg,
    paddingBottom: spacing.sm,
    gap: spacing.sm,
    minHeight: 44,
  },
  text: {
    flex: 1,
  },
  retry: {
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    minHeight: 32,
    justifyContent: "center",
  },
  retryPressed: {
    opacity: 0.7,
  },
});
