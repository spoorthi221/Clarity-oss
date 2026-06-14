import { useEffect } from "react";
import { StyleSheet } from "react-native";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";
import { AlertCircle, CheckCircle2, Loader2, type LucideIcon } from "lucide-react-native";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontWeights } from "@/src/theme/typography";
import { AppText } from "@/src/components/ui/AppText";
import { PRESETS } from "@/src/animations";

type StatusBadgeSize = "sm" | "md";

type StatusTextColorKey = "accent" | "error" | "primary";

type StatusConfig = {
  label: string;
  backgroundColor: string;
  textColor: StatusTextColorKey;
  Icon: LucideIcon;
};

function resolveConfig(status: string): StatusConfig {
  if (status === "completed") {
    return {
      label: "Extracted",
      backgroundColor: colors.accentMuted,
      textColor: "accent",
      Icon: CheckCircle2,
    };
  }
  if (status === "failed" || status === "rejected") {
    return {
      label: "Failed",
      backgroundColor: colors.errorMuted,
      textColor: "error",
      Icon: AlertCircle,
    };
  }
  return {
    label: "Processing",
    backgroundColor: colors.primaryMuted,
    textColor: "primary",
    Icon: Loader2,
  };
}

type StatusBadgeProps = {
  status: string;
  size?: StatusBadgeSize;
};

export function StatusBadge({ status, size = "sm" }: StatusBadgeProps) {
  const config = resolveConfig(status);
  const variant = size === "sm" ? "caption" : "label";

  // Entrance animation — scale 0.8 → 1.0 + fade 0 → 1 on mount.
  // Mount-only: when the status prop changes (e.g., processing →
  // completed), the new label/color/bg swap via style props but the
  // entrance does not replay.
  const opacity = useSharedValue(0);
  const scale = useSharedValue(0.8);

  useEffect(() => {
    opacity.value = withTiming(1, {
      duration: PRESETS.press.duration,
      easing: PRESETS.press.easing,
    });
    scale.value = withTiming(1, {
      duration: PRESETS.press.duration,
      easing: PRESETS.press.easing,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const animatedStyle = useAnimatedStyle(() => ({
    opacity: opacity.value,
    transform: [{ scale: scale.value }],
  }));

  return (
    <Animated.View style={[styles.container, { backgroundColor: config.backgroundColor }, animatedStyle]}>
      <AppText variant={variant} color={config.textColor} style={styles.label}>
        {config.label}
      </AppText>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radii.sm,
    overflow: "hidden",
  },
  label: {
    fontSize: 10,
    lineHeight: 14,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.4,
  },
});
