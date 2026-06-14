import { useState } from "react";
import { motion } from "motion/react";
import { ArrowRight, Check, Loader2 } from "lucide-react";
import { getFirestore, collection, addDoc, serverTimestamp } from "firebase/firestore";
import { initializeApp, getApps } from "firebase/app";

/* ── Firebase (reuse existing app or init) ───────────────── */
function getDb() {
  const app =
    getApps()[0] ??
    initializeApp({
      apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
      authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
      projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
      storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
      messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
      appId: import.meta.env.VITE_FIREBASE_APP_ID,
    });
  return getFirestore(app);
}

const INTERESTS = [
  { id: "vault", label: "Document Vault", emoji: "📄" },
  { id: "market", label: "Market Intelligence", emoji: "📈" },
  { id: "workbench", label: "Research Workbench", emoji: "🔬" },
  { id: "tax", label: "Tax Planning", emoji: "🧾" },
] as const;

interface WaitlistFormProps {
  /** Compact mode — just email + button in a row */
  compact?: boolean;
  className?: string;
}

export function WaitlistForm({ compact = false, className = "" }: WaitlistFormProps) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [interests, setInterests] = useState<string[]>([]);
  const [status, setStatus] = useState<"idle" | "loading" | "success" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState("");

  const toggleInterest = (id: string) =>
    setInterests((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id],
    );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) return;

    setStatus("loading");
    setErrorMsg("");

    try {
      const db = getDb();
      await addDoc(collection(db, "waitlist"), {
        email: email.trim().toLowerCase(),
        name: name.trim() || null,
        interests,
        source: "marketing_landing",
        timestamp: serverTimestamp(),
        userAgent: navigator.userAgent,
      });
      setStatus("success");
      setEmail("");
      setName("");
      setInterests([]);
    } catch (err: unknown) {
      console.error("Waitlist signup failed:", err);
      setStatus("error");
      setErrorMsg("Something went wrong. Please try again.");
    }
  };

  /* ── Success State ─────────────────────────────────────── */
  if (status === "success") {
    return (
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className={`flex flex-col items-center gap-3 py-6 ${className}`}
      >
        <div
          className="w-14 h-14 rounded-full flex items-center justify-center"
          style={{ backgroundColor: "#EDF3EE" }}
        >
          <Check className="w-7 h-7 text-[#6B8F71]" />
        </div>
        <p className="text-lg font-semibold text-[#1C1917]">You're on the list!</p>
        <p className="text-sm text-[#78716C] text-center max-w-xs">
          We'll reach out with early access details soon. Welcome to Clarity.
        </p>
        <button
          onClick={() => setStatus("idle")}
          className="text-xs text-[#C8A96F] hover:underline mt-2"
        >
          Sign up another email
        </button>
      </motion.div>
    );
  }

  /* ── Compact Mode (hero inline) ────────────────────────── */
  if (compact) {
    return (
      <form onSubmit={handleSubmit} className={`flex flex-col sm:flex-row gap-2 w-full max-w-md ${className}`}>
        <input
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Enter your email"
          className="flex-1 min-w-0 px-4 py-3 rounded-full text-sm bg-white border outline-none transition-all focus:ring-2"
          style={{
            borderColor: "#E8E0D4",
            color: "#1C1917",
          }}
          onFocus={(e) => (e.currentTarget.style.borderColor = "#C8A96F")}
          onBlur={(e) => (e.currentTarget.style.borderColor = "#E8E0D4")}
        />
        <motion.button
          type="submit"
          disabled={status === "loading"}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          className="px-6 py-3 rounded-full text-sm font-semibold text-white flex items-center gap-2 shrink-0 disabled:opacity-60"
          style={{ background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)" }}
        >
          {status === "loading" ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <>
              Join Waitlist
              <ArrowRight className="w-4 h-4" />
            </>
          )}
        </motion.button>
      </form>
    );
  }

  /* ── Full Form ─────────────────────────────────────────── */
  return (
    <form onSubmit={handleSubmit} className={`w-full max-w-lg mx-auto ${className}`}>
      <div className="space-y-4">
        {/* Name + Email row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Your name"
            className="px-4 py-3 rounded-xl text-sm bg-white border outline-none transition-all focus:ring-2"
            style={{ borderColor: "#E8E0D4", color: "#1C1917" }}
            onFocus={(e) => (e.currentTarget.style.borderColor = "#C8A96F")}
            onBlur={(e) => (e.currentTarget.style.borderColor = "#E8E0D4")}
          />
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email address *"
            className="px-4 py-3 rounded-xl text-sm bg-white border outline-none transition-all focus:ring-2"
            style={{ borderColor: "#E8E0D4", color: "#1C1917" }}
            onFocus={(e) => (e.currentTarget.style.borderColor = "#C8A96F")}
            onBlur={(e) => (e.currentTarget.style.borderColor = "#E8E0D4")}
          />
        </div>

        {/* Interest tags */}
        <div>
          <p className="text-xs text-[#78716C] mb-2">I'm interested in:</p>
          <div className="flex flex-wrap gap-2">
            {INTERESTS.map((item) => {
              const active = interests.includes(item.id);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => toggleInterest(item.id)}
                  className="px-3.5 py-2 rounded-full text-xs font-medium border transition-all"
                  style={{
                    backgroundColor: active ? "#F5EFE0" : "#FFF",
                    borderColor: active ? "#C8A96F" : "#E8E0D4",
                    color: active ? "#C8A96F" : "#78716C",
                  }}
                >
                  {item.emoji} {item.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Submit */}
        <motion.button
          type="submit"
          disabled={status === "loading"}
          whileHover={{ scale: 1.01 }}
          whileTap={{ scale: 0.99 }}
          className="w-full py-3.5 rounded-full text-sm font-semibold text-white flex items-center justify-center gap-2 disabled:opacity-60"
          style={{
            background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)",
            boxShadow: "0 4px 14px -3px rgba(200,169,110,0.4)",
          }}
        >
          {status === "loading" ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <>
              Join the Waitlist — It's Free
              <ArrowRight className="w-4 h-4" />
            </>
          )}
        </motion.button>

        {errorMsg && (
          <p className="text-xs text-center text-[#DC6B5A]">{errorMsg}</p>
        )}

        <p className="text-[11px] text-center text-[#A8A29E]">
          No spam, ever. Early access + founding member perks.
        </p>
      </div>
    </form>
  );
}
