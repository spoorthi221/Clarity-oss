import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { useState, useEffect, useRef } from "react";
import {
  ArrowRight,
  Shield,
  MapPin,
  Sparkles,
  FileText,
  BarChart3,
  Brain,
  Upload,
  Zap,
  Eye,
  ChevronDown,
  ChevronUp,
  Database,
  Briefcase,
  TrendingUp,
  Calculator,
  Scale,
  Globe,
} from "lucide-react";
import { PhoneMockup } from "../components/marketing/PhoneMockup";
import { WaitlistForm } from "../components/marketing/WaitlistForm";

/* ═══════════════════════════════════════════════════════════
   3-Phone Hero Fan
   ═══════════════════════════════════════════════════════════ */
function HeroPhoneFan() {
  return (
    <>
      {/* Desktop: 3-phone fan */}
      <div className="relative w-full hidden md:flex justify-center items-end" style={{ height: "520px" }}>
        <div
          className="absolute bottom-[10%] left-1/2 -translate-x-1/2 w-[600px] h-[400px] rounded-full blur-[100px]"
          style={{
            background:
              "radial-gradient(ellipse, rgba(200,169,111,0.18) 0%, rgba(200,169,111,0.04) 50%, transparent 80%)",
          }}
        />
        {/* Left phone — Vault */}
        <motion.div
          className="absolute"
          style={{ left: "calc(50% - 260px)", bottom: "30px" }}
          initial={{ opacity: 0, x: -60 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 1, delay: 0.5, ease: [0.16, 1, 0.3, 1] }}
        >
          <div style={{ transform: "perspective(1200px) rotateY(15deg) scale(0.85)" }}>
            <PhoneMockup screen="vault" showDots={false} />
          </div>
        </motion.div>
        {/* Center phone — Dashboard */}
        <motion.div
          className="relative z-20"
          style={{ marginBottom: "40px" }}
          initial={{ opacity: 0, y: 60 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
        >
          <PhoneMockup screen="dashboard" showDots={false} />
        </motion.div>
        {/* Right phone — Markets */}
        <motion.div
          className="absolute"
          style={{ right: "calc(50% - 260px)", bottom: "30px" }}
          initial={{ opacity: 0, x: 60 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 1, delay: 0.5, ease: [0.16, 1, 0.3, 1] }}
        >
          <div style={{ transform: "perspective(1200px) rotateY(-15deg) scale(0.85)" }}>
            <PhoneMockup screen="markets" showDots={false} />
          </div>
        </motion.div>
      </div>

      {/* Mobile: single auto-cycling phone */}
      <motion.div
        className="md:hidden flex justify-center relative"
        initial={{ opacity: 0, y: 40 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8, delay: 0.4, ease: [0.16, 1, 0.3, 1] }}
      >
        <div
          className="absolute inset-0 rounded-full blur-[60px]"
          style={{ backgroundColor: "rgba(200,169,111,0.1)" }}
        />
        <PhoneMockup showDots />
      </motion.div>
    </>
  );
}

/* ═══════════════════════════════════════════════════════════
   Helpers
   ═══════════════════════════════════════════════════════════ */
function FadeIn({
  children,
  delay = 0,
  className = "",
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 24 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "0px 0px -60px 0px" }}
      transition={{ duration: 0.7, delay, ease: [0.16, 1, 0.3, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-sm font-medium tracking-widest uppercase mb-3" style={{ color: "#C8A96F" }}>
      {children}
    </p>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h2
      className="text-xl md:text-4xl font-bold leading-tight"
      style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
    >
      {children}
    </h2>
  );
}

/* ═══════════════════════════════════════════════════════════
   Data
   ═══════════════════════════════════════════════════════════ */
const FEATURES = [
  {
    title: "Smart Document Vault",
    tagline: "Every document. Instantly organized.",
    description:
      "Upload ITR, Form 16, bank statements, insurance policies, CAMS statements — Clarity AI reads every page, extracts structured data, and cross-references across documents. 13+ Indian document types. Zero manual entry.",
    bullets: [
      "AI extraction with per-field confidence scores",
      "Automatic tax, banking, insurance classification",
      "PAN, TAN, GSTIN, IFSC auto-validation",
      "SHA-256 deduplication — no duplicates ever",
    ],
    icon: FileText,
    color: "#C8A96F",
    bg: "#F5EFE0",
    screen: "vault" as const,
  },
  {
    title: "Live Market Intelligence",
    tagline: "Real data. Not AI hallucinations.",
    description:
      "Real-time NSE & BSE data, FII/DII flows, insider trades, corporate actions — grounded in 5 years of actual Indian market history. When you ask 'Why did HDFC Bank fall in Q3 2022?', you get answers from real data.",
    bullets: [
      "Real-time NIFTY, SENSEX, Bank NIFTY",
      "SEBI PIT insider trade filings",
      "5 years of NSE announcements via RAG",
      "Daily AI morning brief with sector analysis",
    ],
    icon: BarChart3,
    color: "#6B8F71",
    bg: "#EDF3EE",
    screen: "markets" as const,
  },
  {
    title: "AI Research Workbench",
    tagline: "Analyst-grade reports. In minutes.",
    description:
      "Generate equity research reports, DCF models, and comparable company analyses. What takes a Wall Street analyst days, Clarity does with a single prompt. Export to Word, PDF, or Excel with live formulas.",
    bullets: [
      "Full equity research reports (Word/PDF)",
      "DCF & comp tables with live Excel formulas",
      "Multi-source: NSE data + news + your vault",
      "Professional blue/black formatting standards",
    ],
    icon: Brain,
    color: "#B85C38",
    bg: "#FBF0EB",
    screen: "chat" as const,
  },
];

const STEPS = [
  {
    num: "01",
    title: "Upload",
    desc: "Drop your financial documents — ITR, Form 16, bank statements, insurance, demat statements.",
    icon: Upload,
    color: "#C8A96F",
    bg: "#F5EFE0",
  },
  {
    num: "02",
    title: "AI Analyzes",
    desc: "Clarity AI extracts data, classifies documents, cross-references everything, builds your financial profile.",
    icon: Zap,
    color: "#6B8F71",
    bg: "#EDF3EE",
  },
  {
    num: "03",
    title: "Get Clarity",
    desc: "Net worth tracking, tax readiness, market insights, research reports — all connected.",
    icon: Eye,
    color: "#B85C38",
    bg: "#FBF0EB",
  },
];

const INDIA_GRID = [
  { label: "NSE & BSE live data", icon: TrendingUp },
  { label: "SEBI PIT filings", icon: Scale },
  { label: "FII/DII flow tracking", icon: Globe },
  { label: "13+ document types", icon: FileText },
  { label: "Section 80C/80D", icon: Calculator },
  { label: "ITR pre-filling", icon: Briefcase },
];

const PERSONAS = [
  {
    title: "Salaried Professional",
    emoji: "💼",
    desc: "ITR season sorted. All documents organized, deductions maximized, tax-ready year-round.",
    color: "#C8A96F",
  },
  {
    title: "Active Trader",
    emoji: "📊",
    desc: "NSE/BSE intelligence with 5 years of context. Understand why markets moved.",
    color: "#6B8F71",
  },
  {
    title: "Financial Advisor",
    emoji: "🏛️",
    desc: "Generate client research reports in minutes. DCF models at a click.",
    color: "#B85C38",
  },
];

const FAQ = [
  {
    q: "Is my data safe?",
    a: "Bank-grade encryption at rest and in transit. Data stays on Indian servers. Per-user isolation — nobody else can access your vault.",
  },
  {
    q: "What documents can I upload?",
    a: "Form 16, Form 16A, Form 26AS, ITR acknowledgements, bank statements, salary slips, CAMS/CAS MF statements, demat statements, broker contract notes, insurance policies, EPF/NPS statements, and more.",
  },
  {
    q: "How is this different from ChatGPT?",
    a: "ChatGPT hallucinates on Indian markets. Clarity uses a RAG system with 5 years of actual NSE/BSE announcements and corporate filings. Real data, not made-up context.",
  },
  {
    q: "Is it free?",
    a: "Free during early access. Premium tier coming later. Waitlist members get founding member perks and extended free access.",
  },
  {
    q: "When does it launch?",
    a: "Early access rolling out in waves. The earlier you join the waitlist, the sooner you get in.",
  },
];

/* ═══════════════════════════════════════════════════════════
   FAQ Item
   ═══════════════════════════════════════════════════════════ */
function FAQItem({ q, a }: { q: string; a: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div style={{ borderBottom: "1px solid #E8E0D4" }}>
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between py-5 text-left group"
      >
        <span className="text-sm font-medium text-[#1C1917] group-hover:text-[#C8A96F] transition-colors">
          {q}
        </span>
        {open ? (
          <ChevronUp className="w-4 h-4 text-[#C8A96F] shrink-0 ml-4" />
        ) : (
          <ChevronDown className="w-4 h-4 text-[#A8A29E] shrink-0 ml-4" />
        )}
      </button>
      <motion.div
        initial={false}
        animate={{ height: open ? "auto" : 0, opacity: open ? 1 : 0 }}
        transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className="overflow-hidden"
      >
        <p className="text-sm leading-relaxed pb-5 text-[#78716C]">{a}</p>
      </motion.div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════
   MAIN PAGE
   ═══════════════════════════════════════════════════════════ */
export function MarketingLanding() {
  const navigate = useNavigate();
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const fn = () => setScrolled(window.scrollY > 60);
    window.addEventListener("scroll", fn, { passive: true });
    return () => window.removeEventListener("scroll", fn);
  }, []);

  const scrollToWaitlist = () =>
    document.getElementById("waitlist")?.scrollIntoView({ behavior: "smooth" });

  return (
    <div className="min-h-screen flex flex-col overflow-x-hidden" style={{ backgroundColor: "#FAF8F5" }}>
      {/* ─── NAV ─────────────────────────────────────────── */}
      <nav
        className="fixed top-0 left-0 right-0 z-50 transition-all duration-500"
        style={{
          backgroundColor: scrolled ? "rgba(250,248,245,0.9)" : "transparent",
          backdropFilter: scrolled ? "blur(16px) saturate(1.4)" : "none",
          borderBottom: scrolled ? "1px solid #E8E0D4" : "none",
        }}
      >
        <div className="max-w-7xl mx-auto flex items-center justify-between px-4 md:px-6 py-3 md:py-4">
          <div className="flex items-center gap-2.5">
            <span className="text-xl leading-none select-none" style={{ color: "#C8A96F" }}>
              &#10047;
            </span>
            <span
              className="text-lg font-semibold tracking-tight"
              style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
            >
              Clarity
            </span>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate("/signin")}
              className="text-sm font-medium transition-colors hidden sm:block"
              style={{ color: "#78716C" }}
              onMouseEnter={(e) => (e.currentTarget.style.color = "#C8A96F")}
              onMouseLeave={(e) => (e.currentTarget.style.color = "#78716C")}
            >
              Sign In
            </button>
            <motion.button
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.97 }}
              onClick={scrollToWaitlist}
              className="px-5 py-2.5 rounded-full text-sm font-semibold text-white"
              style={{
                background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)",
                boxShadow: "0 4px 14px rgba(200,169,111,0.25)",
              }}
            >
              Get Early Access
            </motion.button>
          </div>
        </div>
      </nav>

      {/* ═══════════════════════════════════════════════════
         HERO
         ═══════════════════════════════════════════════════ */}
      <section className="relative min-h-[85vh] md:min-h-screen flex flex-col items-center justify-center overflow-hidden pt-20 pb-8">
        {/* Background orbs */}
        <div className="absolute inset-0 pointer-events-none">
          <div
            className="absolute top-[15%] left-[25%] w-[500px] h-[500px] rounded-full blur-[120px]"
            style={{ backgroundColor: "rgba(200,169,111,0.08)" }}
          />
          <div
            className="absolute bottom-[20%] right-[20%] w-[400px] h-[400px] rounded-full blur-[100px]"
            style={{ backgroundColor: "rgba(107,143,113,0.05)" }}
          />
          <div className="absolute top-[20%] right-[12%] w-40 h-40 rounded-full animate-[float-slow_8s_ease-in-out_infinite]" style={{ backgroundColor: "rgba(200,169,111,0.04)" }} />
          <div className="absolute bottom-[35%] left-[8%] w-28 h-28 rounded-full animate-[float-slower_10s_ease-in-out_infinite]" style={{ backgroundColor: "rgba(184,92,56,0.03)" }} />
        </div>

        {/* Copy */}
        <div className="relative z-10 text-center px-6 mb-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
          >
            <div
              className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-8"
              style={{ backgroundColor: "#F5EFE0", border: "1px solid #E8E0D4" }}
            >
              <span className="w-2 h-2 rounded-full bg-[#6B8F71] animate-pulse" />
              <span className="text-xs font-medium" style={{ color: "#78716C" }}>
                Early access opening soon
              </span>
            </div>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
            className="text-[2.5rem] sm:text-5xl md:text-7xl font-bold tracking-tight leading-[1.05] mb-5"
            style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
          >
            Your Money.{" "}
            <span style={{ color: "#C8A96F" }}>Crystal Clear.</span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.3, ease: [0.16, 1, 0.3, 1] }}
            className="text-sm md:text-lg max-w-xl mx-auto mb-8 md:mb-10 leading-relaxed px-2"
            style={{ color: "#78716C" }}
          >
            AI-powered personal finance for India. Upload documents, track markets,
            plan taxes — all with Clarity AI, your intelligent finance companion.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.5, ease: [0.16, 1, 0.3, 1] }}
          >
            <WaitlistForm compact className="justify-center" />
            <p className="text-[11px] mt-3" style={{ color: "#A8A29E" }}>
              Free during early access. No credit card needed.
            </p>
          </motion.div>
        </div>

        {/* 3 Phone Fan */}
        <div className="relative z-10 w-full max-w-3xl mx-auto px-6">
          <HeroPhoneFan />
        </div>

        {/* Trust strip */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1, delay: 1.2 }}
          className="relative z-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-3 mt-6 px-6"
        >
          {[
            { icon: Shield, text: "Bank-grade encryption" },
            { icon: MapPin, text: "Data stays in India" },
            { icon: Database, text: "5 years NSE/BSE data" },
            { icon: Sparkles, text: "Powered by Claude AI" },
          ].map((t) => (
            <div key={t.text} className="flex items-center gap-2 text-xs" style={{ color: "#A8A29E" }}>
              <t.icon className="w-3.5 h-3.5" style={{ color: "#C8A96F" }} />
              {t.text}
            </div>
          ))}
        </motion.div>

        {/* Scroll hint */}
        <motion.div
          className="absolute bottom-6 left-1/2 -translate-x-1/2 z-10"
          animate={{ y: [0, 8, 0] }}
          transition={{ duration: 2, repeat: Infinity }}
        >
          <ChevronDown className="w-5 h-5" style={{ color: "#E8E0D4" }} />
        </motion.div>
      </section>

      {/* ═══════════════════════════════════════════════════
         PROBLEM
         ═══════════════════════════════════════════════════ */}
      <section
        className="relative px-4 md:px-6 py-16 md:py-24"
        style={{ backgroundColor: "#F5F0E8", borderTop: "1px solid #E8E0D4" }}
      >
        <div className="max-w-4xl mx-auto text-center">
          <FadeIn>
            <SectionLabel>The Problem</SectionLabel>
            <SectionTitle>
              Managing money in India shouldn't
              <br className="hidden md:block" /> require a CA and 3 different apps
            </SectionTitle>
          </FadeIn>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-12">
            {[
              {
                pain: "Documents scattered across email, WhatsApp, and drawers",
                fix: "One vault. AI-organized.",
              },
              {
                pain: "ChatGPT doesn't understand Indian tax rules or SEBI filings",
                fix: "Clarity AI is built for India.",
              },
              {
                pain: "A CA costs ₹5,000–15,000/year for basic tax planning",
                fix: "Clarity does it in seconds.",
              },
            ].map((item, i) => (
              <FadeIn key={i} delay={i * 0.12}>
                <div
                  className="rounded-2xl p-6 h-full text-left"
                  style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
                >
                  <p className="text-sm line-through mb-4" style={{ color: "#DC6B5A", textDecorationColor: "rgba(220,107,90,0.3)" }}>
                    {item.pain}
                  </p>
                  <p className="text-sm font-semibold flex items-center gap-2" style={{ color: "#6B8F71" }}>
                    <Zap className="w-3.5 h-3.5 shrink-0" />
                    {item.fix}
                  </p>
                </div>
              </FadeIn>
            ))}
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         FEATURES — alternating phone mockups
         ═══════════════════════════════════════════════════ */}
      <section className="relative px-4 md:px-6 py-16 md:py-24" style={{ backgroundColor: "#FAF8F5" }}>
        <div className="max-w-6xl mx-auto">
          <FadeIn className="text-center mb-20">
            <SectionLabel>What Clarity Does</SectionLabel>
            <SectionTitle>Three pillars of financial clarity</SectionTitle>
          </FadeIn>

          <div className="space-y-20 md:space-y-32">
            {FEATURES.map((f, i) => (
              <FadeIn key={f.title}>
                <div
                  className={`grid grid-cols-1 lg:grid-cols-2 gap-12 lg:gap-20 items-center ${
                    i % 2 === 1 ? "lg:[direction:rtl]" : ""
                  }`}
                >
                  {/* Text */}
                  <div className={i % 2 === 1 ? "lg:[direction:ltr]" : ""}>
                    <div
                      className="inline-flex items-center justify-center w-14 h-14 rounded-2xl mb-6"
                      style={{ backgroundColor: f.bg }}
                    >
                      <f.icon className="w-7 h-7" style={{ color: f.color }} />
                    </div>
                    <p
                      className="text-xs font-semibold tracking-widest uppercase mb-2"
                      style={{ color: f.color }}
                    >
                      {f.tagline}
                    </p>
                    <h3
                      className="text-lg md:text-3xl font-bold mb-3 md:mb-4"
                      style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
                    >
                      {f.title}
                    </h3>
                    <p className="text-sm leading-relaxed mb-6" style={{ color: "#78716C" }}>
                      {f.description}
                    </p>
                    <ul className="space-y-3">
                      {f.bullets.map((b) => (
                        <li key={b} className="flex items-start gap-3 text-sm" style={{ color: "#78716C" }}>
                          <div
                            className="w-5 h-5 rounded-full flex items-center justify-center shrink-0 mt-0.5"
                            style={{ backgroundColor: f.bg }}
                          >
                            <div className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: f.color }} />
                          </div>
                          {b}
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Phone with glow */}
                  <div className={`flex justify-center relative ${i % 2 === 1 ? "lg:[direction:ltr]" : ""}`}>
                    <div
                      className="absolute inset-0 rounded-full blur-[80px] opacity-15"
                      style={{ backgroundColor: f.color }}
                    />
                    <PhoneMockup screen={f.screen} showDots={false} tilt={i % 2 === 0 ? 5 : -5} />
                  </div>
                </div>
              </FadeIn>
            ))}
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         HOW IT WORKS
         ═══════════════════════════════════════════════════ */}
      <section
        className="relative px-4 md:px-6 py-16 md:py-24"
        style={{ backgroundColor: "#F5F0E8", borderTop: "1px solid #E8E0D4" }}
      >
        <div className="max-w-4xl mx-auto">
          <FadeIn className="text-center mb-16">
            <SectionLabel>How It Works</SectionLabel>
            <SectionTitle>Three steps to clarity</SectionTitle>
          </FadeIn>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 relative">
            {/* Line */}
            <div
              className="hidden md:block absolute top-14 left-[20%] right-[20%] h-px"
              style={{ background: "linear-gradient(90deg, #C8A96F, #6B8F71, #B85C38)", opacity: 0.2 }}
            />

            {STEPS.map((s, i) => (
              <FadeIn key={s.num} delay={i * 0.15} className="text-center relative">
                <div
                  className="w-16 h-16 rounded-2xl flex items-center justify-center mx-auto mb-5 relative z-10"
                  style={{
                    backgroundColor: s.bg,
                    border: "1px solid #E8E0D4",
                    boxShadow: "0 4px 12px rgba(0,0,0,0.03)",
                  }}
                >
                  <s.icon className="w-7 h-7" style={{ color: s.color }} />
                </div>
                <p className="text-[11px] font-bold tracking-[0.2em] mb-2" style={{ color: s.color }}>
                  STEP {s.num}
                </p>
                <h3 className="text-lg font-bold mb-2" style={{ color: "#1C1917" }}>
                  {s.title}
                </h3>
                <p className="text-sm leading-relaxed" style={{ color: "#78716C" }}>
                  {s.desc}
                </p>
              </FadeIn>
            ))}
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         BUILT FOR INDIA
         ═══════════════════════════════════════════════════ */}
      <section className="relative px-4 md:px-6 py-16 md:py-24" style={{ backgroundColor: "#FAF8F5" }}>
        <div className="max-w-4xl mx-auto relative z-10">
          <FadeIn className="text-center mb-14">
            <SectionLabel>Made for India</SectionLabel>
            <SectionTitle>Built for India, not retrofitted</SectionTitle>
            <p className="text-sm mt-4 max-w-lg mx-auto" style={{ color: "#78716C" }}>
              Most AI tools hallucinate on Indian financial context. Clarity is built
              from the ground up for NSE, SEBI, Indian tax law, and your financial life.
            </p>
          </FadeIn>

          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            {INDIA_GRID.map((f, i) => (
              <FadeIn key={f.label} delay={i * 0.06}>
                <motion.div
                  whileHover={{ y: -2, boxShadow: "0 8px 24px rgba(0,0,0,0.04)" }}
                  className="rounded-xl p-5 text-center"
                  style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
                >
                  <f.icon className="w-5 h-5 mx-auto mb-3" style={{ color: "#C8A96F" }} />
                  <p className="text-xs font-medium" style={{ color: "#1C1917" }}>{f.label}</p>
                </motion.div>
              </FadeIn>
            ))}
          </div>

          <FadeIn className="text-center mt-10">
            <span className="text-2xl">🇮🇳</span>
            <p className="text-xs mt-2" style={{ color: "#A8A29E" }}>
              Indian servers &bull; Indian regulations &bull; Indian financial context
            </p>
          </FadeIn>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         PERSONAS
         ═══════════════════════════════════════════════════ */}
      <section
        className="relative px-4 md:px-6 py-16 md:py-24"
        style={{ backgroundColor: "#F5F0E8", borderTop: "1px solid #E8E0D4" }}
      >
        <div className="max-w-5xl mx-auto">
          <FadeIn className="text-center mb-14">
            <SectionLabel>Who It's For</SectionLabel>
            <SectionTitle>Built for everyone who manages money in India</SectionTitle>
          </FadeIn>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {PERSONAS.map((p, i) => (
              <FadeIn key={p.title} delay={i * 0.1}>
                <motion.div
                  whileHover={{ y: -4, boxShadow: "0 12px 40px rgba(0,0,0,0.06)" }}
                  className="rounded-2xl p-7 h-full"
                  style={{
                    backgroundColor: "#FFF",
                    border: "1px solid #E8E0D4",
                    borderTop: `3px solid ${p.color}`,
                  }}
                >
                  <span className="text-4xl mb-4 block">{p.emoji}</span>
                  <h3 className="text-base font-bold mb-2" style={{ color: "#1C1917" }}>
                    {p.title}
                  </h3>
                  <p className="text-sm leading-relaxed italic" style={{ color: "#78716C" }}>
                    &ldquo;{p.desc}&rdquo;
                  </p>
                </motion.div>
              </FadeIn>
            ))}
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         STATS
         ═══════════════════════════════════════════════════ */}
      <section
        className="relative px-4 md:px-6 py-12 md:py-16"
        style={{ backgroundColor: "#FAF8F5", borderTop: "1px solid #E8E0D4", borderBottom: "1px solid #E8E0D4" }}
      >
        <div className="max-w-4xl mx-auto grid grid-cols-2 md:grid-cols-4 gap-8">
          {[
            { value: "13+", label: "Indian document types" },
            { value: "5 yrs", label: "NSE/BSE market history" },
            { value: "<3s", label: "AI response time" },
            { value: "100%", label: "Data stays in India" },
          ].map((s, i) => (
            <FadeIn key={s.label} delay={i * 0.1} className="text-center">
              <p
                className="text-3xl md:text-4xl font-bold mb-1"
                style={{ fontFamily: "'Playfair Display', serif", color: "#C8A96F" }}
              >
                {s.value}
              </p>
              <p className="text-xs" style={{ color: "#78716C" }}>{s.label}</p>
            </FadeIn>
          ))}
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         MEET CLARITY AI
         ═══════════════════════════════════════════════════ */}
      <section className="relative px-4 md:px-6 py-16 md:py-24" style={{ backgroundColor: "#FAF8F5" }}>
        <div className="max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-14 items-center">
          <FadeIn className="flex justify-center relative">
            <div
              className="absolute inset-0 rounded-full blur-[80px] opacity-10"
              style={{ backgroundColor: "#C8A96F" }}
            />
            <PhoneMockup screen="chat" showDots={false} tilt={5} />
          </FadeIn>
          <FadeIn delay={0.2}>
            <SectionLabel>Meet Clarity AI</SectionLabel>
            <SectionTitle>Your AI finance companion</SectionTitle>
            <p className="text-sm leading-relaxed mt-4 mb-8" style={{ color: "#78716C" }}>
              Ask anything about your finances in plain language. Clarity AI reads your
              documents, tracks investments, understands Indian tax law, and connects
              the dots across your entire financial picture.
            </p>
            <div className="flex flex-wrap gap-2">
              {[
                "How much tax can I save?",
                "Why did NIFTY fall today?",
                "Compare my MF vs NIFTY 50",
                "Research report on Reliance",
              ].map((q) => (
                <span
                  key={q}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-xs"
                  style={{ backgroundColor: "#F5EFE0", color: "#C8A96F", border: "1px solid #E8E0D4" }}
                >
                  <Sparkles className="w-3 h-3" />
                  {q}
                </span>
              ))}
            </div>
          </FadeIn>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         FAQ
         ═══════════════════════════════════════════════════ */}
      <section
        className="relative px-4 md:px-6 py-16 md:py-24"
        style={{ backgroundColor: "#F5F0E8", borderTop: "1px solid #E8E0D4" }}
      >
        <div className="max-w-2xl mx-auto">
          <FadeIn className="text-center mb-12">
            <SectionLabel>FAQ</SectionLabel>
            <SectionTitle>Common questions</SectionTitle>
          </FadeIn>
          <FadeIn>
            <div
              className="rounded-2xl p-6 md:p-8"
              style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
            >
              <div style={{ borderTop: "1px solid #E8E0D4" }}>
                {FAQ.map((f) => (
                  <FAQItem key={f.q} q={f.q} a={f.a} />
                ))}
              </div>
            </div>
          </FadeIn>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         WAITLIST CTA
         ═══════════════════════════════════════════════════ */}
      <section
        id="waitlist"
        className="relative px-4 md:px-6 py-16 md:py-28 overflow-hidden"
        style={{
          backgroundColor: "#FAF8F5",
          background:
            "linear-gradient(180deg, #FAF8F5 0%, #F5EFE0 100%)",
        }}
      >
        {/* Soft orbs */}
        <div className="absolute inset-0 pointer-events-none">
          <div
            className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] rounded-full blur-[120px]"
            style={{ backgroundColor: "rgba(200,169,111,0.1)" }}
          />
        </div>

        <div className="max-w-xl mx-auto text-center relative z-10">
          <FadeIn>
            <motion.span
              className="text-6xl block mb-8 select-none"
              style={{ color: "#C8A96F" }}
              animate={{ scale: [1, 1.05, 1] }}
              transition={{ duration: 4, repeat: Infinity }}
            >
              &#10047;
            </motion.span>

            <SectionTitle>
              Be the first to experience
              <br />
              financial clarity
            </SectionTitle>
            <p className="text-sm mt-4 mb-10 max-w-sm mx-auto" style={{ color: "#78716C" }}>
              Join the waitlist for early access. Founding members get priority
              access and exclusive perks.
            </p>
            <WaitlistForm />
          </FadeIn>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════
         FOOTER
         ═══════════════════════════════════════════════════ */}
      <footer className="px-6 py-10" style={{ backgroundColor: "#FAF8F5", borderTop: "1px solid #E8E0D4" }}>
        <div className="max-w-6xl mx-auto flex flex-col items-center gap-4">
          <div className="flex items-center gap-2.5">
            <span className="text-lg leading-none select-none" style={{ color: "#C8A96F" }}>
              &#10047;
            </span>
            <span
              className="text-base font-semibold tracking-tight"
              style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
            >
              Clarity
            </span>
          </div>
          <p className="text-sm flex items-center gap-1.5" style={{ color: "#78716C" }}>
            Made in India <span className="text-base">🇮🇳</span>
          </p>
          <div className="flex items-center gap-6 text-xs" style={{ color: "#A8A29E" }}>
            <button className="hover:text-[#C8A96F] transition-colors">Privacy</button>
            <span style={{ color: "#E8E0D4" }}>|</span>
            <button className="hover:text-[#C8A96F] transition-colors">Terms</button>
          </div>
          <p className="text-[11px]" style={{ color: "#A8A29E" }}>
            &copy; 2026 Clarity. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}
