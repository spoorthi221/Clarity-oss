import { ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  View,
} from "react-native";
import Animated from "react-native-reanimated";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { AppText } from "@/src/components/ui/AppText";
import { usePressScale } from "@/src/animations";

// Module-level animated component (per standing rule: never recreate
// Animated components inside render). Wrapping Pressable so the press
// scale animation applies to the whole button as a unit — frame, border,
// background, and content all scale together.
const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

type AppButtonProps = {
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "ghost";
  disabled?: boolean;
  loading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
  accessibilityLabel?: string;
  accessibilityHint?: string;
};

export function AppButton({
  label,
  onPress,
  variant = "primary",
  disabled = false,
  loading = false,
  leftIcon,
  rightIcon,
  accessibilityLabel,
  accessibilityHint,
}: AppButtonProps) {
  const isPrimary = variant === "primary";
  const isGhost = variant === "ghost";
  const { animatedStyle, onPressIn, onPressOut } = usePressScale();

  return (
    <AnimatedPressable
      disabled={disabled || loading}
      onPress={onPress}
      onPressIn={onPressIn}
      onPressOut={onPressOut}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel || label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: disabled || loading, busy: loading }}
      style={[
        styles.base,
        isPrimary && styles.primary,
        !isPrimary && !isGhost && styles.secondary,
        isGhost && styles.ghost,
        disabled && styles.disabled,
        animatedStyle,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={isPrimary ? colors.inverseText : colors.primary} />
      ) : (
        <View style={styles.content}>
          {leftIcon}
          <AppText
            variant="button"
            color={isPrimary ? "inverseText" : "foreground"}
            align="center"
          >
            {label}
          </AppText>
          {rightIcon}
        </View>
      )}
    </AnimatedPressable>
  );
}

const styles = StyleSheet.create({
  base: {
    width: "100%",
    minHeight: 44,
    borderRadius: radii.xl,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm,
  },
  content: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  primary: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
  secondary: {
    backgroundColor: colors.surface2,
    borderColor: colors.surface3,
  },
  ghost: {
    backgroundColor: "transparent",
    borderColor: "transparent",
  },
  disabled: {
    opacity: 0.5,
  },
});
