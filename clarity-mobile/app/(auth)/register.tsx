import { useState, useRef } from "react";
import * as WebBrowser from "expo-web-browser";
import * as Google from "expo-auth-session/providers/google";
import { router } from "expo-router";
import { KeyboardAvoidingView, Platform, View, StyleSheet, Pressable, TextInput, ActivityIndicator, ScrollView, Modal } from "react-native";
import { ArrowLeft, User, Mail, Lock, Eye, EyeOff, CheckCircle2, KeyRound, ChevronDown, Shield } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { FirebaseRecaptchaVerifierModal } from "expo-firebase-recaptcha";
import Animated, { FadeInDown } from "react-native-reanimated";

import { AppText, AppleLogo, BrandLogo, ErrorState, GoogleLogo } from "@/src/components/ui";
import { googleLogin, register } from "@/src/api/auth";
import { getUserMeWithRetry } from "@/src/api/user";
import { useAuthStore } from "@/src/state/auth-store";
import { signInWithApple, signInWithGoogleIdToken, sendPhoneOTP, verifyPhoneOTP } from "@/src/auth/firebase-auth";
import { colors, radii } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useFocusBorder, useSlideUp } from "@/src/animations";

WebBrowser.maybeCompleteAuthSession();

const INVESTOR_TYPES = [
  { label: "Beginner", value: "beginner" },
  { label: "Intermediate", value: "intermediate" },
  { label: "Advanced", value: "advanced" },
  { label: "Professional", value: "professional" },
];

export default function RegisterScreen() {
  const insets = useSafeAreaInsets();
  const setSession = useAuthStore((s) => s.setSession);
  const setOnboardingComplete = useAuthStore((s) => s.setOnboardingComplete);

  const recaptchaVerifier = useRef(null);

  const [formData, setFormData] = useState({
    name: "",
    email: "",
    phone: "",
    otp: "",
    password: "",
    confirmPassword: "",
    investorType: "beginner",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [agreedToTerms, setAgreedToTerms] = useState(false);

  // Field-level validation error — kept as plain inline text (same UX
  // as before). Fired before any API call when required inputs are
  // missing or fail format checks.
  const [validationError, setValidationError] = useState<string | null>(null);
  // Screen-level API error — rendered as inline ErrorState with retry.
  // Set by sendPhoneOTP / register / Google / Apple catch blocks.
  const [apiError, setApiError] = useState<string | null>(null);
  // Tracks which API path most recently failed so the retry button
  // replays the correct flow.
  const [lastAttempt, setLastAttempt] = useState<"register" | "otp" | "google" | "apple" | null>(null);
  // Success info — "OTP sent" etc. Not an error, kept unchanged.
  const [info, setInfo] = useState<string | null>(null);

  const [loading, setLoading] = useState(false);
  const [isSendingOtp, setIsSendingOtp] = useState(false);
  const [oauthLoading, setOauthLoading] = useState<"google" | "apple" | null>(null);

  const [focusedInput, setFocusedInput] = useState<string | null>(null);
  const [verificationId, setVerificationId] = useState<string | null>(null);
  const [showPicker, setShowPicker] = useState(false);

  // Entrance animations — header slides up + fades, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  const headerStyle = useSlideUp({ delay: 0 });
  const oauthStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const formStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const actionsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const footerStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });

  // Focus border smooth color transition for each TextInput wrapper.
  // Investor Type uses a Pressable + modal, not focus — skipped here.
  const nameBorderStyle = useFocusBorder(focusedInput === "name");
  const emailBorderStyle = useFocusBorder(focusedInput === "email");
  const phoneBorderStyle = useFocusBorder(focusedInput === "phone");
  const otpBorderStyle = useFocusBorder(focusedInput === "otp");
  const passwordBorderStyle = useFocusBorder(focusedInput === "password");
  const confirmBorderStyle = useFocusBorder(focusedInput === "confirm");

  const otpSent = Boolean(verificationId);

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
      throw new Error(response.message || "Unable to complete authentication.");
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

  const handleSendOtp = async () => {
    if (!formData.phone || formData.phone.length !== 10) {
      setValidationError("Enter a valid 10-digit phone number first.");
      setApiError(null);
      return;
    }
    setValidationError(null);
    setApiError(null);
    setInfo(null);
    setLastAttempt("otp");
    setIsSendingOtp(true);

    try {
      const fullPhone = `+91${formData.phone}`;
      const vId = await sendPhoneOTP(fullPhone, recaptchaVerifier.current);
      setVerificationId(vId);
      setInfo("OTP sent to your phone via SMS.");
    } catch (err: any) {
      const msg = err?.code === "auth/too-many-requests"
        ? "Too many attempts. Please wait a few minutes."
        : err?.code === "auth/invalid-phone-number"
          ? "Invalid phone number. Check and try again."
          : err instanceof Error ? err.message : "Failed to send OTP";
      setApiError(msg);
    } finally {
      setIsSendingOtp(false);
    }
  };

  const onSubmit = async () => {
    setValidationError(null);
    setApiError(null);
    setInfo(null);

    if (!formData.name.trim() || !formData.email.trim() || !formData.phone.trim() || !formData.password.trim()) {
      setValidationError("All fields are required.");
      return;
    }
    if (formData.password !== formData.confirmPassword) {
      setValidationError("Passwords don't match.");
      return;
    }
    if (!agreedToTerms) {
      setValidationError("Please agree to the terms and conditions.");
      return;
    }
    if (!formData.otp || formData.otp.length !== 6) {
      setValidationError("Enter the 6-digit OTP sent to your phone.");
      return;
    }
    if (!verificationId) {
      setValidationError("Please click 'Send OTP' first.");
      return;
    }

    setLoading(true);
    setLastAttempt("register");
    try {
      // Step 1: Verify OTP with Firebase to get Id token
      const { idToken } = await verifyPhoneOTP(verificationId, formData.otp);

      // Step 2: Register on our backend using verified phone
      const response = await register({
        name: formData.name.trim(),
        email: formData.email.trim(),
        phone: formData.phone.trim(),
        password: formData.password,
        confirm_password: formData.confirmPassword,
        investor_type: formData.investorType as any,
        interests: [],
        firebase_id_token: idToken,
      });

      // Actually, standard parity tells us the backend may expect standard JWT or Firebase.
      // But we will use the logic specified in the web Register.tsx which passes firebase_id_token.

      await finalizeAuth(response, "firebase"); // Custom JWT with firebase proof
    } catch (err: any) {
      const msg = err?.code === "auth/invalid-verification-code"
        ? "Invalid OTP. Please check and try again."
        : err?.code === "auth/code-expired"
          ? "OTP expired. Click 'Send OTP' again."
          : err instanceof Error ? err.message : "Registration failed";
      setApiError(msg);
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
        if (promptResponse.type !== "dismiss" && promptResponse.type !== "cancel") throw new Error("Cancelled");
        return;
      }
      const googleIdToken = promptResponse.params?.id_token;
      if (!googleIdToken) throw new Error("No ID token returned.");

      const firebaseAuth = await signInWithGoogleIdToken(googleIdToken);
      const response = await googleLogin(firebaseAuth.idToken);
      await finalizeAuth(response, "firebase");
    } catch (oauthError) {
      const message = oauthError instanceof Error ? oauthError.message : "Google sign-in failed.";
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
      const message = oauthError instanceof Error ? oauthError.message : "Apple sign-in failed.";
      setApiError(message);
    } finally {
      setOauthLoading(null);
    }
  };

  // Replays whichever API path most recently failed. Each handler clears
  // errors and manages its own loading flag, so we don't need to gate
  // — but skip if no prior attempt is recorded.
  const retryLastAttempt = () => {
    if (lastAttempt === "register") void onSubmit();
    else if (lastAttempt === "otp") void handleSendOtp();
    else if (lastAttempt === "google") void onGoogleSignIn();
    else if (lastAttempt === "apple") void onAppleSignIn();
  };

  const passwordStrength = (pwd: string) => {
    if (pwd.length === 0) return { label: "", segments: 0 };
    if (pwd.length < 8) return { label: "Weak", segments: 1 };
    if (pwd.length < 10) return { label: "Fair", segments: 2 };
    if (pwd.length < 12) return { label: "Good", segments: 3 };
    return { label: "Strong", segments: 4 };
  };

  const strength = passwordStrength(formData.password);

  const strengthLabelColor = (() => {
    if (formData.password.length === 0) return colors.mutedForeground;
    if (formData.password.length < 8) return '#ef4444';
    if (formData.password.length < 10) return '#f59e0b';
    return '#16a34a';
  })();

  const segmentColor = (index: number) => {
    if (index >= strength.segments) return colors.border;
    if (strength.segments === 1) return '#ef4444';
    if (strength.segments === 2) return '#f59e0b';
    if (strength.segments === 3) return colors.primary;
    return '#22c55e';
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      {/* Invisible Recaptcha */}
      <FirebaseRecaptchaVerifierModal
        ref={recaptchaVerifier}
        firebaseConfig={{
          apiKey: process.env.EXPO_PUBLIC_FIREBASE_API_KEY,
          authDomain: process.env.EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN,
          projectId: process.env.EXPO_PUBLIC_FIREBASE_PROJECT_ID,
        }}
      />

      <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        <Animated.View style={[styles.brandHeader, headerStyle]}>
          <BrandLogo width={72} height={72} style={styles.logo} />
          <AppText style={styles.title}>Create your account</AppText>
          <AppText style={styles.subtitle}>Register with OTP verification</AppText>
        </Animated.View>

        <View style={styles.card}>
          <Animated.View style={oauthStyle}>
          <Pressable
            onPress={onGoogleSignIn}
            disabled={!googleRequest || Boolean(loading) || oauthLoading === "apple"}
            style={({ pressed }) => [ styles.oauthBtn, pressed && { backgroundColor: "rgba(200,169,110,0.05)" } ]}
          >
            {oauthLoading === "google" ? (
              <ActivityIndicator size="small" color={colors.mutedForeground} />
            ) : (
              <>
                <GoogleLogo width={18} height={18} />
                <AppText style={styles.oauthText}>Sign up with Google</AppText>
              </>
            )}
          </Pressable>

          {Platform.OS !== "android" && (
            <Pressable
              onPress={onAppleSignIn}
              disabled={Boolean(loading) || oauthLoading === "google"}
              style={({ pressed }) => [ styles.appleBtn, pressed && { opacity: 0.8 } ]}
            >
              {oauthLoading === "apple" ? (
                <ActivityIndicator size="small" color={colors.inverseText} />
              ) : (
                <>
                  <AppleLogo width={18} height={18} fill={colors.inverseText} />
                  <AppText style={styles.appleText}>Sign up with Apple</AppText>
                </>
              )}
            </Pressable>
          )}

          <View style={styles.divider}>
            <View style={styles.dividerLine} />
            <AppText style={styles.dividerText}>Or register with email</AppText>
            <View style={styles.dividerLine} />
          </View>
          </Animated.View>

          <Animated.View style={formStyle}>
          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Full Name</AppText>
            <Animated.View style={[styles.inputWrapper, focusedInput === "name" && styles.inputWrapperFocused, nameBorderStyle]}>
              <User size={16} color={colors.primary} style={styles.inputIconLeft} />
              <TextInput style={styles.input} value={formData.name} onChangeText={(t) => setFormData(p => ({...p, name: t}))} placeholder="Your full name" placeholderTextColor={colors.soft} onFocus={() => setFocusedInput("name")} onBlur={() => setFocusedInput(null)} />
            </Animated.View>
          </View>

          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Email</AppText>
            <Animated.View style={[styles.inputWrapper, focusedInput === "email" && styles.inputWrapperFocused, emailBorderStyle]}>
              <Mail size={16} color={colors.primary} style={styles.inputIconLeft} />
              <TextInput style={styles.input} value={formData.email} onChangeText={(t) => setFormData(p => ({...p, email: t}))} placeholder="you@example.com" placeholderTextColor={colors.soft} keyboardType="email-address" autoCapitalize="none" onFocus={() => setFocusedInput("email")} onBlur={() => setFocusedInput(null)} />
            </Animated.View>
          </View>

          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Phone</AppText>
            <Animated.View style={[styles.inputWrapper, focusedInput === "phone" && styles.inputWrapperFocused, phoneBorderStyle]}>
              <View style={styles.phonePrefix}>
                <AppText style={styles.phonePrefixText}>+91</AppText>
              </View>
              <TextInput style={styles.input} value={formData.phone} onChangeText={(t) => setFormData(p => ({...p, phone: t.replace(/[^0-9]/g, "").slice(0, 10)}))} placeholder="10-digit phone number" placeholderTextColor={colors.soft} keyboardType="phone-pad" onFocus={() => setFocusedInput("phone")} onBlur={() => setFocusedInput(null)} />
            </Animated.View>
          </View>

          {/* OTP */}
          <View style={styles.inputGroup}>
            <AppText style={styles.label}>OTP</AppText>
            <View style={styles.otpRow}>
              <Animated.View style={[styles.inputWrapper, { flex: 1 }, focusedInput === "otp" && styles.inputWrapperFocused, otpBorderStyle]}>
                <KeyRound size={16} color={colors.primary} style={styles.inputIconLeft} />
                <TextInput style={styles.input} value={formData.otp} onChangeText={(t) => setFormData(p => ({...p, otp: t.replace(/[^0-9]/g, "").slice(0, 6)}))} placeholder="6-digit OTP" placeholderTextColor={colors.soft} keyboardType="number-pad" onFocus={() => setFocusedInput("otp")} onBlur={() => setFocusedInput(null)} />
              </Animated.View>
              <Pressable onPress={handleSendOtp} disabled={isSendingOtp || loading} style={({ pressed }) => [styles.sendOtpBtn, (pressed || isSendingOtp) && { opacity: 0.7 }]}>
                <AppText style={styles.sendOtpBtnText}>{isSendingOtp ? "Sending..." : otpSent ? "Resend OTP" : "Send OTP"}</AppText>
              </Pressable>
            </View>
          </View>

          {/* Investor Type */}
          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Investor Type</AppText>
            <Pressable onPress={() => setShowPicker(true)} style={[styles.inputWrapper, showPicker && styles.inputWrapperFocused]}>
              <View style={{ flex: 1, paddingLeft: 14 }}>
                <AppText style={{ fontSize: 14, color: colors.foreground }}>
                  {INVESTOR_TYPES.find(o => o.value === formData.investorType)?.label}
                </AppText>
              </View>
              <ChevronDown size={16} color={colors.mutedForeground} style={styles.inputIconRight} />
            </Pressable>
          </View>

          <Modal
            visible={showPicker}
            transparent
            animationType="fade"
            // Android requires onRequestClose so the hardware back button
            // dismisses the modal instead of exiting the app. No-op on iOS
            // (iOS has no hardware back). statusBarTranslucent lets the
            // overlay extend under the status bar with edge-to-edge enabled.
            onRequestClose={() => setShowPicker(false)}
            statusBarTranslucent
          >
            <View style={styles.pickerOverlay}>
              <View style={styles.pickerModal}>
                 {INVESTOR_TYPES.map(op => (
                   <Pressable key={op.value} onPress={() => { setFormData(p => ({...p, investorType: op.value})); setShowPicker(false); }} style={styles.pickerOption}>
                      <AppText style={styles.pickerOptionText}>{op.label}</AppText>
                   </Pressable>
                 ))}
                 <Pressable onPress={() => setShowPicker(false)} style={styles.pickerCancel}>
                    <AppText style={styles.pickerCancelText}>Cancel</AppText>
                 </Pressable>
              </View>
            </View>
          </Modal>

          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Password</AppText>
            <Animated.View style={[styles.inputWrapper, focusedInput === "password" && styles.inputWrapperFocused, passwordBorderStyle]}>
              <Lock size={16} color={colors.primary} style={styles.inputIconLeft} />
              <TextInput style={styles.input} value={formData.password} onChangeText={(t) => setFormData(p => ({...p, password: t}))} placeholder="Create a password" placeholderTextColor={colors.soft} secureTextEntry={!showPassword} autoCapitalize="none" onFocus={() => setFocusedInput("password")} onBlur={() => setFocusedInput(null)} />
              <Pressable onPress={() => setShowPassword(!showPassword)} style={styles.inputIconRightPress}>
                {showPassword ? <EyeOff size={16} color={colors.mutedForeground} /> : <Eye size={16} color={colors.mutedForeground} />}
              </Pressable>
            </Animated.View>
          </View>

          {formData.password.length > 0 && (
            <View style={styles.strengthWrap}>
              <View style={styles.strengthRow}>
                <AppText style={styles.strengthTitle}>Password strength</AppText>
                <AppText style={[styles.strengthLabel, { color: strengthLabelColor }]}>{strength.label}</AppText>
              </View>
              <View style={styles.strengthBars}>
                {[0, 1, 2, 3].map((i) => (
                  <View key={i} style={[styles.strengthBar, { backgroundColor: segmentColor(i) }]} />
                ))}
              </View>
            </View>
          )}

          <View style={styles.inputGroup}>
            <AppText style={styles.label}>Confirm Password</AppText>
            <Animated.View style={[styles.inputWrapper, focusedInput === "confirm" && styles.inputWrapperFocused, confirmBorderStyle]}>
              <Lock size={16} color={colors.primary} style={styles.inputIconLeft} />
              <TextInput style={styles.input} value={formData.confirmPassword} onChangeText={(t) => setFormData(p => ({...p, confirmPassword: t}))} placeholder="Confirm your password" placeholderTextColor={colors.soft} secureTextEntry={!showConfirmPassword} autoCapitalize="none" onFocus={() => setFocusedInput("confirm")} onBlur={() => setFocusedInput(null)} />
              <Pressable onPress={() => setShowConfirmPassword(!showConfirmPassword)} style={styles.inputIconRightPress}>
                {showConfirmPassword ? <EyeOff size={16} color={colors.mutedForeground} /> : <Eye size={16} color={colors.mutedForeground} />}
              </Pressable>
            </Animated.View>
          </View>

          {formData.confirmPassword !== "" && formData.password === formData.confirmPassword && (
            <View style={styles.matchRow}>
              <CheckCircle2 size={14} color="#16a34a" />
              <AppText style={styles.matchText}>Passwords match</AppText>
            </View>
          )}

          <View style={styles.termsWrapper}>
            <Pressable onPress={() => setAgreedToTerms(p => !p)} style={styles.checkbox}>
              {agreedToTerms && <View style={styles.checkboxInner} />}
            </Pressable>
            <AppText style={styles.termsText}>
              I agree to the <AppText style={styles.termsLink}>Terms</AppText> and <AppText style={styles.termsLink}>Privacy Policy</AppText>
            </AppText>
          </View>

          {/* Field-level validation error — empty-fields, password mismatch,
              missing terms, OTP format, etc. Kept as a plain inline message
              per the existing form-validation pattern. */}
          {validationError ? (
            <Animated.View
              entering={FadeInDown.duration(PRESETS.errorEntrance.duration).easing(PRESETS.errorEntrance.easing)}
            >
              <AppText style={styles.errorText}>{validationError}</AppText>
            </Animated.View>
          ) : null}

          {/* Screen-level API error — sendPhoneOTP / register / OAuth failures.
              Inline ErrorState gives a one-tap retry that replays the same
              method that just failed (tracked via lastAttempt). */}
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

          {info && (
            <Animated.View
              entering={FadeInDown.duration(PRESETS.errorEntrance.duration).easing(PRESETS.errorEntrance.easing)}
            >
              <AppText style={styles.infoText}>{info}</AppText>
            </Animated.View>
          )}
          </Animated.View>

          <Animated.View style={actionsStyle}>
          <Pressable onPress={onSubmit} disabled={loading || isSendingOtp} style={({ pressed }) => [ styles.primaryBtn, pressed && { opacity: 0.8 } ]}>
            {loading ? (
              <>
                <ActivityIndicator size="small" color={colors.inverseText} />
                <AppText style={styles.primaryBtnText}>Creating account...</AppText>
              </>
            ) : (
              <AppText style={styles.primaryBtnText}>Create Account</AppText>
            )}
          </Pressable>

          <View style={styles.loginRow}>
            <AppText style={styles.loginText}>Already have an account? </AppText>
            <Pressable onPress={() => router.push("/(auth)/sign-in")}>
              <AppText style={styles.loginLink}>Sign In</AppText>
            </Pressable>
          </View>
          </Animated.View>

        </View>

        <Animated.View style={[styles.trustFooter, footerStyle]}>
          <View style={styles.trustItem}>
            <AppText style={{ fontSize: 12 }}>🔒</AppText>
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
  container: { flex: 1, backgroundColor: colors.background },
  backBtn: { position: "absolute", left: 24, zIndex: 20, flexDirection: "row", alignItems: "center", gap: 8 },
  backText: { fontSize: 14, color: colors.mutedForeground },
  scrollContent: { paddingHorizontal: 24, minHeight: "100%", justifyContent: "center", paddingVertical: 80 },
  brandHeader: { alignItems: "center", marginBottom: 32 },
  logo: { marginBottom: 16 },
  title: { fontFamily: fontFamilies.displayBold, fontSize: 28, color: colors.foreground, marginBottom: 4 },
  subtitle: { fontSize: 14, color: colors.mutedForeground },
  card: { backgroundColor: colors.card, borderRadius: radii.xl, padding: 24, borderWidth: 1, borderColor: colors.border },
  inputGroup: { marginBottom: 16 },
  label: { fontSize: 14, fontWeight: "500", color: colors.foreground, marginBottom: 6 },
  inputWrapper: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: colors.border, backgroundColor: colors.card, borderRadius: radii.lg, height: 44 },
  inputWrapperFocused: { borderColor: colors.primary, shadowColor: colors.primary, shadowOffset: { width: 0, height: 0 }, shadowOpacity: 0.2, shadowRadius: 3, elevation: 2 },
  inputIconLeft: { marginLeft: 14, marginRight: 8 },
  inputIconRight: { paddingHorizontal: 14 },
  inputIconRightPress: { paddingHorizontal: 14, height: "100%", justifyContent: "center" },
  input: { flex: 1, height: "100%", color: colors.foreground, fontSize: 14 },
  phonePrefix: { backgroundColor: colors.surface1, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 8, paddingVertical: 2, borderRadius: 6, marginLeft: 10, marginRight: 8 },
  phonePrefixText: { fontSize: 12, fontWeight: "600", color: colors.primary },
  otpRow: { flexDirection: "row", gap: 8 },
  sendOtpBtn: { paddingHorizontal: 16, height: 44, justifyContent: "center", alignItems: "center", borderRadius: radii.lg, borderWidth: 1, borderColor: "rgba(200,169,110,0.3)", backgroundColor: "rgba(200,169,110,0.05)" },
  sendOtpBtnText: { fontSize: 14, fontWeight: "500", color: colors.primary },
  pickerOverlay: { flex: 1, backgroundColor: "rgba(0,0,0,0.5)", justifyContent: "center", alignItems: "center", padding: 24 },
  pickerModal: { width: "100%", backgroundColor: colors.card, borderRadius: radii.xl, overflow: "hidden" },
  pickerOption: { padding: 16, borderBottomWidth: 1, borderBottomColor: colors.border, alignItems: "center" },
  pickerOptionText: { fontSize: 16, color: colors.foreground },
  pickerCancel: { padding: 16, alignItems: "center", backgroundColor: colors.background },
  pickerCancelText: { fontSize: 16, fontWeight: "600", color: colors.secondary },
  strengthWrap: { marginBottom: 16, marginTop: -8 },
  strengthRow: { flexDirection: "row", justifyContent: "space-between", marginBottom: 6 },
  strengthTitle: { fontSize: 12, color: colors.mutedForeground },
  strengthLabel: { fontSize: 12, fontWeight: "500" },
  strengthBars: { flexDirection: "row", gap: 6 },
  strengthBar: { flex: 1, height: 6, borderRadius: radii.pill },
  matchRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: -8, marginBottom: 16 },
  matchText: { fontSize: 12, color: "#16a34a" },
  termsWrapper: { flexDirection: "row", alignItems: "flex-start", gap: 12, marginBottom: 16 },
  checkbox: { width: 16, height: 16, borderWidth: 1, borderColor: colors.border, borderRadius: 4, alignItems: "center", justifyContent: "center", marginTop: 2 },
  checkboxInner: { width: 10, height: 10, borderRadius: 2, backgroundColor: colors.primary },
  termsText: { flex: 1, fontSize: 14, color: colors.mutedForeground, lineHeight: 20 },
  termsLink: { color: colors.primary, textDecorationLine: "underline" },
  errorText: { color: colors.secondary, fontSize: 14, marginBottom: 16 },
  infoText: { color: colors.primary, fontSize: 14, marginBottom: 16 },
  primaryBtn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, backgroundColor: colors.primary, paddingVertical: 12, borderRadius: radii.lg, marginTop: 8 },
  primaryBtnText: { fontSize: 14, fontWeight: "600", color: colors.card },
  divider: { flexDirection: "row", alignItems: "center", gap: 16, marginVertical: 24 },
  dividerLine: { flex: 1, height: 1, backgroundColor: colors.border },
  dividerText: { fontSize: 12, color: colors.mutedForeground },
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
    marginBottom: 12,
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
  },
  appleText: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.card,
  },
  loginRow: { flexDirection: "row", alignItems: "center", justifyContent: "center", marginTop: 24 },
  loginText: { fontSize: 14, color: colors.mutedForeground },
  loginLink: { fontSize: 14, fontWeight: "500", color: colors.primary },
  trustFooter: { flexDirection: "row", justifyContent: "center", alignItems: "center", gap: 16, marginTop: 24 },
  trustItem: { flexDirection: "row", alignItems: "center", gap: 6 },
  trustFooterText: { fontSize: 12, color: colors.mutedForeground },
});
