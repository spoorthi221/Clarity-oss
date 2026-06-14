import { ReactNode } from "react";
import { Pressable, StyleProp, StyleSheet, View, ViewStyle } from "react-native";
import Animated from "react-native-reanimated";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { PRESETS, usePressScale } from "@/src/animations";

// Module-level animated component (per standing rule: never recreate
// Animated components inside render). Used only when AppCard is given
// an onPress prop.
const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

type AppCardProps = {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
  elevated?: boolean;
  /**
   * When provided, the card becomes pressable and receives subtle
   * press-scale feedback (cardScale = 0.98 — less than buttons since
   * cards are larger). Without onPress, the card stays a static View.
   */
  onPress?: () => void;
  disabled?: boolean;
  accessibilityLabel?: string;
  accessibilityHint?: string;
};

export function AppCard({
  children,
  style,
  elevated = true,
  onPress,
  disabled,
  accessibilityLabel,
  accessibilityHint,
}: AppCardProps) {
  if (onPress) {
    return (
      <PressableCard
        onPress={onPress}
        style={style}
        elevated={elevated}
        disabled={disabled}
        accessibilityLabel={accessibilityLabel}
        accessibilityHint={accessibilityHint}
      >
        {children}
      </PressableCard>
    );
  }
  return (
    <View style={[styles.base, elevated ? shadows.sm : null, style]}>{children}</View>
  );
}

// Hook-bearing branch lives in its own component so the static AppCard
// path doesn't pay the hook cost when not pressable.
function PressableCard({
  children,
  style,
  elevated,
  onPress,
  disabled,
  accessibilityLabel,
  accessibilityHint,
}: {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
  elevated?: boolean;
  onPress: () => void;
  disabled?: boolean;
  accessibilityLabel?: string;
  accessibilityHint?: string;
}) {
  const { animatedStyle, onPressIn, onPressOut } = usePressScale({
    scale: PRESETS.press.cardScale,
  });
  return (
    <AnimatedPressable
      onPress={onPress}
      onPressIn={onPressIn}
      onPressOut={onPressOut}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled }}
      style={[
        styles.base,
        elevated ? shadows.sm : null,
        disabled ? styles.disabled : null,
        style,
        animatedStyle,
      ]}
    >
      {children}
    </AnimatedPressable>
  );
}

const styles = StyleSheet.create({
  base: {
    backgroundColor: colors.card,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
  },
  disabled: {
    opacity: 0.5,
  },
});
