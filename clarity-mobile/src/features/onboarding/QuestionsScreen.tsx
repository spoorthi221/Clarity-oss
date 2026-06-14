import { useEffect } from "react";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";
import { ArrowLeft, ArrowRight } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";
import { AppButton, AppText, ErrorState } from "@/src/components/ui";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";
import { OptionCard, type OptionVariant } from "./OptionCard";
import type { OnboardingQuestion } from "./questions";

type Answers = Record<string, string | string[]>;

type Props = {
  questions: OnboardingQuestion[];
  stepIndex: number;
  answers: Answers;
  saving: boolean;
  submitting: boolean;
  error: string | null;
  onStepChange: (next: number) => void;
  onAnswersChange: (next: Answers) => void;
  onBack: () => void;
  onSetLocalError: (msg: string | null) => void;
  onComplete: () => Promise<void>;
};

/* ── Map question ID to visual variant, mirrors web's getUiVariant ─── */
function getVariant(questionId: number): OptionVariant {
  if (questionId === 3) return "icon-row";
  if (questionId === 4 || questionId === 5) return "bento-small";
  if (questionId === 6) return "block-row";
  return "list";
}

export function QuestionsScreen({
  questions,
  stepIndex,
  answers,
  saving,
  submitting,
  error,
  onStepChange,
  onAnswersChange,
  onBack,
  onSetLocalError,
  onComplete,
}: Props) {
  const insets = useSafeAreaInsets();
  const question = questions[stepIndex];

  const fadeOp = useSharedValue(0);
  const fadeY = useSharedValue(24);
  const progressWidth = useSharedValue(0);

  const percent = question
    ? Math.round(((stepIndex + 1) / questions.length) * 100)
    : 0;

  // Reset + play entrance animation on every step change (mirrors AnimatePresence)
  useEffect(() => {
    fadeOp.value = 0;
    fadeY.value = 24;
    fadeOp.value = withTiming(1, {
      duration: PRESETS.contentEntrance.duration,
      easing: PRESETS.contentEntrance.easing,
    });
    fadeY.value = withTiming(0, {
      duration: PRESETS.contentEntrance.duration,
      easing: PRESETS.contentEntrance.easing,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stepIndex]);

  useEffect(() => {
    // Progress bar fill is a numeric value transition between steps.
    progressWidth.value = withTiming(percent, {
      duration: PRESETS.valueChange.duration,
      easing: PRESETS.valueChange.easing,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [percent]);

  const fadeStyle = useAnimatedStyle(() => ({
    opacity: fadeOp.value,
    transform: [{ translateY: fadeY.value }],
  }));

  const progressStyle = useAnimatedStyle(() => ({
    width: `${progressWidth.value}%`,
  }));

  if (!question) return null;

  const variant = getVariant(question.id);
  const currentAnswer = answers[String(question.id)];
  const isAnswered =
    question.type === "multi"
      ? Array.isArray(currentAnswer) && currentAnswer.length > 0
      : Boolean(currentAnswer);
  const canProceed = question.required ? isAnswered : true;

  const toggleOption = (optionId: string) => {
    const qId = String(question.id);
    onSetLocalError(null);
    if (question.type === "single") {
      onAnswersChange({ ...answers, [qId]: optionId });
      return;
    }
    const existing = Array.isArray(answers[qId])
      ? (answers[qId] as string[])
      : [];
    if (existing.includes(optionId)) {
      onAnswersChange({
        ...answers,
        [qId]: existing.filter((id) => id !== optionId),
      });
    } else {
      onAnswersChange({ ...answers, [qId]: [...existing, optionId] });
    }
  };

  const isSelected = (optionId: string) => {
    const value = answers[String(question.id)];
    if (question.type === "single") return value === optionId;
    return Array.isArray(value) && value.includes(optionId);
  };

  const onSkip = () => {
    if (question.required) return;
    if (stepIndex < questions.length - 1) {
      onStepChange(stepIndex + 1);
      return;
    }
    void onComplete();
  };

  const onContinue = () => {
    if (!canProceed) {
      onSetLocalError("Please complete this required step before continuing.");
      return;
    }
    if (stepIndex < questions.length - 1) {
      onStepChange(stepIndex + 1);
      return;
    }
    void onComplete();
  };

  return (
    <View style={styles.root}>
      <View style={[styles.topBar, { paddingTop: Math.max(insets.top, spacing.md) }]}>
        <Pressable
          onPress={onBack}
          style={styles.iconBack}
          hitSlop={spacing.sm}
          accessibilityRole="button"
          accessibilityLabel="Go back to previous step"
        >
          <ArrowLeft size={20} color={colors.mutedForeground} />
        </Pressable>
        <View style={styles.spacer} />
        <Pressable
          onPress={onSkip}
          disabled={question.required}
          hitSlop={spacing.sm}
          accessibilityRole="button"
          accessibilityLabel="Skip this question"
          accessibilityState={{ disabled: question.required }}
          style={[styles.skipButton, question.required && styles.skipDisabled]}
        >
          <AppText
            color={question.required ? "mutedSoft" : "primary"}
            style={styles.skipText}
          >
            Skip
          </AppText>
        </Pressable>
      </View>

      <View style={styles.body}>
        <View style={styles.progressWrap}>
          <View style={styles.progressHeader}>
            <AppText variant="label" color="muted" style={styles.stepCounter}>
              Step {stepIndex + 1} of {questions.length}
            </AppText>
            <AppText variant="bodySm" color="muted" style={styles.percentText}>
              {stepIndex === questions.length - 1
                ? "Final Selection"
                : `${percent}% Complete`}
            </AppText>
          </View>
          <View
            style={styles.progressTrack}
            accessibilityRole="progressbar"
            accessibilityLabel={`Step ${stepIndex + 1} of ${questions.length}`}
            accessibilityValue={{
              min: 0,
              max: questions.length,
              now: stepIndex + 1,
            }}
          >
            <Animated.View style={[styles.progressFill, progressStyle]} />
          </View>
        </View>

        <ScrollView
          style={styles.scroller}
          contentContainerStyle={styles.scrollerContent}
          showsVerticalScrollIndicator={false}
        >
          <Animated.View style={fadeStyle}>
            <View style={styles.questionHeader}>
              <AppText variant="displayMd" align="center">
                {question.question}
              </AppText>
              <AppText variant="bodySm" color="muted" align="center">
                {question.description}
              </AppText>
            </View>

            <View
              style={variant === "bento-small" ? styles.bentoGrid : styles.stack}
            >
              {question.options.map((option) => (
                <OptionCard
                  key={option.id}
                  option={option}
                  selected={isSelected(option.id)}
                  variant={variant}
                  onSelect={toggleOption}
                />
              ))}
            </View>
          </Animated.View>
        </ScrollView>
      </View>

      <View
        style={[styles.footer, { paddingBottom: Math.max(insets.bottom, spacing.lg) }]}
      >
        {/* Save-onboarding-answers error — fired by the parent's
            onSubmitAnswers when saveOnboarding rejects. The Continue
            button right below acts as the natural retry: tapping it
            re-fires the submission with the current answers. */}
        {error ? (
          <ErrorState
            variant="inline"
            title="Couldn't save your answers"
            subtitle="Tap Continue to try again"
            error={error}
          />
        ) : null}
        <AppButton
          label={stepIndex === questions.length - 1 ? "Finish" : "Continue"}
          onPress={onContinue}
          disabled={!canProceed || saving || submitting}
          loading={saving || submitting}
          rightIcon={
            stepIndex < questions.length - 1 ? (
              <ArrowRight size={18} color={colors.inverseText} />
            ) : undefined
          }
        />
      </View>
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
    justifyContent: "space-between",
    backgroundColor: colors.scrimBackground,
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
  skipButton: { padding: spacing.sm },
  skipDisabled: { opacity: 0.3 },
  skipText: { fontSize: 13, fontWeight: "600", letterSpacing: 0.5 },
  body: { flex: 1, paddingHorizontal: spacing.xl, paddingTop: spacing.lg },
  progressWrap: { width: "100%", marginBottom: spacing.xl },
  progressHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: spacing.sm,
  },
  stepCounter: { fontSize: 10, letterSpacing: 1.5, fontWeight: "800" },
  percentText: { fontSize: 11, fontStyle: "italic", fontWeight: "600" },
  progressTrack: {
    height: 6,
    backgroundColor: colors.surface1,
    borderRadius: radii.pill,
    overflow: "hidden",
  },
  progressFill: {
    height: "100%",
    backgroundColor: colors.primary,
    borderRadius: radii.pill,
  },
  scroller: { flex: 1 },
  scrollerContent: { paddingBottom: spacing.x2l },
  questionHeader: {
    alignItems: "center",
    gap: spacing.md,
    marginBottom: spacing.xl,
  },
  stack: { gap: spacing.md },
  bentoGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.sm,
    paddingHorizontal: spacing.xs / 2,
  },
  footer: {
    backgroundColor: colors.background,
    paddingTop: spacing.lg,
    paddingHorizontal: spacing.xl,
    paddingBottom: spacing.lg,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
    gap: spacing.md,
  },
});
