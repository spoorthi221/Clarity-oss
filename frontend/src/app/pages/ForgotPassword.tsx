import { useState } from "react";
import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { Mail, ArrowLeft, Loader2, Shield, Smartphone } from "lucide-react";
import { sendOtp } from "../../lib/api";

export function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      const res = await sendOtp(email, "");
      if (!res.success) {
        throw new Error(res.message || "Failed to send reset link");
      }
      setSuccess(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex items-center justify-center p-6 relative overflow-hidden">
      <button
        onClick={() => navigate("/signin")}
        className="fixed top-6 left-6 z-20 flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors"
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
          <h1 className="text-3xl font-display font-bold text-foreground">
            Reset Password
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            We'll send you a link to reset your password
          </p>
        </div>

        {/* Card */}
        <div className="bg-white border border-border rounded-xl shadow-sm">
          <div className="p-8">
            {success ? (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="text-center space-y-4"
              >
                <div className="w-12 h-12 rounded-full bg-accent/10 flex items-center justify-center mx-auto">
                  <Mail className="w-6 h-6 text-accent" />
                </div>
                <h2 className="text-lg font-display font-semibold text-foreground">
                  Check your inbox
                </h2>
                <p className="text-sm text-muted-foreground">
                  We've sent a reset link to{" "}
                  <span className="font-medium text-foreground">{email}</span>.
                  Follow the instructions in the email to reset your password.
                </p>
                <button
                  onClick={() => navigate("/signin")}
                  className="w-full py-2.5 text-sm font-semibold text-white gradient-gold rounded-xl transition-colors shadow-sm mt-4"
                >
                  Back to Sign In
                </button>
              </motion.div>
            ) : (
              <>
                <form onSubmit={handleSubmit} className="space-y-4">
                  <div>
                    <label
                      htmlFor="email"
                      className="block text-sm font-medium text-foreground mb-1.5"
                    >
                      Email address
                    </label>
                    <div className="relative">
                      <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                      <input
                        id="email"
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        required
                        className="w-full pl-11 pr-4 py-2.5 bg-white border border-border rounded-xl text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all duration-200"
                      />
                    </div>
                  </div>

                  {error && (
                    <motion.p
                      initial={{ opacity: 0, y: -4 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="text-sm text-secondary"
                    >
                      {error}
                    </motion.p>
                  )}

                  <motion.button
                    type="submit"
                    disabled={isLoading}
                    whileHover={{ scale: isLoading ? 1 : 1.01 }}
                    whileTap={{ scale: isLoading ? 1 : 0.98 }}
                    className="w-full py-2.5 text-sm font-semibold text-white gradient-gold rounded-xl transition-colors disabled:opacity-50 flex items-center justify-center gap-2 shadow-sm"
                  >
                    {isLoading ? (
                      <>
                        <motion.span
                          animate={{ rotate: 360 }}
                          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                        >
                          <Loader2 className="w-4 h-4" />
                        </motion.span>
                        <span>Sending...</span>
                      </>
                    ) : (
                      "Send Reset Link"
                    )}
                  </motion.button>
                </form>

                {/* Divider */}
                <div className="flex items-center gap-4 my-6">
                  <div className="flex-1 h-px bg-border" />
                  <span className="text-xs text-muted-foreground">Or</span>
                  <div className="flex-1 h-px bg-border" />
                </div>

                {/* OTP option */}
                <button
                  onClick={() => {
                    // Could navigate to an OTP-specific page or toggle a mode
                    setError("OTP reset coming soon. Use email link for now.");
                  }}
                  className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-white border border-border hover:border-primary/30 rounded-xl transition-colors"
                >
                  <Smartphone className="w-4 h-4 text-muted-foreground" />
                  <span className="text-sm font-medium text-foreground">
                    Reset via OTP
                  </span>
                </button>

                {/* Sign in link */}
                <div className="mt-6 text-center">
                  <p className="text-sm text-muted-foreground">
                    Remember your password?{" "}
                    <button
                      onClick={() => navigate("/signin")}
                      className="text-primary hover:text-primary/80 transition-colors font-medium"
                    >
                      Sign In
                    </button>
                  </p>
                </div>
              </>
            )}
          </div>
        </div>

        {/* Trust signal */}
        <div className="flex items-center justify-center gap-1.5 mt-5">
          <Shield className="w-3.5 h-3.5 text-muted-foreground" />
          <span className="text-xs text-muted-foreground">
            Check your spam folder if you don't see the email
          </span>
        </div>
      </motion.div>
    </div>
  );
}
