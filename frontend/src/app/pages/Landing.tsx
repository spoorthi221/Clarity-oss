import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { ArrowRight, Shield, MapPin, Sparkles } from "lucide-react";

const PILLARS = [
  {
    title: "Smart Document Vault",
    description:
      "Upload ITR, Form 16, bank statements, insurance policies, and more. AI extracts every detail, cross-references your documents, and keeps you tax-ready year-round.",
    color: "primary" as const,
    borderLeftColor: "#C8A96F",
    iconBg: "#F5EFE0",
    iconColor: "#C8A96F",
  },
  {
    title: "Live Market Intelligence",
    description:
      "Real-time NSE & BSE data, FII/DII flows, insider trades, and corporate actions grounded in five years of Indian market history. Not generic AI guesses.",
    color: "accent" as const,
    borderLeftColor: "#6B8F71",
    iconBg: "#EDF3EE",
    iconColor: "#6B8F71",
  },
  {
    title: "AI That Speaks Finance",
    description:
      "Ask anything about your finances in plain language. Clarity understands Indian tax law, SEBI regulations, and your personal financial picture all at once.",
    color: "secondary" as const,
    borderLeftColor: "#B85C38",
    iconBg: "#FBF0EB",
    iconColor: "#B85C38",
  },
];

const TRUST_ITEMS = [
  { label: "4,800+ Indians trust Clarity" },
  { label: "Bank-grade encryption", icon: Shield },
  { label: "Data stays in India", icon: MapPin },
  { label: "AI-powered", icon: Sparkles },
];

export function Landing() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen flex flex-col relative overflow-hidden" style={{ backgroundColor: '#FAF8F5' }}>
      {/* --- Header -------------------------------------------------- */}
      <nav className="fixed top-0 left-0 right-0 z-50 backdrop-blur-sm" style={{ backgroundColor: 'rgba(250,248,245,0.8)' }}>
        <div className="max-w-3xl mx-auto flex items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <svg viewBox="0 0 64 64" style={{ width: 24, height: 24 }}>
              <polygon points="18,10 46,10 42,16 14,16" fill="#D9C48A"/>
              <polygon points="14,16 42,16 42,22 14,22" fill="#B99B5E"/>
              <polygon points="14,16 18,10 18,48 14,54" fill="#D9C48A"/>
              <polygon points="14,16 14,54 24,54 24,22" fill="#C8A96E"/>
              <polygon points="14,42 42,42 46,36 18,36" fill="#D9C48A"/>
              <polygon points="14,42 42,42 42,54 14,54" fill="#B99B5E"/>
              <line x1="22" y1="8" x2="36" y2="56" stroke="#6B8F71" strokeWidth="2.5" strokeLinecap="round"/>
            </svg>
            <span className="text-lg font-semibold tracking-tight" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
              Clarity
            </span>
          </div>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => navigate("/signin")}
            className="text-sm font-medium transition-colors"
            style={{ color: '#C8A96F' }}
            onMouseEnter={(e) => (e.currentTarget.style.color = '#B89A5E')}
            onMouseLeave={(e) => (e.currentTarget.style.color = '#C8A96F')}
          >
            Sign In
          </motion.button>
        </div>
      </nav>

      {/* --- Hero ----------------------------------------------------- */}
      <section className="flex-1 flex flex-col items-center justify-center px-6 text-center min-h-[100svh] relative z-10">
        {/* Subtle radial gold glow */}
        <div className="absolute inset-0 pointer-events-none">
          <div
            className="absolute top-1/3 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full"
            style={{
              background:
                "radial-gradient(circle, rgba(200,169,110,0.1) 0%, rgba(200,169,110,0.03) 50%, transparent 70%)",
            }}
          />
          {/* Floating ambient circles */}
          <div className="absolute top-[20%] right-[15%] w-32 h-32 rounded-full animate-[float-slow_8s_ease-in-out_infinite]" style={{ backgroundColor: 'rgba(200,169,111,0.05)' }} />
          <div className="absolute bottom-[25%] left-[10%] w-24 h-24 rounded-full animate-[float-slower_10s_ease-in-out_infinite]" style={{ backgroundColor: 'rgba(184,92,56,0.05)' }} />
          <div className="absolute top-[60%] right-[8%] w-16 h-16 rounded-full animate-[float-slow_12s_ease-in-out_infinite_2s]" style={{ backgroundColor: 'rgba(107,143,113,0.05)' }} />
        </div>

        {/* Mandala pattern watermark */}
        <div
          className="absolute inset-0 opacity-30 pointer-events-none"
          style={{
            backgroundImage: 'radial-gradient(circle at center, rgba(200,169,111,0.08) 0%, transparent 70%)',
          }}
        />

        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
          className="max-w-lg relative z-10"
        >
          {/* Lotus icon */}
          <motion.div
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
            className="mb-8"
          >
            <svg viewBox="0 0 64 64" style={{ width: 56, height: 56 }}>
              <polygon points="18,10 46,10 42,16 14,16" fill="#D9C48A"/>
              <polygon points="14,16 42,16 42,22 14,22" fill="#B99B5E"/>
              <polygon points="14,16 18,10 18,48 14,54" fill="#D9C48A"/>
              <polygon points="14,16 14,54 24,54 24,22" fill="#C8A96E"/>
              <polygon points="14,42 42,42 46,36 18,36" fill="#D9C48A"/>
              <polygon points="14,42 42,42 42,54 14,54" fill="#B99B5E"/>
              <line x1="22" y1="8" x2="36" y2="56" stroke="#6B8F71" strokeWidth="2.5" strokeLinecap="round"/>
            </svg>
          </motion.div>

          {/* Headlines */}
          <p className="text-lg mb-2" style={{ color: '#78716C' }}>Your finances,</p>
          <h1 className="text-[2.75rem] md:text-[3.5rem] leading-[1.05] font-bold tracking-tight mb-6" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
            Crystal clear.
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4, duration: 0.6 }}
            className="text-base leading-relaxed max-w-sm mx-auto mb-10"
            style={{ color: '#78716C' }}
          >
            AI-powered personal finance for India. Upload documents, track investments, plan taxes — all with Clarity AI, your intelligent companion.
          </motion.p>

          {/* CTA */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.6, duration: 0.5 }}
            className="flex flex-col items-center gap-5"
          >
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => navigate("/register")}
              className="w-full max-w-xs inline-flex items-center justify-center gap-2.5 px-8 py-4 text-sm font-semibold text-white rounded-full shadow-lg transition-all"
              style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
              onMouseEnter={(e) => (e.currentTarget.style.boxShadow = '0 10px 25px -5px rgba(200,169,111,0.3)')}
              onMouseLeave={(e) => (e.currentTarget.style.boxShadow = '')}
            >
              Get Started — It's Free
              <ArrowRight className="w-4 h-4" />
            </motion.button>
            <button
              onClick={() => navigate("/signin")}
              className="text-sm transition-colors"
              style={{ color: '#78716C' }}
              onMouseEnter={(e) => (e.currentTarget.style.color = '#C8A96F')}
              onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
            >
              Already have an account?{" "}
              <span style={{ color: '#C8A96F' }} className="font-medium">Sign in</span>
            </button>
          </motion.div>
        </motion.div>
      </section>

      {/* --- Trust Strip --------------------------------------------- */}
      <section className="relative z-10" style={{ borderTop: '1px solid #E8E0D4', backgroundColor: 'rgba(245,240,232,0.5)' }}>
        <div className="max-w-3xl mx-auto px-6 py-5">
          <motion.div
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="flex flex-wrap items-center justify-center gap-x-8 gap-y-3"
          >
            {TRUST_ITEMS.map((item) => (
              <div
                key={item.label}
                className="flex items-center gap-1.5 text-xs"
                style={{ color: '#78716C' }}
              >
                {item.icon ? (
                  <item.icon className="w-3.5 h-3.5" style={{ color: '#C8A96F' }} />
                ) : (
                  <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: '#C8A96F' }} />
                )}
                <span>{item.label}</span>
              </div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* --- Three Pillars ------------------------------------------- */}
      <section className="relative z-10 px-6 py-20">
        <div className="max-w-2xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="text-center mb-14"
          >
            <p className="text-sm font-medium tracking-wide uppercase mb-2" style={{ color: '#C8A96F' }}>
              What Clarity does
            </p>
            <h2 className="text-2xl md:text-3xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
              Three pillars of financial clarity
            </h2>
          </motion.div>

          <div className="space-y-5">
            {PILLARS.map((pillar, i) => (
              <motion.div
                key={pillar.title}
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.12, duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
                className="rounded-xl p-6 hover:shadow-sm transition-shadow"
                style={{
                  backgroundColor: '#FFFFFF',
                  border: '1px solid #E8E0D4',
                  borderLeft: `4px solid ${pillar.borderLeftColor}`,
                }}
              >
                <div className="flex items-start gap-4">
                  <div
                    className="shrink-0 w-10 h-10 rounded-lg flex items-center justify-center"
                    style={{ backgroundColor: pillar.iconBg }}
                  >
                    <span className="text-lg select-none" style={{ color: pillar.iconColor }}>
                      {pillar.color === "primary"
                        ? "\u2709"
                        : pillar.color === "accent"
                          ? "\u2191"
                          : "\u2728"}
                    </span>
                  </div>
                  <div>
                    <h3 className="text-base font-semibold mb-1.5" style={{ color: '#1C1917' }}>
                      {pillar.title}
                    </h3>
                    <p className="text-sm leading-relaxed" style={{ color: '#78716C' }}>
                      {pillar.description}
                    </p>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* --- Final CTA ----------------------------------------------- */}
      <section className="relative z-10 px-6 py-20" style={{ background: 'linear-gradient(to bottom, rgba(200,169,111,0.03), rgba(184,92,56,0.03))' }}>
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.6 }}
          className="max-w-md mx-auto text-center"
        >
          <h2 className="text-2xl md:text-3xl font-bold mb-3" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
            Start for free.
          </h2>
          <p className="text-sm mb-8" style={{ color: '#78716C' }}>
            No credit card needed. Your financial clarity begins today.
          </p>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => navigate("/register")}
            className="w-full max-w-xs inline-flex items-center justify-center gap-2.5 px-8 py-4 text-sm font-semibold text-white rounded-full shadow-lg transition-all"
            style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
            onMouseEnter={(e) => (e.currentTarget.style.boxShadow = '0 10px 25px -5px rgba(200,169,111,0.3)')}
            onMouseLeave={(e) => (e.currentTarget.style.boxShadow = '')}
          >
            Get Started — It's Free
            <ArrowRight className="w-4 h-4" />
          </motion.button>
        </motion.div>
      </section>

      {/* --- Footer -------------------------------------------------- */}
      <footer className="px-6 py-8 relative z-10" style={{ borderTop: '1px solid #E8E0D4' }}>
        <div className="max-w-2xl mx-auto flex flex-col items-center gap-4">
          <p className="text-sm flex items-center gap-1.5" style={{ color: '#78716C' }}>
            Made in India <span className="text-base">&#127470;&#127475;</span>
          </p>
          <div className="flex items-center gap-6 text-xs" style={{ color: '#78716C' }}>
            <button
              onClick={() => navigate("/privacy")}
              className="transition-colors"
              onMouseEnter={(e) => (e.currentTarget.style.color = '#C8A96F')}
              onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
            >
              Privacy
            </button>
            <span style={{ color: '#E8E0D4' }}>|</span>
            <button
              onClick={() => navigate("/terms")}
              className="transition-colors"
              onMouseEnter={(e) => (e.currentTarget.style.color = '#C8A96F')}
              onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
            >
              Terms
            </button>
          </div>
          <p className="text-[11px]" style={{ color: '#A8A29E' }}>
            &copy; 2026 Clarity. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}
