import { useEffect } from "react";
import { ScrollView, StyleSheet, View } from "react-native";
import { ArrowRight, BarChart2, FileText, Sparkles } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withDelay,
  withTiming,
} from "react-native-reanimated";
import { AppButton, AppText, ErrorState } from "@/src/components/ui";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS } from "@/src/animations";
import { AmbientBackground, AnimateOrb, FeatureBullet } from "./shared";

type Props = {
  firstName?: string;
  onStart: () => void;
  onSignOut: () => Promise<void>;
  error: string | null;
};

const ILLUSTRATION = 180;

export function WelcomeScreen({ firstName, onStart, onSignOut, error }: Props) {
  const insets = useSafeAreaInsets();

  const heroOp = useSharedValue(0);
  const heroY = useSharedValue(20);
  const subOp = useSharedValue(0);
  const bulletsOp = useSharedValue(0);
  const ctaOp = useSharedValue(0);
  const ctaScale = useSharedValue(0.95);

  useEffect(() => {
    // Hero leads at delay 0 (screen entrance: slow + standard easing).
    // Sub/bullets/CTA cascade in stagger.itemDelay increments
    // (content entrance: base + standard easing).
    // CTA scale uses withTiming, not withSpring — spring is reserved
    // for the success preset (success/upload/onboarding-complete only).
    const screenDur = PRESETS.screenEntrance.duration;
    const screenEase = PRESETS.screenEntrance.easing;
    const contentDur = PRESETS.contentEntrance.duration;
    const contentEase = PRESETS.contentEntrance.easing;
    const step = PRESETS.stagger.itemDelay;

    heroOp.value = withDelay(
      0,
      withTiming(1, { duration: screenDur, easing: screenEase }),
    );
    heroY.value = withDelay(
      0,
      withTiming(0, { duration: screenDur, easing: screenEase }),
    );
    subOp.value = withDelay(
      step,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    bulletsOp.value = withDelay(
      step * 2,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    ctaOp.value = withDelay(
      step * 3,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    ctaScale.value = withDelay(
      step * 3,
      withTiming(1, { duration: contentDur, easing: contentEase }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const heroStyle = useAnimatedStyle(() => ({
    opacity: heroOp.value,
    transform: [{ translateY: heroY.value }],
  }));
  const subStyle = useAnimatedStyle(() => ({ opacity: subOp.value }));
  const bulletsStyle = useAnimatedStyle(() => ({ opacity: bulletsOp.value }));
  const ctaStyle = useAnimatedStyle(() => ({
    opacity: ctaOp.value,
    transform: [{ scale: ctaScale.value }],
  }));

  return (
    <View style={styles.root}>
      <AmbientBackground />

      <View style={[styles.header, { paddingTop: Math.max(insets.top, spacing.md) }]}>
        <AppText variant="h2" style={styles.headerText}>
          Welcome to Clarity
        </AppText>
        <AppText variant="h2" color="primary" style={styles.headerText}>
          {firstName || "User"}
        </AppText>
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
        {/* Compact illustration: three floating orbs, no mandala behind */}
        <View
          style={styles.illustration}
          accessible={false}
          importantForAccessibility="no-hide-descendants"
        >
          <AnimateOrb style={[styles.orb, styles.orbSage]} delay={PRESETS.stagger.itemDelay * 2}>
            <View style={styles.orbInner}>
              <BarChart2 size={20} color={colors.accent} />
            </View>
          </AnimateOrb>
          <AnimateOrb style={[styles.orb, styles.orbTerracotta]} delay={PRESETS.stagger.itemDelay * 3}>
            <View style={styles.orbInner}>
              <Sparkles size={18} color={colors.secondary} />
            </View>
          </AnimateOrb>
          <AnimateOrb style={[styles.orb, styles.orbGold]} delay={PRESETS.stagger.itemDelay}>
            <View style={[styles.orbInner, styles.orbInnerLg]}>
              <FileText size={28} color={colors.primary} />
            </View>
          </AnimateOrb>
        </View>

        <View style={styles.body}>
          <Animated.View style={heroStyle}>
            <AppText variant="displayLg" style={styles.headingAlign}>
              Finance made{"\n"}
              <AppText
                variant="displayLg"
                color="primary"
                style={styles.italic}
              >
                Crystal Clear
              </AppText>
            </AppText>
          </Animated.View>

          <Animated.View style={subStyle}>
            <AppText variant="body" color="muted" style={styles.subAlign}>
              Your AI-powered companion for Indian personal finance.
            </AppText>
          </Animated.View>

          <Animated.View style={[styles.benefits, bulletsStyle]}>
            <FeatureBullet
              color={colors.primary}
              text="Direct document parsing — fully automated detail extraction"
            />
            <FeatureBullet
              color={colors.accent}
              text="Market intelligence — real-time insight on your terms"
            />
            <FeatureBullet
              color={colors.secondary}
              text="Finance AI — built specifically for Indian regulations"
            />
          </Animated.View>
        </View>

        {/* marginTop: auto pushes actions to the bottom when content is short */}
        <Animated.View style={[styles.actions, ctaStyle]}>
          {/* Onboarding load/save error — surfaced via inline ErrorState
              instead of plain text. No retry: the parent's loadOnboarding
              effect only runs on mount, and the user can simply tap
              "Get Started" to continue with a fresh-answers flow. */}
          {error ? (
            <ErrorState
              variant="inline"
              title="Couldn't load your onboarding"
              subtitle="You can still continue — your answers will save fresh"
              error={error}
            />
          ) : null}
          <AppButton
            label="Get Started"
            onPress={onStart}
            accessibilityHint="Begins the onboarding questions"
            rightIcon={<ArrowRight size={18} color={colors.inverseText} />}
          />
          <AppButton
            label="Sign Out"
            variant="ghost"
            onPress={() => {
              void onSignOut();
            }}
            accessibilityHint="Returns you to the sign in screen"
          />
        </Animated.View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.background },
  header: {
    minHeight: 56,
    paddingBottom: spacing.md,
    paddingHorizontal: spacing.xl,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  headerText: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 20,
  },
  scroll: { flex: 1 },
  scrollContent: {
    flexGrow: 1,
    paddingHorizontal: spacing.xl,
    paddingTop: spacing.sm,
  },
  illustration: {
    width: ILLUSTRATION,
    height: ILLUSTRATION,
    alignSelf: "center",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: spacing.sm,
  },
  orb: {
    position: "absolute",
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  orbSage: {
    width: 62,
    height: 62,
    backgroundColor: colors.accentTint20,
    top: spacing.sm,
    left: spacing.sm,
  },
  orbTerracotta: {
    width: 56,
    height: 56,
    backgroundColor: colors.secondaryTint20,
    bottom: spacing.md,
    right: spacing.sm,
  },
  orbGold: {
    width: 92,
    height: 92,
    backgroundColor: colors.primaryTint20,
    ...shadows.md,
  },
  orbInner: {
    width: 40,
    height: 40,
    borderRadius: radii.pill,
    backgroundColor: colors.card,
    alignItems: "center",
    justifyContent: "center",
    ...shadows.sm,
  },
  orbInnerLg: {
    width: 58,
    height: 58,
    borderRadius: radii.pill,
  },
  body: {
    width: "100%",
    gap: spacing.md,
  },
  headingAlign: {
    textAlign: "left",
  },
  italic: {
    fontStyle: "italic",
  },
  subAlign: {
    textAlign: "left",
  },
  benefits: {
    gap: spacing.md,
    marginTop: spacing.xs / 2,
  },
  actions: {
    gap: spacing.md,
    marginTop: spacing.x2l,
    paddingTop: spacing.xl,
  },
});
