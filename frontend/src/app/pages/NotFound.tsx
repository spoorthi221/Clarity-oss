import { motion } from "motion/react";
import { ArrowLeft, Search } from "lucide-react";
import { useNavigate } from "react-router";

export function NotFound() {
  const navigate = useNavigate();

  return (
    <div
      className="min-h-screen flex items-center justify-center px-6"
      style={{ backgroundColor: "#FAF8F5" }}
    >
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
        className="text-center max-w-sm"
      >
        <div
          className="w-20 h-20 rounded-2xl mx-auto mb-6 flex items-center justify-center"
          style={{ backgroundColor: "rgba(200,169,110,0.1)" }}
        >
          <Search className="w-9 h-9" style={{ color: "#C8A96E" }} />
        </div>
        <p
          className="text-6xl font-bold mb-2"
          style={{ color: "#C8A96E", fontFamily: "'Playfair Display', serif" }}
        >
          404
        </p>
        <h1
          className="text-xl font-bold mb-2"
          style={{ color: "#1C1917", fontFamily: "'Playfair Display', serif" }}
        >
          Page Not Found
        </h1>
        <p className="text-sm mb-8" style={{ color: "#78716C" }}>
          The page you're looking for doesn't exist or has been moved.
        </p>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => navigate("/app")}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-semibold text-white"
          style={{
            background: "linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)",
            boxShadow: "0 2px 8px rgba(200,169,110,0.3)",
          }}
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Home
        </motion.button>
      </motion.div>
    </div>
  );
}
