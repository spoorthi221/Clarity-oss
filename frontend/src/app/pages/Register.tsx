import { useState, useEffect } from "react";
import { motion } from "motion/react";
import { useNavigate } from "react-router";
import {
  Mail,
  Lock,
  Eye,
  EyeOff,
  ArrowLeft,
  User,
  CheckCircle2,
  KeyRound,
  ChevronDown,
  Loader2,
} from "lucide-react";
import { register, googleLogin } from "../../lib/api";
import { setCurrentUser } from "../../lib/auth";
import { signInWithGoogle, signInWithApple, setupRecaptcha, sendPhoneOTP, verifyPhoneOTP } from "../../lib/firebase";

export function Register() {
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [formData, setFormData] = useState({
    name: "",
    email: "",
    phone: "",
    otp: "",
    password: "",
    confirmPassword: "",
    investorType: "beginner",
  });
  const [isLoading, setIsLoading] = useState(false);
  const [isSendingOtp, setIsSendingOtp] = useState(false);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);
  const [isAppleLoading, setIsAppleLoading] = useState(false);
  const [agreedToTerms, setAgreedToTerms] = useState(false);
  const [otpSent, setOtpSent] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  // Set up invisible reCAPTCHA when component mounts
  useEffect(() => {
    try {
      setupRecaptcha("send-otp-btn");
    } catch (e) {
      console.warn("reCAPTCHA setup deferred:", e);
    }
  }, []);

  const handleGoogleRegister = async () => {
    setError("");
    setIsGoogleLoading(true);
    try {
      const { idToken } = await signInWithGoogle();
      const res = await googleLogin(idToken);
      if (!res.success || !res.user) {
        throw new Error(res.message || "Google sign-up failed");
      }
      // Use backend's custom JWT (contains correct Firestore user ID in sub claim)
      setCurrentUser(res.user, res.token || idToken, "firebase");
      navigate("/onboarding", { state: { fromRegistration: true } });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Google sign-up failed";
      if (!msg.includes("popup-closed")) {
        setError(msg);
      }
    } finally {
      setIsGoogleLoading(false);
    }
  };

  const handleAppleRegister = async () => {
    setError("");
    setIsAppleLoading(true);
    try {
      const { idToken } = await signInWithApple();
      const res = await googleLogin(idToken);
      if (!res.success || !res.user) {
        throw new Error(res.message || "Apple sign-up failed");
      }
      setCurrentUser(res.user, res.token || idToken, "firebase");
      navigate("/app", { state: { fromRegistration: true } });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Apple sign-up failed";
      if (!msg.includes("popup-closed")) {
        setError(msg);
      }
    } finally {
      setIsAppleLoading(false);
    }
  };

  const handleSendOtp = async () => {
    if (!formData.phone || formData.phone.length !== 10) {
      setError("Enter a valid 10-digit phone number first.");
      return;
    }
    setError("");
    setInfo("");
    setIsSendingOtp(true);
    try {
      const fullPhone = `+91${formData.phone}`;
      await sendPhoneOTP(fullPhone);
      setOtpSent(true);
      setInfo("OTP sent to your phone via SMS.");
    } catch (err: any) {
      const msg = err?.code === "auth/too-many-requests"
        ? "Too many attempts. Please wait a few minutes."
        : err?.code === "auth/invalid-phone-number"
          ? "Invalid phone number. Check and try again."
          : err instanceof Error ? err.message : "Failed to send OTP";
      setError(msg);
    } finally {
      setIsSendingOtp(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setInfo("");

    if (formData.password !== formData.confirmPassword) {
      setError("Passwords don't match.");
      return;
    }
    if (!agreedToTerms) {
      setError("Please agree to the terms and conditions.");
      return;
    }
    if (!formData.otp || formData.otp.length !== 6) {
      setError("Enter the 6-digit OTP sent to your phone.");
      return;
    }
    if (!otpSent) {
      setError("Please click 'Send OTP' first.");
      return;
    }

    setIsLoading(true);
    try {
      // Step 1: Verify OTP with Firebase (SMS code)
      const { idToken } = await verifyPhoneOTP(formData.otp);

      // Step 2: Register user on our backend (with Firebase verification proof)
      const res = await register({
        name: formData.name,
        email: formData.email,
        phone: formData.phone,
        password: formData.password,
        confirm_password: formData.confirmPassword,
        investor_type: formData.investorType,
        interests: [],
        firebase_id_token: idToken,
      });
      if (!res.success || !res.user) {
        throw new Error(res.message || "Registration failed");
      }
      // Use backend's custom JWT (contains correct Firestore user ID in sub claim)
      setCurrentUser(res.user, res.token || idToken, "firebase");
      navigate("/onboarding", { state: { fromRegistration: true } });
    } catch (err: any) {
      const msg = err?.code === "auth/invalid-verification-code"
        ? "Invalid OTP. Please check and try again."
        : err?.code === "auth/code-expired"
          ? "OTP expired. Click 'Send OTP' again."
          : err instanceof Error ? err.message : "Registration failed";
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const passwordStrength = (password: string) => {
    if (password.length === 0)
      return { strength: 0, label: "", segments: 0 };
    if (password.length < 8)
      return { strength: 25, label: "Weak", segments: 1 };
    if (password.length < 10)
      return { strength: 50, label: "Fair", segments: 2 };
    if (password.length < 12)
      return { strength: 75, label: "Good", segments: 3 };
    return { strength: 100, label: "Strong", segments: 4 };
  };

  const strength = passwordStrength(formData.password);

  const strengthLabelColor = (() => {
    if (formData.password.length === 0) return '#78716C';
    if (formData.password.length < 8) return '#ef4444';
    if (formData.password.length < 10) return '#f59e0b';
    return '#16a34a';
  })();

  const segmentColor = (index: number) => {
    if (index >= strength.segments) return '#E8E0D4';
    if (strength.segments === 1) return '#ef4444';
    if (strength.segments === 2) return '#f59e0b';
    if (strength.segments === 3) return '#C8A96F';
    return '#22c55e';
  };

  const inputBaseStyle: React.CSSProperties = {
    backgroundColor: '#FFFFFF',
    border: '1px solid #E8E0D4',
    color: '#1C1917',
  };

  const handleInputFocus = (e: React.FocusEvent<HTMLInputElement | HTMLSelectElement>) => {
    e.currentTarget.style.borderColor = '#C8A96F';
    e.currentTarget.style.boxShadow = '0 0 0 3px rgba(200,169,111,0.2)';
  };

  const handleInputBlur = (e: React.FocusEvent<HTMLInputElement | HTMLSelectElement>) => {
    e.currentTarget.style.borderColor = '#E8E0D4';
    e.currentTarget.style.boxShadow = 'none';
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6" style={{ backgroundColor: '#FAF8F5' }}>
      <button
        onClick={() => navigate("/")}
        className="fixed top-6 left-6 z-20 flex items-center gap-2 text-sm transition-colors"
        style={{ color: '#78716C' }}
        onMouseEnter={(e) => (e.currentTarget.style.color = '#1C1917')}
        onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back</span>
      </button>

      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: "easeOut" }}
        className="w-full max-w-md"
      >
        {/* Brand Icon */}
        <div className="flex flex-col items-center mb-8">
          <div className="w-14 h-14 flex items-center justify-center mb-4">
            <svg viewBox="0 0 64 64" className="w-12 h-12">
              <polygon points="18,10 46,10 42,16 14,16" fill="#D9C48A"/>
              <polygon points="14,16 42,16 42,22 14,22" fill="#B99B5E"/>
              <polygon points="14,16 18,10 18,48 14,54" fill="#D9C48A"/>
              <polygon points="14,16 14,54 24,54 24,22" fill="#C8A96E"/>
              <polygon points="14,42 42,42 46,36 18,36" fill="#D9C48A"/>
              <polygon points="14,42 42,42 42,54 14,54" fill="#B99B5E"/>
              <line x1="22" y1="8" x2="36" y2="56" stroke="#6B8F71" strokeWidth="2.5" strokeLinecap="round"/>
            </svg>
          </div>
          <h1 className="text-3xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
            Create your account
          </h1>
          <p className="text-sm mt-1" style={{ color: '#78716C' }}>
            Register with OTP verification
          </p>
        </div>

        {/* Card */}
        <div className="rounded-xl shadow-sm p-8" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
          {/* Google sign-up */}
          <motion.button
            type="button"
            onClick={handleGoogleRegister}
            disabled={isLoading || isGoogleLoading}
            whileHover={{ scale: 1.01 }}
            whileTap={{ scale: 0.98 }}
            className="w-full flex items-center justify-center gap-2.5 px-4 py-2.5 rounded-xl transition-colors disabled:opacity-50 mb-4"
            style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
            onMouseEnter={(e) => (e.currentTarget.style.borderColor = 'rgba(200,169,111,0.3)')}
            onMouseLeave={(e) => (e.currentTarget.style.borderColor = '#E8E0D4')}
          >
            {isGoogleLoading ? (
              <Loader2 className="w-4 h-4 animate-spin" style={{ color: '#78716C' }} />
            ) : (
              <svg className="w-4 h-4" viewBox="0 0 24 24">
                <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 01-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" />
                <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
              </svg>
            )}
            <span className="text-sm font-medium" style={{ color: '#1C1917' }}>
              {isGoogleLoading ? "Signing up..." : "Sign up with Google"}
            </span>
          </motion.button>

          {/* Apple sign-up */}
          <motion.button
            type="button"
            onClick={handleAppleRegister}
            disabled={isLoading || isAppleLoading}
            whileHover={{ scale: 1.01 }}
            whileTap={{ scale: 0.98 }}
            className="w-full flex items-center justify-center gap-2.5 px-4 py-2.5 rounded-xl transition-colors disabled:opacity-50 mb-4"
            style={{ backgroundColor: '#000000' }}
          >
            {isAppleLoading ? (
              <Loader2 className="w-4 h-4 animate-spin text-white" />
            ) : (
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="white">
                <path d="M17.05 20.28c-.98.95-2.05.88-3.08.4-1.09-.5-2.08-.48-3.24 0-1.44.62-2.2.44-3.06-.4C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/>
              </svg>
            )}
            <span className="text-sm font-medium text-white">
              {isAppleLoading ? "Signing up..." : "Sign up with Apple"}
            </span>
          </motion.button>

          <div className="flex items-center gap-4 mb-4">
            <div className="flex-1 h-px" style={{ backgroundColor: '#E8E0D4' }} />
            <span className="text-xs" style={{ color: '#78716C' }}>Or register with email</span>
            <div className="flex-1 h-px" style={{ backgroundColor: '#E8E0D4' }} />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Name */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                Full Name
              </label>
              <div className="relative">
                <User className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) =>
                    setFormData({ ...formData, name: e.target.value })
                  }
                  placeholder="Your full name"
                  required
                  className="w-full pl-11 pr-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                  style={inputBaseStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
              </div>
            </div>

            {/* Email */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                Email
              </label>
              <div className="relative">
                <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) =>
                    setFormData({ ...formData, email: e.target.value })
                  }
                  placeholder="you@example.com"
                  required
                  className="w-full pl-11 pr-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                  style={inputBaseStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
              </div>
            </div>

            {/* Phone */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                Phone
              </label>
              <div className="relative">
                <div className="absolute left-3.5 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
                  <span className="text-xs font-semibold px-2 py-0.5 rounded-md" style={{ color: '#C8A96F', backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}>+91</span>
                </div>
                <input
                  type="tel"
                  value={formData.phone}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      phone: e.target.value.replace(/[^0-9]/g, "").slice(0, 10),
                    })
                  }
                  placeholder="10-digit phone number"
                  required
                  className="w-full pl-16 pr-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                  style={inputBaseStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
              </div>
            </div>

            {/* OTP */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                OTP
              </label>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <KeyRound className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                  <input
                    type="text"
                    value={formData.otp}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        otp: e.target.value
                          .replace(/[^0-9]/g, "")
                          .slice(0, 6),
                      })
                    }
                    placeholder="6-digit OTP"
                    className="w-full pl-11 pr-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                    style={inputBaseStyle}
                    onFocus={handleInputFocus}
                    onBlur={handleInputBlur}
                  />
                </div>
                <button
                  id="send-otp-btn"
                  type="button"
                  onClick={() => void handleSendOtp()}
                  disabled={isSendingOtp || isLoading}
                  className="px-4 py-2.5 rounded-xl text-sm font-medium transition-colors disabled:opacity-50"
                  style={{ border: '1px solid rgba(200,169,111,0.3)', backgroundColor: 'rgba(200,169,111,0.05)', color: '#C8A96F' }}
                  onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = 'rgba(200,169,111,0.1)')}
                  onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'rgba(200,169,111,0.05)')}
                >
                  {isSendingOtp ? "Sending..." : otpSent ? "Resend OTP" : "Send OTP"}
                </button>
              </div>
            </div>

            {/* Investor Type */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                Investor Type
              </label>
              <div className="relative">
                <select
                  value={formData.investorType}
                  onChange={(e) =>
                    setFormData({ ...formData, investorType: e.target.value })
                  }
                  className="w-full appearance-none px-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                  style={inputBaseStyle}
                  onFocus={handleInputFocus as any}
                  onBlur={handleInputBlur as any}
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                  <option value="professional">Professional</option>
                </select>
                <ChevronDown className="absolute right-3.5 top-1/2 -translate-y-1/2 w-4 h-4 pointer-events-none" style={{ color: '#78716C' }} />
              </div>
            </div>

            {/* Password */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                <input
                  type={showPassword ? "text" : "password"}
                  value={formData.password}
                  onChange={(e) =>
                    setFormData({ ...formData, password: e.target.value })
                  }
                  placeholder="Create a password"
                  required
                  className="w-full pl-11 pr-11 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                  style={inputBaseStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 transition-colors"
                  style={{ color: '#78716C' }}
                  onMouseEnter={(e) => (e.currentTarget.style.color = '#1C1917')}
                  onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
                >
                  {showPassword ? (
                    <EyeOff className="w-4 h-4" />
                  ) : (
                    <Eye className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>

            {/* Password strength indicator - 4 segments */}
            {formData.password && (
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-xs" style={{ color: '#78716C' }}>
                    Password strength
                  </span>
                  <span className="text-xs font-medium" style={{ color: strengthLabelColor }}>
                    {strength.label}
                  </span>
                </div>
                <div className="flex gap-1.5">
                  {[0, 1, 2, 3].map((i) => (
                    <div
                      key={i}
                      className="h-1.5 flex-1 rounded-full transition-colors duration-300"
                      style={{ backgroundColor: segmentColor(i) }}
                    />
                  ))}
                </div>
              </div>
            )}

            {/* Confirm Password */}
            <div>
              <label className="block text-sm font-medium mb-1.5" style={{ color: '#1C1917' }}>
                Confirm Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                <input
                  type={showConfirmPassword ? "text" : "password"}
                  value={formData.confirmPassword}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      confirmPassword: e.target.value,
                    })
                  }
                  placeholder="Confirm your password"
                  required
                  className="w-full pl-11 pr-11 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                  style={inputBaseStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 transition-colors"
                  style={{ color: '#78716C' }}
                  onMouseEnter={(e) => (e.currentTarget.style.color = '#1C1917')}
                  onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
                >
                  {showConfirmPassword ? (
                    <EyeOff className="w-4 h-4" />
                  ) : (
                    <Eye className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>

            {/* Passwords match indicator */}
            {formData.confirmPassword &&
              formData.password === formData.confirmPassword && (
                <div className="flex items-center gap-2 text-xs text-green-600">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>Passwords match</span>
                </div>
              )}

            {/* Terms */}
            <div className="flex items-start gap-3 pt-1">
              <input
                id="terms"
                type="checkbox"
                checked={agreedToTerms}
                onChange={(e) => setAgreedToTerms(e.target.checked)}
                className="mt-0.5 w-4 h-4 rounded"
                style={{ borderColor: '#E8E0D4', accentColor: '#C8A96F' }}
              />
              <label
                htmlFor="terms"
                className="text-sm leading-tight"
                style={{ color: '#78716C' }}
              >
                I agree to the{" "}
                <span onClick={() => window.open('/terms', '_blank')} className="cursor-pointer hover:underline" style={{ color: '#C8A96F' }}>Terms</span>
                {" "}and{" "}
                <span onClick={() => window.open('/privacy', '_blank')} className="cursor-pointer hover:underline" style={{ color: '#C8A96F' }}>Privacy Policy</span>
              </label>
            </div>

            {/* Error / Info messages */}
            {error && <p className="text-sm" style={{ color: '#B85C38' }}>{error}</p>}
            {info && <p className="text-sm" style={{ color: '#C8A96F' }}>{info}</p>}

            {/* Submit */}
            <motion.button
              type="submit"
              disabled={isLoading || isSendingOtp}
              whileHover={{ scale: isLoading ? 1 : 1.01 }}
              whileTap={{ scale: isLoading ? 1 : 0.98 }}
              className="w-full py-2.5 text-sm font-semibold text-white rounded-xl transition-colors disabled:opacity-50 flex items-center justify-center gap-2 shadow-sm"
              style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
            >
              {isLoading ? (
                <>
                  <motion.span
                    animate={{ rotate: 360 }}
                    transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                  >
                    <Loader2 className="w-4 h-4" />
                  </motion.span>
                  <span>Creating account...</span>
                </>
              ) : (
                "Create Account"
              )}
            </motion.button>
          </form>

          <div className="mt-6 text-center">
            <p className="text-sm" style={{ color: '#78716C' }}>
              Already have an account?{" "}
              <button
                onClick={() => navigate("/signin")}
                className="transition-colors font-medium"
                style={{ color: '#C8A96F' }}
                onMouseEnter={(e) => (e.currentTarget.style.color = '#B89A5E')}
                onMouseLeave={(e) => (e.currentTarget.style.color = '#C8A96F')}
              >
                Sign In
              </button>
            </p>
          </div>
        </div>

        {/* Trust signal */}
        <div className="flex items-center justify-center gap-4 mt-5">
          <div className="flex items-center gap-1.5">
            <span className="text-xs">&#128274;</span>
            <span className="text-xs" style={{ color: '#78716C' }}>256-bit encrypted</span>
          </div>
          <span style={{ color: '#E8E0D4' }}>|</span>
          <div className="flex items-center gap-1.5">
            <span className="text-xs">&#127470;&#127475;</span>
            <span className="text-xs" style={{ color: '#78716C' }}>Data stays in India</span>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
