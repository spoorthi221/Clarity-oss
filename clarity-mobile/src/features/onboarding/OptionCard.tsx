import { memo } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { CheckCircle } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { AppText } from "@/src/components/ui";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { usePressScale } from "@/src/animations";
import type { OnboardingOption } from "./questions";
import { LucideIcon } from "./shared";

export type OptionVariant = "list" | "icon-row" | "bento-small" | "block-row";

type Props = {
  option: OnboardingOption;
  selected: boolean;
  variant: OptionVariant;
  onSelect: (optionId: string) => void;
};

/**
 * Animated Pressable so layout styles (width: 48%, aspectRatio, etc.) sit on
 * the same element that owns the touch handlers — wrapping Pressable in an
 * extra Animated.View broke percentage widths in the bento grid.
 */
const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

function Tappable({
  children,
  onPress,
  style,
  accessibilityLabel,
  selected,
}: {
  children: React.ReactNode;
  onPress: () => void;
  style: any;
  accessibilityLabel: string;
  selected: boolean;
}) {
  // Press feedback via the shared usePressScale hook — drives scale 0.97
  // through PRESETS.press timing/easing. Replaces the previous manual
  // withSpring physics implementation: spring is reserved for the
  // success preset only, and routing through the hook keeps press
  // feedback consistent with AppButton and AppCard.
  const { animatedStyle, onPressIn, onPressOut } = usePressScale();

  return (
    <AnimatedPressable
      onPress={onPress}
      onPressIn={onPressIn}
      onPressOut={onPressOut}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityState={{ selected }}
      style={[style, animatedStyle]}
    >
      {children}
    </AnimatedPressable>
  );
}

export const OptionCard = memo(function OptionCard({
  option,
  selected,
  variant,
  onSelect,
}: Props) {
  const onPress = () => onSelect(option.id);

  if (variant === "icon-row") {
    const label = option.subtitle
      ? `${option.label}. ${option.subtitle}`
      : option.label;
    return (
      <Tappable
        onPress={onPress}
        accessibilityLabel={label}
        selected={selected}
        style={[styles.cardIconRow, selected && styles.selectedAccent]}
      >
        <View style={[styles.iconBubble, selected && styles.iconBubbleSelected]}>
          <LucideIcon
            name={option.icon || ""}
            color={selected ? colors.inverseText : colors.primary}
            size={22}
          />
        </View>
        <View style={styles.content}>
          <AppText variant="label" style={styles.titleUpper}>
            {option.label}
          </AppText>
          {option.subtitle ? (
            <AppText variant="bodySm" color="muted">
              {option.subtitle}
            </AppText>
          ) : null}
        </View>
        {selected ? <CheckCircle size={20} color={colors.primary} /> : null}
      </Tappable>
    );
  }

  if (variant === "bento-small") {
    return (
      <Tappable
        onPress={onPress}
        accessibilityLabel={option.label}
        selected={selected}
        style={[styles.bento, selected && styles.selectedAccent]}
      >
        <View style={styles.bentoIcon}>
          <LucideIcon name={option.icon || ""} color={colors.primary} size={24} />
        </View>
        <AppText variant="bodySm" style={styles.bentoLabel} numberOfLines={2}>
          {option.label}
        </AppText>
        {selected ? (
          <View style={styles.bentoCheck}>
            <CheckCircle size={16} color={colors.primary} />
          </View>
        ) : null}
      </Tappable>
    );
  }

  if (variant === "block-row") {
    const label = option.subtitle
      ? `${option.label}. ${option.subtitle}`
      : option.label;
    return (
      <Tappable
        onPress={onPress}
        accessibilityLabel={label}
        selected={selected}
        style={[styles.blockRow, selected && styles.selectedAccent]}
      >
        <View style={styles.blockHeader}>
          <AppText variant="h2" style={styles.blockTitle}>
            {option.label}
          </AppText>
          {selected ? <CheckCircle size={20} color={colors.primary} /> : null}
        </View>
        {option.subtitle ? (
          <AppText color="muted" style={styles.blockSubtitle}>
            {option.subtitle}
          </AppText>
        ) : null}
      </Tappable>
    );
  }

  const listLabel = option.tier
    ? `${option.tier}. ${option.label}`
    : option.label;
  return (
    <Tappable
      onPress={onPress}
      accessibilityLabel={listLabel}
      selected={selected}
      style={[styles.listRow, selected && styles.selectedAccent]}
    >
      <View style={styles.content}>
        {option.tier ? (
          <AppText variant="label" color="primary" style={styles.tier}>
            {option.tier}
          </AppText>
        ) : null}
        <AppText variant="title" style={styles.listTitle}>
          {option.label}
        </AppText>
      </View>
      {selected ? <CheckCircle size={20} color={colors.primary} /> : null}
    </Tappable>
  );
});

const styles = StyleSheet.create({
  // Shared selected accent — applies to all four variants. Each variant's
  // base style declares which edge(s) carry borderWidth, so primary color
  // only renders on those edges (other edges have width 0 = invisible).
  selectedAccent: {
    borderColor: colors.primary,
    backgroundColor: colors.card,
    ...shadows.sm,
  },
  // ── list (O1: borderBottomWidth: 2 only) ──────────────────────
  listRow: {
    backgroundColor: colors.surface1,
    borderRadius: radii.lg,
    borderBottomWidth: 2,
    borderBottomColor: "transparent",
    padding: spacing.lg,
    flexDirection: "row",
    alignItems: "center",
  },
  content: { flex: 1, gap: spacing.xs },
  tier: { fontSize: 9, letterSpacing: 1, fontWeight: "700" },
  listTitle: { fontSize: 18, color: colors.foreground },
  // ── icon-row (O2: borderLeftWidth: 4 only) ─────────────────────
  cardIconRow: {
    backgroundColor: colors.surface1,
    borderRadius: radii.lg,
    borderLeftWidth: 4,
    borderLeftColor: "transparent",
    padding: spacing.lg,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.lg,
  },
  iconBubble: {
    width: 48,
    height: 48,
    borderRadius: radii.pill,
    backgroundColor: colors.card,
    alignItems: "center",
    justifyContent: "center",
  },
  iconBubbleSelected: { backgroundColor: colors.primary },
  titleUpper: { fontSize: 10, letterSpacing: 1, fontWeight: "800" },
  // ── bento-small (full border, unchanged) ───────────────────────
  bento: {
    width: "48%",
    aspectRatio: 1.1,
    backgroundColor: colors.surface1,
    borderWidth: 2,
    borderColor: "transparent",
    borderRadius: radii.lg,
    padding: spacing.lg,
    justifyContent: "space-between",
  },
  bentoIcon: {
    width: 40,
    height: 40,
    alignItems: "center",
    justifyContent: "center",
  },
  bentoLabel: { fontSize: 13, fontWeight: "600", color: colors.foreground },
  bentoCheck: { position: "absolute", top: spacing.md, right: spacing.md },
  // ── block-row (full border, unchanged) ─────────────────────────
  blockRow: {
    backgroundColor: colors.surface1,
    borderRadius: radii.lg,
    borderWidth: 2,
    borderColor: "transparent",
    padding: spacing.xl,
    gap: spacing.sm,
  },
  blockHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  blockTitle: { color: colors.foreground },
  blockSubtitle: { fontSize: 13, color: colors.mutedForeground },
});
