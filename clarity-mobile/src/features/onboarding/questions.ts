export type OnboardingOption = {
  id: string;
  label: string;
  tier?: string;
  subtitle?: string;
  icon?: string;
};

export type OnboardingQuestion = {
  id: number;
  question: string;
  description: string;
  type: "single" | "multi";
  required: boolean;
  options: OnboardingOption[];
};

export const ONBOARDING_QUESTIONS: OnboardingQuestion[] = [
  {
    id: 1,
    question: "What is your annual income bracket?",
    description: "This helps us personalise tax-saving and investment suggestions for you.",
    type: "single",
    required: true,
    options: [
      { id: "under_5l", label: "Under 5L", tier: "Entry Tier" },
      { id: "5_10l", label: "5-10L", tier: "Growth Tier" },
      { id: "10_25l", label: "10-25L", tier: "Executive Tier" },
      { id: "25_50l", label: "25-50L", tier: "Wealth Tier" },
      { id: "50l_plus", label: "50L+", tier: "HNWI Tier" },
    ],
  },
  {
    id: 2,
    question: "What is your tax filing status?",
    description:
      "This information helps us curate the specific tax-saving instruments and vault strategies relevant to your income stream.",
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
      {
        id: "beginner",
        label: "Beginner",
        subtitle: "I am new to wealth management and looking for guided growth.",
        icon: "account-balance-wallet",
      },
      {
        id: "intermediate",
        label: "Intermediate",
        subtitle: "I have managed assets before and understand market volatility.",
        icon: "insights",
      },
      {
        id: "advanced",
        label: "Advanced",
        subtitle: "I am an active investor seeking sophisticated, high-yield instruments.",
        icon: "account-balance",
      },
    ],
  },
  {
    id: 4,
    question: "Financial Goals",
    description:
      "Select all objectives that resonate with your long-term vision. We will tailor your vault experience to these priorities.",
    type: "multi",
    required: false,
    options: [
      { id: "retirement", label: "Retirement planning", icon: "savings" },
      { id: "tax_saving", label: "Tax saving", icon: "account-balance-wallet" },
      { id: "wealth_building", label: "Wealth building", icon: "trending-up" },
      { id: "emergency_fund", label: "Emergency fund", icon: "security" },
      { id: "home_purchase", label: "Home purchase", icon: "home" },
      { id: "child_education", label: "Child's education", icon: "school" },
      { id: "debt_payoff", label: "Debt payoff", icon: "money-off" },
    ],
  },
  {
    id: 5,
    question: "Products You Use",
    description:
      "Select all financial instruments currently in your portfolio. This helps us curate your personal vault view.",
    type: "multi",
    required: false,
    options: [
      { id: "mutual_funds", label: "Mutual Funds", icon: "account-balance-wallet" },
      { id: "stocks", label: "Stocks", icon: "trending-up" },
      { id: "fds", label: "FDs", icon: "lock-clock" },
      { id: "ppf_epf", label: "PPF / EPF", icon: "savings" },
      { id: "nps", label: "NPS", icon: "elderly" },
      { id: "insurance", label: "Insurance", icon: "verified-user" },
      { id: "home_loan", label: "Home Loan", icon: "home" },
      { id: "gold_sgbs", label: "Gold / SGBs", icon: "payments" },
      { id: "crypto", label: "Crypto", icon: "currency-bitcoin" },
      { id: "esops", label: "ESOPs", icon: "work-history" },
    ],
  },
  {
    id: 6,
    question: "Explanation Style",
    description:
      "Personalize how our digital atelier presents financial insights to your private dashboard.",
    type: "single",
    required: false,
    options: [
      { id: "simple", label: "Simple", subtitle: "Bottom line, no jargon" },
      { id: "balanced", label: "Balanced", subtitle: "Digestible detail" },
      { id: "detailed", label: "Detailed", subtitle: "Full analysis with data" },
    ],
  },
];
