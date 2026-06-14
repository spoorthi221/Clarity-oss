import { Stack } from "expo-router";

import { PRESETS } from "@/src/animations";

export default function VaultLayout() {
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
      <Stack.Screen name="collections" />
      <Stack.Screen name="portfolio-valuation" />
      <Stack.Screen name="upload" />
      <Stack.Screen name="[docId]" />
    </Stack>
  );
}
