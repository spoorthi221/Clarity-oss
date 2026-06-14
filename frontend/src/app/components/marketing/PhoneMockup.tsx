import { motion, AnimatePresence } from "motion/react";
import { useState, useEffect } from "react";
import {
  TrendingUp,
  TrendingDown,
  Upload,
  MessageCircle,
  BarChart3,
  FileText,
  Shield,
  Brain,
  Wallet,
  IndianRupee,
} from "lucide-react";

/* ── Screen Variants ─────────────────────────────────────── */

function DashboardScreen() {
  return (
    <div className="h-full flex flex-col bg-[#FAF8F5] px-3 pt-2 pb-3 text-[10px]">
      {/* Status bar */}
      <div className="flex justify-between items-center text-[8px] text-[#A8A29E] mb-2">
        <span>9:41</span>
        <div className="flex gap-1 items-center">
          <div className="w-3 h-1.5 border border-[#A8A29E] rounded-[1px]">
            <div className="w-[70%] h-full bg-[#6B8F71] rounded-[0.5px]" />
          </div>
        </div>
      </div>

      {/* Greeting */}
      <p className="text-[9px] text-[#78716C]">Good morning,</p>
      <p className="text-[12px] font-bold text-[#1C1917] mb-2">Virat</p>

      {/* Net Worth Card */}
      <div
        className="rounded-xl p-3 mb-2 relative overflow-hidden"
        style={{
          background: "linear-gradient(135deg, #1C1917 0%, #292524 100%)",
        }}
      >
        <div
          className="absolute inset-0 opacity-10"
          style={{
            backgroundImage:
              "radial-gradient(circle at 80% 20%, #C8A96F 0%, transparent 60%)",
          }}
        />
        <p className="text-[8px] text-[#A8A29E] relative z-10">Net Worth</p>
        <p className="text-[18px] font-bold text-white relative z-10 flex items-center gap-0.5">
          <IndianRupee className="w-3.5 h-3.5" />
          24.5L
        </p>
        <div className="flex gap-2 mt-1.5 relative z-10">
          {[
            { label: "Equity", val: "12.3L", color: "#6B8F71" },
            { label: "FD", val: "8.2L", color: "#C8A96F" },
            { label: "MF", val: "4.0L", color: "#B85C38" },
          ].map((a) => (
            <div
              key={a.label}
              className="flex items-center gap-1 text-[7px] text-white/70"
            >
              <div
                className="w-1.5 h-1.5 rounded-full"
                style={{ backgroundColor: a.color }}
              />
              {a.label} {a.val}
            </div>
          ))}
        </div>
      </div>

      {/* Market Pulse */}
      <p className="text-[9px] font-semibold text-[#1C1917] mb-1.5">
        Market Pulse
      </p>
      <div className="flex gap-1.5 mb-2">
        {[
          { name: "NIFTY 50", val: "22,456", chg: "+1.2%", up: true },
          { name: "SENSEX", val: "73,891", chg: "+0.9%", up: true },
          { name: "BANKNIFTY", val: "47,234", chg: "-0.3%", up: false },
        ].map((idx) => (
          <div
            key={idx.name}
            className="flex-1 rounded-lg p-1.5"
            style={{
              backgroundColor: "rgba(255,255,255,0.8)",
              border: "1px solid #E8E0D4",
            }}
          >
            <p className="text-[7px] text-[#78716C]">{idx.name}</p>
            <p className="text-[9px] font-bold text-[#1C1917]">{idx.val}</p>
            <div className="flex items-center gap-0.5">
              {idx.up ? (
                <TrendingUp className="w-2 h-2 text-[#6B8F71]" />
              ) : (
                <TrendingDown className="w-2 h-2 text-[#DC6B5A]" />
              )}
              <span
                className="text-[7px] font-medium"
                style={{ color: idx.up ? "#6B8F71" : "#DC6B5A" }}
              >
                {idx.chg}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-4 gap-1.5">
        {[
          { icon: Upload, label: "Upload", bg: "#F5EFE0", fg: "#C8A96F" },
          {
            icon: MessageCircle,
            label: "Ask Clarity AI",
            bg: "#FBF0EB",
            fg: "#B85C38",
          },
          { icon: BarChart3, label: "Markets", bg: "#EDF3EE", fg: "#6B8F71" },
          { icon: FileText, label: "Research", bg: "#F5EFE0", fg: "#C8A96F" },
        ].map((a) => (
          <div key={a.label} className="flex flex-col items-center gap-0.5">
            <div
              className="w-7 h-7 rounded-lg flex items-center justify-center"
              style={{ backgroundColor: a.bg }}
            >
              <a.icon className="w-3 h-3" style={{ color: a.fg }} />
            </div>
            <span className="text-[6px] text-[#78716C]">{a.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function VaultScreen() {
  return (
    <div className="h-full flex flex-col bg-[#FAF8F5] px-3 pt-2 pb-3 text-[10px]">
      <div className="flex justify-between items-center text-[8px] text-[#A8A29E] mb-2">
        <span>9:41</span>
        <div className="w-3 h-1.5 border border-[#A8A29E] rounded-[1px]">
          <div className="w-[70%] h-full bg-[#6B8F71] rounded-[0.5px]" />
        </div>
      </div>

      <div className="flex items-center justify-between mb-3">
        <p className="text-[12px] font-bold text-[#1C1917]">Document Vault</p>
        <div
          className="w-5 h-5 rounded-full flex items-center justify-center"
          style={{ backgroundColor: "#F5EFE0" }}
        >
          <Shield className="w-2.5 h-2.5 text-[#C8A96F]" />
        </div>
      </div>

      {/* Vault Stats */}
      <div className="flex gap-1.5 mb-3">
        {[
          { n: "12", label: "Documents", color: "#C8A96F" },
          { n: "98%", label: "Tax Ready", color: "#6B8F71" },
          { n: "3", label: "Alerts", color: "#B85C38" },
        ].map((s) => (
          <div
            key={s.label}
            className="flex-1 rounded-lg p-2 text-center"
            style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
          >
            <p className="text-[13px] font-bold" style={{ color: s.color }}>
              {s.n}
            </p>
            <p className="text-[7px] text-[#78716C]">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Documents */}
      <p className="text-[9px] font-semibold text-[#1C1917] mb-1.5">Recent</p>
      {[
        {
          name: "Form 16 — FY 2024-25",
          type: "Tax",
          status: "Extracted",
          color: "#6B8F71",
        },
        {
          name: "HDFC Bank Statement",
          type: "Banking",
          status: "Processing",
          color: "#C8A96F",
        },
        {
          name: "LIC Policy #48291",
          type: "Insurance",
          status: "Extracted",
          color: "#6B8F71",
        },
        {
          name: "CAMS MF Statement",
          type: "Investment",
          status: "Extracted",
          color: "#6B8F71",
        },
      ].map((d) => (
        <div
          key={d.name}
          className="flex items-center gap-2 rounded-lg p-2 mb-1"
          style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
        >
          <div
            className="w-6 h-6 rounded flex items-center justify-center shrink-0"
            style={{ backgroundColor: "#F5EFE0" }}
          >
            <FileText className="w-3 h-3 text-[#C8A96F]" />
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-[8px] font-medium text-[#1C1917] truncate">
              {d.name}
            </p>
            <p className="text-[6px] text-[#78716C]">{d.type}</p>
          </div>
          <span
            className="text-[6px] font-medium px-1.5 py-0.5 rounded-full"
            style={{
              color: d.color,
              backgroundColor: d.color === "#6B8F71" ? "#EDF3EE" : "#F5EFE0",
            }}
          >
            {d.status}
          </span>
        </div>
      ))}
    </div>
  );
}

function MarketScreen() {
  return (
    <div className="h-full flex flex-col bg-[#FAF8F5] px-3 pt-2 pb-3 text-[10px]">
      <div className="flex justify-between items-center text-[8px] text-[#A8A29E] mb-2">
        <span>9:41</span>
        <div className="w-3 h-1.5 border border-[#A8A29E] rounded-[1px]">
          <div className="w-[70%] h-full bg-[#6B8F71] rounded-[0.5px]" />
        </div>
      </div>

      <p className="text-[12px] font-bold text-[#1C1917] mb-0.5">
        Morning Brief
      </p>
      <p className="text-[7px] text-[#78716C] mb-2">Tue, 25 Mar 2026</p>

      {/* Executive Summary */}
      <div
        className="rounded-xl p-2.5 mb-2"
        style={{
          backgroundColor: "#FFF",
          border: "1px solid #E8E0D4",
          borderLeft: "3px solid #C8A96F",
        }}
      >
        <div className="flex items-center gap-1 mb-1">
          <Brain className="w-2.5 h-2.5 text-[#C8A96F]" />
          <p className="text-[8px] font-semibold text-[#C8A96F]">
            Executive Summary
          </p>
        </div>
        <p className="text-[7px] text-[#78716C] leading-relaxed">
          Markets opened positive on FII inflows. NIFTY testing resistance at
          22,500. Banking sector leads gains on strong Q4 expectations. IT
          sector under pressure on global macro concerns.
        </p>
      </div>

      {/* Sector Performance */}
      <p className="text-[8px] font-semibold text-[#1C1917] mb-1">
        Sector Moves
      </p>
      {[
        { name: "Bank NIFTY", chg: "+1.8%", up: true },
        { name: "NIFTY Auto", chg: "+1.2%", up: true },
        { name: "NIFTY IT", chg: "-0.9%", up: false },
        { name: "NIFTY Pharma", chg: "+0.4%", up: true },
      ].map((s) => (
        <div
          key={s.name}
          className="flex items-center justify-between py-1 px-2 rounded mb-0.5"
          style={{ backgroundColor: "#FFF" }}
        >
          <span className="text-[8px] text-[#1C1917]">{s.name}</span>
          <span
            className="text-[8px] font-medium flex items-center gap-0.5"
            style={{ color: s.up ? "#6B8F71" : "#DC6B5A" }}
          >
            {s.up ? (
              <TrendingUp className="w-2 h-2" />
            ) : (
              <TrendingDown className="w-2 h-2" />
            )}
            {s.chg}
          </span>
        </div>
      ))}

      {/* Key Levels */}
      <div
        className="rounded-lg p-2 mt-2"
        style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
      >
        <p className="text-[7px] font-semibold text-[#1C1917] mb-1">
          NIFTY Key Levels
        </p>
        <div className="flex justify-between text-[7px]">
          <div>
            <span className="text-[#6B8F71]">R1: 22,550</span>
            <span className="text-[#78716C] mx-1">|</span>
            <span className="text-[#6B8F71]">R2: 22,680</span>
          </div>
          <div>
            <span className="text-[#DC6B5A]">S1: 22,350</span>
            <span className="text-[#78716C] mx-1">|</span>
            <span className="text-[#DC6B5A]">S2: 22,200</span>
          </div>
        </div>
      </div>
    </div>
  );
}

function ChatScreen() {
  return (
    <div className="h-full flex flex-col bg-[#FAF8F5] px-3 pt-2 pb-3 text-[10px]">
      <div className="flex justify-between items-center text-[8px] text-[#A8A29E] mb-2">
        <span>9:41</span>
        <div className="w-3 h-1.5 border border-[#A8A29E] rounded-[1px]">
          <div className="w-[70%] h-full bg-[#6B8F71] rounded-[0.5px]" />
        </div>
      </div>

      <div className="flex items-center gap-2 mb-3">
        <div
          className="w-6 h-6 rounded-full flex items-center justify-center"
          style={{
            background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)",
          }}
        >
          <Wallet className="w-3 h-3 text-white" />
        </div>
        <div>
          <p className="text-[10px] font-bold text-[#1C1917]">Clarity AI</p>
          <p className="text-[6px] text-[#6B8F71]">Online</p>
        </div>
      </div>

      {/* Chat Messages */}
      <div className="flex-1 space-y-2 overflow-hidden">
        {/* User */}
        <div className="flex justify-end">
          <div className="max-w-[80%] rounded-xl rounded-br-sm px-2.5 py-1.5 text-[8px] text-white bg-[#C8A96F]">
            How much tax can I save this year?
          </div>
        </div>
        {/* AI */}
        <div className="flex gap-1.5">
          <div
            className="w-4 h-4 rounded-full shrink-0 flex items-center justify-center mt-0.5"
            style={{
              background:
                "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)",
            }}
          >
            <span className="text-[6px] text-white">C</span>
          </div>
          <div
            className="max-w-[85%] rounded-xl rounded-bl-sm px-2.5 py-1.5 text-[8px] text-[#1C1917]"
            style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
          >
            <p className="mb-1">
              Based on your vault documents, here's your tax optimization
              summary:
            </p>
            <div className="space-y-0.5 text-[7px]">
              <p>
                <span className="font-semibold">80C:</span> ₹1.2L / ₹1.5L used
              </p>
              <p>
                <span className="font-semibold">80D:</span> ₹15K / ₹25K used
              </p>
              <p>
                <span className="font-semibold">24(b):</span> ₹1.8L / ₹2L used
              </p>
            </div>
            <p className="mt-1 text-[#6B8F71] font-medium">
              You can save ₹67,500 more by maximizing 80C and 80D.
            </p>
          </div>
        </div>
      </div>

      {/* Input */}
      <div
        className="flex items-center gap-1.5 rounded-full px-3 py-1.5 mt-2"
        style={{ backgroundColor: "#FFF", border: "1px solid #E8E0D4" }}
      >
        <span className="text-[8px] text-[#A8A29E] flex-1">
          Ask about your finances...
        </span>
        <div
          className="w-5 h-5 rounded-full flex items-center justify-center"
          style={{
            background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)",
          }}
        >
          <MessageCircle className="w-2.5 h-2.5 text-white" />
        </div>
      </div>
    </div>
  );
}

/* ── Phone Frame ─────────────────────────────────────────── */

const SCREENS = [
  { key: "dashboard", component: DashboardScreen, label: "Dashboard" },
  { key: "vault", component: VaultScreen, label: "Vault" },
  { key: "markets", component: MarketScreen, label: "Markets" },
  { key: "chat", component: ChatScreen, label: "AI Chat" },
];

interface PhoneMockupProps {
  /** Which screen to show. Omit to auto-cycle. */
  screen?: "dashboard" | "vault" | "markets" | "chat";
  /** Extra class on the outer wrapper */
  className?: string;
  /** Show cycling dots */
  showDots?: boolean;
  /** Tilt angle in degrees (default 0) */
  tilt?: number;
}

export function PhoneMockup({
  screen,
  className = "",
  showDots = true,
  tilt = 0,
}: PhoneMockupProps) {
  const [activeIdx, setActiveIdx] = useState(
    screen ? SCREENS.findIndex((s) => s.key === screen) : 0,
  );

  useEffect(() => {
    if (screen) return; // manual mode
    const t = setInterval(() => setActiveIdx((i) => (i + 1) % SCREENS.length), 4000);
    return () => clearInterval(t);
  }, [screen]);

  const ActiveScreen = SCREENS[activeIdx].component;

  return (
    <div className={`flex flex-col items-center gap-3 ${className}`}>
      <motion.div
        className="relative"
        style={{ transform: `perspective(1200px) rotateY(${tilt}deg)` }}
        initial={{ opacity: 0, y: 40 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      >
        {/* Phone body */}
        <div
          className="relative w-[220px] h-[440px] rounded-[32px] p-[8px] shadow-2xl"
          style={{
            background: "linear-gradient(145deg, #1C1917 0%, #0C0A09 100%)",
            boxShadow:
              "0 25px 60px -12px rgba(0,0,0,0.35), 0 0 0 1px rgba(255,255,255,0.05) inset",
          }}
        >
          {/* Notch */}
          <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[80px] h-[22px] bg-[#0C0A09] rounded-b-2xl z-20" />

          {/* Screen */}
          <div className="w-full h-full rounded-[24px] overflow-hidden relative bg-[#FAF8F5]">
            <AnimatePresence mode="wait">
              <motion.div
                key={SCREENS[activeIdx].key}
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
                className="absolute inset-0"
              >
                <ActiveScreen />
              </motion.div>
            </AnimatePresence>
          </div>

          {/* Home indicator */}
          <div className="absolute bottom-[4px] left-1/2 -translate-x-1/2 w-[60px] h-[3px] bg-white/20 rounded-full" />
        </div>

        {/* Glow behind phone */}
        <div
          className="absolute -inset-12 -z-10 rounded-full blur-3xl"
          style={{
            background:
              "radial-gradient(circle, rgba(200,169,110,0.15) 0%, transparent 70%)",
          }}
        />
      </motion.div>

      {/* Screen indicator dots */}
      {showDots && !screen && (
        <div className="flex gap-1.5">
          {SCREENS.map((s, i) => (
            <button
              key={s.key}
              onClick={() => setActiveIdx(i)}
              className="transition-all duration-300"
              style={{
                width: i === activeIdx ? 20 : 6,
                height: 6,
                borderRadius: 3,
                backgroundColor:
                  i === activeIdx ? "#C8A96F" : "rgba(200,169,110,0.3)",
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
