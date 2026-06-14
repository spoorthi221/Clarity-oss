import { useEffect } from "react";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";
import { ArrowLeft, Sparkles } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withDelay,
  withSequence,
  withTiming,
} from "react-native-reanimated";
import { AppButton, AppText, ErrorState } from "@/src/components/ui";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";
import { AmbientBackground, LucideIcon } from "./shared";

type Props = {
  firstName?: string;
  submitting: boolean;
  error: string | null;
  onBack: () => void;
  onEnter: (destination?: string) => Promise<void>;
};

const SUCCESS_CARDS = [
  {
    icon: "file-text",
    title: "Upload your first document",
    subtitle: "Start with Form 16 or a bank statement",
    borderColor: colors.primary,
    iconBg: colors.primaryTint08,
    route: "/(app)/(tabs)/vault",
  },
  {
    icon: "bar-chart-2",
    title: "Explore markets",
    subtitle: "Check live NSE/BSE data and trends",
    borderColor: colors.accent,
    iconBg: colors.accentTint08,
    route: "/(app)/(tabs)/market",
  },
  {
    icon: "auto-awesome",
    title: "Chat with Clarity AI",
    subtitle: "Ask any financial question",
    borderColor: colors.secondary,
    iconBg: colors.secondaryTint08,
    route: "/(app)/(tabs)/ai-chat",
  },
] as const;

export function SuccessScreen({
  firstName,
  submitting,
  error,
  onBack,
  onEnter,
}: Props) {
  const insets = useSafeAreaInsets();

  // Icon scale starts at success preset's first scaleSequence value (0).
  // Explicit <number> widens from the literal type so peak/settle (1.1, 1.0)
  // can be assigned later in the sequence animation.
  const iconScale = useSharedValue<number>(PRESETS.success.scaleSequence[0]);
  const iconOp = useSharedValue(0);
  const titleOp = useSharedValue(0);
  const titleY = useSharedValue(16);
  const subOp = useSharedValue(0);
  const card0 = useSharedValue(0);
  const card1 = useSharedValue(0);
  const card2 = useSharedValue(0);
  const ctaOp = useSharedValue(0);

  useEffect(() => {
    // Onboarding-complete screen — the icon scale is the success delight
    // moment (the only allowed use of easing.spring). The cascade itself
    // uses the standard contentEntrance/screenEntrance presets at
    // stagger.itemDelay increments, consistent with the rest of the app.
    const screenDur = PRESETS.screenEntrance.duration;
    const screenEase = PRESETS.screenEntrance.easing;
    const contentDur = PRESETS.contentEntrance.duration;
    const contentEase = PRESETS.contentEntrance.easing;
    const successDur = PRESETS.success.duration;
    const successEase = PRESETS.success.easing;
    const peak = PRESETS.success.scaleSequence[1];
    const settle = PRESETS.success.scaleSequence[2];
    const step = PRESETS.stagger.itemDelay;

    // Icon: fade + 0 → 1.1 → 1.0 keyframe with bezier-spring overshoot.
    iconOp.value = withTiming(1, { duration: contentDur, easing: contentEase });
    iconScale.value = withSequence(
      withTiming(peak, { duration: successDur, easing: successEase }),
      withTiming(settle, { duration: successDur, easing: successEase }),
    );

    // Title (slide + fade) at delay step — screen-header preset.
    titleOp.value = withDelay(
      step,
      withTiming(1, { duration: screenDur, easing: screenEase }),
    );
    titleY.value = withDelay(
      step,
      withTiming(0, { duration: screenDur, easing: screenEase }),
    );

    // Sub at delay step * 2.
    subOp.value = withDelay(
      step * 2,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );

    // Cards staggered at step * 3 / 4 / 5.
    card0.value = withDelay(
      step * 3,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    card1.value = withDelay(
      step * 4,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    card2.value = withDelay(
      step * 5,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );

    // CTA at delay step * 6.
    ctaOp.value = withDelay(
      step * 6,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const iconStyle = useAnimatedStyle(() => ({
    opacity: iconOp.value,
    transform: [{ scale: iconScale.value }],
  }));
  const titleStyle = useAnimatedStyle(() => ({
    opacity: titleOp.value,
    transform: [{ translateY: titleY.value }],
  }));
  const subStyle = useAnimatedStyle(() => ({ opacity: subOp.value }));
  const card0Style = useAnimatedStyle(() => ({
    opacity: card0.value,
    transform: [{ translateY: (1 - card0.value) * 20 }],
  }));
  const card1Style = useAnimatedStyle(() => ({
    opacity: card1.value,
    transform: [{ translateY: (1 - card1.value) * 20 }],
  }));
  const card2Style = useAnimatedStyle(() => ({
    opacity: card2.value,
    transform: [{ translateY: (1 - card2.value) * 20 }],
  }));
  const ctaStyle = useAnimatedStyle(() => ({ opacity: ctaOp.value }));

  const cardStyles = [card0Style, card1Style, card2Style];

  return (
    <View style={styles.root}>
      <AmbientBackground />

      <View style={[styles.topBar, { paddingTop: Math.max(insets.top, spacing.md) }]}>
        <Pressable
          onPress={onBack}
          style={styles.iconBack}
          hitSlop={spacing.sm}
          accessibilityRole="button"
          accessibilityLabel="Go back to onboarding questions"
        >
          <ArrowLeft size={20} color={colors.mutedForeground} />
        </Pressable>
        <View style={styles.spacer} />
      </View>

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={[
          styles.scrollContent,
          { paddingBottom: Math.max(insets.bottom, spacing.lg) },
        ]}
        showsVerticalScrollIndicator={false}
        bounces={false}
        alwaysBounceVertical={false}
        overScrollMode="never"
      >
        <Animated.View
          style={[styles.iconOuter, iconStyle]}
          accessible={false}
          importantForAccessibility="no-hide-descendants"
        >
          <View style={styles.iconWrap}>
            <AppText style={styles.flower}>✿</AppText>
            <View style={styles.sparkle1}>
              <Sparkles size={16} color={colors.primary} />
            </View>
            <View style={styles.sparkle2}>
              <Sparkles size={12} color={colors.primary} />
            </View>
          </View>
        </Animated.View>

        <Animated.View style={titleStyle}>
          <AppText variant="displayMd" align="center" style={styles.titleSpacing}>
            You&apos;re all set,{"\n"}
            {firstName || "User"}!
          </AppText>
        </Animated.View>

        <Animated.View style={subStyle}>
          <AppText
            variant="bodySm"
            color="muted"
            align="center"
            style={styles.subtitleSpacing}
          >
            Your personalized Clarity experience is ready. Here&apos;s what you
            can do next:
          </AppText>
        </Animated.View>

        <View style={styles.cards}>
          {SUCCESS_CARDS.map((card, i) => (
            <Animated.View key={card.icon} style={cardStyles[i]}>
              <Pressable
                onPress={() => {
                  void onEnter(card.route);
                }}
                accessibilityRole="button"
                accessibilityLabel={`${card.title}. ${card.subtitle}`}
                style={[styles.card, { borderTopColor: card.borderColor }]}
              >
                <View
                  style={[styles.cardIcon, { backgroundColor: card.iconBg }]}
                >
                  <LucideIcon
                    name={card.icon}
                    color={card.borderColor}
                    size={24}
                  />
                </View>
                <View style={styles.cardText}>
                  <AppText variant="title" style={styles.cardTitle}>
                    {card.title}
                  </AppText>
                  <AppText color="muted" style={styles.cardSubtitle}>
                    {card.subtitle}
                  </AppText>
                </View>
              </Pressable>
            </Animated.View>
          ))}
        </View>

        {/* Actions pinned to bottom via marginTop: auto — no bg, blends with page */}
        <Animated.View style={[styles.actions, ctaStyle]}>
          {/* Onboarding completion error — propagated from the parent if
              an earlier step's error survived to this screen. The "Enter
              Clarity" button below is the natural retry. */}
          {error ? (
            <ErrorState
              variant="inline"
              title="Couldn't complete onboarding"
              subtitle="Tap Enter Clarity to try again"
              error={error}
            />
          ) : null}
          <AppButton
            label="Enter Clarity"
            onPress={() => {
              void onEnter();
            }}
            loading={submitting}
            disabled={submitting}
            accessibilityHint="Completes onboarding and opens the Clarity dashboard"
          />
          <AppText
            variant="label"
            color="muted"
            align="center"
            style={styles.note}
          >
            YOU CAN ALWAYS CHANGE PREFERENCES IN SETTINGS
          </AppText>
        </Animated.View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.background },
  topBar: {
    minHeight: 56,
    paddingBottom: spacing.md,
    paddingHorizontal: spacing.xl,
    flexDirection: "row",
    alignItems: "center",
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  spacer: { flex: 1 },
  iconBack: {
    width: 40,
    height: 40,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "transparent",
  },
  scroll: { flex: 1 },
  scrollContent: {
    flexGrow: 1,
    paddingHorizontal: spacing.xl,
    paddingTop: spacing.lg,
  },
  iconOuter: { alignItems: "center", marginBottom: spacing.lg },
  iconWrap: {
    width: 120,
    height: 120,
    borderRadius: radii.pill,
    backgroundColor: colors.primaryTint12,
    alignItems: "center",
    justifyContent: "center",
  },
  flower: { fontSize: 64, lineHeight: 76, color: colors.primary },
  sparkle1: { position: "absolute", top: spacing.lg, right: spacing.lg },
  sparkle2: { position: "absolute", bottom: spacing.lg, left: spacing.md },
  titleSpacing: {
    marginBottom: spacing.sm,
  },
  subtitleSpacing: {
    marginBottom: spacing.xl,
  },
  cards: { gap: spacing.md },
  card: {
    flexDirection: "row",
    backgroundColor: colors.card,
    borderRadius: radii.lg,
    padding: spacing.md,
    borderTopWidth: 3,
    gap: spacing.md,
    ...shadows.sm,
  },
  cardIcon: {
    width: 44,
    height: 44,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  cardText: { flex: 1, gap: spacing.xs },
  cardTitle: { fontSize: 15, fontWeight: "700" },
  cardSubtitle: { fontSize: 13 },
  actions: {
    gap: spacing.md,
    marginTop: "auto",
    paddingTop: spacing.xl,
  },
  note: {
    fontSize: 9,
    letterSpacing: 1.5,
    textTransform: "uppercase",
    marginTop: spacing.xs,
  },
});
