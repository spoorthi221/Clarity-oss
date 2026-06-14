import { Redirect, Stack, useSegments } from "expo-router";
import { useAuthStore } from "@/src/state/auth-store";
import { GlobalOrb } from "@/src/components/clarity-ai/GlobalOrb";
import { PRESETS } from "@/src/animations";

export default function AppLayout() {
  const segments = useSegments();
  const segmentList = segments as unknown as string[];
  const isHydrated = useAuthStore((s) => s.isHydrated);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const onboardingComplete = useAuthStore((s) => s.onboardingComplete);

  if (!isHydrated) return null;
  if (!isAuthenticated) return <Redirect href="/(auth)/sign-in" />;

  const inOnboarding = segmentList.includes("onboarding");
  const inAiChat = segmentList.includes("ai-chat");
  // Dashboard is the (tabs) index route, which adds no child segment.
  // Hide the orb there since the dashboard already exposes its own
  // entry point into Clarity AI.
  const inDashboard = segmentList[segmentList.length - 1] === "(tabs)";

  if (!onboardingComplete && !inOnboarding) {
    return <Redirect href="/(app)/onboarding" />;
  }
  if (onboardingComplete && inOnboarding) {
    return <Redirect href="/(app)/(tabs)" />;
  }

  const showOrb = onboardingComplete && !inOnboarding && !inAiChat && !inDashboard;

  return (
    <>
      {/*
        Both children — (tabs) and onboarding — are context-change
        boundaries (auth→onboarding, onboarding→tabs). Default to fade
        for the whole stack rather than per-screen overrides.
      */}
      <Stack
        screenOptions={{
          headerShown: false,
          animation: "fade",
          animationDuration: PRESETS.screenEntrance.duration,
        }}
      >
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="onboarding" />
      </Stack>
      {showOrb && <GlobalOrb />}
    </>
  );
}
