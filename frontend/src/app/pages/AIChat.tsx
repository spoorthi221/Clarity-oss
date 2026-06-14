import { useState, useRef, useEffect, useCallback } from "react";
import { useLocation, useNavigate } from "react-router";
import {
  Plus,
  History,
  X,
  Trash2,
  MessageSquare,
  Paperclip,
  Mic,
  Send,
  Loader2,
  MessageSquarePlus,
  Download,
  TrendingUp,
  FileText,
  BarChart3,
  Sparkles,
  ArrowRight,
  Search,
  Camera,
} from "lucide-react";
import {
  streamChatMessage,
  streamMultimodalChatMessage,
  getUserSettings,
  listChatSessions,
  getChatMessages,
  deleteChatSession,
  exportChatSession,
} from "../../lib/api";
import type { ChatSession } from "../../lib/api";
import { getCurrentUser } from "../../lib/auth";
import { useFileUpload } from "../../lib/hooks/useFileUpload";
import { MultimodalMessage as MultimodalMessageType } from "../../lib/multimodal-types";
import { MultimodalMessage } from "../components/chat/MultimodalMessage";
import type { RenderWidgetOptions } from "../components/chat/ChatWidgets";
import { motion, AnimatePresence } from "motion/react";
import { InlineRowSkeleton } from "../components/LoadingSkeleton";

const CHAT_SESSION_KEY = (userId: string) => `clarity_chat_session_${userId}`;

function formatRelativeDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return "Just now";
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

const ACTION_CARDS = [
  {
    icon: TrendingUp,
    title: "Stock Analysis",
    subtitle: "Deep dive into any NSE/BSE stock",
    color: "#6B8F71",
    bg: "rgba(107,143,113,0.08)",
    prompt: "Analyze HDFC Bank stock — fundamentals, insider activity, and outlook",
  },
  {
    icon: FileText,
    title: "Tax Planning",
    subtitle: "Optimize your tax savings",
    color: "#B85C38",
    bg: "rgba(184,92,56,0.08)",
    prompt: "Help me plan my tax deductions under Section 80C, 80D, and 24(b)",
  },
  {
    icon: BarChart3,
    title: "Market Overview",
    subtitle: "Nifty, Sensex & sector trends",
    color: "#C8A96F",
    bg: "rgba(200,169,111,0.08)",
    prompt: "Give me today's market overview — Nifty, Sensex, top gainers and losers",
  },
  {
    icon: Sparkles,
    title: "Ask Anything",
    subtitle: "Financial queries, simplified",
    color: "#735B28",
    bg: "rgba(115,91,40,0.08)",
    prompt: "What are the best large-cap mutual funds for long-term SIP investment?",
  },
];

const QUICK_SUGGESTIONS = [
  "What's happening in the market today?",
  "Compare HDFC Bank vs ICICI Bank",
  "Best tax saving investments for FY 2025-26",
  "Analyze my portfolio risk",
  "Explain FII/DII flows this week",
  "Top dividend stocks on NSE",
];

export function AIChat() {
  const location = useLocation();
  const navigate = useNavigate();
  const user = getCurrentUser();
  const state = location.state as { initialMessage?: string } | null;
  const [query, setQuery] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(() => {
    try {
      return user?.id
        ? localStorage.getItem(CHAT_SESSION_KEY(user.id)) || undefined
        : undefined;
    } catch {
      return undefined;
    }
  });
  const [isLoading, setIsLoading] = useState(false);
  const [messages, setMessages] = useState<MultimodalMessageType[]>([]);

  const [userSettings, setUserSettings] = useState<Record<string, any>>({});

  // Widget card click handler — navigates to document in vault
  const widgetOptions: RenderWidgetOptions = {
    onDocumentClick: (docType) => {
      navigate(`/app?doc=${docType}`);
    },
  };

  // History drawer state
  const [historyOpen, setHistoryOpen] = useState(false);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // Whether to show the welcome screen
  const showWelcome = messages.length === 0;

  // Fetch user settings (language preference, etc.) on mount
  useEffect(() => {
    if (user?.id) {
      getUserSettings(user.id)
        .then((res) => {
          if (res?.settings) setUserSettings(res.settings);
        })
        .catch((err) => console.warn("Failed to fetch user settings:", err));
    }
  }, [user?.id]);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const {
    attachments,
    uploadProgress,
    addFile,
    removeAttachment,
    updateProgress,
    setError,
    clearAttachments,
  } = useFileUpload();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  // Pre-fill from brief/vault "Ask about this" navigation
  useEffect(() => {
    const initial = state?.initialMessage?.trim();
    if (initial) {
      setQuery(initial);
      navigate("/app/ai-chat", { replace: true, state: {} });
    }
  }, [state?.initialMessage, navigate]);

  // Load chat sessions when drawer opens
  const loadSessions = useCallback(async () => {
    if (!user?.id) return;
    setSessionsLoading(true);
    try {
      const res = await listChatSessions(user.id);
      setSessions(res.sessions || []);
    } catch (err) {
      console.warn("Failed to load chat sessions:", err);
      setSessions([]);
    } finally {
      setSessionsLoading(false);
    }
  }, [user?.id]);

  useEffect(() => {
    if (historyOpen) {
      loadSessions();
    }
  }, [historyOpen, loadSessions]);

  // Load a past conversation
  const handleSelectSession = async (session: ChatSession) => {
    if (!user?.id) return;
    setHistoryOpen(false);
    setIsLoading(true);
    try {
      const res = await getChatMessages(session.id, user.id);
      const loadedMessages: MultimodalMessageType[] = res.messages.map(
        (msg) => ({
          id: msg.id,
          type: msg.role === "user" ? ("user" as const) : ("ai" as const),
          content: msg.content,
          timestamp: new Date(msg.created_at),
        }),
      );

      setMessages(loadedMessages);
      setSessionId(session.id);
      try {
        localStorage.setItem(CHAT_SESSION_KEY(user.id), session.id);
      } catch (err) { console.warn("Failed to save chat session to localStorage:", err); }
    } catch (err) {
      console.warn("Failed to load conversation:", err);
    } finally {
      setIsLoading(false);
    }
  };

  // Delete a session
  const handleDeleteSession = async (
    e: React.MouseEvent,
    sessionIdToDelete: string,
  ) => {
    e.stopPropagation();
    if (!user?.id) return;
    setDeletingId(sessionIdToDelete);
    try {
      await deleteChatSession(sessionIdToDelete, user.id);
      setSessions((prev) =>
        prev.filter((s) => s.id !== sessionIdToDelete),
      );
      // If we deleted the active session, start fresh
      if (sessionId === sessionIdToDelete) {
        setSessionId(undefined);
        try {
          localStorage.removeItem(CHAT_SESSION_KEY(user.id));
        } catch (err) { console.warn("Failed to remove chat session from localStorage:", err); }
        setMessages([]);
      }
    } catch (err) {
      console.warn("Failed to delete session:", err);
    } finally {
      setDeletingId(null);
    }
  };

  // New chat handler
  const handleNewChat = () => {
    setSessionId(undefined);
    if (user?.id)
      try {
        localStorage.removeItem(CHAT_SESSION_KEY(user.id));
      } catch (err) { console.warn("Failed to clear chat session from localStorage:", err); }
    setMessages([]);
    setHistoryOpen(false);
  };

  const handleSubmit = async (
    message: string,
    messageAttachments: typeof attachments,
  ) => {
    if (!message.trim() && messageAttachments.length === 0) return;
    if (isLoading) return;

    const userMessage: MultimodalMessageType = {
      id: Date.now().toString(),
      type: "user",
      content: message.trim(),
      attachments: messageAttachments.length > 0 ? messageAttachments : undefined,
      timestamp: new Date(),
    };

    const aiMessageId = `${Date.now()}-ai`;
    setMessages((prev) => [
      ...prev,
      userMessage,
      { id: aiMessageId, type: "ai", content: "", timestamp: new Date() },
    ]);
    setQuery("");
    setIsLoading(true);

    try {
      let fullResponse = "";

      const hasAttachments = messageAttachments.length > 0;

      if (hasAttachments) {
        const files = messageAttachments
          .map((att) => {
            if (!att.data) return null;
            return new File([att.data], att.fileName, { type: att.mimeType });
          })
          .filter((f): f is File => f !== null);

        for await (const chunk of streamMultimodalChatMessage({
          message: message.trim(),
          session_id: sessionId,
          user_id: user?.id,
          files,
        })) {
          if (chunk.type === "token") {
            fullResponse += chunk.content;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aiMessageId ? { ...m, content: fullResponse } : m,
              ),
            );
          } else if (chunk.type === "done") {
            // Only use done response if it's at least as long as streamed content
            // (backend post-processing can truncate; prefer the longer version)
            if (chunk.response && chunk.response.length >= fullResponse.length) {
              fullResponse = chunk.response;
            }
            if (chunk.session_id && user?.id) {
              setSessionId(chunk.session_id);
              try {
                localStorage.setItem(
                  CHAT_SESSION_KEY(user.id),
                  chunk.session_id,
                );
              } catch (err) { console.warn("Failed to persist chat session ID:", err); }
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aiMessageId ? { ...m, content: fullResponse } : m,
              ),
            );
            break;
          } else if (chunk.type === "error") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aiMessageId
                  ? { ...m, content: `Error: ${chunk.message}`, error: chunk.message }
                  : m,
              ),
            );
            break;
          }
        }
      } else {
        for await (const chunk of streamChatMessage({
          message: message.trim(),
          session_id: sessionId,
          user_id: user?.id,
          user_context: userSettings?.ai?.language
            ? {
              language_preference: userSettings.ai.language,
            }
            : undefined,
        })) {
          if (chunk.type === "token") {
            fullResponse += chunk.content;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aiMessageId ? { ...m, content: fullResponse } : m,
              ),
            );
          } else if (chunk.type === "done") {
            // Only use done response if it's at least as long as streamed content
            if (chunk.response && chunk.response.length >= fullResponse.length) {
              fullResponse = chunk.response;
            }
            if (chunk.session_id && user?.id) {
              setSessionId(chunk.session_id);
              try {
                localStorage.setItem(
                  CHAT_SESSION_KEY(user.id),
                  chunk.session_id,
                );
              } catch (err) { console.warn("Failed to persist chat session ID:", err); }
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aiMessageId ? { ...m, content: fullResponse } : m,
              ),
            );
            break;
          } else if (chunk.type === "error") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aiMessageId
                  ? { ...m, content: `Error: ${chunk.message}`, error: chunk.message }
                  : m,
              ),
            );
            break;
          }
        }
      }
    } catch (error) {
      const msg = error instanceof Error ? error.message : "Chat failed";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiMessageId
            ? { ...m, content: `Could not reach backend: ${msg}`, error: msg }
            : m,
        ),
      );
    } finally {
      setIsLoading(false);
      clearAttachments();
    }
  };

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [exporting, setExporting] = useState(false);

  const handleExport = async () => {
    if (!user?.id || !sessionId || exporting) return;
    setExporting(true);
    try {
      await exportChatSession(sessionId, user.id, "pdf");
    } catch (err) {
      console.warn("Export failed:", err);
    } finally {
      setExporting(false);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.currentTarget.files;
    if (files) {
      Array.from(files).forEach((file) => addFile(file));
    }
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleInputSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim() && attachments.length === 0) return;
    handleSubmit(query, attachments);
  };

  const handleActionCard = (prompt: string) => {
    setQuery(prompt);
    handleSubmit(prompt, []);
  };

  const handleSuggestion = (suggestion: string) => {
    setQuery(suggestion);
    handleSubmit(suggestion, []);
  };

  const firstName = user?.name?.split(" ")[0] || "there";

  return (
    <div className="flex flex-col h-full overflow-hidden relative" style={{ backgroundColor: '#FAF8F5' }}>
      {/* History Drawer Overlay */}
      <AnimatePresence>
        {historyOpen && (
          <motion.div
            className="absolute inset-0 z-40"
            style={{ backgroundColor: 'rgba(28,25,23,0.12)' }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            onClick={() => setHistoryOpen(false)}
          />
        )}
      </AnimatePresence>

      {/* History Drawer */}
      <AnimatePresence>
        {historyOpen && (
          <motion.div
            className="absolute inset-y-0 left-0 z-50 w-full sm:w-80 flex flex-col"
            style={{ backgroundColor: '#FFFFFF', borderRight: '1px solid #E8E0D4' }}
            initial={{ x: "-100%" }}
            animate={{ x: 0 }}
            exit={{ x: "-100%" }}
            transition={{ type: "spring", damping: 30, stiffness: 300 }}
          >
            {/* Drawer Header */}
            <div className="h-14 flex items-center justify-between px-4 shrink-0" style={{ borderBottom: '1px solid #E8E0D4' }}>
              <div className="flex items-center gap-2">
                <History className="w-4 h-4" style={{ color: '#C8A96F' }} />
                <h2 className="text-base font-semibold" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
                  Chat History
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleNewChat}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-white text-sm font-medium hover:opacity-90 transition-opacity"
                  style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
                >
                  <Plus className="w-3.5 h-3.5" />
                  New
                </button>
                <button
                  type="button"
                  onClick={() => setHistoryOpen(false)}
                  className="p-1.5 rounded-full transition-colors"
                  style={{ color: 'rgba(28,25,23,0.4)' }}
                  onMouseEnter={(e) => { e.currentTarget.style.color = '#1C1917'; e.currentTarget.style.backgroundColor = '#F5F0E8'; }}
                  onMouseLeave={(e) => { e.currentTarget.style.color = 'rgba(28,25,23,0.4)'; e.currentTarget.style.backgroundColor = 'transparent'; }}
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Sessions List */}
            <div className="flex-1 overflow-y-auto p-3 space-y-2">
              {sessionsLoading ? (
                <div className="space-y-2 pt-1">
                  {[0, 1, 2, 3].map(i => (
                    <InlineRowSkeleton key={i} />
                  ))}
                </div>
              ) : sessions.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12 gap-3">
                  <MessageSquare className="w-10 h-10" style={{ color: 'rgba(28,25,23,0.2)' }} />
                  <p className="text-sm text-center" style={{ color: 'rgba(28,25,23,0.5)' }}>
                    No past conversations yet.
                    <br />
                    Start chatting to build your history.
                  </p>
                </div>
              ) : (
                sessions.map((session) => (
                  <motion.button
                    key={session.id}
                    type="button"
                    onClick={() => handleSelectSession(session)}
                    className="w-full text-left rounded-xl p-3 transition-colors group"
                    style={
                      sessionId === session.id
                        ? { backgroundColor: '#F5F0E8', border: '1px solid rgba(200,169,111,0.3)' }
                        : { backgroundColor: '#FFFFFF', border: '1px solid transparent' }
                    }
                    onMouseEnter={(e) => { if (sessionId !== session.id) e.currentTarget.style.backgroundColor = '#F5F0E8'; }}
                    onMouseLeave={(e) => { if (sessionId !== session.id) e.currentTarget.style.backgroundColor = '#FFFFFF'; }}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, x: -100 }}
                    transition={{ duration: 0.15 }}
                    layout
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate" style={{ color: '#1C1917' }}>
                          {session.title || "Untitled conversation"}
                        </p>
                        <div className="flex items-center gap-2 mt-1">
                          <span className="text-xs" style={{ color: 'rgba(28,25,23,0.4)' }}>
                            {formatRelativeDate(session.updated_at)}
                          </span>
                          <span className="text-xs" style={{ color: 'rgba(28,25,23,0.3)' }}>
                            {session.message_count}{" "}
                            {session.message_count === 1 ? "msg" : "msgs"}
                          </span>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => handleDeleteSession(e, session.id)}
                        disabled={deletingId === session.id}
                        className="p-1.5 rounded-lg transition-all shrink-0"
                        style={{ color: 'transparent' }}
                        onMouseEnter={(e) => { e.currentTarget.style.color = '#DC6B5A'; e.currentTarget.style.backgroundColor = 'rgba(220,107,90,0.1)'; }}
                        onMouseLeave={(e) => { e.currentTarget.style.color = 'transparent'; e.currentTarget.style.backgroundColor = 'transparent'; }}
                        aria-label="Delete conversation"
                      >
                        {deletingId === session.id ? (
                          <div className="w-3.5 h-3.5 rounded-full animate-spin" style={{ border: '2px solid rgba(28,25,23,0.4)', borderTopColor: 'transparent' }} />
                        ) : (
                          <Trash2 className="w-3.5 h-3.5" />
                        )}
                      </button>
                    </div>
                  </motion.button>
                ))
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Header — Clarity AI style */}
      <div
        className="shrink-0 px-6 py-4 flex items-center justify-between"
        style={{ backgroundColor: '#FAF8F5' }}
      >
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="transition-opacity hover:opacity-80 active:scale-95"
            style={{ color: '#735B28' }}
            aria-label="Go back"
          >
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M19 12H5M12 19l-7-7 7-7" />
            </svg>
          </button>
          <div className="flex items-center gap-2">
            <h1
              className="text-2xl leading-none"
              style={{ fontFamily: "'Newsreader', 'Playfair Display', serif", fontStyle: 'italic', color: '#1B1C1A' }}
            >
              Clarity AI
            </h1>
            <div className="w-2 h-2 rounded-full mt-1" style={{ backgroundColor: '#44664B' }} />
          </div>
        </div>
        <div className="flex items-center gap-5">
          <button
            type="button"
            onClick={handleNewChat}
            className="transition-opacity hover:opacity-80 active:scale-95"
            style={{ color: '#735B28' }}
            aria-label="New chat"
          >
            <Plus className="w-6 h-6" />
          </button>
          <button
            type="button"
            onClick={() => setHistoryOpen(true)}
            className="transition-opacity hover:opacity-80 active:scale-95"
            style={{ color: '#735B28' }}
            aria-label="Chat history"
          >
            <History className="w-6 h-6" />
          </button>
        </div>
      </div>

      {/* Main Content Area */}
      <main className="flex-1 overflow-y-auto pb-28" style={{ backgroundColor: '#FAF8F5' }}>
        {showWelcome ? (
          /* ===================== WELCOME STATE ===================== */
          <div className="max-w-2xl mx-auto px-6 py-6 flex flex-col gap-6">
            {/* Greeting */}
            <motion.div
              className="text-center pt-4"
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
            >
              <h2
                className="text-[28px] font-bold tracking-tight"
                style={{ fontFamily: "'Newsreader', 'Playfair Display', serif", color: '#1B1C1A' }}
              >
                Hello, {firstName}
              </h2>
              <p className="mt-1.5 text-[15px]" style={{ color: '#4D463A', fontFamily: "'Manrope', sans-serif" }}>
                What would you like to explore today?
              </p>
            </motion.div>

            {/* Action Cards Grid */}
            <motion.div
              className="grid grid-cols-2 gap-3"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.1 }}
            >
              {ACTION_CARDS.map((card) => {
                const Icon = card.icon;
                return (
                  <button
                    key={card.title}
                    type="button"
                    onClick={() => handleActionCard(card.prompt)}
                    className="group text-left rounded-2xl p-4 transition-all hover:shadow-md hover:-translate-y-0.5"
                    style={{
                      backgroundColor: '#FFFFFF',
                      border: '1px solid rgba(208,197,181,0.3)',
                    }}
                  >
                    <div
                      className="w-10 h-10 rounded-xl flex items-center justify-center mb-3"
                      style={{ backgroundColor: card.bg }}
                    >
                      <Icon className="w-5 h-5" style={{ color: card.color }} />
                    </div>
                    <p className="text-sm font-bold mb-0.5" style={{ color: '#1B1C1A', fontFamily: "'Manrope', sans-serif" }}>
                      {card.title}
                    </p>
                    <p className="text-xs" style={{ color: '#4D463A' }}>
                      {card.subtitle}
                    </p>
                    <div className="flex items-center gap-1 mt-3 opacity-0 group-hover:opacity-100 transition-opacity">
                      <span className="text-xs font-medium" style={{ color: '#735B28' }}>Start</span>
                      <ArrowRight className="w-3 h-3" style={{ color: '#735B28' }} />
                    </div>
                  </button>
                );
              })}
            </motion.div>

            {/* Quick Suggestions */}
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.2 }}
            >
              <p className="text-xs font-semibold mb-3 uppercase tracking-wider" style={{ color: '#4D463A' }}>
                Try asking
              </p>
              <div className="flex flex-wrap gap-2">
                {QUICK_SUGGESTIONS.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => handleSuggestion(suggestion)}
                    className="text-[13px] px-4 py-2.5 rounded-full transition-all hover:shadow-sm"
                    style={{
                      backgroundColor: '#FFFFFF',
                      border: '1px solid rgba(208,197,181,0.4)',
                      color: '#1B1C1A',
                    }}
                    onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'rgba(200,169,110,0.06)'; e.currentTarget.style.borderColor = 'rgba(200,169,110,0.4)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = '#FFFFFF'; e.currentTarget.style.borderColor = 'rgba(208,197,181,0.4)'; }}
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </motion.div>
          </div>
        ) : (
          /* ===================== CHAT MESSAGES ===================== */
          <div className="max-w-2xl mx-auto px-6 py-6 space-y-10">
            {messages.map((message) => (
              <div key={message.id}>
                <MultimodalMessage message={message} widgetOptions={widgetOptions} />
              </div>
            ))}
            {/* Typing indicator (standalone, when no empty AI message exists) */}
            {isLoading &&
              !messages.some((m) => m.type === "ai" && m.content === "") && (
                <div className="flex justify-start">
                  <div
                    className="flex items-center gap-3 rounded-2xl px-5 py-3"
                    style={{ backgroundColor: '#F5F3F0' }}
                  >
                    <span
                      className="text-[12px] font-medium italic"
                      style={{ color: '#4D463A' }}
                    >
                      AI is typing
                    </span>
                    <div className="flex gap-1">
                      <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#C8A96E' }} />
                      <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#C8A96E', animationDelay: '75ms' }} />
                      <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#C8A96E', animationDelay: '150ms' }} />
                    </div>
                  </div>
                </div>
              )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </main>

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept="image/*,audio/*,.pdf,.txt,.csv"
        onChange={handleFileSelect}
        className="hidden"
        aria-label="Upload files"
      />

      {/* Chat Input Area — pill-shaped, fixed at bottom */}
      <div className="fixed bottom-6 left-0 right-0 px-4 max-w-2xl mx-auto z-40">
        {/* Attachment previews */}
        {attachments.length > 0 && (
          <div className="mb-2 flex gap-2 flex-wrap">
            {attachments.map((att) => (
              <div
                key={att.id}
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs"
                style={{ backgroundColor: '#EFEEEB', border: '1px solid rgba(208,197,181,0.3)', color: '#4D463A' }}
              >
                <FileText className="w-3.5 h-3.5" style={{ color: '#735B28' }} />
                <span className="max-w-[120px] truncate">{att.fileName}</span>
                <button
                  type="button"
                  onClick={() => removeAttachment(att.id)}
                  className="p-0.5 rounded-full hover:bg-red-50"
                  style={{ color: '#7F7668' }}
                >
                  <X className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleInputSubmit}>
          <div
            className="rounded-full p-2 flex items-center gap-2"
            style={{
              backgroundColor: 'rgba(255,255,255,0.9)',
              backdropFilter: 'blur(12px)',
              WebkitBackdropFilter: 'blur(12px)',
              border: '1px solid rgba(208,197,181,0.1)',
              boxShadow: '0 25px 50px -12px rgba(0,0,0,0.15)',
            }}
          >
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isLoading}
              className="p-2 shrink-0 transition-colors disabled:opacity-40"
              style={{ color: '#4D463A' }}
              onMouseEnter={(e) => { e.currentTarget.style.color = '#735B28'; }}
              onMouseLeave={(e) => { e.currentTarget.style.color = '#4D463A'; }}
              aria-label="Attach file"
            >
              <Paperclip className="w-5 h-5" />
            </button>
            <button
              type="button"
              disabled={isLoading}
              className="p-2 shrink-0 transition-colors disabled:opacity-40"
              style={{ color: '#4D463A' }}
              onMouseEnter={(e) => { e.currentTarget.style.color = '#735B28'; }}
              onMouseLeave={(e) => { e.currentTarget.style.color = '#4D463A'; }}
              aria-label="Take photo"
            >
              <Camera className="w-5 h-5" />
            </button>
            <input
              type="text"
              placeholder="Ask anything..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              disabled={isLoading}
              className="flex-1 bg-transparent border-none focus:ring-0 focus:outline-none text-sm px-2 disabled:opacity-50"
              style={{ color: '#1B1C1A', fontFamily: "'Manrope', sans-serif", outline: 'none', boxShadow: 'none' }}
            />
            <button
              type="button"
              disabled={isLoading}
              className="p-2 shrink-0 transition-colors disabled:opacity-40"
              style={{ color: '#4D463A' }}
              onMouseEnter={(e) => { e.currentTarget.style.color = '#735B28'; }}
              onMouseLeave={(e) => { e.currentTarget.style.color = '#4D463A'; }}
              aria-label="Voice input"
            >
              <Mic className="w-5 h-5" />
            </button>
            <button
              type="submit"
              disabled={(!query.trim() && attachments.length === 0) || isLoading}
              className="w-10 h-10 shrink-0 rounded-full flex items-center justify-center text-white disabled:opacity-25 disabled:cursor-not-allowed active:scale-90 transition-all"
              style={{ backgroundColor: '#C8A96E', boxShadow: '0 4px 12px rgba(200,169,110,0.2)' }}
              aria-label="Send message"
            >
              {isLoading ? <Loader2 className="w-[18px] h-[18px] animate-spin" /> : <Send className="w-[18px] h-[18px]" />}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
