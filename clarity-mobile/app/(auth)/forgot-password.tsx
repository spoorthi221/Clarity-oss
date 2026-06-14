import { useEffect, useState } from "react";
import { router } from "expo-router";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  TextInput,
  View,
} from "react-native";
import { ArrowLeft, Mail, Shield } from "lucide-react-native";
import Animated, {
  FadeInDown,
  useAnimatedStyle,
  useSharedValue,
  withSequence,
  withTiming,
} from "react-native-reanimated";

import { AppText, BrandLogo, ErrorState } from "@/src/components/ui";
import { forgotPassword } from "@/src/api/auth";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useFocusBorder, useSlideUp } from "@/src/animations";

// Success state's Mail icon — scales in 0 → 1.1 → 1.0 (overshoot then
// settle) using PRESETS.success. This is the ONE allowed use of
// easing.spring per the brief: success delight moments. Mounts only
// when the password-reset email send succeeds.
function SuccessIcon() {
  const scale = useSharedValue<number>(PRESETS.success.scaleSequence[0]);

  useEffect(() => {
    const peak = PRESETS.success.scaleSequence[1];
    const settle = PRESETS.success.scaleSequence[2];
    scale.value = withSequence(
      withTiming(peak, {
        duration: PRESETS.success.duration,
        easing: PRESETS.success.easing,
      }),
      withTiming(settle, {
        duration: PRESETS.success.duration,
        easing: PRESETS.success.easing,
      }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
  }));

  return (
    <Animated.View style={[styles.successIcon, animatedStyle]}>
      <Mail size={22} color={colors.accent} />
    </Animated.View>
  );
}

export default function ForgotPasswordScreen() {
  const [email, setEmail] = useState("");
  const [focused, setFocused] = useState(false);
  const [loading, setLoading] = useState(false);
  // Field-level validation error — kept as plain inline text (existing
  // pattern). Fired before the API call when the email field is empty.
  const [validationError, setValidationError] = useState<string | null>(null);
  // Screen-level API error — rendered as inline ErrorState with retry.
  // Set by the forgotPassword catch block. Only one API path on this
  // screen so retry simply replays handleSubmit.
  const [apiError, setApiError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  // Entrance animations — header slides up + fades, card and footer
  // fade in staggered by stagger.itemDelay (50ms) increments.
  const headerStyle = useSlideUp({ delay: 0 });
  const cardStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const footerStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });

  // Focus border smooth color transition for the email input wrapper.
  const emailBorderStyle = useFocusBorder(focused);

  const handleSubmit = async () => {
    if (!email.trim()) {
      setValidationError("Enter your email address.");
      setApiError(null);
      return;
    }
    setValidationError(null);
    setApiError(null);
    setLoading(true);
    try {
      const res = await forgotPassword(email.trim());
      if (!res.success) {
        throw new Error(res.message || "Failed to send reset link.");
      }
      setSuccess(true);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <Pressable onPress={() => router.push("/(auth)/sign-in")} style={styles.backBtn}>
        <ArrowLeft size={16} color={colors.mutedForeground} />
        <AppText style={styles.backText}>Back</AppText>
      </Pressable>

      <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        <Animated.View style={[styles.brandHeader, headerStyle]}>
          <BrandLogo width={72} height={72} style={styles.logo} />
          <AppText style={styles.title}>Reset Password</AppText>
          <AppText style={styles.subtitle}>We&apos;ll send you a link to reset your password</AppText>
        </Animated.View>

        <Animated.View style={[styles.card, cardStyle]}>
          {success ? (
            <View style={styles.successWrap}>
              <SuccessIcon />
              <AppText style={styles.successTitle}>Check your inbox</AppText>
              <AppText style={styles.successBody}>
                We&apos;ve sent a reset link to{" "}
                <AppText style={styles.successEmail}>{email}</AppText>. Follow the instructions in the
                email to reset your password.
              </AppText>
              <Pressable onPress={() => router.push("/(auth)/sign-in")} style={styles.primaryBtn}>
                <AppText style={styles.primaryBtnText}>Back to Sign In</AppText>
              </Pressable>
            </View>
          ) : (
            <>
              <View style={styles.inputGroup}>
                <AppText style={styles.label}>Email address</AppText>
                <Animated.View style={[styles.inputWrapper, focused && styles.inputWrapperFocused, emailBorderStyle]}>
                  <Mail size={16} color={colors.primary} style={styles.inputIconLeft} />
                  <TextInput
                    style={styles.input}
                    value={email}
                    onChangeText={setEmail}
                    placeholder="you@example.com"
                    placeholderTextColor={colors.mutedSoft}
                    keyboardType="email-address"
                    autoCapitalize="none"
                    autoComplete="email"
                    onFocus={() => setFocused(true)}
                    onBlur={() => setFocused(false)}
                  />
                </Animated.View>
              </View>

              {/* Field-level validation — empty email. Plain inline text
                  per the existing form-validation pattern. */}
              {validationError ? (
                <Animated.View
                  entering={FadeInDown.duration(PRESETS.errorEntrance.duration).easing(PRESETS.errorEntrance.easing)}
                >
                  <AppText style={styles.errorText}>{validationError}</AppText>
                </Animated.View>
              ) : null}

              {/* Screen-level API error — forgotPassword network/server
                  failure. Inline ErrorState with one-tap retry. */}
              {apiError ? (
                <Animated.View
                  entering={FadeInDown.duration(PRESETS.errorEntrance.duration).easing(PRESETS.errorEntrance.easing)}
                  style={{ marginBottom: spacing.lg }}
                >
                  <ErrorState
                    variant="inline"
                    title="Couldn't sign you in"
                    subtitle="Check your credentials and try again"
                    onRetry={() => void handleSubmit()}
                    error={apiError}
                  />
                </Animated.View>
              ) : null}

              <Pressable
                onPress={handleSubmit}
                disabled={loading}
                style={({ pressed }) => [styles.primaryBtn, pressed && { opacity: 0.85 }]}
              >
                {loading ? (
                  <>
                    <ActivityIndicator size="small" color={colors.inverseText} />
                    <AppText style={styles.primaryBtnText}>Sending...</AppText>
                  </>
                ) : (
                  <AppText style={styles.primaryBtnText}>Send Reset Link</AppText>
                )}
              </Pressable>

              <View style={styles.signInRow}>
                <AppText style={styles.signInText}>Remember your password? </AppText>
                <Pressable onPress={() => router.push("/(auth)/sign-in")}>
                  <AppText style={styles.signInLink}>Sign In</AppText>
                </Pressable>
              </View>
            </>
          )}
        </Animated.View>

        <Animated.View style={[styles.trustFooter, footerStyle]}>
          <Shield size={12} color={colors.mutedForeground} />
          <AppText style={styles.trustFooterText}>
            Check your spam folder if you don&apos;t see the email
          </AppText>
        </Animated.View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
  },
  backBtn: {
    position: "absolute",
    top: Platform.OS === "ios" ? 56 : 32,
    left: spacing.xl,
    zIndex: 20,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  backText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  scrollContent: {
    paddingHorizontal: spacing.xl,
    minHeight: "100%",
    justifyContent: "center",
    paddingVertical: 80,
  },
  brandHeader: {
    alignItems: "center",
    marginBottom: 32,
  },
  logo: {
    marginBottom: spacing.lg,
  },
  title: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 28,
    color: colors.foreground,
    marginBottom: 4,
  },
  subtitle: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  card: {
    backgroundColor: colors.card,
    borderRadius: radii.xl,
    padding: 24,
    borderWidth: 1,
    borderColor: colors.border,
  },
  inputGroup: {
    marginBottom: spacing.lg,
  },
  label: {
    fontSize: 14,
    fontWeight: "500",
    color: colors.foreground,
    marginBottom: 6,
  },
  inputWrapper: {
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    borderRadius: radii.lg,
    height: 44,
  },
  inputWrapperFocused: {
    borderColor: colors.primary,
    shadowColor: colors.primary,
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.2,
    shadowRadius: 3,
    elevation: 2,
  },
  inputIconLeft: {
    marginLeft: spacing.lg - 2,
    marginRight: spacing.sm,
  },
  input: {
    flex: 1,
    height: "100%",
    color: colors.foreground,
    fontSize: 14,
  },
  errorText: {
    color: colors.secondary,
    fontSize: 14,
    marginBottom: spacing.lg,
  },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: spacing.sm,
    backgroundColor: colors.primary,
    paddingVertical: 12,
    borderRadius: radii.lg,
    marginTop: spacing.sm,
  },
  primaryBtnText: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.inverseText,
  },
  signInRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    marginTop: spacing.xl,
  },
  signInText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  signInLink: {
    fontSize: 14,
    fontWeight: "500",
    color: colors.primary,
  },
  successWrap: {
    alignItems: "center",
    gap: spacing.lg,
  },
  successIcon: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: "rgba(107,143,113,0.1)",
    alignItems: "center",
    justifyContent: "center",
  },
  successTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 18,
    color: colors.foreground,
  },
  successBody: {
    fontSize: 14,
    color: colors.mutedForeground,
    textAlign: "center",
    lineHeight: 20,
  },
  successEmail: {
    fontWeight: "500",
    color: colors.foreground,
  },
  trustFooter: {
    flexDirection: "row",
    justifyContent: "center",
    alignItems: "center",
    gap: 6,
    marginTop: spacing.xl,
  },
  trustFooterText: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
});
