import { useCallback, useState } from "react";
import { router } from "expo-router";
import { ONBOARDING_QUESTIONS } from "./questions";
import { QuestionsScreen } from "./QuestionsScreen";
import { SuccessScreen } from "./SuccessScreen";
import { WelcomeScreen } from "./WelcomeScreen";

type Answers = Record<string, string | string[]>;
type Step = "welcome" | "questions" | "success";

type Props = {
  firstName?: string;
  initialAnswers: Answers;
  saving: boolean;
  submitting: boolean;
  onSubmitAnswers: (answers: Answers) => Promise<void>;
  onFinishOnboarding: () => Promise<void>;
  onSignOut: () => Promise<void>;
  error: string | null;
};

function normalizeAnswers(raw: Answers): Answers {
  const next: Answers = {};
  for (const [k, value] of Object.entries(raw)) {
    if (typeof value === "string") {
      next[k] = value;
      continue;
    }
    if (Array.isArray(value)) {
      next[k] = value.filter((entry): entry is string => typeof entry === "string");
    }
  }
  return next;
}

/* ── Shell: orchestrates step state and renders the active screen ─── */
export function OnboardingExperience({
  firstName,
  initialAnswers,
  saving,
  submitting,
  onSubmitAnswers,
  onFinishOnboarding,
  onSignOut,
  error,
}: Props) {
  const [step, setStep] = useState<Step>("welcome");
  const [stepIndex, setStepIndex] = useState(0);
  const [answers, setAnswers] = useState<Answers>(
    normalizeAnswers(initialAnswers),
  );
  const [localError, setLocalError] = useState<string | null>(null);

  const mergedError = error || localError;

  const goToQuestions = useCallback(() => {
    setLocalError(null);
    setStepIndex(0);
    setStep("questions");
  }, []);

  const onBackFromQuestions = useCallback(() => {
    if (stepIndex > 0) {
      setStepIndex((i) => i - 1);
      return;
    }
    setStep("welcome");
  }, [stepIndex]);

  const onCompleteFlow = useCallback(async () => {
    try {
      await onSubmitAnswers(answers);
      setLocalError(null);
      setStep("success");
    } catch (submitError) {
      const message =
        submitError instanceof Error
          ? submitError.message
          : "Unable to save onboarding answers.";
      setLocalError(message);
    }
  }, [answers, onSubmitAnswers]);

  const onEnterClarity = useCallback(
    async (destination?: string) => {
      await onFinishOnboarding();
      router.replace((destination as any) ?? "/(app)/(tabs)");
    },
    [onFinishOnboarding],
  );

  const onBackFromSuccess = useCallback(() => {
    setStep("questions");
    setStepIndex(ONBOARDING_QUESTIONS.length - 1);
  }, []);

  if (step === "welcome") {
    return (
      <WelcomeScreen
        firstName={firstName}
        onStart={goToQuestions}
        onSignOut={onSignOut}
        error={mergedError}
      />
    );
  }

  if (step === "questions") {
    return (
      <QuestionsScreen
        questions={ONBOARDING_QUESTIONS}
        stepIndex={stepIndex}
        answers={answers}
        saving={saving}
        submitting={submitting}
        error={mergedError}
        onStepChange={setStepIndex}
        onAnswersChange={setAnswers}
        onBack={onBackFromQuestions}
        onSetLocalError={setLocalError}
        onComplete={onCompleteFlow}
      />
    );
  }

  return (
    <SuccessScreen
      firstName={firstName}
      submitting={submitting}
      error={mergedError}
      onBack={onBackFromSuccess}
      onEnter={onEnterClarity}
    />
  );
}
