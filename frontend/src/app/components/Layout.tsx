import { Outlet, useLocation, useNavigate } from "react-router";
import { getPageTitle } from "../../lib/navigation";
import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Home,
  TrendingUp,
  MessageCircle,
  Archive,
  FlaskConical,
  Bell,
  Search,
  LogOut,
  ArrowLeft,
  User,
  Settings,
} from "lucide-react";
import { getCurrentUser, isTokenExpired, getAuthMethod, isOnboardingCompleted, setOnboardingCompleted } from "../../lib/auth";
import { setupAuthTokenRefresh, waitForFirebaseAuth, refreshFirebaseToken } from "../../lib/firebase";
import { getOnboarding } from "../../lib/api";
import { ClarityAIContextProvider, useClarityAIContext } from '../contexts/ClarityAIContext';
import { CommandPalette } from "./CommandPalette";
import { ErrorBoundary } from "./ErrorBoundary";
import { DynamicBreadcrumb, buildBreadcrumbSegments } from "./DynamicBreadcrumb";

const NAV_ITEMS = [
  { icon: Home, label: "Home", path: "/app" },
  { icon: TrendingUp, label: "Markets", path: "/app/morning-brief" },
  { icon: MessageCircle, label: "Chat", path: "/app/ai-chat" },
  { icon: Archive, label: "Vault", path: "/app/data-edge" },
  { icon: FlaskConical, label: "Research", path: "/app/workbench" },
];


function LayoutInner() {
  const [cmdOpen, setCmdOpen] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [isValidated, setIsValidated] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const user = getCurrentUser();

  // Auth guard — redirect to sign-in if not authenticated
  useEffect(() => {
    if (!user?.id && location.pathname.startsWith("/app")) {
      navigate("/signin", { replace: true });
    }
  }, [user?.id, location.pathname, navigate]);

  // Keep Firebase token fresh — only for users who signed in via Google/Firebase.
  // Email/password users have a custom JWT that must NOT be overwritten by Firebase tokens,
  // because the Firebase UID differs from the Firestore doc ID used in the custom JWT.
  useEffect(() => {
    const method = getAuthMethod();
    let unsub: (() => void) | undefined;

    if (method === "firebase") {
      try {
        unsub = setupAuthTokenRefresh((token) => {
          localStorage.setItem("clarity_auth_token", token);
        });
      } catch {
        // Firebase not configured — no-op
      }

      // Proactively refresh expired tokens on mount (prevents 401 cascade)
      if (user?.id && isTokenExpired()) {
        waitForFirebaseAuth().then(() => refreshFirebaseToken()).then((token) => {
          if (token) localStorage.setItem("clarity_auth_token", token);
        }).catch(() => {});
      }
    }

    return () => unsub?.();
  }, [user?.id]);

  // Onboarding guard: ensure user has finished setup before accessing anything in /app
  useEffect(() => {
    if (!user?.id) return;

    // 1. Check local cache first for instant access
    if (isOnboardingCompleted()) {
      setIsValidated(true);
      return;
    }

    // 2. Perform one-time server check on first entry to /app
    getOnboarding(user.id)
      .then((res) => {
        if (res.completed) {
          setOnboardingCompleted(true);
          setIsValidated(true);
        } else {
          // If incomplete, force back to onboarding
          navigate("/onboarding", { replace: true });
        }
      })
      .catch(() => {
        // Fail-safe: if API fails, don't block user indefinitely but keep them on current path
        setIsValidated(true);
      });
  }, [user?.id, navigate]);

  // Cmd+K shortcut
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setCmdOpen(true);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  // Close user menu on click outside
  useEffect(() => {
    if (!showUserMenu) return;
    const h = () => setShowUserMenu(false);
    document.addEventListener("click", h);
    return () => document.removeEventListener("click", h);
  }, [showUserMenu]);

  const { setContext } = useClarityAIContext();

  useEffect(() => {
    const path = location.pathname;
    if (path === '/app') {
      setContext({ pageType: 'home' });
    } else if (path.startsWith('/app/morning-brief')) {
      setContext({ pageType: 'markets' });
    } else if (path.startsWith('/app/workbench')) {
      setContext({ pageType: 'workbench' });
    } else if (path.startsWith('/app/tax-intelligence')) {
      setContext({ pageType: 'tax' });
    } else if (path.startsWith('/app/data-edge')) {
      setContext({ pageType: 'vault' });
    }
  }, [location.pathname, setContext]);

  const isActive = (path: string) =>
    path === "/app"
      ? location.pathname === "/app"
      : location.pathname.startsWith(path);

  const initials = (user?.name || user?.email || "U")[0].toUpperCase();
  const isChat = location.pathname === "/app/ai-chat";
  const isHome = location.pathname === "/app";
  const isOnboarding = location.pathname === "/onboarding";
  const showOrb = !isChat && !isOnboarding;


  return (
    <div
      className="flex flex-col h-screen overflow-hidden"
      style={{ backgroundColor: '#FAF8F5' }}
    >
      {/* Top bar — hidden on home (has its own header) */}
      <header
        className={`shrink-0 flex items-center gap-3 px-4 md:px-6 h-14 z-20 ${isHome ? 'hidden' : ''}`}
        style={{ backgroundColor: '#FFFFFF', boxShadow: '0 1px 3px 0 rgba(0,0,0,0.1), 0 1px 2px -1px rgba(0,0,0,0.1)' }}
      >
        {/* Logo + brand */}
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            onClick={() => navigate("/app")}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-shadow"
            style={{
              boxShadow: '0 0 0 0 rgba(200,169,111,0.2)',
            }}
            onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 10px 15px -3px rgba(200,169,111,0.2)'; }}
            onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 0 0 0 rgba(200,169,111,0.2)'; }}
            aria-label="Go to home"
          >
            <svg viewBox="0 0 64 64" className="w-5 h-5">
              <polygon points="18,10 46,10 42,16 14,16" fill="#D9C48A"/>
              <polygon points="14,16 42,16 42,22 14,22" fill="#B99B5E"/>
              <polygon points="14,16 18,10 18,48 14,54" fill="#D9C48A"/>
              <polygon points="14,16 14,54 24,54 24,22" fill="#C8A96E"/>
              <polygon points="14,42 42,42 46,36 18,36" fill="#D9C48A"/>
              <polygon points="14,42 42,42 42,54 14,54" fill="#B99B5E"/>
              <line x1="22" y1="8" x2="36" y2="56" stroke="#6B8F71" strokeWidth="2.5" strokeLinecap="round"/>
            </svg>
          </button>
          <span
            className="hidden sm:block text-sm font-semibold tracking-tight"
            style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
          >
            Clarity
          </span>
        </div>

        {/* Separator */}
        <div
          className="hidden md:block w-px h-5"
          style={{ backgroundColor: '#E8E0D4' }}
        />

        {/* Dynamic Breadcrumbs */}
        <div className="flex items-center gap-2">
          {!isHome && <DynamicBreadcrumb />}
        </div>

        {/* Spacer */}
        <div className="flex-1" />

        {/* Search trigger */}
        <button
          onClick={() => setCmdOpen(true)}
          aria-label="Open search"
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-[13px] transition-all"
          style={{
            color: '#78716C',
            borderWidth: '1px',
            borderStyle: 'solid',
            borderColor: '#E8E0D4',
            backgroundColor: '#FFFFFF',
          }}
          onMouseEnter={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#1C1917';
            el.style.borderColor = '#C8A96F';
            el.style.boxShadow = '0 4px 6px -1px rgba(200,169,111,0.1)';
          }}
          onMouseLeave={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#78716C';
            el.style.borderColor = '#E8E0D4';
            el.style.boxShadow = 'none';
          }}
        >
          <Search className="w-3.5 h-3.5 shrink-0" />
          <span className="hidden sm:inline">Search</span>
          <kbd
            className="hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] font-mono"
            style={{
              color: '#78716C',
              backgroundColor: '#F5F0E8',
              borderWidth: '1px',
              borderStyle: 'solid',
              borderColor: '#E8E0D4',
            }}
          >
            {"\u2318"}K
          </kbd>
        </button>

        {/* Notifications */}
        <button
          onClick={() => {
            navigate("/app/notifications", {
              state: { breadcrumbPrefix: buildBreadcrumbSegments(location.pathname, location.search) }
            });
          }}
          aria-label="Notifications"
          className="relative w-8 h-8 flex items-center justify-center rounded-lg transition-colors"
          style={{ color: '#78716C' }}
          onMouseEnter={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#1C1917';
            el.style.backgroundColor = '#F5F0E8';
          }}
          onMouseLeave={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#78716C';
            el.style.backgroundColor = 'transparent';
          }}
        >
          <Bell className="w-4 h-4" />
          {/* Notification badge dot */}
          <span
            className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full"
            style={{ backgroundColor: '#B85C38' }}
          />
        </button>

        {/* Avatar */}
        {user?.id && (
          <div className="relative">
            <button
              onClick={(e) => {
                e.stopPropagation();
                setShowUserMenu((v) => !v);
              }}
              aria-label="User menu"
              className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-all"
              style={{
                backgroundColor: 'rgba(200,169,111,0.1)',
                boxShadow: '0 0 0 2px rgba(200,169,111,0.3)',
                color: '#C8A96F',
              }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 0 0 2px rgba(200,169,111,0.5)'; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 0 0 2px rgba(200,169,111,0.3)'; }}
            >
              {initials}
            </button>
            {showUserMenu && (
              <div
                className="absolute right-0 top-full mt-2 w-52 rounded-xl p-2 z-50"
                style={{
                  backgroundColor: '#FFFFFF',
                  borderWidth: '1px',
                  borderStyle: 'solid',
                  borderColor: '#E8E0D4',
                  boxShadow: '0 25px 50px -12px rgba(0,0,0,0.25)',
                }}
              >
                <div
                  className="px-3 py-2 mb-1"
                  style={{ borderBottomWidth: '1px', borderBottomStyle: 'solid', borderBottomColor: '#E8E0D4' }}
                >
                  <p
                    className="text-sm font-medium truncate"
                    style={{ color: '#1C1917' }}
                  >
                    {user?.name || "User"}
                  </p>
                  <p
                    className="text-[11px] truncate"
                    style={{ color: '#78716C' }}
                  >
                    {user?.email || ""}
                  </p>
                </div>
                <button
                  onClick={() => {
                    navigate("/app/profile", {
                      state: { breadcrumbPrefix: buildBreadcrumbSegments(location.pathname, location.search) }
                    });
                    setShowUserMenu(false);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] transition-colors"
                  style={{ color: '#1C1917' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#F5F0E8'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent'; }}
                >
                  <User className="w-3.5 h-3.5" />
                  Profile
                </button>
                <button
                  onClick={() => {
                    navigate("/app/settings", {
                      state: { breadcrumbPrefix: buildBreadcrumbSegments(location.pathname, location.search) }
                    });
                    setShowUserMenu(false);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] transition-colors"
                  style={{ color: '#1C1917' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#F5F0E8'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent'; }}
                >
                  <Settings className="w-3.5 h-3.5" />
                  Settings
                </button>
                <button
                  onClick={() => {
                    localStorage.removeItem("clarity_auth_user");
                    localStorage.removeItem("clarity_auth_token");
                    navigate("/", { replace: true });
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] transition-colors"
                  style={{ color: '#DC6B5A' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#FDF0EE'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent'; }}
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Sign out
                </button>
              </div>
            )}
          </div>
        )}
      </header>

      {/* Page content */}
      <main
        className={`flex-1 overflow-y-auto scrollbar-thin ${
          isChat || isHome ? "" : "px-4 md:px-8 py-6 pb-6 safe-area-inset"
        }`}
      >
        {!isValidated ? (
          <div className="h-full flex items-center justify-center p-12">
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="flex flex-col items-center gap-4 text-center"
            >
              <div className="w-12 h-12 rounded-full border-2 border-primary/20 border-t-primary animate-spin" />
              <p className="text-sm font-medium" style={{ color: '#78716C' }}>Preparing your dashboard...</p>
            </motion.div>
          </div>
        ) : isChat || isHome ? (
          /* Chat & Home get full width — they manage their own layout */
          <div className={isChat ? "h-full" : "h-full overflow-y-auto scrollbar-thin"}>
            <ErrorBoundary>
              <Outlet />
            </ErrorBoundary>
          </div>
        ) : (
          <div className="mx-auto h-full max-w-lg md:max-w-3xl">
            <AnimatePresence mode="wait">
              <motion.div
                key={location.pathname}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.2, ease: [0.4, 0, 0.2, 1] }}
                className="h-full"
              >
                <ErrorBoundary>
                  <Outlet />
                </ErrorBoundary>
              </motion.div>
            </AnimatePresence>
          </div>
        )}
      </main>

      {/* Bottom nav removed — navigation via Quick Actions on Home + in-page headers */}

      {/* ═══ FLOATING CLARITY AI ORB — Center-bottom, always visible ═══ */}
      {showOrb && (
        <div className="fixed z-50 bottom-[88px] left-0 right-0 flex justify-center pointer-events-none">
        <motion.button
          type="button"
          onClick={() => {
            navigate('/app/ai-chat', {
              state: { breadcrumbPrefix: buildBreadcrumbSegments(location.pathname, location.search) }
            });
          }}
          initial={{ scale: 0, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 300, damping: 20, delay: 0.5 }}
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.9 }}
          className="relative flex items-center justify-center rounded-full pointer-events-auto cursor-pointer"
          style={{
            width: '60px',
            height: '60px',
            background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)',
            boxShadow: '0 4px 20px rgba(200,169,111,0.4), 0 0 0 4px rgba(200,169,111,0.1)',
          }}
          aria-label="Open Clarity AI assistant"
        >
          {/* Breathing pulse ring */}
          <motion.div
            className="absolute inset-0 rounded-full"
            style={{ border: '2px solid rgba(200,169,111,0.3)' }}
            animate={{
              scale: [1, 1.25, 1],
              opacity: [0.6, 0, 0.6],
            }}
            transition={{
              duration: 2.5,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
          />
          {/* Second pulse ring (offset) */}
          <motion.div
            className="absolute inset-0 rounded-full"
            style={{ border: '1.5px solid rgba(200,169,111,0.2)' }}
            animate={{
              scale: [1, 1.5, 1],
              opacity: [0.4, 0, 0.4],
            }}
            transition={{
              duration: 2.5,
              repeat: Infinity,
              ease: 'easeInOut',
              delay: 0.8,
            }}
          />
          {/* Inner glow */}
          <motion.div
            className="absolute inset-1 rounded-full"
            style={{ background: 'radial-gradient(circle, rgba(255,255,255,0.3) 0%, transparent 70%)' }}
            animate={{
              opacity: [0.5, 0.8, 0.5],
            }}
            transition={{
              duration: 3,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
          />
          <MessageCircle className="relative z-10 w-6 h-6 text-white" />
        </motion.button>
        </div>
      )}

      {/* Command palette */}
      <CommandPalette isOpen={cmdOpen} onClose={() => setCmdOpen(false)} />
    </div>
  );
}

export function Layout() {
  return (
    <ClarityAIContextProvider>
      <LayoutInner />
    </ClarityAIContextProvider>
  );
}
