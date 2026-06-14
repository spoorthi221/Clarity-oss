import { useState } from "react";
import { OnboardingQuestionItem, OnboardingOption } from "../../../lib/api";
import { Button } from "../ui/button";
import { Progress } from "../ui/progress";
import { ArrowLeft, ArrowRight, CheckCircle, Circle } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";

type DynamicFlowProps = {
  questions: OnboardingQuestionItem[];
  savedAnswers?: Record<string, string | string[]>;
  defaultStepIndex?: number;
  onComplete: (answers: Record<string, string | string[]>) => void;
  onSkip: () => void;
  onBack: () => void;
};

export function DynamicFlow({
  questions,
  savedAnswers,
  defaultStepIndex = 0,
  onComplete,
  onSkip,
  onBack,
}: DynamicFlowProps) {
  const [stepIndex, setStepIndex] = useState(defaultStepIndex);
  const [answers, setAnswers] = useState<Record<string, string | string[]>>(
    savedAnswers || {},
  );

  const currentQuestion = questions[stepIndex];
  if (!currentQuestion) return null;

  const currentAnswer = answers[currentQuestion.id.toString()];
  const isAnswered =
    currentQuestion.type === "multi"
      ? Array.isArray(currentAnswer) && currentAnswer.length > 0
      : !!currentAnswer;

  const canProceed = currentQuestion.required ? isAnswered : true;
  const progressPercent = Math.round(
    ((stepIndex + 1) / questions.length) * 100,
  );

  const handleNext = () => {
    if (stepIndex < questions.length - 1) {
      setStepIndex(stepIndex + 1);
    } else {
      onComplete(answers);
    }
  };

  const handleBack = () => {
    if (stepIndex > 0) {
      setStepIndex(stepIndex - 1);
    } else {
      onBack();
    }
  };

  const toggleOption = (optionId: string) => {
    const qId = currentQuestion.id.toString();
    if (currentQuestion.type === "single") {
      setAnswers((prev) => ({ ...prev, [qId]: optionId }));
    } else {
      const prev = Array.isArray(answers[qId])
        ? (answers[qId] as string[])
        : [];
      if (prev.includes(optionId)) {
        setAnswers({ ...answers, [qId]: prev.filter((id) => id !== optionId) });
      } else {
        setAnswers({ ...answers, [qId]: [...prev, optionId] });
      }
    }
  };

  const isSelected = (optionId: string) => {
    const qId = currentQuestion.id.toString();
    if (currentQuestion.type === "single") {
      return answers[qId] === optionId;
    } else {
      const arr = answers[qId];
      return Array.isArray(arr) && arr.includes(optionId);
    }
  };

  // Maps question ID to layout styles based on Figma
  const getUiVariant = (id: number) => {
    switch (id) {
      case 1:
        return "list";
      case 2:
        return "list";
      case 3:
        return "icon-row";
      case 4:
        return "bento-small";
      case 5:
        return "bento-small";
      case 6:
        return "block-row";
      default:
        return "list";
    }
  };

  const variant = getUiVariant(currentQuestion.id);

  return (
    <div className="bg-background text-foreground min-h-[100dvh] flex flex-col relative">
      <header className="fixed top-0 w-full z-50 bg-background/90 backdrop-blur border-b border-border">
        <div className="flex justify-between items-center px-8 h-16 w-full max-w-7xl mx-auto">
          <Button
            variant="ghost"
            size="icon"
            onClick={handleBack}
            className="text-muted-foreground hover:text-primary hover:bg-primary/10"
          >
            {/* <span className="material-symbols-outlined">arrow_back</span> */}
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <div className="flex-1"></div>
          <Button
            variant="ghost"
            onClick={currentQuestion.required ? undefined : handleNext}
            disabled={currentQuestion.required}
            className={`font-medium tracking-tight ${
              currentQuestion.required
                ? "opacity-30 cursor-not-allowed"
                : "text-primary hover:text-primary hover:bg-primary-glow"
            }`}
          >
            Skip
          </Button>
        </div>
      </header>

      <main className="flex-grow pt-28 pb-20 px-6 max-w-4xl mx-auto w-full flex flex-col items-center z-10 overflow-hidden">
        <AnimatePresence mode="wait">
          <motion.div
            key={stepIndex}
            initial={{ opacity: 0, y: 40, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -30, scale: 0.98 }}
            transition={{ duration: 0.35, ease: "easeOut" }}
            className="w-full flex flex-col items-center"
          >
            {/* Progress */}
            <div className="w-full max-w-2xl mb-8">
              <div className="flex justify-between items-end mb-4 px-1">
                <span className="text-[10px] sm:text-xs font-bold uppercase tracking-widest text-muted-foreground">
                  Step {stepIndex + 1} of {questions.length}
                </span>
                <span className="text-xs text-muted-foreground italic font-medium">
                  {stepIndex === questions.length - 1
                    ? "Final Selection"
                    : `${progressPercent}% Complete`}
                </span>
              </div>
              <Progress value={progressPercent} className="h-1.5" />
            </div>

            {/* Header */}
            <section className="w-full mb-8 flex flex-col gap-4 text-center items-center">
              <h1 className="font-display text-4xl text-foreground leading-[1.2] tracking-tight">
                {currentQuestion.question}
              </h1>
              <p className="text-base text-muted-foreground max-w-xl leading-relaxed">
                {currentQuestion.description}
              </p>
            </section>

            {/* Dynamic Options Grid */}
            <div className="w-full max-w-2xl">
              <div
                className={`
            ${["list", "icon-row", "block-row"].includes(variant) ? "flex flex-col gap-2.5" : ""}
            ${variant === "bento-small" ? "grid grid-cols-2 md:grid-cols-3 gap-3" : ""}
          `}
              >
                {currentQuestion.options.map((opt) => (
                  <OptionCard
                    key={opt.id}
                    option={opt}
                    selected={isSelected(opt.id)}
                    variant={variant}
                    type={currentQuestion.type}
                    onClick={() => toggleOption(opt.id)}
                  />
                ))}
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      </main>

      <footer className="fixed bottom-0 left-0 w-full z-50 flex flex-col items-center px-6 pb-6 bg-gradient-to-t from-background via-background to-transparent pointer-events-none">
        <div className="w-full max-w-md flex flex-col gap-4 pointer-events-auto mt-4">
          <Button
            size="lg"
            disabled={!canProceed}
            onClick={handleNext}
            className="w-full h-14 text-sm font-bold uppercase tracking-widest shadow-lg group"
          >
            {stepIndex === questions.length - 1 ? "Finish" : "Continue"}
            {/* <span className="material-symbols-outlined ml-2 transition-transform group-hover:translate-x-1">
              east
            </span> */}
            <ArrowRight className="ml-2 w-4 h-4 transition-transform group-hover:translate-x-1" />
          </Button>
        </div>
      </footer>
    </div>
  );
}

function OptionCard({
  option,
  selected,
  variant,
  type,
  onClick,
}: {
  option: OnboardingOption;
  selected: boolean;
  variant: string;
  type: "single" | "multi";
  onClick: () => void;
}) {
  if (variant === "pill") {
    return (
      <button
        onClick={onClick}
        className={`px-5 py-2.5 rounded-full border font-medium transition-all duration-300 outline-none focus-visible:ring-2 focus-visible:ring-ring ${
          selected
            ? "bg-primary border-primary text-primary-foreground shadow-sm"
            : "bg-card border-border text-primary hover:bg-primary hover:text-primary-foreground"
        }`}
      >
        {option.label}
      </button>
    );
  }

  if (variant === "icon-row") {
    return (
      <button
        onClick={onClick}
        className={`group flex items-center p-4 md:p-5 w-full transition-all duration-300 rounded-xl text-left border-l-4 outline-none focus-visible:ring-2 focus-visible:ring-ring ${
          selected
            ? "bg-card border-primary shadow-sm ring-1 ring-primary/20"
            : "bg-surface-1 border-transparent hover:bg-surface-2 hover:border-primary"
        }`}
      >
        <div
          className={`w-12 h-12 flex items-center justify-center rounded-full mr-6 transition-transform shadow-sm ${
            selected
              ? "bg-primary text-primary-foreground"
              : "bg-card text-primary group-hover:scale-110"
          }`}
        >
          <span
            className="material-symbols-outlined text-2xl"
            style={selected ? { fontVariationSettings: "'FILL' 1" } : {}}
          >
            {option.icon}
          </span>
        </div>
        <div className="flex-grow">
          <h3 className="font-label font-bold text-foreground uppercase tracking-wider text-[11px] mb-1">
            {option.label}
          </h3>
          <p className="text-xs text-muted-foreground leading-relaxed">
            {option.subtitle}
          </p>
        </div>
        {/* <span
          className={`material-symbols-outlined ml-4 transition-colors ${selected ? "text-primary" : "text-muted-foreground group-hover:text-primary"}`}
        >
          {selected ? "check_circle" : "radio_button_unchecked"}
        </span> */}
        {selected ? <CheckCircle className="w-5 h-5 text-primary" /> : null}
      </button>
    );
  }

  if (variant === "bento-small") {
    return (
      <button
        onClick={onClick}
        className={`group relative flex flex-col items-start p-4 transition-colors duration-300 text-left rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-ring border ${
          selected
            ? "bg-card border-primary shadow-sm"
            : "bg-surface-1 border-transparent hover:border-border hover:bg-surface-2"
        }`}
      >
        <span className="material-symbols-outlined text-primary mb-3 text-2xl">
          {option.icon}
        </span>
        <span className="font-body font-semibold text-xs text-foreground">
          {option.label}
        </span>
        <div
          className={`absolute top-2.5 right-2.5 transition-opacity ${selected ? "opacity-100" : "opacity-0"}`}
        >
          <CheckCircle className="w-4 h-4 text-primary" />
        </div>
      </button>
    );
  }

  if (variant === "block-row") {
    return (
      <button
        onClick={onClick}
        className={`group relative flex flex-col items-start p-6 transition-all duration-300 rounded-xl text-left outline-none focus-visible:ring-2 focus-visible:ring-ring border-2 ${
          selected
            ? "bg-card border-primary shadow-sm"
            : "bg-surface-1 border-transparent hover:border-border hover:bg-surface-2"
        }`}
      >
        <div className="flex items-center justify-between w-full mb-2">
          <span className="font-headline text-xl font-semibold text-foreground">
            {option.label}
          </span>
          {selected ? <CheckCircle className="w-5 h-5 text-primary" /> : null}
        </div>
        <p className="text-sm text-muted-foreground font-body">
          {option.subtitle}
        </p>
      </button>
    );
  }

  // default: list
  return (
    <label className="group relative block cursor-pointer" onClick={onClick}>
      <input
        type="radio"
        className="peer sr-only"
        checked={selected}
        readOnly
      />
      <div
        className={`flex items-center justify-between px-5 py-4 rounded-xl border-b-2 transition-all duration-300 ${
          selected
            ? "bg-card border-primary shadow-sm"
            : "bg-surface-1 border-transparent hover:border-border hover:bg-surface-2"
        }`}
      >
        <div className="text-left">
          {option.tier && (
            <span className="font-label font-bold uppercase tracking-widest text-[10px] text-primary block mb-1">
              {option.tier}
            </span>
          )}
          <span className="font-body text-xl text-foreground ">
            {option.label}
          </span>
        </div>
        {selected ? <CheckCircle className="w-5 h-5 text-primary" /> : null}
      </div>
    </label>
  );
}
