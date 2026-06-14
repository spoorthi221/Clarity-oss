import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Shield, Lock, Eye, EyeOff, KeyRound } from "lucide-react";
import { getCurrentUser } from "../../../lib/auth";
import {
  getVaultPinStatus,
  setupVaultPin,
  verifyVaultPin,
} from "../../../lib/api";

type Props = {
  onUnlocked: () => void;
};

type Mode = "loading" | "setup" | "verify";

const PIN_LENGTH = 6;

export function VaultPinGate({ onUnlocked }: Props) {
  const [mode, setMode] = useState<Mode>("loading");
  const [pin, setPin] = useState<string[]>(Array(PIN_LENGTH).fill(""));
  const [confirmPin, setConfirmPin] = useState<string[]>(Array(PIN_LENGTH).fill(""));
  const [step, setStep] = useState<"enter" | "confirm">("enter");
  const [error, setError] = useState("");
  const [showPin, setShowPin] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const inputRefs = useRef<(HTMLInputElement | null)[]>([]);
  const confirmRefs = useRef<(HTMLInputElement | null)[]>([]);

  const user = getCurrentUser();

  useEffect(() => {
    if (!user?.id) return;
    getVaultPinStatus(user.id)
      .then((res) => setMode(res.pinEnabled ? "verify" : "setup"))
      .catch(() => setMode("setup"));
  }, [user?.id]);

  const handleDigit = (
    index: number,
    value: string,
    arr: string[],
    setArr: React.Dispatch<React.SetStateAction<string[]>>,
    refs: React.MutableRefObject<(HTMLInputElement | null)[]>
  ) => {
    if (!/^\d?$/.test(value)) return;
    const next = [...arr];
    next[index] = value;
    setArr(next);
    setError("");
    if (value && index < PIN_LENGTH - 1) {
      refs.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (
    index: number,
    e: React.KeyboardEvent,
    arr: string[],
    setArr: React.Dispatch<React.SetStateAction<string[]>>,
    refs: React.MutableRefObject<(HTMLInputElement | null)[]>
  ) => {
    if (e.key === "Backspace" && !arr[index] && index > 0) {
      refs.current[index - 1]?.focus();
      const next = [...arr];
      next[index - 1] = "";
      setArr(next);
    }
  };

  const handlePaste = (
    e: React.ClipboardEvent,
    setArr: React.Dispatch<React.SetStateAction<string[]>>,
    refs: React.MutableRefObject<(HTMLInputElement | null)[]>
  ) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, PIN_LENGTH);
    if (!pasted) return;
    const next = Array(PIN_LENGTH).fill("");
    for (let i = 0; i < pasted.length; i++) next[i] = pasted[i];
    setArr(next);
    const focusIdx = Math.min(pasted.length, PIN_LENGTH - 1);
    refs.current[focusIdx]?.focus();
  };

  const pinValue = pin.join("");
  const confirmValue = confirmPin.join("");

  const handleSetup = async () => {
    if (!user?.id) return;
    if (step === "enter") {
      if (pinValue.length < PIN_LENGTH) {
        setError(`Enter all ${PIN_LENGTH} digits`);
        return;
      }
      setStep("confirm");
      setConfirmPin(Array(PIN_LENGTH).fill(""));
      setTimeout(() => confirmRefs.current[0]?.focus(), 100);
      return;
    }
    if (confirmValue !== pinValue) {
      setError("PINs don't match. Try again.");
      setConfirmPin(Array(PIN_LENGTH).fill(""));
      confirmRefs.current[0]?.focus();
      return;
    }
    setSubmitting(true);
    try {
      await setupVaultPin(user.id, pinValue);
      // Auto-verify after setup
      const res = await verifyVaultPin(user.id, pinValue);
      sessionStorage.setItem("clarity_vault_token", res.vaultToken);
      onUnlocked();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to set PIN");
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerify = async () => {
    if (!user?.id || pinValue.length < PIN_LENGTH) {
      setError(`Enter all ${PIN_LENGTH} digits`);
      return;
    }
    setSubmitting(true);
    try {
      const res = await verifyVaultPin(user.id, pinValue);
      sessionStorage.setItem("clarity_vault_token", res.vaultToken);
      onUnlocked();
    } catch {
      setError("Incorrect PIN. Try again.");
      setPin(Array(PIN_LENGTH).fill(""));
      inputRefs.current[0]?.focus();
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = () => {
    if (mode === "setup") handleSetup();
    else handleVerify();
  };

  // Auto-submit when all digits entered (verify mode)
  useEffect(() => {
    if (mode === "verify" && pinValue.length === PIN_LENGTH) {
      handleVerify();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pinValue, mode]);

  // Auto-submit confirm step
  useEffect(() => {
    if (mode === "setup" && step === "confirm" && confirmValue.length === PIN_LENGTH) {
      handleSetup();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [confirmValue, step]);

  // Focus first input on mount
  useEffect(() => {
    if (mode !== "loading") {
      setTimeout(() => inputRefs.current[0]?.focus(), 200);
    }
  }, [mode]);

  if (mode === "loading") {
    return (
      <div className="flex items-center justify-center py-32">
        <div className="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const renderPinInputs = (
    arr: string[],
    setArr: React.Dispatch<React.SetStateAction<string[]>>,
    refs: React.MutableRefObject<(HTMLInputElement | null)[]>
  ) => (
    <div className="flex items-center gap-2.5 justify-center" onPaste={(e) => handlePaste(e, setArr, refs)}>
      {arr.map((digit, i) => (
        <motion.input
          key={i}
          ref={(el) => { refs.current[i] = el; }}
          type={showPin ? "text" : "password"}
          inputMode="numeric"
          maxLength={1}
          value={digit}
          onChange={(e) => handleDigit(i, e.target.value, arr, setArr, refs)}
          onKeyDown={(e) => handleKeyDown(i, e, arr, setArr, refs)}
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: i * 0.05, type: "spring", stiffness: 400, damping: 25 }}
          className={`w-11 h-13 text-center text-lg font-bold rounded-xl border-2 bg-surface-1 text-foreground outline-none transition-all ${
            digit
              ? "border-primary shadow-md shadow-primary/10"
              : "border-border focus:border-primary"
          }`}
          autoComplete="off"
        />
      ))}
    </div>
  );

  return (
    <div className="flex flex-col items-center justify-center py-16 px-6">
      <motion.div
        initial={{ scale: 0.8, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: "spring", stiffness: 300, damping: 25 }}
        className="flex flex-col items-center max-w-sm w-full"
      >
        {/* Shield icon */}
        <motion.div
          className="w-16 h-16 rounded-2xl bg-primary-muted flex items-center justify-center mb-6"
          animate={{ y: [0, -4, 0] }}
          transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
        >
          {mode === "setup" ? (
            <KeyRound className="w-8 h-8 text-primary" />
          ) : (
            <Lock className="w-8 h-8 text-primary" />
          )}
        </motion.div>

        {/* Title */}
        <h2 className="text-lg font-bold text-foreground mb-1">
          {mode === "setup"
            ? step === "enter"
              ? "Set Your Vault PIN"
              : "Confirm Your PIN"
            : "Enter Vault PIN"}
        </h2>
        <p className="text-xs text-muted-foreground text-center mb-8 max-w-[260px] leading-relaxed">
          {mode === "setup"
            ? step === "enter"
              ? "Create a 6-digit PIN to protect your financial documents. You'll need this every time you access the vault."
              : "Enter your PIN again to confirm."
            : "Enter your 6-digit PIN to access your document vault."}
        </p>

        {/* PIN Inputs */}
        <AnimatePresence mode="wait">
          <motion.div
            key={`${mode}-${step}`}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.2 }}
          >
            {mode === "setup" && step === "confirm"
              ? renderPinInputs(confirmPin, setConfirmPin, confirmRefs)
              : renderPinInputs(pin, setPin, inputRefs)}
          </motion.div>
        </AnimatePresence>

        {/* Show/Hide toggle */}
        <button
          onClick={() => setShowPin((v) => !v)}
          className="flex items-center gap-1.5 mt-4 text-[11px] text-muted-foreground hover:text-foreground transition-colors"
        >
          {showPin ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
          {showPin ? "Hide PIN" : "Show PIN"}
        </button>

        {/* Error */}
        <AnimatePresence>
          {error && (
            <motion.p
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="text-xs text-loss mt-3 font-medium"
            >
              {error}
            </motion.p>
          )}
        </AnimatePresence>

        {/* Submit button (for setup mode) */}
        {mode === "setup" && (
          <motion.button
            onClick={handleSubmit}
            disabled={submitting}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="mt-6 w-full h-10 rounded-xl bg-primary text-primary-foreground text-sm font-semibold hover:bg-primary-hover transition-colors disabled:opacity-50"
          >
            {submitting
              ? "Setting up..."
              : step === "enter"
              ? "Continue"
              : "Set PIN"}
          </motion.button>
        )}

        {/* Security note */}
        <div className="flex items-center gap-2 mt-8 px-4 py-3 rounded-xl bg-surface-1 border border-border">
          <Shield className="w-4 h-4 text-primary shrink-0" />
          <p className="text-[11px] text-muted-foreground leading-relaxed">
            Your PIN is hashed and never stored in plaintext. All sensitive document data is encrypted at rest.
          </p>
        </div>
      </motion.div>
    </div>
  );
}
