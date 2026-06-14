import { useNavigate } from "react-router";
import { Button } from "../ui/button";
import { Card, CardTitle, CardDescription, CardContent } from "../ui/card";
import { getCurrentUser } from "../../../lib/auth";
import { ArrowLeft } from "lucide-react";
import { motion } from "motion/react";

export function SuccessPage({
  onComplete,
  onBack,
}: {
  onComplete: () => void;
  onBack?: () => void;
}) {
  const navigate = useNavigate();
  const user = getCurrentUser();
  const firstName = user?.name ? user.name.split(" ")[0] : "User";

  return (
    <div className="bg-background text-foreground min-h-screen flex flex-col relative overflow-hidden">
      
      {/* Navigation */}
      <header className="fixed top-0 w-full z-50 bg-background/90 backdrop-blur border-b border-border">
        <div className="flex justify-between items-center px-8 h-16 w-full max-w-7xl mx-auto">
          <Button
            variant="ghost"
            size="icon"
            onClick={onBack || (() => navigate(-1))}
            className="text-muted-foreground hover:text-primary hover:bg-primary/10"
          >
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <div className="flex-1"></div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 flex flex-col items-center justify-center px-6 pt-24 pb-32 z-10 w-full max-h-screen overflow-y-auto">
        
        <div className="w-full max-w-4xl mx-auto flex flex-col items-center text-center">
          
          {/* Success Icon */}
          <motion.div
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: "spring", stiffness: 180, damping: 12 }}
            className="mb-8 relative flex flex-col items-center justify-center"
          >
            <div className="absolute inset-0 bg-primary/20 rounded-full blur-3xl scale-[2.0] z-0" />
            <div className="relative z-10 text-primary">
              <span className="material-symbols-outlined !text-[80px]">
                local_florist
              </span>

              {/* Sparkles */}
              <span className="material-symbols-outlined absolute -top-2 -right-2 text-primary/60 text-xl">
                auto_awesome
              </span>
              <span className="material-symbols-outlined absolute -bottom-1 -left-3 text-primary/40 text-lg">
                flare
              </span>
            </div>
          </motion.div>
          
          {/* Headlines */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="font-display text-4xl md:text-5xl text-foreground font-bold tracking-tight mb-4 leading-tight text-center"
          >
            You're all set, {firstName}!
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            className="text-lg md:text-xl text-muted-foreground max-w-[280px] md:max-w-md mx-auto mb-10 leading-relaxed text-center"
          >
            Your personalized Clarity experience is ready. Here's what you can do next:
          </motion.p>

          {/* Cards */}
          <motion.div
            initial="hidden"
            animate="visible"
            variants={{
              visible: {
                transition: {
                  staggerChildren: 0.1,
                },
              },
            }}
            className="grid grid-cols-1 md:grid-cols-3 gap-6 w-full text-left mb-8 items-stretch"
          >
            
            {/* Card 1 */}
            <motion.button
              variants={{
                hidden: { opacity: 0, y: 30 },
                visible: { opacity: 1, y: 0 },
              }}
              onClick={() => navigate("/app/data-edge")}
            >
              <Card className="bg-card hover:bg-surface-1 transition-colors border-t-2 border-t-primary shadow-sm group h-full">
                <CardContent className="p-6 flex flex-col items-start gap-4 h-full">
                  <div className="size-12 rounded-full bg-primary/10 flex items-center justify-center">
                    <span className="material-symbols-outlined text-primary text-2xl">
                      account_balance_wallet
                    </span>
                  </div>
                  <div>
                    <CardTitle className="text-base font-bold">
                      Upload your first document
                    </CardTitle>
                    <CardDescription className="text-sm">
                      Start with Form 16 or a bank statement
                    </CardDescription>
                  </div>
                </CardContent>
              </Card>
            </motion.button>

            {/* Card 2 */}
            <motion.button
              variants={{
                hidden: { opacity: 0, y: 30 },
                visible: { opacity: 1, y: 0 },
              }}
              onClick={() => navigate("/app/morning-brief")}
            >
              <Card className="bg-card hover:bg-surface-1 transition-colors border-t-2 border-t-[#6B8F71] shadow-sm group h-full">
                <CardContent className="p-6 flex flex-col items-start gap-4 h-full">
                  <div className="size-12 rounded-full bg-[#6B8F71]/10 flex items-center justify-center">
                    <span className="material-symbols-outlined text-[#6B8F71] text-2xl">
                      trending_up
                    </span>
                  </div>
                  <div>
                    <CardTitle className="text-base font-bold">
                      Explore markets
                    </CardTitle>
                    <CardDescription className="text-sm">
                      Check live NSE/BSE data and trends
                    </CardDescription>
                  </div>
                </CardContent>
              </Card>
            </motion.button>

            {/* Card 3 */}
            <motion.button
              variants={{
                hidden: { opacity: 0, y: 30 },
                visible: { opacity: 1, y: 0 },
              }}
              onClick={() => navigate("/app/ai-chat")}
            >
              <Card className="bg-card hover:bg-surface-1 transition-colors border-t-2 border-t-[#B85C38] shadow-sm group h-full">
                <CardContent className="p-6 flex flex-col items-start gap-4 h-full">
                  <div className="size-12 rounded-full bg-[#B85C38]/10 flex items-center justify-center">
                    <span className="material-symbols-outlined text-[#B85C38] text-2xl">
                      auto_fix_high
                    </span>
                  </div>
                  <div>
                    <CardTitle className="text-base font-bold">
                      Chat with Clarity AI
                    </CardTitle>
                    <CardDescription className="text-sm">
                      Ask any financial question
                    </CardDescription>
                  </div>
                </CardContent>
              </Card>
            </motion.button>

          </motion.div>
        </div>
      </main>

      {/* Footer */}
      <footer className="fixed bottom-0 left-0 w-full z-50 flex flex-col items-center px-6 pb-8 bg-gradient-to-t from-background via-background to-transparent pt-12">
        <div className="w-full max-w-md text-center">
          <Button
            size="lg"
            onClick={onComplete}
            className="w-full h-14 text-sm font-bold uppercase tracking-widest shadow-lg bg-primary hover:bg-primary/90 text-primary-foreground"
          >
            Enter Clarity
          </Button>

          <p className="mt-4 text-[11px] text-muted-foreground uppercase tracking-widest">
            You can always change preferences in Settings
          </p>
        </div>
      </footer>

      {/* Background Glow */}
      <div className="fixed top-0 right-0 -z-10 opacity-30 pointer-events-none">
        <div className="w-[800px] h-[800px] bg-primary/10 blur-[100px] rounded-full translate-x-1/3 -translate-y-1/3" />
      </div>
    </div>
  );
}