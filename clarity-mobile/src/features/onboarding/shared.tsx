import { useEffect } from "react";
import { StyleSheet, View } from "react-native";
import Animated, {
  Easing,
  useAnimatedStyle,
  useSharedValue,
  withDelay,
  withRepeat,
  withSequence,
  withTiming,
} from "react-native-reanimated";
import { PRESETS } from "@/src/animations";
import {
  Activity,
  BarChart2,
  Briefcase,
  CircleDollarSign,
  FileText,
  Gem,
  History,
  Home,
  Milestone,
  School,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Verified,
  Wallet,
} from "lucide-react-native";
import { AppText } from "@/src/components/ui";
import { colors, radii, spacing } from "@/src/theme/tokens";

/* ── Icon mapping from web's material-symbol names to Lucide RN ─── */
export function LucideIcon({
  name,
  color = colors.primary,
  size = 20,
}: {
  name: string;
  color?: string;
  size?: number;
}) {
  const icons: Record<string, any> = {
    "trending-up": TrendingUp,
    "currency-bitcoin": CircleDollarSign,
    "money-off": CircleDollarSign,
    "lock-clock": History,
    "work-history": Briefcase,
    "verified-user": Verified,
    "account-balance-wallet": Wallet,
    "account-balance": Milestone,
    insights: BarChart2,
    savings: Gem,
    security: ShieldCheck,
    home: Home,
    school: School,
    payments: CircleDollarSign,
    "notifications-active": Activity,
    "auto-awesome": Sparkles,
    "file-text": FileText,
    "bar-chart-2": BarChart2,
  };
  const IconComponent = icons[name] || Sparkles;
  return <IconComponent color={color} size={size} />;
}

/* ── Ambient radial glow (mirrors web's radial gradient watermark) ─── */
export function AmbientBackground() {
  return (
    <View
      style={StyleSheet.absoluteFill}
      pointerEvents="none"
      accessible={false}
      importantForAccessibility="no-hide-descendants"
    >
      <View style={[sharedStyles.bgGlow, sharedStyles.bgGlowTop]} />
      <View style={[sharedStyles.bgGlow, sharedStyles.bgGlowBottom]} />
    </View>
  );
}

/* ── Rotating mandala watermark contained within a parent ─── */
export function MandalaWatermark({ size = 220 }: { size?: number }) {
  const rotation = useSharedValue(0);
  const fade = useSharedValue(0);

  useEffect(() => {
    // Perpetual rotation loop — duration is ambient content, not brand
    // timing (similar exception to PRESETS.shimmer's 1200ms loop).
    // Easing must be linear; any non-linear curve would visibly
    // accelerate/decelerate the rotation at loop boundaries.
    // Follow-up: consider adding a `mandala` preset to PRESETS.
    rotation.value = withRepeat(
      withTiming(360, { duration: 60000, easing: Easing.linear }),
      -1,
      false,
    );
    fade.value = withTiming(1, {
      duration: PRESETS.screenEntrance.duration,
      easing: PRESETS.screenEntrance.easing,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const style = useAnimatedStyle(() => ({
    opacity: fade.value * 0.1,
    transform: [{ rotate: `${rotation.value}deg` }],
  }));

  return (
    <Animated.View
      style={[
        StyleSheet.absoluteFill,
        { alignItems: "center", justifyContent: "center" },
        style,
      ]}
      pointerEvents="none"
    >
      <AppText
        style={{
          fontSize: size * 0.85,
          lineHeight: size,
          color: colors.primary,
          textAlign: "center",
        }}
      >
        ✿
      </AppText>
    </Animated.View>
  );
}

/* ── Floating orb wrapper — fades + scales in, then gently bobs ─── */
export function AnimateOrb({
  children,
  style,
  delay = 0,
}: {
  children: React.ReactNode;
  style: any;
  delay?: number;
}) {
  const float = useSharedValue(0);
  const appear = useSharedValue(0);

  useEffect(() => {
    appear.value = withTiming(1, {
      duration: PRESETS.contentEntrance.duration,
      easing: PRESETS.contentEntrance.easing,
    });
    // Perpetual ambient float loop — duration randomized so multiple
    // orbs stay visually out of phase. Same exception class as
    // PRESETS.shimmer and the mandala rotation above.
    // setTimeout would violate "Never use setTimeout for animation
    // sequencing"; using withDelay keeps the sequence on the UI thread
    // and lets Reanimated cancel cleanly on unmount (no manual cleanup).
    // Follow-up: consider adding a `float` preset to PRESETS.
    float.value = withDelay(
      delay,
      withRepeat(
        withSequence(
          withTiming(-8, {
            duration: 3000 + Math.random() * 1000,
            easing: Easing.inOut(Easing.sin),
          }),
          withTiming(0, {
            duration: 3000 + Math.random() * 1000,
            easing: Easing.inOut(Easing.sin),
          }),
        ),
        -1,
        true,
      ),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const animatedStyle = useAnimatedStyle(() => ({
    opacity: appear.value,
    transform: [
      { translateY: float.value },
      { scale: 0.92 + appear.value * 0.08 },
    ],
  }));

  return <Animated.View style={[style, animatedStyle]}>{children}</Animated.View>;
}

/* ── Coloured dot + text used on welcome benefits list ─── */
export function FeatureBullet({ color, text }: { color: string; text: string }) {
  return (
    <View style={sharedStyles.featureRow}>
      <View
        style={[sharedStyles.featureDot, { backgroundColor: color, shadowColor: color }]}
      />
      <AppText style={sharedStyles.featureText}>{text}</AppText>
    </View>
  );
}

const sharedStyles = StyleSheet.create({
  bgGlow: {
    position: "absolute",
    width: 360,
    height: 360,
    borderRadius: radii.pill,
    opacity: 0.12,
  },
  bgGlowTop: {
    top: -100,
    right: -100,
    backgroundColor: colors.primary,
  },
  bgGlowBottom: {
    bottom: -100,
    left: -100,
    backgroundColor: colors.accent,
  },
  featureRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  featureDot: {
    width: spacing.sm,
    height: spacing.sm,
    borderRadius: radii.pill,
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.5,
    shadowRadius: 4,
  },
  featureText: {
    flex: 1,
    fontSize: 14,
    color: colors.mutedForeground,
  },
});
