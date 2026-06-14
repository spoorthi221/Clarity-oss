import { useState } from "react";
import * as WebBrowser from "expo-web-browser";
import * as Google from "expo-auth-session/providers/google";
import { router } from "expo-router";
import { KeyboardAvoidingView, Platform, View, StyleSheet, Pressable, TextInput, ActivityIndicator, ScrollView } from "react-native";
import { ArrowLeft, Mail, Lock, Eye, EyeOff, Shield } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated, { FadeInDown } from "react-native-reanimated";

import { AppText, AppleLogo, BrandLogo, ErrorState, GoogleLogo } from "@/src/components/ui";
import { googleLogin, login } from "@/src/api/auth";
import { getUserMeWithRetry } from "@/src/api/user";
import { useAuthStore } from "@/src/state/auth-store";
import { signInWithApple, signInWithGoogleIdToken } from "@/src/auth/firebase-auth";
import { colors, radii } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useFocusBorder, useSlideUp } from "@/src/animations";

WebBrowser.maybeCompleteAuthSession();

export default function SignInScreen() {
  const insets = useSafeAreaInsets();
  const setSession = useAuthStore((s) => s.setSession);
  const setOnboardingComplete = useAuthStore((s) => s.setOnboardingComplete);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  // Field-level validation error (kept as plain inline text, same UX as
  // before — fired before any API call when required fields are empty).
  const [validationError, setValidationError] = useState<string | null>(null);
  // Screen-level API error (rendered as inline ErrorState with retry).
  // Set by the email, Google, and Apple sign-in catch blocks.
  const [apiError, setApiError] = useState<string | null>(null);
  // Tracks which sign-in method most recently failed so the retry button
  // can replay the same flow.
  const [lastAttempt, setLastAttempt] = useState<"email" | "google" | "apple" | null>(null);

  const [loading, setLoading] = useState(false);
  const [oauthLoading, setOauthLoading] = useState<"google" | "apple" | null>(null);
  const [focusedInput, setFocusedInput] = useState<"email" | "password" | null>(null);

  // Entrance animations — header slides up + fades, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  const headerStyle = useSlideUp({ delay: 0 });
  const inputsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const actionsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const footerStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });

  // Focus border smooth color transition — borderColor interpolates from
  // colors.border (unfocused) to colors.focusBorder (focused) over 100ms.
  // The state-based inputWrapperFocused style still applies the shadow
  // (snaps in/out); the animated border overrides its borderColor.
  const emailBorderStyle = useFocusBorder(focusedInput === "email");
  const passwordBorderStyle = useFocusBorder(focusedInput === "password");

  const [googleRequest, , promptGoogleAsync] = Google.useIdTokenAuthRequest({
    webClientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID,
    androidClientId: process.env.EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID,
    iosClientId: process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID,
  });

  const finalizeAuth = async (response: {
    success: boolean;
    message: string;
    user?: Parameters<typeof setSession>[0]["user"];
    token?: string | null;
  }, authMethod: "jwt" | "firebase") => {
    if (!response.success || !response.user || !response.token) {
      throw new Error(response.message || "Unable to sign in.");
    }

    await setSession({
      user: response.user,
      token: response.token,
      authMethod,
      onboardingComplete: false,
    });

    try {
      const me = await getUserMeWithRetry();
      await setOnboardingComplete(Boolean(me.onboardingCompleted));
    } catch {
      // All retries failed — leave onboardingComplete=false so the user is
      // routed through onboarding; bootstrap() will re-sync on next cold start.
    }
  };

  const onSubmit = async () => {
    if (!email.trim() || !password.trim()) {
      setValidationError("Email and password are required.");
      setApiError(null);
      return;
    }

    setLoading(true);
    setValidationError(null);
    setApiError(null);
    setLastAttempt("email");

    try {
      const response = await login(email.trim(), password);
      await finalizeAuth(response, "jwt");
    } catch (submitError) {
      const message =
        submitError instanceof Error ? submitError.message : "Unable to sign in. Try again.";
      setApiError(message);
    } finally {
      setLoading(false);
    }
  };

  const onGoogleSignIn = async () => {
    setOauthLoading("google");
    setValidationError(null);
    setApiError(null);
    setLastAttempt("google");

    try {
      const promptResponse = await promptGoogleAsync();
      if (promptResponse.type !== "success") {
        if (promptResponse.type !== "dismiss" && promptResponse.type !== "cancel") {
          throw new Error("Google sign-in was not completed.");
        }
        return;
      }

      const googleIdToken = promptResponse.params?.id_token;
      if (!googleIdToken) {
        throw new Error("Google sign-in did not return an ID token.");
      }

      const firebaseAuth = await signInWithGoogleIdToken(googleIdToken);
      const response = await googleLogin(firebaseAuth.idToken);
      await finalizeAuth(response, "firebase");
    } catch (oauthError) {
      const message =
        oauthError instanceof Error ? oauthError.message : "Google sign-in failed. Try again.";
      setApiError(message);
    } finally {
      setOauthLoading(null);
    }
  };

  const onAppleSignIn = async () => {
    setOauthLoading("apple");
    setValidationError(null);
    setApiError(null);
    setLastAttempt("apple");

    try {
      const firebaseAuth = await signInWithApple();
      const response = await googleLogin(firebaseAuth.idToken);
      await finalizeAuth(response, "firebase");
    } catch (oauthError) {
      const message =
        oauthError instanceof Error ? oauthError.message : "Apple sign-in failed. Try again.";
      setApiError(message);
    } finally {
      setOauthLoading(null);
    }
  };

  // Replays whichever sign-in method most recently failed. Each onX
  // function clears errors and sets isLoading internally, so we don't
  // need to gate this — but skip if no prior attempt is recorded.
  const retryLastAttempt = () => {
    if (lastAttempt === "email") void onSubmit();
    else if (lastAttempt === "google") void onGoogleSignIn();
    else if (lastAttempt === "apple") void onAppleSignIn();
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        <Animated.View style={[styles.brandHeader, headerStyle]}>
          <BrandLogo width={72} height={72} style={styles.logo} />
          <AppText style={styles.title}>Welcome back</AppText>
          <AppText style={styles.subtitle}>Sign in to access your portfolio</AppText>
        </Animated.View>

        <View style={styles.card}>
          <Animated.View style={inputsStyle}>
          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Email</AppText>
            <Animated.View style={[styles.inputWrapper, focusedInput === "email" && styles.inputWrapperFocused, emailBorderStyle]}>
              <Mail size={16} color={colors.primary}style={styles.inputIconLeft} />
              <TextInput
                style={styles.input}
                value={email}
                onChangeText={setEmail}
                placeholder="you@example.com"
                placeholderTextColor={colors.soft}
                keyboardType="email-address"
                autoCapitalize="none"
                autoComplete="email"
                onFocus={() => setFocusedInput("email")}
                onBlur={() => setFocusedInput(null)}
              />
            </Animated.View>
          </View>

          <View style={styles.inputGroup}>
            <View style={styles.labelRow}>
              <AppText style={styles.label}>Password</AppText>
              <Pressable onPress={() => router.push("/(auth)/forgot-password")}>
                <AppText style={styles.forgotText}>Forgot password?</AppText>
              </Pressable>
            </View>
            <Animated.View style={[styles.inputWrapper, focusedInput === "password" && styles.inputWrapperFocused, passwordBorderStyle]}>
              <Lock size={16} color={colors.primary}style={styles.inputIconLeft} />
              <TextInput
                style={styles.input}
                value={password}
                onChangeText={setPassword}
                placeholder="Enter your password"
                placeholderTextColor={colors.soft}
                secureTextEntry={!showPassword}
                autoCapitalize="none"
                autoComplete="password"
                onFocus={() => setFocusedInput("password")}
                onBlur={() => setFocusedInput(null)}
              />
              <Pressable onPress={() => setShowPassword(!showPassword)} style={styles.inputIconRight}>
                {showPassword ? <EyeOff size={16} color={colors.mutedForeground} /> : <Eye size={16} color={colors.mutedForeground} />}
              </Pressable>
            </Animated.View>
          </View>

          {/* Field-level validation error — fired BEFORE any API call when
              required inputs are empty. Kept as a plain inline message
              per the existing form-validation pattern. */}
          {validationError ? (
            <Animated.View
              entering={FadeInDown.duration(PRESETS.errorEntrance.duration).easing(PRESETS.errorEntrance.easing)}
            >
              <AppText style={styles.errorText}>{validationError}</AppText>
            </Animated.View>
          ) : null}

          {/* Screen-level API error — login / OAuth network or auth-server
              failure. Inline ErrorState gives the user a one-tap retry
              that replays the same method that just failed. */}
          {apiError ? (
            <Animated.View
              entering={FadeInDown.duration(PRESETS.errorEntrance.duration).easing(PRESETS.errorEntrance.easing)}
            >
              <ErrorState
                variant="inline"
                title="Couldn't sign you in"
                subtitle="Check your credentials and try again"
                onRetry={retryLastAttempt}
                error={apiError}
              />
            </Animated.View>
          ) : null}
          </Animated.View>

          <Animated.View style={actionsStyle}>
          <Pressable
            onPress={onSubmit}
            disabled={loading}
            style={({ pressed }) => [
              styles.primaryBtn,
              pressed && { opacity: 0.8 }
            ]}
          >
            {loading ? (
              <>
                <ActivityIndicator size="small" color={colors.inverseText} />
                <AppText style={styles.primaryBtnText}>Signing in...</AppText>
              </>
            ) : (
              <AppText style={styles.primaryBtnText}>Sign In</AppText>
            )}
          </Pressable>

          <View style={styles.divider}>
            <View style={styles.dividerLine} />
            <AppText style={styles.dividerText}>Or continue with</AppText>
            <View style={styles.dividerLine} />
          </View>

          <Pressable
            onPress={onGoogleSignIn}
            disabled={!googleRequest || Boolean(loading) || oauthLoading === "apple"}
            style={({ pressed }) => [
              styles.oauthBtn,
              pressed && { backgroundColor: "rgba(200,169,110,0.05)", borderColor: "rgba(200,169,110,0.3)" }
            ]}
          >
            {oauthLoading === "google" ? (
              <ActivityIndicator size="small" color={colors.mutedForeground} />
            ) : (
              <>
                <GoogleLogo width={18} height={18} />
                <AppText style={styles.oauthText}>Continue with Google</AppText>
              </>
            )}
          </Pressable>

          {Platform.OS !== "android" && (
            <Pressable
              onPress={onAppleSignIn}
              disabled={Boolean(loading) || oauthLoading === "google"}
              style={({ pressed }) => [
                styles.appleBtn,
                pressed && { opacity: 0.8 }
              ]}
            >
              {oauthLoading === "apple" ? (
                <ActivityIndicator size="small" color={colors.inverseText} />
              ) : (
                <>
                  <AppleLogo width={18} height={18} fill={colors.inverseText} />
                  <AppText style={styles.appleText}>Continue with Apple</AppText>
                </>
              )}
            </Pressable>
          )}

          <View style={styles.registerRow}>
            <AppText style={styles.registerText}>Don’t have an account? </AppText>
            <Pressable onPress={() => router.push("/(auth)/register")}>
              <AppText style={styles.registerLink}>Register</AppText>
            </Pressable>
          </View>
          </Animated.View>

        </View>

        <Animated.View style={[styles.trustFooter, footerStyle]}>
          <View style={styles.trustItem}>
            <Shield size={12} color="rgba(200,169,110,0.6)" />
            <AppText style={styles.trustFooterText}>256-bit encrypted</AppText>
          </View>
          <AppText style={{ color: colors.border, fontSize: 12 }}>|</AppText>
          <View style={styles.trustItem}>
            <AppText style={{ fontSize: 12 }}>🇮🇳</AppText>
            <AppText style={styles.trustFooterText}>Data stays in India</AppText>
          </View>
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
    left: 24,
    zIndex: 20,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  backText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  scrollContent: {
    paddingHorizontal: 24,
    minHeight: "100%",
    justifyContent: "center",
    paddingVertical: 80,
  },
  brandHeader: {
    alignItems: "center",
    marginBottom: 32,
  },
  logo: {
    marginBottom: 16,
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
    marginBottom: 16,
  },
  labelRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 6,
  },
  label: {
    fontSize: 14,
    fontWeight: "500",
    color: colors.foreground,
    marginBottom: 6,
  },
  forgotText: {
    fontSize: 12,
    fontWeight: "500",
    color: colors.primary,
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
    // In React Native, shadow to emulate focus ring:
    shadowColor: colors.primary,
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.2,
    shadowRadius: 3,
    elevation: 2,
  },
  inputIconLeft: {
    marginLeft: 14,
    marginRight: 8,
  },
  inputIconRight: {
    paddingHorizontal: 14,
    height: "100%",
    justifyContent: "center",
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
    marginBottom: 16,
  },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: colors.primary,
    paddingVertical: 12,
    borderRadius: radii.lg,
    marginTop: 8,
  },
  primaryBtnText: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.inverseText,
  },
  divider: {
    flexDirection: "row",
    alignItems: "center",
    gap: 16,
    marginVertical: 24,
  },
  dividerLine: {
    flex: 1,
    height: 1,
    backgroundColor: colors.border,
  },
  dividerText: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
  oauthBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
    height: 48,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
  },
  oauthText: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.foreground,
  },
  appleBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
    height: 48,
    borderRadius: radii.lg,
    backgroundColor: "#000000",
    marginTop: 12,
  },
  appleText: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.inverseText,
  },
  registerRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    marginTop: 24,
  },
  registerText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  registerLink: {
    fontSize: 14,
    fontWeight: "500",
    color: colors.primary,
  },
  trustFooter: {
    flexDirection: "row",
    justifyContent: "center",
    alignItems: "center",
    gap: 16,
    marginTop: 24,
  },
  trustItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  trustFooterText: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
});
