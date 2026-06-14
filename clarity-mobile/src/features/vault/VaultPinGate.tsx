import { useCallback, useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, TextInput, View, Dimensions, Platform, ActivityIndicator, ScrollView } from "react-native";
import { Shield, Lock, Eye, EyeOff, KeyRound, AlertTriangle } from "lucide-react-native";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from "react-native-reanimated";

import { AppButton, AppCard, AppText, AppSkeleton, ErrorState } from "@/src/components/ui";
import { getVaultPinStatus, setupVaultPin, verifyVaultPin } from "@/src/api";
import { useAuthStore } from "@/src/state/auth-store";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS } from "@/src/animations";
import { readVaultLockout, writeVaultLockout } from "./vault-lockout-storage";

type Mode = "loading" | "setup" | "verify";
type SetupStep = "enter" | "confirm";

const PIN_LENGTH = 6;
const MAX_FAILED_ATTEMPTS = 5;
const LOCKOUT_DURATION_MS = 60_000;
const { width: scrWidth } = Dimensions.get("window");

function formatCountdown(remainingMs: number): string {
  const totalSec = Math.max(0, Math.ceil(remainingMs / 1000));
  const min = Math.floor(totalSec / 60);
  const sec = totalSec % 60;
  return `${min}:${String(sec).padStart(2, "0")}`;
}

type Props = {
  onUnlocked: () => void;
};

function nextPinValue(value: string): string {
  return value.replace(/\D/g, "").slice(0, PIN_LENGTH);
}

function FloatingIcon({ isSetup }: { isSetup: boolean }) {
  const Icon = isSetup ? KeyRound : Lock;
  const float = useSharedValue(0);

  useEffect(() => {
    // Perpetual gentle float — same exception class as PRESETS.shimmer
    // and the orb float in src/features/onboarding/shared.tsx (duration
    // is ambient content, not brand timing). easing.inOut from the
    // shimmer preset gives a smooth in/out feel; default linear felt
    // mechanical here.
    float.value = withRepeat(
      withSequence(
        withTiming(-4, { duration: 1500, easing: PRESETS.shimmer.easing }),
        withTiming(0, { duration: 1500, easing: PRESETS.shimmer.easing }),
      ),
      -1,
      true,
    );
  }, [float]);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ translateY: float.value }],
  }));

  return (
    <Animated.View style={[styles.floatingIconContainer, animatedStyle]}>
      <Icon size={32} color={colors.primary} strokeWidth={2} />
    </Animated.View>
  );
}

// Single PIN cell — pulses scale 1.0 → 1.05 → 1.0 when its digit
// transitions from empty to filled. Pulse uses PRESETS.press timing
// (fast + inOut) per the brief.
function PinCell({ digit, secure }: { digit: string; secure: boolean }) {
  const isFilled = Boolean(digit);
  const scale = useSharedValue(1);

  useEffect(() => {
    if (!isFilled) return;
    scale.value = withSequence(
      withTiming(1.05, {
        duration: PRESETS.press.duration,
        easing: PRESETS.press.easing,
      }),
      withTiming(1, {
        duration: PRESETS.press.duration,
        easing: PRESETS.press.easing,
      }),
    );
  }, [isFilled, scale]);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
  }));

  return (
    <Animated.View
      style={[styles.inputCell, isFilled && styles.inputCellFilled, animatedStyle]}
    >
      <AppText style={styles.inputDigit}>
        {isFilled ? (secure ? "●" : digit) : ""}
      </AppText>
    </Animated.View>
  );
}

function PinInputDisplay({
  value,
  secure,
}: {
  value: string;
  secure: boolean;
}) {
  return (
    <View style={styles.inputsRow}>
      {Array.from({ length: PIN_LENGTH }).map((_, index) => (
        <PinCell key={index} digit={value[index] || ""} secure={secure} />
      ))}
    </View>
  );
}

export function VaultPinGate({ onUnlocked }: Props) {
  const userId = useAuthStore((s) => s.user?.id ?? null);
  const [mode, setMode] = useState<Mode>("loading");
  const [setupStep, setSetupStep] = useState<SetupStep>("enter");
  const [pin, setPin] = useState("");
  const [confirmPin, setConfirmPin] = useState("");
  const [showPin, setShowPin] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failedAttempts, setFailedAttempts] = useState(0);
  const [lockedUntil, setLockedUntil] = useState<number | null>(null);
  const [remainingMs, setRemainingMs] = useState(0);
  const inputRef = useRef<TextInput | null>(null);

  const isLocked = lockedUntil !== null && remainingMs > 0;

  useEffect(() => {
    let mounted = true;
    const bootstrap = async () => {
      setMode("loading");
      setError(null);
      try {
        const status = await getVaultPinStatus();
        if (!mounted) return;
        setMode(status.pinEnabled ? "verify" : "setup");
      } catch {
        if (!mounted) return;
        setMode("setup");
      }
    };
    void bootstrap();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (mode === "loading" || isLocked) return;
    const timer = setTimeout(() => inputRef.current?.focus(), 200);
    return () => clearTimeout(timer);
  }, [mode, setupStep, isLocked]);

  useEffect(() => {
    if (!userId) return;
    let mounted = true;
    void readVaultLockout(userId).then((state) => {
      if (!mounted) return;
      const now = Date.now();
      if (state.lockedUntil !== null && state.lockedUntil > now) {
        setFailedAttempts(state.failedAttempts);
        setLockedUntil(state.lockedUntil);
        setRemainingMs(state.lockedUntil - now);
      } else if (state.lockedUntil !== null) {
        // Persisted lockout already expired in the background — clear it
        // so the next failed attempt starts a fresh streak rather than
        // tripping the cap on the very first try.
        void writeVaultLockout(userId, { failedAttempts: 0, lockedUntil: null });
      } else {
        setFailedAttempts(state.failedAttempts);
      }
    });
    return () => {
      mounted = false;
    };
  }, [userId]);

  useEffect(() => {
    if (lockedUntil === null) {
      setRemainingMs(0);
      return;
    }
    const tick = () => {
      const remaining = lockedUntil - Date.now();
      if (remaining <= 0) {
        setLockedUntil(null);
        setFailedAttempts(0);
        setRemainingMs(0);
        setError(null);
        setPin("");
        if (userId) {
          void writeVaultLockout(userId, { failedAttempts: 0, lockedUntil: null });
        }
        return;
      }
      setRemainingMs(remaining);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [lockedUntil, userId]);

  const activePin = mode === "setup" && setupStep === "confirm" ? confirmPin : pin;

  const handlePinChange = (rawValue: string) => {
    const value = nextPinValue(rawValue);
    setError(null);
    if (mode === "setup" && setupStep === "confirm") {
      setConfirmPin(value);
      return;
    }
    setPin(value);
  };

  const trySetup = useCallback(async () => {
    if (setupStep === "enter") {
      if (pin.length < PIN_LENGTH) {
        setError(`Enter all ${PIN_LENGTH} digits.`);
        return;
      }
      setSetupStep("confirm");
      setConfirmPin("");
      return;
    }
    if (confirmPin.length < PIN_LENGTH) {
      setError(`Confirm all ${PIN_LENGTH} digits.`);
      return;
    }
    if (confirmPin !== pin) {
      setError("PINs do not match. Please try again.");
      setConfirmPin("");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      await setupVaultPin(pin);
      await verifyVaultPin(pin);
      onUnlocked();
    } catch (pinError) {
      const message = pinError instanceof Error ? pinError.message : "Unable to set vault PIN.";
      setError(message);
    } finally {
      setSubmitting(false);
    }
  }, [confirmPin, onUnlocked, pin, setupStep]);

  const tryVerify = useCallback(async () => {
    if (isLocked) return;
    if (pin.length < PIN_LENGTH) {
      setError(`Enter all ${PIN_LENGTH} digits.`);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await verifyVaultPin(pin);
      setFailedAttempts(0);
      setLockedUntil(null);
      if (userId) {
        await writeVaultLockout(userId, { failedAttempts: 0, lockedUntil: null });
      }
      onUnlocked();
    } catch {
      const nextFailed = failedAttempts + 1;
      if (nextFailed >= MAX_FAILED_ATTEMPTS) {
        const nextLockedUntil = Date.now() + LOCKOUT_DURATION_MS;
        setFailedAttempts(nextFailed);
        setLockedUntil(nextLockedUntil);
        setError(null);
        if (userId) {
          await writeVaultLockout(userId, {
            failedAttempts: nextFailed,
            lockedUntil: nextLockedUntil,
          });
        }
      } else {
        setFailedAttempts(nextFailed);
        const remaining = MAX_FAILED_ATTEMPTS - nextFailed;
        setError(
          `Incorrect PIN. ${remaining} attempt${remaining === 1 ? "" : "s"} remaining.`,
        );
        if (userId) {
          await writeVaultLockout(userId, {
            failedAttempts: nextFailed,
            lockedUntil: null,
          });
        }
      }
      setPin("");
      inputRef.current?.focus();
    } finally {
      setSubmitting(false);
    }
  }, [failedAttempts, isLocked, onUnlocked, pin, userId]);

  useEffect(() => {
    if (mode === "verify" && pin.length === PIN_LENGTH && !isLocked) {
      void tryVerify();
    }
  }, [mode, pin, tryVerify, isLocked]);

  useEffect(() => {
    if (mode === "setup" && setupStep === "confirm" && confirmPin.length === PIN_LENGTH) {
      void trySetup();
    }
  }, [confirmPin, mode, setupStep, trySetup]);

  if (mode === "loading") {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={colors.primary} />
      </View>
    );
  }

  const title =
    mode === "setup"
      ? setupStep === "enter"
        ? "Set Your Vault PIN"
        : "Confirm Your PIN"
      : "Enter Vault PIN";

  const subtitle =
    mode === "setup"
      ? setupStep === "enter"
        ? "Create a 6-digit PIN to protect your financial documents. You'll need this every time you access the vault."
        : "Enter your PIN again to confirm."
      : "Enter your 6-digit PIN to access your document vault.";

  return (
    <ScrollView contentContainerStyle={styles.scrollContainer} keyboardShouldPersistTaps="handled">
      <View style={styles.gateContent}>
        <FloatingIcon isSetup={mode === "setup"} />

        <AppText style={styles.title}>{title}</AppText>
        <AppText style={styles.subtitle}>{subtitle}</AppText>

        <Pressable
          onPress={() => {
            if (!isLocked) inputRef.current?.focus();
          }}
          style={styles.inputArea}
        >
          <PinInputDisplay value={activePin} secure={!showPin} />
          <TextInput
            ref={inputRef}
            value={activePin}
            onChangeText={handlePinChange}
            keyboardType="number-pad"
            maxLength={PIN_LENGTH}
            editable={!isLocked}
            style={styles.hiddenInput}
          />
        </Pressable>

        <Pressable
          onPress={() => setShowPin((v) => !v)}
          style={styles.toggleRow}
        >
          {showPin ? <EyeOff size={14} color={colors.mutedForeground} /> : <Eye size={14} color={colors.mutedForeground} />}
          <AppText style={styles.toggleLabel}>{showPin ? "Hide PIN" : "Show PIN"}</AppText>
        </Pressable>

        {isLocked ? (
          <View style={styles.lockoutContainer}>
            <ErrorState
              variant="inline"
              title="Too many incorrect attempts"
              subtitle={`Try again in ${formatCountdown(remainingMs)}`}
            />
          </View>
        ) : error ? (
          <View style={styles.errorRow}>
            <AlertTriangle size={14} color={colors.loss} />
            <AppText style={styles.errorText}>{error}</AppText>
          </View>
        ) : null}

        {mode === "setup" && (
          <View style={styles.ctaWrapper}>
            <AppButton
              label={submitting ? "Setting up..." : (setupStep === "enter" ? "Continue" : "Set PIN")}
              onPress={() => void trySetup()}
              loading={submitting}
            />
          </View>
        )}

        <View style={styles.securityBox}>
          <Shield size={18} color={colors.primary} />
          <AppText style={styles.securityText}>
            Your PIN is hashed and never stored in plaintext. All sensitive document data is encrypted at rest.
          </AppText>
        </View>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  loadingContainer: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 100,
  },
  scrollContainer: {
    paddingVertical: 40,
    paddingHorizontal: 24,
  },
  gateContent: {
    alignItems: "center",
    width: "100%",
  },
  floatingIconContainer: {
    width: 64,
    height: 64,
    borderRadius: 20,
    backgroundColor: colors.primaryMuted,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 24,
  },
  title: {
    fontSize: 20,
    fontFamily: fontFamilies.displayBold,
    color: colors.foreground,
    marginBottom: 8,
    textAlign: "center",
  },
  subtitle: {
    fontSize: 12,
    color: colors.mutedForeground,
    textAlign: "center",
    lineHeight: 18,
    maxWidth: 280,
    marginBottom: 32,
  },
  inputArea: {
    width: "100%",
    marginBottom: 16,
  },
  inputsRow: {
    flexDirection: "row",
    justifyContent: "center",
    gap: 8,
  },
  inputCell: {
    width: 44,
    height: 52,
    borderRadius: 14,
    borderWidth: 2,
    borderColor: colors.border,
    backgroundColor: colors.surface1,
    alignItems: "center",
    justifyContent: "center",
  },
  inputCellFilled: {
    borderColor: colors.primary,
    ...Platform.select({
      ios: { shadowColor: colors.primary, shadowOffset: { width: 0, height: 4 }, shadowOpacity: 0.1, shadowRadius: 8 },
      android: { elevation: 2 },
    }),
  },
  inputDigit: {
    fontSize: 20,
    fontWeight: "bold",
    color: colors.foreground,
  },
  hiddenInput: {
    position: "absolute",
    width: 0,
    height: 0,
    opacity: 0,
  },
  toggleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    marginBottom: 12,
    padding: 8,
  },
  toggleLabel: {
    fontSize: 11,
    fontWeight: "600",
    color: colors.mutedForeground,
  },
  errorRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    marginBottom: 20,
  },
  lockoutContainer: {
    width: "100%",
    marginBottom: 20,
  },
  errorText: {
    fontSize: 12,
    color: colors.loss,
    fontWeight: "600",
  },
  ctaWrapper: {
    width: "100%",
    marginBottom: 32,
  },
  securityBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: colors.surface1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 16,
    paddingHorizontal: 16,
    paddingVertical: 12,
    marginTop: 8,
  },
  securityText: {
    flex: 1,
    fontSize: 11,
    color: colors.mutedForeground,
    lineHeight: 16,
  },
});
