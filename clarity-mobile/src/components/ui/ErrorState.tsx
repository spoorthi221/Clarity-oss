import { Pressable, StyleSheet, View, ViewStyle } from "react-native";
import { AlertCircle } from "lucide-react-native";
import { AppButton } from "@/src/components/ui/AppButton";
import { AppText } from "@/src/components/ui/AppText";
import { colors, radii, spacing } from "@/src/theme/tokens";

export type ErrorStateVariant = "fullscreen" | "inline" | "card";

type ErrorStateProps = {
  // Content — defaults match the generic copy approved in Phase 0.
  // Screens should pass context-specific copy from the approved error
  // table (e.g. "Couldn't load your vault").
  title?: string;
  subtitle?: string;
  // Optional underlying error — surfaced as a small debug line in __DEV__
  // only. Silently ignored in production.
  error?: Error | string;

  // Actions — both optional. Pass `onRetry` to show the primary
  // "Try again" button; pass `onGoBack` to show the ghost "Go back"
  // button. Either, both, or neither.
  onRetry?: () => void;
  onGoBack?: () => void;

  // Variants:
  //   fullscreen — flex:1 column, centered. Used as a screen replacement.
  //   inline     — compact row banner. Used in chat / list / form contexts
  //                where a fullscreen takeover would be too aggressive.
  //   card       — column layout wrapped in surface chrome. Used for
  //                section-level errors inside an otherwise healthy screen.
  variant?: ErrorStateVariant;

  style?: ViewStyle;
};

const DEFAULT_TITLE = "Something went wrong";
const DEFAULT_SUBTITLE = "Please try again";

export function ErrorState({
  title = DEFAULT_TITLE,
  subtitle = DEFAULT_SUBTITLE,
  error,
  onRetry,
  onGoBack,
  variant = "fullscreen",
  style,
}: ErrorStateProps) {
  const a11yLabel = `Error: ${title}. ${subtitle}`;
  const debugMessage =
    __DEV__ && error
      ? typeof error === "string"
        ? error
        : error.message
      : null;

  // ── Inline variant ──────────────────────────────────────────────────
  // Row layout with a small icon, title/subtitle text column, and a
  // compact text-only retry pressable. We can't use AppButton here
  // because AppButton enforces width:"100%" which would break the row.
  if (variant === "inline") {
    return (
      <View
        accessible
        accessibilityRole="alert"
        accessibilityLabel={a11yLabel}
        accessibilityLiveRegion="polite"
        style={[styles.inlineContainer, style]}
      >
        <AlertCircle size={20} color={colors.error} />
        <View style={styles.inlineText}>
          <AppText variant="label" numberOfLines={2} style={styles.inlineTitle}>
            {title}
          </AppText>
          {subtitle ? (
            <AppText variant="caption" color="muted" numberOfLines={2}>
              {subtitle}
            </AppText>
          ) : null}
        </View>
        {onRetry ? (
          <Pressable
            onPress={onRetry}
            accessibilityRole="button"
            accessibilityLabel="Try again"
            accessibilityHint="Retries the failed request"
            hitSlop={8}
            style={({ pressed }) => [
              styles.inlineRetry,
              pressed && styles.inlineRetryPressed,
            ]}
          >
            <AppText variant="button" color="primary">
              Try again
            </AppText>
          </Pressable>
        ) : null}
      </View>
    );
  }

  // ── Fullscreen + card variants ──────────────────────────────────────
  // Same column layout; card adds surface chrome (bg + border).
  return (
    <View
      accessible
      accessibilityRole="alert"
      accessibilityLabel={a11yLabel}
      accessibilityLiveRegion="polite"
      style={[
        variant === "fullscreen" ? styles.fullscreenContainer : styles.cardContainer,
        style,
      ]}
    >
      <View style={styles.iconContainer}>
        <AlertCircle size={48} color={colors.error} />
      </View>
      <AppText variant="h4" align="center" style={styles.title}>
        {title}
      </AppText>
      <AppText variant="bodySm" color="muted" align="center" style={styles.subtitle}>
        {subtitle}
      </AppText>
      {debugMessage ? (
        <AppText
          variant="caption"
          color="muted"
          align="center"
          style={styles.debug}
        >
          {debugMessage}
        </AppText>
      ) : null}
      {onRetry || onGoBack ? (
        <View style={styles.actionsWrap}>
          {onRetry ? (
            <AppButton
              label="Try again"
              onPress={onRetry}
              variant="primary"
              accessibilityLabel="Try again"
              accessibilityHint="Retries the failed request"
            />
          ) : null}
          {onGoBack ? (
            <AppButton
              label="Go back"
              onPress={onGoBack}
              variant="ghost"
              accessibilityLabel="Go back"
              accessibilityHint="Returns to the previous screen"
            />
          ) : null}
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  fullscreenContainer: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.x2l,
    paddingVertical: spacing.x2l,
  },
  cardContainer: {
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.x2l,
    paddingVertical: spacing.x2l,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.cardBorder,
  },
  iconContainer: {
    width: 64,
    height: 64,
    borderRadius: radii.pill,
    backgroundColor: colors.errorMuted,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: spacing.lg,
  },
  title: {
    color: colors.foreground,
    marginBottom: spacing.sm,
  },
  subtitle: {
    maxWidth: 320,
    marginBottom: spacing.xl,
  },
  debug: {
    maxWidth: 320,
    marginBottom: spacing.lg,
    opacity: 0.7,
  },
  actionsWrap: {
    width: "100%",
    maxWidth: 320,
    alignSelf: "center",
    gap: spacing.sm,
  },
  inlineContainer: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radii.md,
    backgroundColor: colors.errorMuted,
    minHeight: 44,
  },
  inlineText: {
    flex: 1,
    gap: spacing.xs,
  },
  inlineTitle: {
    color: colors.foreground,
  },
  inlineRetry: {
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    minHeight: 32,
    justifyContent: "center",
  },
  inlineRetryPressed: {
    opacity: 0.7,
  },
});
