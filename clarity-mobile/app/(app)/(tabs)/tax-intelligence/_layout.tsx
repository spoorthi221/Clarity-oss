import { Stack } from "expo-router";

import { PRESETS } from "@/src/animations";

export default function TaxIntelligenceLayout() {
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        animation: "slide_from_right",
        animationDuration: PRESETS.screenEntrance.duration,
        gestureEnabled: true,
        gestureDirection: "horizontal",
      }}
    >
      <Stack.Screen name="index" />
    </Stack>
  );
}
