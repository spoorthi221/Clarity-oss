import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { router } from "expo-router";
import { View } from "react-native";
import { Loader2 } from "lucide-react-native";
import Animated from "react-native-reanimated";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { AppScreen, AppSkeleton, AppText, ErrorState } from "@/src/components/ui";
import { listVaultDocuments, type VaultDocument } from "@/src/api";
import { VaultPinGate } from "@/src/features/vault/VaultPinGate";
import { UploadSheet, type UploadSheetRef } from "@/src/features/vault/UploadSheet";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { trackEvent } from "@/src/utils/telemetry";
import { useAuthStore } from "@/src/state/auth-store";
import { spacing } from "@/src/theme/tokens";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import { StepHeader, StepperBar, type TaxStep } from "@/src/features/tax-intelligence/shared";
import { StepUpload } from "@/src/features/tax-intelligence/steps/upload";
import { StepExtraction } from "@/src/features/tax-intelligence/steps/extract";
import { StepDeductions } from "@/src/features/tax-intelligence/steps/deductions";
import { StepOptimization } from "@/src/features/tax-intelligence/steps/optimize";
import { StepReport } from "@/src/features/tax-intelligence/steps/report";

// ─── Step persistence ────────────────────────────────────────────────────
//   When the user manually advances past the autoStep heuristic, then
//   leaves the tab and returns, the previous behavior snapped them back
//   to the auto-detected step — losing mid-flow context. Persist the
//   current step + completed set with a 30-minute freshness window; after
//   that the autoStep heuristic takes over again so users returning the
//   next day get a fresh evaluation rather than stale navigation.
const STEP_STATE_STORAGE_KEY = "tax-intelligence:step-state";
const STEP_STATE_TTL_MS = 30 * 60 * 1000;

type PersistedStepState = {
  currentStep: TaxStep;
  completedSteps: number[];
  savedAt: number;
};

function isTaxStep(value: unknown): value is TaxStep {
  return value === 1 || value === 2 || value === 3 || value === 4 || value === 5;
}

async function loadPersistedStepState(): Promise<PersistedStepState | null> {
  try {
    const raw = await AsyncStorage.getItem(STEP_STATE_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedStepState>;
    if (
      !parsed ||
      typeof parsed.savedAt !== "number" ||
      !isTaxStep(parsed.currentStep) ||
      !Array.isArray(parsed.completedSteps)
    ) {
      return null;
    }
    if (Date.now() - parsed.savedAt > STEP_STATE_TTL_MS) return null;
    return {
      currentStep: parsed.currentStep,
      completedSteps: parsed.completedSteps.filter((n) => typeof n === "number"),
      savedAt: parsed.savedAt,
    };
  } catch {
    return null;
  }
}

function persistStepState(currentStep: TaxStep, completedSteps: Set<number>): void {
  const payload: PersistedStepState = {
    currentStep,
    completedSteps: Array.from(completedSteps),
    savedAt: Date.now(),
  };
  // Fire-and-forget — failure to persist navigation state must not block
  // the user; worst case they re-traverse the autoStep path on next mount.
  void AsyncStorage.setItem(STEP_STATE_STORAGE_KEY, JSON.stringify(payload)).catch(
    () => undefined,
  );
}

export default function TaxIntelligenceScreen() {
  useScreenTelemetry("tax_intelligence");

  const isVaultUnlocked = useAuthStore((s) => s.isVaultUnlocked);
  const [documents, setDocuments] = useState<VaultDocument[]>([]);
  const [docsLoading, setDocsLoading] = useState(true);
  // Surfaced via fullscreen ErrorState when docs fetch fails on cold load.
  // Previously this was silently swallowed (`catch { setDocuments([]) }`),
  // leaving the user stuck on Step 1 with no indication that anything went
  // wrong — Phase 0 audit gap.
  const [docsError, setDocsError] = useState<string | null>(null);
  const [currentStep, setCurrentStep] = useState<TaxStep | null>(null);
  const [completedSteps, setCompletedSteps] = useState<Set<number>>(new Set());
  // Tracks whether we've finished the one-shot AsyncStorage hydration
  // attempt. The autoStep effect waits for this so a fresh persisted
  // step never gets clobbered by the heuristic on cold-load races.
  const [stepHydrated, setStepHydrated] = useState(false);
  const uploadSheetRef = useRef<UploadSheetRef>(null);

  useEffect(() => {
    let cancelled = false;
    void loadPersistedStepState().then((persisted) => {
      if (cancelled) return;
      if (persisted) {
        setCurrentStep(persisted.currentStep);
        setCompletedSteps(new Set(persisted.completedSteps));
      }
      setStepHydrated(true);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  // Entrance animations — header slides up, body fades in.
  // Declared before the PIN-locked early return so hook count stays stable
  // across the locked / loading / active-step render branches.
  const headerStyle = useSlideUp({ delay: 0 });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });

  const refreshDocs = useCallback(async () => {
    if (!isVaultUnlocked) {
      setDocsLoading(false);
      return;
    }
    setDocsLoading(true);
    setDocsError(null);
    try {
      const response = await listVaultDocuments();
      setDocuments(response.documents || []);
    } catch (err) {
      // Don't clobber cached `documents` on a refresh failure — keep
      // whatever the user already had so partial state stays usable.
      setDocsError(err instanceof Error ? err.message : "Failed to load documents.");
    } finally {
      setDocsLoading(false);
    }
  }, [isVaultUnlocked]);

  useEffect(() => {
    void refreshDocs();
  }, [refreshDocs]);

  const autoStep = useMemo<TaxStep>(() => {
    if (documents.length === 0) return 1;
    const hasProcessing = documents.some((d) =>
      ["pending", "classifying", "extracting", "embedding"].includes(d.parseStatus || ""),
    );
    if (hasProcessing) return 2;
    const hasCompleted = documents.some((d) => d.parseStatus === "completed");
    if (hasCompleted) return 3;
    return 1;
  }, [documents]);

  useEffect(() => {
    // Only fall back to the autoStep heuristic when nothing was hydrated
    // from storage — otherwise we would overwrite the user's mid-flow
    // state on every cold load.
    if (stepHydrated && !docsLoading && currentStep === null) {
      setCurrentStep(autoStep);
      const next = new Set<number>();
      for (let index = 1; index < autoStep; index += 1) next.add(index);
      setCompletedSteps(next);
    }
  }, [autoStep, currentStep, docsLoading, stepHydrated]);

  const goTo = (step: TaxStep) => {
    const nextCompleted = new Set(completedSteps);
    for (let index = 1; index < step; index += 1) nextCompleted.add(index);
    setCompletedSteps(nextCompleted);
    setCurrentStep(step);
    persistStepState(step, nextCompleted);
    if (currentStep !== null && currentStep !== step) {
      trackEvent("tax_intelligence_step_change", {
        from: currentStep,
        to: step,
        direction: step > currentStep ? "forward" : "backward",
      });
    }
  };

  const goNext = () => {
    if (!currentStep || currentStep >= 5) return;
    goTo((currentStep + 1) as TaxStep);
  };

  const goBack = () => {
    if (!currentStep || currentStep <= 1) return;
    goTo((currentStep - 1) as TaxStep);
  };

  const askAI = () => {
    // Routes to the dedicated AI chat surface — the previous target
    // (alerts tab) was a reminders dashboard, not a conversation surface,
    // so the "Ask Clarity AI" CTAs landed users on the wrong screen.
    // Verified against vault/[docId].tsx:185 and GlobalOrb.tsx:141 which
    // already use this path.
    router.push("/(app)/(tabs)/ai-chat");
  };

  if (!isVaultUnlocked) {
    return (
      <AppScreen scroll>
        <AppText variant="displayMd">Tax Intelligence</AppText>
        <AppText color="muted">
          Unlock your vault to access step-by-step tax planning.
        </AppText>
        <VaultPinGate onUnlocked={() => void refreshDocs()} />
      </AppScreen>
    );
  }

  // Fullscreen error takeover — docs fetch failed AND no cache. With cache,
  // the user keeps their previous documents and we show no error UI here
  // (the steps below render normally; refresh failures are silent in that
  // case). Without cache the user can't proceed, so a retryable takeover
  // is appropriate.
  if (docsError && documents.length === 0) {
    return (
      <AppScreen scroll>
        <ErrorState
          variant="fullscreen"
          title="Couldn't load your tax planner"
          subtitle="Check your connection and try again"
          onRetry={() => void refreshDocs()}
          error={docsError}
        />
      </AppScreen>
    );
  }

  if (docsLoading || currentStep === null) {
    return (
      <AppScreen scroll>
        <Animated.View style={headerStyle}>
          <StepHeader
            title="Tax Intelligence"
            subtitle="Loading your tax planner..."
            icon={Loader2}
            spinning
          />
        </Animated.View>
        <Animated.View
          style={[{ gap: spacing.sm }, bodyStyle]}
          accessible
          accessibilityLabel="Loading tax planner"
          accessibilityState={{ busy: true }}
        >
          <AppSkeleton height={90} />
          <AppSkeleton height={120} />
          <AppSkeleton height={120} />
        </Animated.View>
      </AppScreen>
    );
  }

  return (
    <AppScreen scroll contentStyle={{ gap: spacing.md }}>
      <Animated.View style={headerStyle}>
        <StepperBar currentStep={currentStep} completedSteps={completedSteps} onStepClick={goTo} />
      </Animated.View>

      <Animated.View style={bodyStyle}>
        {currentStep === 1 ? (
          <StepUpload
            documents={documents}
            onUpload={() => uploadSheetRef.current?.open()}
            onContinue={goNext}
          />
        ) : null}
        {currentStep === 2 ? (
          <StepExtraction
            documents={documents}
            onContinue={goNext}
            onBack={goBack}
            onUpload={() => uploadSheetRef.current?.open()}
          />
        ) : null}
        {currentStep === 3 ? <StepDeductions onContinue={goNext} onBack={goBack} /> : null}
        {currentStep === 4 ? (
          <StepOptimization onContinue={goNext} onBack={goBack} onAskAI={askAI} />
        ) : null}
        {currentStep === 5 ? <StepReport onBack={goBack} onAskAI={askAI} /> : null}
      </Animated.View>

      <UploadSheet ref={uploadSheetRef} onUploadComplete={() => void refreshDocs()} />
    </AppScreen>
  );
}
