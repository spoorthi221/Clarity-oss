import type { ComponentType } from "react";
import { useEffect } from "react";

import { Tabs } from "expo-router";
import { Home, TrendingUp, Archive, Bell } from "lucide-react-native";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";

import { colors } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";

// ── AnimatedTabIcon ─────────────────────────────────────────────────────
//   Defined at module level (per the standing rule: never recreate
//   Animated components inside render). Each visible tab passes its
//   Lucide icon as `Icon`; this wrapper scales the View on focus.
//
//   Color transition is already handled natively by react-navigation
//   via tabBarActiveTintColor / tabBarInactiveTintColor — we just
//   forward the `color` prop straight through.
type IconComponent = ComponentType<{ size?: number; color?: string }>;

function AnimatedTabIcon({
  Icon,
  focused,
  color,
}: {
  Icon: IconComponent;
  focused: boolean;
  color: string;
}) {
  const scale = useSharedValue(focused ? PRESETS.tab.activeScale : 1);

  useEffect(() => {
    scale.value = withTiming(focused ? PRESETS.tab.activeScale : 1, {
      duration: PRESETS.tab.duration,
      easing: PRESETS.tab.easing,
    });
  }, [focused, scale]);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
  }));

  return (
    <Animated.View style={animatedStyle}>
      <Icon size={20} color={color} />
    </Animated.View>
  );
}

export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.mutedForeground,
        tabBarStyle: {
          backgroundColor: colors.card,
          borderTopColor: colors.border,
        },
        // Fade between tab content — slides feel wrong for peer-level
        // navigation. Per @react-navigation/bottom-tabs v7.
        animation: "fade",
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Dashboard",
          tabBarIcon: ({ color, focused }) => (
            <AnimatedTabIcon Icon={Home} focused={focused} color={color} />
          ),
        }}
      />
      <Tabs.Screen
        name="vault"
        options={{
          title: "Vault",
          headerShown: false,
          tabBarIcon: ({ color, focused }) => (
            <AnimatedTabIcon Icon={Archive} focused={focused} color={color} />
          ),
        }}
      />
      <Tabs.Screen
        name="market/index"
        options={{
          title: "Market",
          tabBarIcon: ({ color, focused }) => (
            <AnimatedTabIcon Icon={TrendingUp} focused={focused} color={color} />
          ),
        }}
      />
      <Tabs.Screen
        name="alerts/index"
        options={{
          title: "Alerts",
          tabBarIcon: ({ color, focused }) => (
            <AnimatedTabIcon Icon={Bell} focused={focused} color={color} />
          ),
        }}
      />
      <Tabs.Screen name="ai-chat" options={{ href: null }} />
      <Tabs.Screen name="profile" options={{ href: null, headerShown: false }} />
      <Tabs.Screen name="settings" options={{ href: null, headerShown: false }} />
      <Tabs.Screen name="tax-intelligence" options={{ href: null, headerShown: false }} />
    </Tabs>
  );
}
