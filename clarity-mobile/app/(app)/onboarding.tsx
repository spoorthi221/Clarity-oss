import { useEffect, useMemo, useState } from "react";
import { router } from "expo-router";
import { ScrollView, View } from "react-native";
import { getOnboarding, saveOnboarding } from "@/src/api/user";
import { OnboardingExperience } from "@/src/features/onboarding/OnboardingExperience";
import { AppSkeleton } from "@/src/components/ui";
import { useAuthStore } from "@/src/state/auth-store";
import { colors, radii, spacing } from "@/src/theme/tokens";

export default function OnboardingScreen() {
  const completeOnboarding = useAuthStore((s) => s.completeOnboarding);
  const signOut = useAuthStore((s) => s.signOut);
  const user = useAuthStore((s) => s.user);

  const [answers, setAnswers] = useState<Record<string, string | string[]>>({});
  const [booting, setBooting] = useState(true);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    const loadOnboarding = async () => {
      try {
        const response = await getOnboarding();
        if (!mounted) return;

        if (response.completed) {
          await completeOnboarding();
          router.replace("/(app)/(tabs)");
          return;
        }

        const fromApi = response.onboarding as { answers?: unknown } | null;
        const nextAnswers =
          fromApi && fromApi.answers && typeof fromApi.answers === "object"
            ? (fromApi.answers as Record<string, string | string[]>)
            : {};
        setAnswers(nextAnswers);
      } catch (loadError) {
        if (!mounted) return;
        const message =
          loadError instanceof Error
            ? loadError.message
            : "Unable to load onboarding details. You can still continue.";
        setError(message);
      } finally {
        if (mounted) setBooting(false);
      }
    };

    void loadOnboarding();
    return () => {
      mounted = false;
    };
  }, [completeOnboarding]);

  const firstName = useMemo(() => {
    if (!user?.name) return "User";
    return user.name.trim().split(" ")[0] || "User";
  }, [user?.name]);

  const onSubmitAnswers = async (finalAnswers: Record<string, string | string[]>) => {
    setLoading(true);
    setError(null);
    try {
      await saveOnboarding({
        answers: finalAnswers,
      });
      setAnswers(finalAnswers);
    } catch (submitError) {
      const message =
        submitError instanceof Error
          ? submitError.message
          : "Unable to save onboarding. Please try again.";
      setError(message);
      throw submitError;
    } finally {
      setLoading(false);
    }
  };

  const onFinishOnboarding = async () => {
    setSubmitting(true);
    try {
      await completeOnboarding();
    } finally {
      setSubmitting(false);
    }
  };

  if (booting) {
    // Skeleton mirrors the WelcomeScreen layout (the most common landing
    // step after boot): brand block at top, feature bullets in middle,
    // two action buttons at bottom. Replaces the previous bare `null`
    // return that flashed a blank screen during cold-start fetch.
    return (
      <ScrollView
        style={{ flex: 1, backgroundColor: colors.background }}
        contentContainerStyle={{ paddingHorizontal: spacing.xl, paddingVertical: spacing.x2l, gap: spacing.x2l }}
        accessible
        accessibilityLabel="Loading onboarding"
        accessibilityState={{ busy: true }}
      >
        {/* Brand / hero block */}
        <View style={{ alignItems: "center", gap: spacing.lg, marginTop: spacing.x2l }}>
          <AppSkeleton width={64} height={64} borderRadius={32} />
          <AppSkeleton width={220} height={28} borderRadius={radii.sm} />
          <AppSkeleton width={280} height={16} borderRadius={radii.sm} />
        </View>
        {/* Feature bullets */}
        <View style={{ gap: spacing.md }}>
          <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
          <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
          <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
        </View>
        {/* Action buttons */}
        <View style={{ gap: spacing.sm, marginTop: spacing.xl }}>
          <AppSkeleton width="100%" height={48} borderRadius={radii.lg} />
          <AppSkeleton width="100%" height={48} borderRadius={radii.lg} />
        </View>
      </ScrollView>
    );
  }

  return (
    <OnboardingExperience
      firstName={firstName}
      initialAnswers={answers}
      saving={loading}
      submitting={submitting}
      onSubmitAnswers={onSubmitAnswers}
      onFinishOnboarding={onFinishOnboarding}
      onSignOut={signOut}
      error={error}
    />
  );
}
