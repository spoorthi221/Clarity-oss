import { createBrowserRouter } from "react-router";
import { Layout } from "./components/Layout";
import { Landing } from "./pages/Landing";
import { SignIn } from "./pages/SignIn";
import { Register } from "./pages/Register";
import { NotFound } from "./pages/NotFound";
import { MarketingLanding } from "./pages/MarketingLanding";
import { Home } from "./pages/Home";
import { MorningBrief } from "./pages/MorningBrief";
import { DataEdge } from "./pages/DataInfrastructure";
import { Workbench } from "./pages/Workbench";
import { AIChat } from "./pages/AIChat";
import { Onboarding } from "./pages/Onboarding";
import { Profile } from "./pages/Profile";
import { Settings } from "./pages/Settings";
import { PrivacyPolicy } from "./pages/PrivacyPolicy";
import { TermsConditions } from "./pages/TermsConditions";

const TaxIntelligenceLazy = async () => {
  const { TaxIntelligence } = await import("./pages/TaxIntelligence");
  return { Component: TaxIntelligence };
};

const ForgotPasswordLazy = async () => {
  const { ForgotPassword } = await import("./pages/ForgotPassword");
  return { Component: ForgotPassword };
};

const SplashLazy = async () => {
  const { Splash } = await import("./pages/Splash");
  return { Component: Splash };
};

const NotificationsLazy = async () => {
  const { Notifications } = await import("./pages/Notifications");
  return { Component: Notifications };
};

const PortfolioValuationLazy = async () => {
  const { PortfolioValuation } = await import("./pages/PortfolioValuation");
  return { Component: PortfolioValuation };
};

export const router = createBrowserRouter([
  {
    path: "/",
    Component: Landing,
  },
  {
    path: "/marketing",
    Component: MarketingLanding,
  },
  {
    path: "/signin",
    Component: SignIn,
  },
  {
    path: "/register",
    Component: Register,
  },
  {
    path: "/forgot-password",
    lazy: ForgotPasswordLazy,
  },
  {
    path: "/privacy",
    Component: PrivacyPolicy,
  },
  {
    path: "/terms",
    Component: TermsConditions,
  },
  {
    path: "/splash",
    lazy: SplashLazy,
  },
  {
    path: "/onboarding",
    Component: Onboarding,
  },
  {
    path: "/app",
    Component: Layout,
    children: [
      { index: true, Component: Home },
      { path: "morning-brief", Component: MorningBrief },
      { path: "data-edge", Component: DataEdge },
      { path: "workbench", Component: Workbench },
      { path: "ai-chat", Component: AIChat },
      { path: "profile", Component: Profile },
      { path: "settings", Component: Settings },
      { path: "tax-intelligence", lazy: TaxIntelligenceLazy },
      { path: "notifications", lazy: NotificationsLazy },
      { path: "portfolio-valuation", lazy: PortfolioValuationLazy },
    ],
  },
  {
    path: "*",
    Component: NotFound,
  },
]);
