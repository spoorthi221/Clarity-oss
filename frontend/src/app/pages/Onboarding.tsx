import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { getCurrentUser } from "../../lib/auth";
import { getOnboarding, saveOnboarding, type OnboardingData } from "../../lib/api";
import { WelcomePage } from "../components/onboarding/WelcomePage";
import { DynamicFlow } from "../components/onboarding/DynamicFlow";
import { SuccessPage } from "../components/onboarding/SuccessPage";
import type { OnboardingQuestionItem } from "../../lib/api";

/**
 * Hard-coded question definitions matching the spec exactly.
 * These follow the required order, content, type, and mandatory flags.
 */
const QUESTIONS: OnboardingQuestionItem[] = [
  {
    id: 1,
    question: "What is your annual income bracket?",
    description: "This helps us personalise tax-saving and investment suggestions for you.",
    type: "single",
    required: true,
    options: [
      { id: "under_5l", label: "Under 5L", tier: "Entry Tier" },
      { id: "5_10l", label: "5–10L", tier: "Growth Tier" },
      { id: "10_25l", label: "10–25L", tier: "Executive Tier" },
      { id: "25_50l", label: "25–50L", tier: "Wealth Tier" },
      { id: "50l_plus", label: "50L+", tier: "HNWI Tier" },
    ],
  },
  {
    id: 2,
    question: "What is your tax filing status?",
    description: "This information helps us curate the specific tax-saving instruments and vault strategies relevant to your income stream.",
    type: "single",
    required: true,
    options: [
      { id: "salaried", label: "Salaried" },
      { id: "self_employed", label: "Self-employed/Freelancer" },
      { id: "business_owner", label: "Business owner" },
      { id: "nri", label: "NRI" },
      { id: "not_filing", label: "Not filing yet" },
    ],
  },
  {
    id: 3,
    question: "What is your experience level?",
    description: "We'll adjust the depth and complexity of our explanations.",
    type: "single",
    required: true,
    options: [
      { id: "beginner", label: "Beginner", subtitle: "I am new to wealth management and looking for guided growth.", icon: "account_balance_wallet" },
      { id: "intermediate", label: "Intermediate", subtitle: "I have managed assets before and understand market volatility.", icon: "insights" },
      { id: "advanced", label: "Advanced", subtitle: "I am an active investor seeking sophisticated, high-yield instruments.", icon: "account_balance" },
    ],
  },
  {
    id: 4,
    question: "Financial Goals",
    description: "Select all objectives that resonate with your long-term vision. We will tailor your vault experience to these priorities.",
    type: "multi",
    required: false,
    options: [
      { id: "retirement", label: "Retirement planning", icon: "savings" },
      { id: "tax_saving", label: "Tax saving", icon: "account_balance_wallet" },
      { id: "wealth_building", label: "Wealth building", icon: "trending_up" },
      { id: "emergency_fund", label: "Emergency fund", icon: "security" },
      { id: "home_purchase", label: "Home purchase", icon: "home" },
      { id: "child_education", label: "Child’s education", icon: "school" },
      { id: "debt_payoff", label: "Debt payoff", icon: "money_off" },
    ],
  },
  {
    id: 5,
    question: "Products You Use",
    description: "Select all financial instruments currently in your portfolio. This helps us curate your personal vault view.",
    type: "multi",
    required: false,
    options: [
      { id: "mutual_funds", label: "Mutual Funds", icon: "account_balance_wallet" },
      { id: "stocks", label: "Stocks", icon: "trending_up" },
      { id: "fds", label: "FDs", icon: "lock_clock" },
      { id: "ppf_epf", label: "PPF / EPF", icon: "savings" },
      { id: "nps", label: "NPS", icon: "elderly" },
      { id: "insurance", label: "Insurance", icon: "verified_user" },
      { id: "home_loan", label: "Home Loan", icon: "home" },
      { id: "gold_sgbs", label: "Gold / SGBs", icon: "payments" },
      { id: "crypto", label: "Crypto", icon: "currency_bitcoin" },
      { id: "esops", label: "ESOPs", icon: "work_history" },
    ],
  },
  {
    id: 6,
    question: "Explanation Style",
    description: "Personalize how our digital atelier presents financial insights to your private dashboard.",
    type: "single",
    required: false,
    options: [
      { id: "simple", label: "Simple", subtitle: "Bottom line, no jargon" },
      { id: "balanced", label: "Balanced", subtitle: "Digestible detail" },
      { id: "detailed", label: "Detailed", subtitle: "Full analysis with data" },
    ],
  },
];

type OnboardingStep = "welcome" | "questions" | "success";

export function Onboarding() {
  const navigate = useNavigate();
  const [step, setStep] = useState<OnboardingStep>("welcome");
  const [answers, setAnswers] = useState<Record<string, string | string[]>>({});
  const [returnToLast, setReturnToLast] = useState(false);

  const user = getCurrentUser();

  // Load existing onboarding data and handle completion redirect
  useEffect(() => {
    if (!user?.id) return;
    getOnboarding(user.id)
      .then((ob) => {
        if (ob.completed) {
          // If already completed, don't show onboarding again
          navigate("/app", { replace: true });
          return;
        }
        if (ob.onboarding?.answers) {
          setAnswers(ob.onboarding.answers);
        }
      })
      .catch((err) => console.warn("Failed to load onboarding data:", err));
  }, [user?.id, navigate]);

  if (!user?.id) {
    navigate("/signin");
    return null;
  }

  const handleComplete = async (finalAnswers: Record<string, string | string[]>) => {
    try {
      const data: OnboardingData = { answers: finalAnswers };
      await saveOnboarding(user.id, data);
    } catch {
      // Still navigate so user isn't stuck
    }
    setStep("success");
  };

  const handleEnterClarity = () => {
    navigate("/app", { state: { onboardingJustCompleted: true } });
  };

  if (step === "welcome") {
    return <WelcomePage onStart={() => setStep("questions")} />;
  }

  if (step === "questions") {
    return (
      <DynamicFlow
        questions={QUESTIONS}
        savedAnswers={answers}
        defaultStepIndex={returnToLast ? QUESTIONS.length - 1 : 0}
        onComplete={handleComplete}
        onSkip={() => setStep("success")}
        onBack={() => setStep("welcome")}
      />
    );
  }

  return <SuccessPage onComplete={handleEnterClarity} onBack={() => { setReturnToLast(true); setStep("questions"); }} />;
}
