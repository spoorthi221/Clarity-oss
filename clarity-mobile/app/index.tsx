import { View, StyleSheet, ScrollView, Pressable, Dimensions } from "react-native";
import Animated from "react-native-reanimated";
import { router } from "expo-router";
import { ArrowRight, Shield, MapPin, Sparkles, Mail, TrendingUp } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { AppText, BrandLogo } from "@/src/components/ui";
import { colors, radii, spacing, shadows } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

const { width: scrWidth } = Dimensions.get("window");

const PILLARS = [
  {
    title: "Smart Document Vault",
    description:
      "Upload ITR, Form 16, bank statements, insurance policies, and more. AI extracts every detail, cross-references your documents, and keeps you tax-ready year-round.",
    color: "primary",
    borderLeftColor: colors.primary,
    iconBg: colors.primaryMuted,
    iconColor: colors.primary,
    Icon: Mail, // representing document/mail
  },
  {
    title: "Live Market Intelligence",
    description:
      "Real-time NSE & BSE data, FII/DII flows, insider trades, and corporate actions grounded in five years of Indian market history. Not generic AI guesses.",
    color: "accent",
    borderLeftColor: colors.accent,
    iconBg: colors.accentMuted,
    iconColor: colors.accent,
    Icon: TrendingUp, // representing markets
  },
  {
    title: "AI That Speaks Finance",
    description:
      "Ask anything about your finances in plain language. Clarity understands Indian tax law, SEBI regulations, and your personal financial picture all at once.",
    color: "secondary",
    borderLeftColor: colors.secondary,
    iconBg: colors.secondaryMuted,
    iconColor: colors.secondary,
    Icon: Sparkles, // representing AI
  },
];

const TRUST_ITEMS = [
  { label: "4,800+ Indians trust Clarity", icon: null },
  { label: "Bank-grade encryption", icon: Shield },
  { label: "Data stays in India", icon: MapPin },
  { label: "AI-powered", icon: Sparkles },
];

export default function LandingScreen() {
  const insets = useSafeAreaInsets();

  // Entrance animations — replaces the legacy RN Animated API previously
  // driving fadeAnim + slideAnim on the hero. Now sourced from PRESETS
  // for consistency with the rest of the app's entrance system.
  const navStyle = useFadeIn({ delay: 0 });
  const heroStyle = useSlideUp({ delay: PRESETS.stagger.itemDelay });
  const trustStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const pillarsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const bottomCtaStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });
  const footerStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 5 });

  return (
    <View style={styles.container}>
      {/* ── Header ─────────────────────────────────────────────────── */}
      <Animated.View style={[styles.nav, { paddingTop: Math.max(insets.top, 16) }, navStyle]}>
        <View style={styles.navInner}>
          <View style={styles.brandGroup}>
            <BrandLogo width={40} height={40} />
            <AppText style={styles.brandText}>Clarity</AppText>
          </View>
          <Pressable onPress={() => router.push("/(auth)/sign-in")} style={({ pressed }) => [styles.signInBtn, pressed && { opacity: 0.7 }]}>
            <AppText style={styles.signInText}>Sign In</AppText>
          </Pressable>
        </View>
      </Animated.View>

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        {/* ── Hero ───────────────────────────────────────────────────── */}
        <View style={styles.heroSection}>
          {/* Subtle background glow effect using radial gradients isn't easily possible in RN natively without SVG, so we use colored circles */}
          <View style={[styles.ambientCircle, { backgroundColor: colors.primaryTint08, width: scrWidth * 1.5, height: scrWidth * 1.5, top: -scrWidth / 2, right: -scrWidth / 2 }]} />

          <Animated.View style={[styles.heroContent, heroStyle]}>
            <View style={styles.heroLogoWrap}>
              <BrandLogo width={88} height={88} />
            </View>
            <AppText style={styles.heroSub}>Your finances,</AppText>
            <AppText style={styles.heroTitle}>Crystal clear.</AppText>
            <AppText style={styles.heroDesc}>
              AI-powered personal finance for India. Upload documents, track investments, plan taxes — all with Clarity AI, your intelligent companion.
            </AppText>

            <View style={styles.ctaGroup}>
              <Pressable
                onPress={() => router.push("/(auth)/register")}
                style={({ pressed }) => [
                  styles.primaryBtn,
                  pressed && { opacity: 0.9, transform: [{ scale: 0.98 }] },
                ]}
              >
                <AppText style={styles.primaryBtnText}>Get Started — It’s Free</AppText>
                <ArrowRight size={16} color={colors.inverseText} strokeWidth={3} />
              </Pressable>

              <View style={styles.altCtaRow}>
                <AppText style={styles.altText}>Already have an account? </AppText>
                <Pressable onPress={() => router.push("/(auth)/sign-in")}>
                  <AppText style={styles.altLinkText}>Sign in</AppText>
                </Pressable>
              </View>
            </View>
          </Animated.View>
        </View>

        {/* ── Trust Strip ────────────────────────────────────────────── */}
        <Animated.View style={[styles.trustStrip, { borderTopWidth: 1, borderColor: colors.border }, trustStyle]}>
          <View style={styles.trustGrid}>
            {TRUST_ITEMS.map((item, i) => {
              const Icon = item.icon;
              return (
                <View key={`trust-${i}`} style={styles.trustItem}>
                  {Icon ? (
                    <Icon size={14} color={colors.primary} />
                  ) : (
                    <View style={styles.trustDot} />
                  )}
                  <AppText style={styles.trustLabel}>{item.label}</AppText>
                </View>
              );
            })}
          </View>
        </Animated.View>

        {/* ── Three Pillars ──────────────────────────────────────────── */}
        <Animated.View style={[styles.pillarsSection, pillarsStyle]}>
          <View style={styles.pillarsHeader}>
            <AppText style={styles.pillarsEyebrow}>What Clarity does</AppText>
            <AppText style={styles.pillarsTitle}>Three pillars of financial clarity</AppText>
          </View>

          <View style={styles.pillarsList}>
            {PILLARS.map((pillar, i) => {
              const Icon = pillar.Icon;
              return (
                <View key={`pillar-${i}`} style={[styles.pillarCard, { borderLeftColor: pillar.borderLeftColor }]}>
                  <View style={[styles.pillarIconWrap, { backgroundColor: pillar.iconBg }]}>
                     <Icon size={18} color={pillar.iconColor} />
                  </View>
                  <View style={styles.pillarTextWrap}>
                    <AppText style={styles.pillarHeading}>{pillar.title}</AppText>
                    <AppText style={styles.pillarBody}>{pillar.description}</AppText>
                  </View>
                </View>
              );
            })}
          </View>
        </Animated.View>

        {/* ── Final CTA ──────────────────────────────────────────────── */}
        <Animated.View style={[styles.bottomCtaSection, bottomCtaStyle]}>
          <AppText style={styles.bottomCtaTitle}>Start for free.</AppText>
          <AppText style={styles.bottomCtaDesc}>
            No credit card needed. Your financial clarity begins today.
          </AppText>
          <Pressable
            onPress={() => router.push("/(auth)/register")}
            style={({ pressed }) => [
              styles.primaryBtn,
              { width: "auto", paddingHorizontal: spacing.x3l },
              pressed && { opacity: 0.9, transform: [{ scale: 0.98 }] },
            ]}
          >
            <AppText style={styles.primaryBtnText}>Get Started — It’s Free</AppText>
            <ArrowRight size={16} color={colors.inverseText} strokeWidth={3} />
          </Pressable>
        </Animated.View>

        {/* ── Footer ─────────────────────────────────────────────────── */}
        <Animated.View style={[styles.footer, { paddingBottom: Math.max(insets.bottom, 24) }, footerStyle]}>
          <AppText style={styles.footerText}>Made in India 🇮🇳</AppText>
          <View style={styles.footerLinks}>
            <Pressable onPress={() => router.push("/privacy")} accessibilityRole="link">
              <AppText style={styles.footerLink}>Privacy</AppText>
            </Pressable>
            <AppText style={{ color: colors.border }}>|</AppText>
            <Pressable onPress={() => router.push("/terms")} accessibilityRole="link">
              <AppText style={styles.footerLink}>Terms</AppText>
            </Pressable>
          </View>
          <AppText style={styles.footerCopyright}>&copy; 2026 Clarity. All rights reserved.</AppText>
        </Animated.View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
  },
  ambientCircle: {
    position: "absolute",
    borderRadius: 9999,
  },
  nav: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    zIndex: 50,
    backgroundColor: "rgba(250,248,245,0.85)",
  },
  navInner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 24,
    paddingVertical: 16,
  },
  brandGroup: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  brandText: {
    fontFamily: fontFamilies.displaySemi,
    fontSize: 20,
    color: colors.foreground,
    letterSpacing: -0.5,
  },
  signInBtn: {
    paddingVertical: 4,
    paddingHorizontal: 8,
  },
  signInText: {
    fontSize: 14,
    fontWeight: "500",
    color: colors.primary,
  },
  scrollContent: {
    paddingTop: 80, // account for floating nav
    flexGrow: 1,
  },
  heroSection: {
    minHeight: Dimensions.get("window").height * 0.75,
    justifyContent: "center",
    alignItems: "center",
    paddingHorizontal: 24,
    position: "relative",
    overflow: "hidden",
  },
  heroContent: {
    alignItems: "center",
    maxWidth: 400,
    width: "100%",
  },
  heroLogoWrap: {
    marginBottom: 32,
  },
  heroSub: {
    fontSize: 20,
    color: colors.mutedForeground,
    marginBottom: 8,
  },
  heroTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 44,
    color: colors.foreground,
    textAlign: "center",
    lineHeight: 48,
    marginBottom: 24,
  },
  heroDesc: {
    fontSize: 16,
    color: colors.mutedForeground,
    textAlign: "center",
    lineHeight: 24,
    marginBottom: 40,
    maxWidth: 320,
  },
  ctaGroup: {
    alignItems: "center",
    gap: 20,
    width: "100%",
  },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
    backgroundColor: colors.primary, // Gradient approximation
    paddingVertical: 16,
    paddingHorizontal: 32,
    borderRadius: radii.pill,
    width: "100%",
    maxWidth: 320,
    ...shadows.lg,
    shadowColor: colors.primary,
  },
  primaryBtnText: {
    fontSize: 15,
    fontWeight: "600",
    color: colors.card,
  },
  altCtaRow: {
    flexDirection: "row",
    alignItems: "center",
  },
  altText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  altLinkText: {
    fontSize: 14,
    fontWeight: "500",
    color: colors.primary,
  },
  trustStrip: {
    backgroundColor: "rgba(245,240,232,0.5)",
    paddingVertical: 20,
    paddingHorizontal: 24,
    alignItems: "center",
  },
  trustGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "center",
    columnGap: 24,
    rowGap: 12,
  },
  trustItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  trustDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.primary,
  },
  trustLabel: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
  pillarsSection: {
    paddingHorizontal: 24,
    paddingVertical: 60,
  },
  pillarsHeader: {
    alignItems: "center",
    marginBottom: 40,
  },
  pillarsEyebrow: {
    fontSize: 12,
    fontWeight: "600",
    letterSpacing: 1,
    textTransform: "uppercase",
    color: colors.primary,
    marginBottom: 8,
  },
  pillarsTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 28,
    color: colors.foreground,
    textAlign: "center",
  },
  pillarsList: {
    gap: 20,
  },
  pillarCard: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderLeftWidth: 4,
    borderRadius: radii.xl,
    padding: 24,
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 16,
  },
  pillarIconWrap: {
    width: 40,
    height: 40,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
  },
  pillarTextWrap: {
    flex: 1,
  },
  pillarHeading: {
    fontSize: 16,
    fontWeight: "600",
    color: colors.foreground,
    marginBottom: 6,
  },
  pillarBody: {
    fontSize: 14,
    color: colors.mutedForeground,
    lineHeight: 22,
  },
  bottomCtaSection: {
    paddingHorizontal: 24,
    paddingVertical: 60,
    alignItems: "center",
    backgroundColor: "rgba(200,169,110,0.02)",
  },
  bottomCtaTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 28,
    color: colors.foreground,
    marginBottom: 12,
  },
  bottomCtaDesc: {
    fontSize: 14,
    color: colors.mutedForeground,
    marginBottom: 32,
    textAlign: "center",
  },
  footer: {
    paddingHorizontal: 24,
    paddingVertical: 32,
    borderTopWidth: 1,
    borderColor: colors.border,
    alignItems: "center",
    gap: 16,
  },
  footerText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  footerLinks: {
    flexDirection: "row",
    alignItems: "center",
    gap: 24,
  },
  footerLink: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
  footerCopyright: {
    fontSize: 11,
    color: colors.soft,
  },
});
