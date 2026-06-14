import { useEffect } from "react";
import { useNavigate } from "react-router";
import { motion } from "motion/react";
import { getCurrentUser } from "../../lib/auth";

export function Splash() {
  const navigate = useNavigate();

  useEffect(() => {
    const timer = setTimeout(() => {
      const user = getCurrentUser();
      if (user) {
        navigate("/app", { replace: true });
      } else {
        navigate("/", { replace: true });
      }
    }, 2200);

    return () => clearTimeout(timer);
  }, [navigate]);

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center relative overflow-hidden">
      {/* Centered Brand */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
        className="flex flex-col items-center"
      >
        {/* Geometric Prism Logo */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
          className="w-20 h-20 rounded-2xl flex items-center justify-center mb-6 shadow-lg"
          style={{ backgroundColor: '#FAF8F5' }}
        >
          <svg viewBox="0 0 64 64" className="w-12 h-12">
            <polygon points="18,10 46,10 42,16 14,16" fill="#D9C48A"/>
            <polygon points="14,16 42,16 42,22 14,22" fill="#B99B5E"/>
            <polygon points="14,16 18,10 18,48 14,54" fill="#D9C48A"/>
            <polygon points="14,16 14,54 24,54 24,22" fill="#C8A96E"/>
            <polygon points="14,42 42,42 46,36 18,36" fill="#D9C48A"/>
            <polygon points="14,42 42,42 42,54 14,54" fill="#B99B5E"/>
            <line x1="22" y1="8" x2="36" y2="56" stroke="#6B8F71" strokeWidth="2.5" strokeLinecap="round"/>
          </svg>
        </motion.div>

        {/* App Name */}
        <motion.h1
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.3 }}
          className="text-4xl font-display font-bold text-foreground tracking-tight"
        >
          Clarity
        </motion.h1>

        {/* Tagline */}
        <motion.p
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.5 }}
          className="text-sm text-muted-foreground mt-2 tracking-wide"
        >
          Your finances, crystal clear.
        </motion.p>

        {/* Loading dots */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.8 }}
          className="flex gap-1.5 mt-10"
        >
          {[0, 1, 2].map((i) => (
            <motion.div
              key={i}
              className="w-2 h-2 rounded-full bg-primary"
              animate={{
                opacity: [0.3, 1, 0.3],
                scale: [0.8, 1.1, 0.8],
              }}
              transition={{
                duration: 1.2,
                repeat: Infinity,
                delay: i * 0.2,
                ease: "easeInOut",
              }}
            />
          ))}
        </motion.div>
      </motion.div>

      {/* Made in India */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1, duration: 0.5 }}
        className="absolute bottom-8"
      >
        <p className="text-xs text-muted-foreground tracking-wide">
          Made in India
        </p>
      </motion.div>
    </div>
  );
}
