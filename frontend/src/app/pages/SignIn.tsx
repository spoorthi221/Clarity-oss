import { useState } from "react";
import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { Mail, Lock, Eye, EyeOff, ArrowLeft, Loader2, Shield } from "lucide-react";
import { login, googleLogin, getOnboarding } from "../../lib/api";
import { setCurrentUser, setOnboardingCompleted } from "../../lib/auth";
import { signInWithGoogle, signInWithApple } from "../../lib/firebase";

export function SignIn() {
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      const res = await login(email, password);
      if (!res.success || !res.user) {
        throw new Error(res.message || "Login failed");
      }
      setCurrentUser(res.user, res.token, "jwt");
      
      const ob = await getOnboarding(res.user.id);
      if (ob.completed) {
        setOnboardingCompleted(true);
        navigate("/app");
      } else {
        navigate("/onboarding");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setIsLoading(false);
    }
  };

  const [isGoogleLoading, setIsGoogleLoading] = useState(false);
  const [isAppleLoading, setIsAppleLoading] = useState(false);

  const handleGoogleLogin = async () => {
    setError("");
    setIsGoogleLoading(true);
    try {
      const { idToken } = await signInWithGoogle();
      const res = await googleLogin(idToken);
      if (!res.success || !res.user) {
        throw new Error(res.message || "Google sign-in failed");
      }
      setCurrentUser(res.user, res.token || idToken, "firebase");

      const ob = await getOnboarding(res.user.id);
      if (ob.completed) {
        setOnboardingCompleted(true);
        navigate("/app");
      } else {
        navigate("/onboarding");
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Google sign-in failed";
      if (!msg.includes("popup-closed")) {
        setError(msg);
      }
    } finally {
      setIsGoogleLoading(false);
    }
  };

  const handleAppleLogin = async () => {
    setError("");
    setIsAppleLoading(true);
    try {
      const { idToken } = await signInWithApple();
      const res = await googleLogin(idToken);
      if (!res.success || !res.user) {
        throw new Error(res.message || "Apple sign-in failed");
      }
      setCurrentUser(res.user, res.token || idToken, "firebase");
      navigate("/app");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Apple sign-in failed";
      if (!msg.includes("popup-closed")) {
        setError(msg);
      }
    } finally {
      setIsAppleLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 relative overflow-hidden" style={{ backgroundColor: '#FAF8F5' }}>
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
        initial={{ opacity: 0, scale: 0.98, y: 12 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
        className="w-full max-w-md relative z-10"
      >
        {/* Lotus / Brand Icon */}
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
            Welcome back
          </h1>
          <p className="text-sm mt-1" style={{ color: '#78716C' }}>
            Sign in to access your portfolio
          </p>
        </div>

        {/* Card */}
        <div className="rounded-xl shadow-sm" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
          <div className="p-8">
            {/* Form */}
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label
                  htmlFor="email"
                  className="block text-sm font-medium mb-1.5"
                  style={{ color: '#1C1917' }}
                >
                  Email
                </label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                  <input
                    id="email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    required
                    className="w-full pl-11 pr-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                    style={{
                      backgroundColor: '#FFFFFF',
                      border: '1px solid #E8E0D4',
                      color: '#1C1917',
                    }}
                    onFocus={(e) => { e.currentTarget.style.borderColor = '#C8A96F'; e.currentTarget.style.boxShadow = '0 0 0 3px rgba(200,169,111,0.2)'; }}
                    onBlur={(e) => { e.currentTarget.style.borderColor = '#E8E0D4'; e.currentTarget.style.boxShadow = 'none'; }}
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label
                    htmlFor="password"
                    className="block text-sm font-medium"
                    style={{ color: '#1C1917' }}
                  >
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={() => navigate("/forgot-password")}
                    className="text-xs transition-colors font-medium"
                    style={{ color: '#C8A96F' }}
                    onMouseEnter={(e) => (e.currentTarget.style.color = '#B89A5E')}
                    onMouseLeave={(e) => (e.currentTarget.style.color = '#C8A96F')}
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: '#C8A96F' }} />
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    required
                    className="w-full pl-11 pr-11 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 transition-all duration-200"
                    style={{
                      backgroundColor: '#FFFFFF',
                      border: '1px solid #E8E0D4',
                      color: '#1C1917',
                    }}
                    onFocus={(e) => { e.currentTarget.style.borderColor = '#C8A96F'; e.currentTarget.style.boxShadow = '0 0 0 3px rgba(200,169,111,0.2)'; }}
                    onBlur={(e) => { e.currentTarget.style.borderColor = '#E8E0D4'; e.currentTarget.style.boxShadow = 'none'; }}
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

              {error && (
                <motion.p
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="text-sm"
                  style={{ color: '#B85C38' }}
                >
                  {error}
                </motion.p>
              )}

              <motion.button
                type="submit"
                disabled={isLoading}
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
                    <span>Signing in...</span>
                  </>
                ) : (
                  "Sign In"
                )}
              </motion.button>
            </form>

            {/* Divider */}
            <div className="flex items-center gap-4 my-6">
              <div className="flex-1 h-px" style={{ backgroundColor: '#E8E0D4' }} />
              <span className="text-xs" style={{ color: '#78716C' }}>Or continue with</span>
              <div className="flex-1 h-px" style={{ backgroundColor: '#E8E0D4' }} />
            </div>

            {/* Google sign-in */}
            <motion.button
              onClick={handleGoogleLogin}
              disabled={isLoading || isGoogleLoading}
              whileHover={{ scale: 1.01 }}
              whileTap={{ scale: 0.98 }}
              className="w-full flex items-center justify-center gap-2.5 px-4 py-2.5 rounded-xl transition-colors disabled:opacity-50"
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
                {isGoogleLoading ? "Signing in..." : "Continue with Google"}
              </span>
            </motion.button>

            {/* Apple sign-in */}
            <motion.button
              onClick={handleAppleLogin}
              disabled={isLoading || isAppleLoading}
              whileHover={{ scale: 1.01 }}
              whileTap={{ scale: 0.98 }}
              className="w-full flex items-center justify-center gap-2.5 px-4 py-2.5 rounded-xl transition-colors disabled:opacity-50 mt-3"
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
                {isAppleLoading ? "Signing in..." : "Continue with Apple"}
              </span>
            </motion.button>

            {/* Register link */}
            <div className="mt-6 text-center">
              <p className="text-sm" style={{ color: '#78716C' }}>
                Don't have an account?{" "}
                <button
                  onClick={() => navigate("/register")}
                  className="transition-colors font-medium"
                  style={{ color: '#C8A96F' }}
                  onMouseEnter={(e) => (e.currentTarget.style.color = '#B89A5E')}
                  onMouseLeave={(e) => (e.currentTarget.style.color = '#C8A96F')}
                >
                  Register
                </button>
              </p>
            </div>
          </div>
        </div>

        {/* Trust signal */}
        <div className="flex items-center justify-center gap-4 mt-5">
          <div className="flex items-center gap-1.5">
            <Shield className="w-3.5 h-3.5" style={{ color: 'rgba(200,169,111,0.6)' }} />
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
