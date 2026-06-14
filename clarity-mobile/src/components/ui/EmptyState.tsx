import { ComponentType, ReactNode, useEffect } from "react";
import { StyleSheet, View, ViewStyle } from "react-native";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from "react-native-reanimated";
import { AppButton } from "@/src/components/ui/AppButton";
import { AppText } from "@/src/components/ui/AppText";
import { colors, spacing } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";

export type EmptyStateIcon = ComponentType<{ size?: number; color?: string }>;

export type EmptyStateVariant = "default" | "search" | "error" | "offline";

type EmptyStateProps = {
  // Required
  title: string;

  // Content
  subtitle?: string;
  icon?: EmptyStateIcon;
  illustration?: ReactNode;

  // Actions
  actionLabel?: string;
  onAction?: () => void;
  secondaryActionLabel?: string;
  onSecondaryAction?: () => void;

  // Variants — drive icon-circle background + icon color
  variant?: EmptyStateVariant;

  // Layout
  compact?: boolean;
  style?: ViewStyle;

  // Accessibility — overrides the auto-composed label
  accessibilityLabel?: string;

  // Extension slot — rendered after actions
  children?: ReactNode;
};

const VARIANT_TOKENS: Record<EmptyStateVariant, { bg: string; iconColor: string }> = {
  default: { bg: colors.primaryTint12, iconColor: colors.primary },
  search: { bg: colors.surface2, iconColor: colors.mutedForeground },
  error: { bg: colors.errorMuted, iconColor: colors.error },
  offline: { bg: colors.surface2, iconColor: colors.mutedForeground },
};

export function EmptyState({
  icon: Icon,
  illustration,
  title,
  subtitle,
  actionLabel,
  onAction,
  secondaryActionLabel,
  onSecondaryAction,
  variant = "default",
  compact = false,
  style,
  accessibilityLabel,
  children,
}: EmptyStateProps) {
  // Icon entrance: fade-in on mount + perpetual gentle vertical float.
  // The float is a perpetual loop — same exception class as PRESETS.shimmer
  // and the orb float in src/features/onboarding/shared.tsx (duration is
  // ambient content, not brand timing).
  const iconOpacity = useSharedValue(0);
  const iconTranslateY = useSharedValue(0);

  useEffect(() => {
    iconOpacity.value = withTiming(1, {
      duration: PRESETS.contentEntrance.duration,
      easing: PRESETS.contentEntrance.easing,
    });
    iconTranslateY.value = withRepeat(
      withSequence(
        withTiming(-4, { duration: 1500, easing: PRESETS.shimmer.easing }),
        withTiming(0, { duration: 1500, easing: PRESETS.shimmer.easing }),
      ),
      -1,
      true,
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const iconStyle = useAnimatedStyle(() => ({
    opacity: iconOpacity.value,
    transform: [{ translateY: iconTranslateY.value }],
  }));

  const variantTokens = VARIANT_TOKENS[variant];
  const composedA11yLabel =
    accessibilityLabel ?? (subtitle ? `${title}. ${subtitle}` : title);

  const circleSize = compact ? 48 : 64;
  const iconSize = compact ? 24 : 32;
  const hasVisual = Boolean(illustration) || Boolean(Icon);

  return (
    <View
      accessible
      accessibilityRole="text"
      accessibilityLabel={composedA11yLabel}
      style={[compact ? styles.containerCompact : styles.container, style]}
    >
      {hasVisual ? (
        <Animated.View
          style={[
            styles.visualWrap,
            iconStyle,
            illustration
              ? null
              : {
                  width: circleSize,
                  height: circleSize,
                  borderRadius: circleSize / 2,
                  backgroundColor: variantTokens.bg,
                },
          ]}
        >
          {illustration
            ? illustration
            : Icon
              ? <Icon size={iconSize} color={variantTokens.iconColor} />
              : null}
        </Animated.View>
      ) : null}

      <AppText variant={compact ? "h4" : "h3"} align="center" style={styles.title}>
        {title}
      </AppText>

      {subtitle ? (
        <AppText
          variant="bodySm"
          color="muted"
          align="center"
          style={styles.subtitle}
        >
          {subtitle}
        </AppText>
      ) : null}

      {actionLabel && onAction ? (
        <View style={styles.actionsWrap}>
          <AppButton
            label={actionLabel}
            onPress={onAction}
            variant="primary"
            accessibilityLabel={actionLabel}
            accessibilityHint="Activates the suggested next step"
          />
          {secondaryActionLabel && onSecondaryAction ? (
            <AppButton
              label={secondaryActionLabel}
              onPress={onSecondaryAction}
              variant="ghost"
              accessibilityLabel={secondaryActionLabel}
            />
          ) : null}
        </View>
      ) : null}

      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: "center",
    paddingVertical: spacing.x2l,
    paddingHorizontal: spacing.xl,
    gap: spacing.sm,
  },
  containerCompact: {
    alignItems: "center",
    paddingVertical: spacing.lg,
    paddingHorizontal: spacing.lg,
    gap: spacing.xs,
  },
  visualWrap: {
    alignItems: "center",
    justifyContent: "center",
    marginBottom: spacing.sm,
  },
  title: {
    color: colors.foreground,
  },
  subtitle: {
    maxWidth: 320,
    lineHeight: 20,
  },
  actionsWrap: {
    width: "100%",
    maxWidth: 320,
    alignSelf: "center",
    marginTop: spacing.md,
    gap: spacing.sm,
  },
});
