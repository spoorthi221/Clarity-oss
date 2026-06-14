
import { Button } from "../ui/button";
import { getCurrentUser } from "../../../lib/auth";
import { ArrowRight, BarChart2, FileText, Sparkles } from "lucide-react";
import { motion, useMotionValue } from "motion/react";

export function WelcomePage({ onStart }: { onStart: () => void }) {
  const user = getCurrentUser();
  const displayName = user?.name ? user.name.split(" ")[0] : "User";
  // ─── MAGNETIC BUTTON ───
  const btnX = useMotionValue(0);
  const btnY = useMotionValue(0);

  return (
    <div className="bg-background text-foreground min-h-[100dvh] flex flex-col relative overflow-hidden">
      
      {/* Background Glows */}
      <div className="fixed top-0 right-0 -z-10 opacity-30 pointer-events-none">
        <div className="w-[600px] h-[600px] bg-primary/10 blur-[100px] rounded-full translate-x-1/3 -translate-y-1/3" />
      </div>
      <div className="fixed bottom-0 left-0 -z-10 opacity-20 pointer-events-none">
        <div className="w-[500px] h-[500px] bg-accent/10 blur-[100px] rounded-full -translate-x-1/4 translate-y-1/4" />
      </div>

      {/* HEADER */}
      <header className="fixed top-0 left-0 w-full z-50 bg-background/80 backdrop-blur-sm border-b border-border h-14">
        <div className="flex justify-between items-center px-6 md:px-8 h-full max-w-7xl mx-auto">
          <h2 className="text-xl font-headline font-bold text-foreground">
            Welcome to Clarity
          </h2>
          <h2 className="text-xl font-headline font-bold text-foreground">
            {displayName}
          </h2>
        </div>
      </header>
 
      {/* MAIN */}
      <main className="flex-1 flex flex-col items-center justify-center px-6 pt-4 md:pt-14 pb-4 md:pb-8 relative overflow-hidden">
        
        <div className="w-full max-w-6xl mx-auto grid grid-cols-1 md:grid-cols-2 gap-6 md:gap-12 lg:gap-20 items-center">
          
          {/* COLUMN 1: HERO ILLUSTRATION */}
          <div className="order-1 md:order-2 relative w-full flex items-center justify-center py-4 md:py-0">
            
            <div className="relative w-full max-w-[160px] md:max-w-[450px] aspect-square flex items-center justify-center">
              
              {/* Mandala Background Pattern */}
              <motion.div 
                initial={{ opacity: 0, scale: 0.8, rotate: -10 }}
                animate={{ opacity: 0.1, scale: 1.15, rotate: 0 }}
                transition={{ duration: 2, ease: "easeOut" }}
                className="absolute inset-0 flex items-center justify-center pointer-events-none"
              >
                <span className="material-symbols-outlined text-[180px] md:text-[520px] text-primary select-none">
                  filter_vintage
                </span>
              </motion.div>

              {/* SAGE Circle (Markets) - Sage green */}
              <motion.div
                initial={{ opacity: 0, x: -10, y: -5 }}
                animate={{ 
                  opacity: 1, 
                  x: -50, y: -35, 
                  // Desktop specific offsets
                  transition: { delay: 0.4, duration: 1 }
                }}
                className="absolute z-10 md:!-translate-x-[140px] md:!-translate-y-[110px]"
              >
                <motion.div
                  animate={{ y: [0, 10, 0], x: [0, 3, 0] }}
                  transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
                  className="relative w-16 h-16 md:w-44 md:h-44 rounded-full flex items-center justify-center"
                >
                  <div className="absolute inset-0 rounded-full bg-accent/20 backdrop-blur-md border border-accent/20" />
                  <div className="relative z-20 w-7 h-7 md:w-16 md:h-16 bg-white rounded-full flex items-center justify-center shadow-xl border border-accent/10">
                    <BarChart2 className="w-3.5 h-3.5 md:w-8 md:h-8 text-accent" />
                  </div>
                </motion.div>
              </motion.div>

              {/* TERRACOTTA Circle (AI) - Terracotta orange */}
              <motion.div
                initial={{ opacity: 0, x: 10, y: 5 }}
                animate={{ 
                  opacity: 1, 
                  x: 60, y: 45,
                  // Desktop specific offsets
                }}
                transition={{ delay: 0.6, duration: 1 }}
                className="absolute z-10 md:!translate-x-[150px] md:!translate-y-[100px]"
              >
                <motion.div
                  animate={{ y: [0, -8, 0], x: [0, -5, 0] }}
                  transition={{ duration: 7, repeat: Infinity, ease: "easeInOut" }}
                  className="relative w-14 h-14 md:w-36 md:h-36 rounded-full flex items-center justify-center"
                >
                  <div className="absolute inset-0 rounded-full bg-secondary/20 backdrop-blur-md border border-secondary/20" />
                  <div className="relative z-20 w-6 h-6 md:w-12 md:h-12 bg-white rounded-full flex items-center justify-center shadow-xl border border-secondary/10">
                    <Sparkles className="w-3 h-3 md:w-6 md:h-6 text-secondary fill-secondary" />
                  </div>
                </motion.div>
              </motion.div>

              {/* GOLD Circle (Documents) - Gold primary */}
              <motion.div
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: 0.2, duration: 0.8 }}
                className="relative z-20"
              >
                <motion.div
                  animate={{ y: [0, -10, 0] }}
                  transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
                  className="relative w-22 h-22 md:w-52 md:h-52 rounded-full flex items-center justify-center"
                >
                  <div className="absolute inset-0 rounded-full bg-primary/20 backdrop-blur-md border border-primary/20 shadow-[0_0_40px_rgba(200,169,110,0.15)]" />
                  <div className="relative z-20 w-10 h-10 md:w-20 md:h-20 bg-white rounded-full flex items-center justify-center shadow-2xl border border-primary/20">
                    <FileText className="w-5 h-5 md:w-10 md:h-10 text-primary" />
                  </div>
                </motion.div>
              </motion.div>

            </div>
          </div>

          {/* COLUMN 2: TEXT CONTENT AND CTA */}
          <div className="order-2 md:order-1 text-center md:text-left z-10 flex flex-col items-center md:items-start max-w-lg mx-auto md:mx-0">
            <motion.h1 
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 }}
              className="text-3xl sm:text-4xl md:text-5xl lg:text-7xl font-headline font-bold mb-3 md:mb-6 tracking-tight leading-[1.1]"
            >
              Finance made <br className="hidden md:block" />
              <span className="text-primary italic">Crystal Clear</span>
            </motion.h1>

            <motion.p 
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.4 }}
              className="text-xs sm:text-sm md:text-lg text-muted-foreground mb-4 md:mb-8 leading-relaxed max-w-xs md:max-w-sm font-body"
            >
              Your AI-powered companion for Indian personal finance. 
            </motion.p>
  
            {/* FEATURES LIST */}
            <motion.div 
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5 }}
              className="flex flex-col gap-2 md:gap-4 text-left mb-6 md:mb-10 w-full"
            >
              <div className="flex items-center gap-3 md:gap-4 group">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-primary shrink-0 shadow-[0_0_8px_rgba(200,169,110,0.5)]" />
                <p className="text-xs md:text-base font-medium text-foreground/80 leading-snug font-body">Direct document parsing — fully automated detail extraction</p>
              </div>
  
              <div className="flex items-center gap-3 md:gap-4 group">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-accent shrink-0 shadow-[0_0_8px_rgba(107,143,113,0.5)]" />
                <p className="text-xs md:text-base font-medium text-foreground/80 leading-snug font-body">Market intelligence — real-time insight on your terms</p>
              </div>
  
              <div className="flex items-center gap-3 md:gap-4 group">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-secondary shrink-0 shadow-[0_0_8px_rgba(184,92,56,0.5)]" />
                <p className="text-xs md:text-base font-medium text-foreground/80 leading-snug font-body">Finance AI — built specifically for Indian regulations</p>
              </div>
            </motion.div>
  
            {/* CTA (MAGNETIC) */}
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.7, duration: 0.5 }}
              style={{ x: btnX, y: btnY }}
              onMouseMove={(e) => {
                const rect = e.currentTarget.getBoundingClientRect();
                const x = e.clientX - rect.left - rect.width / 2;
                const y = e.clientY - rect.top - rect.height / 2;
                btnX.set(x * 0.1);
                btnY.set(y * 0.1);
              }}
              onMouseLeave={() => {
                btnX.set(0);
                btnY.set(0);
              }}
              className="w-full sm:max-w-xs"
            >
              <Button
                size="lg"
                className="w-full h-14 md:h-16 text-sm tracking-[0.1em] uppercase font-bold shadow-lg shadow-primary/10 group bg-primary hover:bg-primary/95 text-primary-foreground transition-all duration-300 rounded-xl"
                onClick={onStart}
              >
                Get Started
                <ArrowRight className="ml-2 w-5 h-5 group-hover:translate-x-1 transition-transform" />
              </Button>
            </motion.div>
          </div>

        </div>
      </main>
    </div>
  );
}