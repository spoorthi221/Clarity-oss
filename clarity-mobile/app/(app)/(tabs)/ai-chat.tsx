import React, { useState, useRef, useEffect } from 'react';
import { Alert, View, Text, StyleSheet, Pressable, ScrollView, KeyboardAvoidingView, Platform, Keyboard } from 'react-native';
import { useRouter, useLocalSearchParams } from 'expo-router';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { TrendingUp, FileText, BarChart3, Sparkles, Plus, History, MessageSquare, Trash2 } from 'lucide-react-native';
import Animated, { FadeIn, FadeInUp, FadeInDown, FadeOut, SlideInLeft, SlideOutLeft } from 'react-native-reanimated';
import * as Sentry from '@sentry/react-native';
import { trackEvent } from '@/src/utils/telemetry';
import { streamChat } from '@/src/api/chat-stream';
import { deleteChatSession } from '@/src/api/chat';
import { AppSkeleton, AppText, EmptyState } from '@/src/components/ui';
import { useAuthStore } from '@/src/state/auth-store';
import { MultimodalMessageItem } from '@/src/components/chat/MultimodalMessage';
import { MultimodalMessage } from '@/src/components/chat/types';
import { apiRequest } from '@/src/api/client';
import { API_URL } from '@/src/api/config';
import { EnhancedMessageInput } from '@/src/components/chat/EnhancedMessageInput';
import { useFileUpload } from '@/src/lib/hooks/useFileUpload';
import type { MediaAttachment } from '@/src/lib/multimodal-types';
import { colors, radii, spacing } from '@/src/theme/tokens';
import { fontFamilies } from '@/src/theme/typography';
import { dashboardPalette } from '@/src/theme/dashboard-palette';
import { PRESETS } from '@/src/animations';

const ACTION_CARDS = [
  {
    icon: TrendingUp,
    title: "Stock Analysis",
    subtitle: "Deep dive into any\nNSE/BSE stock",
    color: "#4A8268",
    bg: "rgba(74,130,104,0.1)",
    prompt: "Analyze HDFC Bank stock — fundamentals, insider activity, and outlook",
  },
  {
    icon: FileText,
    title: "Tax Planning",
    subtitle: "Optimize your tax\nsavings",
    color: "#BA552D",
    bg: "rgba(186,85,45,0.1)",
    prompt: "Help me plan my tax deductions under Section 80C, 80D, and 24(b)",
  },
  {
    icon: BarChart3,
    title: "Market Overview",
    subtitle: "Nifty, Sensex & sector\ntrends",
    color: "#C59B43",
    bg: "rgba(197,155,67,0.1)",
    prompt: "Give me today's market overview — Nifty, Sensex, top gainers and losers",
  },
  {
    icon: Sparkles,
    title: "Ask Anything",
    subtitle: "Financial queries,\nsimplified",
    color: "#7E5813",
    bg: "rgba(126,88,19,0.1)",
    prompt: "What are the best large-cap mutual funds for long-term SIP investment?",
  },
];

const QUICK_SUGGESTIONS = [
  "What's happening in the market today?",
  "Compare HDFC Bank vs ICICI Bank",
  "Best tax saving investments for FY 2025-26",
];

// Token-stream throttle. The /chat/stream endpoint emits LLM tokens at the
// model's native rate (often >40/sec). Patching setMessages on every token
// thrashes React + react-native-markdown-display's parser. 300ms gives the
// stream a "live typing" feel without re-parsing the whole markdown tree
// per token. On `done`, we flush the buffer immediately so the final text
// is never trailing the network by up to 300ms.
const TOKEN_FLUSH_INTERVAL_MS = 300;

// Shown between tools when the agent is still working but no specific tool
// is active (e.g. the LLM is synthesizing the next reasoning step). Must
// match the visual intent of backend's TOOL_STATUS_FALLBACK in
// backend/routes/chat.py — keeping the literal duplicated here is
// deliberate; the two values are conceptually distinct (chat-screen
// "between tools" vs backend "unmapped tool fallback") even though they
// happen to share text today.
const TOOL_STATUS_BETWEEN_LABEL = "Working on it…";

// Relative timestamp formatter used in the chat-history drawer. Matches
// the frontend's `timeAgo()` exactly so mobile and web tell the same
// story for the same session. Falls back to a short Indian-locale date
// for sessions older than 7 days. Accepts a Date so callers don't need
// to round-trip through new Date() at the call site.
function timeAgo(date: Date): string {
  const diff = Date.now() - date.getTime();
  const mins = Math.floor(diff / 60_000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return date.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export default function AIChatScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const user = useAuthStore((s: any) => s.user);

  const [messages, setMessages] = useState<MultimodalMessage[]>([]);
  const [query, setQuery] = useState('');
  const token = useAuthStore((s) => s.token);
  const { attachments, uploadProgress, addAttachment, removeAttachment, clearAttachments } = useFileUpload();
  const [isLoading, setIsLoading] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [chatHistory, setChatHistory] = useState<{ id: string, title: string, timestamp: Date }[]>([]);
  // Distinct from `isLoading` (chat-message in-flight) — gates the drawer's
  // skeleton vs empty-state vs list rendering. Initialized to true so the
  // first paint of the drawer (before loadHistory resolves) shows skeletons,
  // not "no past conversations yet" — that empty state is only correct
  // once we've actually heard back from the API.
  const [historyLoading, setHistoryLoading] = useState(true);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);

  const scrollViewRef = useRef<ScrollView>(null);
  // Kept in a ref so the initialMessage effect can call it without going stale
  const handleSubmitRef = useRef<(text: string) => Promise<void>>(async () => {});

  // Telemetry refs — reset at the top of every handleSubmit so each request
  // gets a fresh start time and max-index counter. Refs (not state) because
  // we never need a re-render when these change; they're read once on
  // request resolve/reject to build the telemetry payload.
  const requestStartedAtRef = useRef<number>(0);
  const typingIndicatorMaxIndexRef = useRef<number>(0);

  // Welcome only when there are no messages AND no fetch in flight — gating
  // on isLoading prevents the welcome screen from flashing briefly during a
  // session restore (between drawer click and messages populating).
  const showWelcome = messages.length === 0 && !isLoading;
  // Loading skeleton state — fires during session restore (clicked a history
  // entry, messages haven't returned yet). The send-message path has its own
  // optimistic bubble so it never reaches this branch.
  const showRestoreSkeleton = messages.length === 0 && isLoading;
  const firstName = user?.name?.split(" ")[0] || "Spoorthi";

  const scrollToBottom = () => {
    setTimeout(() => {
      scrollViewRef.current?.scrollToEnd({ animated: true });
    }, 100);
  };

  const loadHistory = async () => {
    setHistoryLoading(true);
    try {
      const data = await apiRequest<{ sessions: { id: string, title: string, updated_at: string }[] }>('/chat/sessions');
      if (data && data.sessions) {
        setChatHistory(data.sessions.map(s => ({
          id: s.id,
          title: s.title,
          timestamp: new Date(s.updated_at)
        })));
      }
    } catch(e) { console.error('Failed to load history', e); }
    finally { setHistoryLoading(false); }
  };

  const loadSession = async (id: string) => {
    setIsLoading(true);
    try {
      const data = await apiRequest<{ messages: { id: string, role: string, content: string, created_at: string }[] }>(`/chat/sessions/${id}/messages`);
      if (data && data.messages) {
        setMessages(data.messages.map(m => ({
          id: m.id,
          type: m.role === 'user' ? 'user' : 'ai',
          content: m.content,
          timestamp: new Date(m.created_at)
        })));
        setCurrentSessionId(id);
        setHistoryOpen(false);
      }
    } catch(e) {
      console.error('Failed to load session', e);
    } finally {
      setIsLoading(false);
    }
  };

  const startNewChat = () => {
    setMessages([]);
    setCurrentSessionId(null);
    setHistoryOpen(false);
  };

  // Delete a chat session with optimistic UI + rollback. UX rules:
  // 1. Confirmation prompt mirrors the vault-delete tone
  // 2. Local state updates first so the row vanishes immediately
  // 3. If the deleted session is the currently-active one, fall back
  //    to the next-most-recent session OR start a fresh chat
  // 4. On API failure, restore the deleted item to the list (DON'T
  //    swap back to it as the active session — user already saw it
  //    "deleted", silently re-opening would feel broken)
  const handleDeleteSession = (sessionId: string) => {
    Alert.alert(
      "Delete chat?",
      "This conversation will be permanently removed.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Delete",
          style: "destructive",
          onPress: () => {
            void (async () => {
              const prev = chatHistory;
              const wasActive = currentSessionId === sessionId;
              const remaining = prev.filter((s) => s.id !== sessionId);

              setChatHistory(remaining);

              // Active-session fallback (per the user's spec): swap to the
              // next most recent or, failing that, a fresh empty chat.
              // chatHistory comes from the backend ordered by updated_at
              // desc, so remaining[0] is the next-most-recent.
              if (wasActive) {
                if (remaining.length > 0) {
                  void loadSession(remaining[0].id);
                } else {
                  startNewChat();
                }
              }

              try {
                await deleteChatSession(sessionId);
              } catch {
                // Rollback the list. Don't auto-restore the active
                // switch — user already saw the deletion intent.
                setChatHistory(prev);
                Alert.alert(
                  "Couldn't delete",
                  "Please try again.",
                );
              }
            })();
          },
        },
      ],
    );
  };

  const { initialMessage, initialQuery } = useLocalSearchParams<{
    initialMessage?: string;
    initialQuery?: string;
  }>();

  useEffect(() => {
    loadHistory();
  }, []);

  // Pre-fill the composer (without auto-submitting) when a caller passes
  // `initialQuery` — used by the document-detail "Ask Clarity AI" action so
  // the user can review the suggested question before sending.
  useEffect(() => {
    if (initialQuery && typeof initialQuery === "string" && initialQuery.trim()) {
      setQuery(initialQuery);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);


  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSubmit = async (messageText: string, pending: MediaAttachment[] = []) => {
    const trimmed = messageText.trim();
    if (!trimmed && pending.length === 0) return;
    if (isLoading) return;

    Keyboard.dismiss();

    const userMessage: MultimodalMessage = {
      id: Date.now().toString(),
      type: 'user',
      content: trimmed,
      timestamp: new Date(),
      attachments: pending.length > 0 ? pending : undefined,
      // Mark for entrance animation — `handleSubmit` is the *only* path
      // that should trigger the slide-in. `loadSession` deliberately
      // omits this flag so historical messages mount silently.
      animateEntrance: true,
    };

    const aiMessageId = `${Date.now()}-ai`;
    setMessages((prev) => [
      ...prev,
      userMessage,
      {
        id: aiMessageId,
        type: 'ai',
        content: '',
        timestamp: new Date(),
        animateEntrance: true,
      },
    ]);

    setQuery('');
    clearAttachments();
    setIsLoading(true);

    // Reset per-request telemetry counters BEFORE firing the started event
    // so a stale max-index from a prior request can't bleed into this one.
    requestStartedAtRef.current = Date.now();
    typingIndicatorMaxIndexRef.current = 0;

    const telemetrySource: 'text' | 'multimodal' = pending.length > 0 ? 'multimodal' : 'text';

    trackEvent('chat_request_started', {
      source: telemetrySource,
      has_attachments: pending.length > 0,
      attachment_count: pending.length,
      message_length: trimmed.length,
      is_new_session: !currentSessionId,
    });

    // Per-request accumulators. These survive both the multimodal (POST→JSON)
    // and text (SSE) branches so the completion telemetry below can fire
    // from a single shared block.
    let accumulatedContent = '';
    let receivedSessionId: string | undefined;
    let toolCount = 0;

    try {
      if (pending.length > 0) {
        // ── Multimodal path — POST → JSON, unchanged. /chat/multimodal has
        //    no streaming variant today (separate ticket); these requests
        //    fall through to the canned typing-indicator rotation while
        //    waiting for the response.
        const form = new FormData();
        form.append('message', trimmed);
        if (currentSessionId) form.append('session_id', currentSessionId);
        if (user?.id) form.append('user_id', user.id);
        for (const att of pending) {
          // RN form-data file shape: { uri, name, type }
          form.append('files', {
            uri: att.uri,
            name: att.fileName,
            type: att.mimeType,
          } as any);
        }
        const resp = await fetch(`${API_URL}/chat/multimodal`, {
          method: 'POST',
          headers: {
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
            ...(user?.id ? { 'X-User-Id': user.id } : {}),
          },
          body: form,
        });
        if (!resp.ok) {
          const text = await resp.text();
          throw new Error(text || `Upload failed (${resp.status})`);
        }
        const response = await resp.json();
        accumulatedContent = response?.response || "I received your message. (Streaming emulation)";
        receivedSessionId = response?.session_id;
        setMessages((prev) =>
          prev.map((m) =>
            m.id === aiMessageId ? { ...m, content: accumulatedContent } : m
          )
        );
      } else {
        // ── Text path — SSE streaming via /chat/stream. Tokens patch into
        //    the bubble at TOKEN_FLUSH_INTERVAL_MS; tool_status events
        //    drive the live typing indicator label.
        let pendingTokens = '';
        let flushTimer: ReturnType<typeof setTimeout> | null = null;

        // Closure-captures `accumulatedContent` via the outer `let` — the
        // reassignment inside flushContent is the source of truth for
        // both the bubble's rendered text and the response_length metric.
        const flushContent = () => {
          if (!pendingTokens) return;
          accumulatedContent += pendingTokens;
          pendingTokens = '';
          setMessages((prev) =>
            prev.map((m) =>
              m.id === aiMessageId ? { ...m, content: accumulatedContent } : m
            )
          );
        };

        const scheduleFlush = () => {
          if (flushTimer != null) return;
          flushTimer = setTimeout(() => {
            flushTimer = null;
            flushContent();
          }, TOKEN_FLUSH_INTERVAL_MS);
        };

        try {
          for await (const ev of streamChat({
            message: trimmed,
            session_id: currentSessionId || undefined,
            user_id: user?.id,
          })) {
            switch (ev.type) {
              case 'token':
                if (ev.content) {
                  pendingTokens += ev.content;
                  scheduleFlush();
                }
                break;
              case 'tool_status':
                // New tool started — show its label, freeze rotation.
                // Counted here (not on tool_end) so a tool that errors
                // before tool_end still registers as "user saw this".
                toolCount += 1;
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === aiMessageId ? { ...m, currentToolLabel: ev.label } : m
                  )
                );
                break;
              case 'tool_end':
                // Tool finished — drop to the "between tools" label until
                // either the next tool fires or the response arrives.
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === aiMessageId ? { ...m, currentToolLabel: TOOL_STATUS_BETWEEN_LABEL } : m
                  )
                );
                break;
              case 'replace':
                // Output guardrails rewrote the response — swap content
                // entirely, drop any in-flight token buffer.
                accumulatedContent = ev.content;
                pendingTokens = '';
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === aiMessageId ? { ...m, content: accumulatedContent } : m
                  )
                );
                break;
              case 'done':
                // Final flush — never let tokens trail the network by up
                // to TOKEN_FLUSH_INTERVAL_MS at end-of-stream.
                if (flushTimer != null) {
                  clearTimeout(flushTimer);
                  flushTimer = null;
                }
                flushContent();
                receivedSessionId = ev.session_id;
                // Defensive — if the backend's full_response disagrees
                // with what we accumulated (shouldn't happen, but cheap
                // to guard), trust the backend.
                if (ev.full_response && accumulatedContent !== ev.full_response) {
                  accumulatedContent = ev.full_response;
                  setMessages((prev) =>
                    prev.map((m) =>
                      m.id === aiMessageId ? { ...m, content: accumulatedContent } : m
                    )
                  );
                }
                break;
              case 'error':
                // Backend-emitted error event — surface as exception so
                // the outer catch fires the standard error UX path.
                throw new Error(typeof ev.content === 'string' ? ev.content : 'Stream error');
              // Ignored intentionally: vault_action (no mobile consumer
              // yet), retry (informational), image (no mobile consumer).
              // The default case is a no-op — adding a `default: break`
              // would just inflate the diff.
            }
          }
        } finally {
          // Clean up the throttle timer if we exit the loop early (error
          // thrown, AbortError, etc.). The outer try's catch fires after.
          if (flushTimer != null) {
            clearTimeout(flushTimer);
          }
        }
      }

      if (receivedSessionId && !currentSessionId) {
         setCurrentSessionId(receivedSessionId);
      }

      trackEvent('chat_request_completed', {
        source: telemetrySource,
        duration_ms: Date.now() - requestStartedAtRef.current,
        typing_indicator_max_index: typingIndicatorMaxIndexRef.current,
        response_length: accumulatedContent.length,
        has_session_id: Boolean(receivedSessionId || currentSessionId),
        tool_count: toolCount,
      });

      if (receivedSessionId && !currentSessionId) {
         loadHistory();
      }

    } catch (err) {
      const msg = err instanceof Error ? err.message : "Chat failed";
      const errorClass = err instanceof Error ? (err.name || 'Error') : 'Unknown';
      // User-facing copy stays generic per the approved Phase 0 table.
      // The raw `msg` flows through the message's `error` field so
      // MultimodalMessageItem's ErrorBox can show it in dev / log it to
      // Sentry, but it never lands in the visible bubble content.
      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiMessageId
            ? {
                ...m,
                content: "Message couldn't be sent. Check your connection and tap to retry.",
                error: msg,
              }
            : m
        )
      );

      // Telemetry: failed event uses error_class (never the raw message)
      // to avoid leaking backend implementation detail. Sentry breadcrumb
      // is paired here so a subsequent captureException downstream gets
      // the chat context attached automatically.
      trackEvent('chat_request_failed', {
        source: telemetrySource,
        duration_ms: Date.now() - requestStartedAtRef.current,
        typing_indicator_max_index: typingIndicatorMaxIndexRef.current,
        error_class: errorClass,
        // Captures partial progress when the stream errored after some
        // tools fired. Multimodal path always reports 0 (no streaming
        // signal until /chat/multimodal/stream ships).
        tool_count: toolCount,
      });
      Sentry.addBreadcrumb({
        category: 'chat',
        message: 'chat_request_failed',
        level: 'error',
        data: {
          source: telemetrySource,
          duration_ms: Date.now() - requestStartedAtRef.current,
          error_class: errorClass,
          tool_count: toolCount,
        },
      });
    } finally {
      setIsLoading(false);
    }
  };

  // Keep the ref in sync so the initialMessage effect always calls the latest version
  handleSubmitRef.current = handleSubmit;

  // Retry handler for a failed AI bubble. Looks up the user message that
  // produced the failure (the message immediately before the failed AI
  // bubble), removes both messages from state, and re-fires handleSubmit
  // with the original content + attachments. Wired in via the
  // MultimodalMessageItem `onRetry` prop, which makes the failed bubble
  // tappable per its visible "tap to retry" copy.
  //
  // Note: attachment retries depend on the original local file:// URIs
  // still being valid for the app session. RN preserves these for the
  // session's lifetime, so retries within a session work; cross-session
  // retries (i.e., after app restart) wouldn't, but that's also when
  // the message wouldn't exist in state to retry against.
  const retryMessage = (failedAiMessageId: string) => {
    if (isLoading) return;
    const failedIndex = messages.findIndex((m) => m.id === failedAiMessageId);
    if (failedIndex < 1) return;
    const userMsg = messages[failedIndex - 1];
    if (userMsg?.type !== 'user') return;

    // Drop the failed user+AI pair; handleSubmit will re-add a fresh pair.
    setMessages((prev) => prev.slice(0, failedIndex - 1));
    void handleSubmit(userMsg.content, userMsg.attachments ?? []);
  };

  // Auto-submit the initialMessage param from Morning Brief "Ask" button — runs once on mount
  useEffect(() => {
    if (initialMessage && typeof initialMessage === 'string' && initialMessage.trim()) {
      void handleSubmitRef.current(initialMessage.trim());
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>

      {/* Header */}
      <Animated.View
        style={styles.header}
        entering={FadeInUp.duration(PRESETS.screenEntrance.duration).easing(PRESETS.screenEntrance.easing)}
      >
        <View style={styles.headerLeft}>
          <Text style={styles.headerTitle}>Clarity AI</Text>
          <View style={styles.headerDot} />
        </View>
        <View style={styles.headerRight}>
          <Pressable
            onPress={startNewChat}
            style={({pressed}) => [styles.iconBtn, { opacity: pressed ? 0.7 : 1 }]}
            accessibilityRole="button"
            accessibilityLabel="Start new chat"
          >
            <Plus color={dashboardPalette.primary} size={24} />
          </Pressable>
          <Pressable onPress={() => setHistoryOpen(true)} style={({pressed}) => [styles.iconBtn, { opacity: pressed ? 0.7 : 1 }]}>
            <History color={dashboardPalette.primary} size={24} />
          </Pressable>
        </View>
      </Animated.View>

      <KeyboardAvoidingView
        style={styles.keyboardAvoid}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
      >
        <ScrollView
          ref={scrollViewRef}
          style={styles.scrollArea}
          contentContainerStyle={[
            styles.scrollContent,
            showWelcome && { flexGrow: 1 }
          ]}
        >
          {showRestoreSkeleton ? (
            <View
              style={styles.restoreSkeleton}
              accessible
              accessibilityLabel="Loading conversation"
              accessibilityState={{ busy: true }}
            >
              <AppSkeleton
                width="80%"
                height={60}
                borderRadius={radii.lg}
                style={styles.skeletonRight}
              />
              <AppSkeleton
                width="90%"
                height={80}
                borderRadius={radii.lg}
                style={styles.skeletonLeft}
              />
              <AppSkeleton
                width="70%"
                height={50}
                borderRadius={radii.lg}
                style={styles.skeletonRight}
              />
            </View>
          ) : showWelcome ? (
            <Animated.View
              entering={FadeInUp.duration(PRESETS.contentEntrance.duration).easing(PRESETS.contentEntrance.easing)}
              style={styles.welcomeContainer}
            >
              <View style={styles.welcomeTitleBlock}>
                <Sparkles
                  size={40}
                  color={colors.primary}
                  accessibilityElementsHidden
                  importantForAccessibility="no"
                />
                <Text style={styles.welcomeTitle}>Hello, {firstName}</Text>
                <AppText style={styles.welcomeSubtitle}>What would you like to explore today?</AppText>
              </View>

              <View style={styles.actionGrid}>
                {ACTION_CARDS.map((card, idx) => {
                  const Icon = card.icon;
                  return (
                    <Animated.View
                      key={idx}
                      entering={FadeInUp.delay(PRESETS.stagger.itemDelay * (idx + 1)).duration(PRESETS.contentEntrance.duration).easing(PRESETS.contentEntrance.easing)}
                      style={styles.actionCardWrap}
                    >
                      <Pressable
                        style={({pressed}) => [styles.actionCard, { transform: [{ scale: pressed ? 0.98 : 1 }] }]}
                        onPress={() => handleSubmit(card.prompt)}
                      >
                        <View style={[styles.actionIconWrap, { backgroundColor: card.bg }]}>
                          <Icon size={20} color={card.color} />
                        </View>
                        <Text style={styles.actionCardTitle}>{card.title}</Text>
                        <Text style={styles.actionCardSub}>{card.subtitle}</Text>
                      </Pressable>
                    </Animated.View>
                  );
                })}
              </View>

              <Animated.View
                entering={FadeInUp.delay(PRESETS.stagger.itemDelay * 5).duration(PRESETS.contentEntrance.duration).easing(PRESETS.contentEntrance.easing)}
                style={styles.suggestionsBlock}
              >
                <Text style={styles.suggestionsTitle}>TRY ASKING</Text>
                <View style={styles.suggestionsWrap}>
                  {QUICK_SUGGESTIONS.map((sug, idx) => (
                    <Pressable
                      key={idx}
                      style={styles.suggestionPill}
                      onPress={() => handleSubmit(sug)}
                    >
                      <Text style={styles.suggestionText}>{sug}</Text>
                    </Pressable>
                  ))}
                </View>
              </Animated.View>
            </Animated.View>

          ) : (
            <View style={styles.messagesContainer}>
              {messages.map((m, idx) => {
                // Wire onIndexChange ONLY to the in-flight AI bubble — the
                // most recent AI message while we're still loading. Older
                // bubbles' typing indicators have already unmounted, so the
                // callback would never fire for them anyway, but skipping
                // the prop keeps intent obvious in DevTools and avoids
                // creating closures that won't be used.
                const isInFlightAi =
                  isLoading &&
                  m.type === 'ai' &&
                  !m.content &&
                  idx === messages.length - 1;
                return (
                  <MultimodalMessageItem
                    key={m.id}
                    message={m}
                    onRetry={m.type === 'ai' && m.error ? () => retryMessage(m.id) : undefined}
                    onIndexChange={
                      isInFlightAi
                        ? (i) => {
                            typingIndicatorMaxIndexRef.current = Math.max(
                              typingIndicatorMaxIndexRef.current,
                              i,
                            );
                          }
                        : undefined
                    }
                  />
                );
              })}
            </View>
          )}
        </ScrollView>

        {/* Input Area */}
        <Animated.View entering={FadeInDown.duration(PRESETS.contentEntrance.duration).easing(PRESETS.contentEntrance.easing)}>
          <EnhancedMessageInput
            value={query}
            onChange={setQuery}
            onSubmit={(text, atts) => void handleSubmit(text, atts)}
            isLoading={isLoading}
            attachments={attachments}
            uploadProgress={uploadProgress}
            onRemoveAttachment={removeAttachment}
            onAddAttachment={addAttachment}
            bottomInset={Math.max(insets.bottom, 12)}
          />
        </Animated.View>
      </KeyboardAvoidingView>

      {/* History Drawer Overlay */}
      {historyOpen && (
        <>
          <Pressable
            style={[StyleSheet.absoluteFill, { backgroundColor: 'rgba(28,25,23,0.12)', zIndex: 100 }]}
            onPress={() => setHistoryOpen(false)}
          />
          <Animated.View
            entering={SlideInLeft.duration(PRESETS.screenEntrance.duration).easing(PRESETS.screenEntrance.easing)}
            exiting={SlideOutLeft.duration(PRESETS.screenEntrance.duration).easing(PRESETS.screenEntrance.easing)}
            style={[styles.historyDrawer, { paddingTop: insets.top }]}
          >
            <View style={styles.drawerHeader}>
              <View style={{ flexDirection: 'row', alignItems: 'center' }}>
                <History color={dashboardPalette.gold} size={20} />
                <Text style={styles.drawerTitle}>Chat History</Text>
              </View>
              <Pressable onPress={startNewChat} style={styles.newChatBtnDrawer}>
                <Plus size={16} color={colors.inverseText} />
                <AppText style={{ color: colors.inverseText, fontSize: 13, fontWeight: '600' }}>New</AppText>
              </Pressable>
            </View>
            <ScrollView style={{ flex: 1 }} contentContainerStyle={{ padding: 16 }}>
              {historyLoading ? (
                // Skeleton rows match the real session item's two-line
                // structure (title + timestamp). 3 rows fills the upper
                // drawer area without dominating it; loadHistory typically
                // resolves in <500ms so this is a brief intentional state,
                // not a long stare. accessibilityLabel + busy state lets
                // VoiceOver/TalkBack announce the load instead of swiping
                // past empty rectangles.
                <View
                  accessible
                  accessibilityLabel="Loading chat history"
                  accessibilityState={{ busy: true }}
                >
                  {[0, 1, 2].map((i) => (
                    // Override historyItem's `flexDirection: 'row'` (added
                    // in G.4 for the title/delete sibling layout) — skeletons
                    // are stacked title-above-timestamp, so column direction
                    // is correct here.
                    <View
                      key={`history-skel-${i}`}
                      style={[styles.historyItem, { flexDirection: 'column', alignItems: 'flex-start' }]}
                    >
                      <AppSkeleton
                        width="70%"
                        height={14}
                        borderRadius={radii.sm}
                        style={{ marginBottom: 6 }}
                      />
                      <AppSkeleton
                        width="30%"
                        height={10}
                        borderRadius={radii.sm}
                      />
                    </View>
                  ))}
                </View>
              ) : chatHistory.length === 0 ? (
                <EmptyState
                  compact
                  icon={MessageSquare}
                  title="No past conversations yet"
                  subtitle="Start chatting to build your history"
                  actionLabel="Start a chat"
                  onAction={startNewChat}
                />
              ) : (
                chatHistory.map(session => {
                  const isActive = session.id === currentSessionId;
                  // Row container is an Animated.View so each session can
                  // FadeIn on first mount (initial list render after the
                  // skeleton clears, or when a fresh session is appended)
                  // and FadeOut on unmount (optimistic delete from G.4).
                  // Siblings inside (the selection-area Pressable + delete
                  // Pressable) each capture their own touches independently
                  // — avoids RN's nested-Pressable ambiguity where a tap
                  // on the trash could also fire the row's onPress.
                  return (
                    <Animated.View
                      key={session.id}
                      entering={FadeIn.duration(160)}
                      exiting={FadeOut.duration(160)}
                      style={[styles.historyItem, isActive && styles.historyItemActive]}
                    >
                      <Pressable
                        style={styles.historyItemContent}
                        onPress={() => loadSession(session.id)}
                        accessibilityRole="button"
                        accessibilityState={{ selected: isActive }}
                        accessibilityLabel={isActive ? `${session.title}, currently open` : session.title}
                      >
                        <AppText
                          style={[styles.historyItemTitle, isActive && styles.historyItemTitleActive]}
                          numberOfLines={1}
                        >
                          {session.title}
                        </AppText>
                        <AppText style={styles.historyItemDate}>
                          {timeAgo(session.timestamp)}
                        </AppText>
                      </Pressable>
                      <Pressable
                        onPress={() => handleDeleteSession(session.id)}
                        style={({ pressed }) => [
                          styles.historyItemDeleteBtn,
                          pressed && styles.historyItemDeleteBtnPressed,
                        ]}
                        hitSlop={8}
                        accessibilityRole="button"
                        accessibilityLabel={`Delete chat: ${session.title}`}
                        accessibilityHint="Permanently removes this conversation"
                      >
                        <Trash2
                          size={16}
                          color={colors.mutedForeground}
                          // Quiet at rest, full-opacity on press for tactile
                          // feedback. Always visible (no hover state on
                          // touch); 0.4 keeps it from competing with the
                          // session title for visual attention.
                          opacity={0.4}
                        />
                      </Pressable>
                    </Animated.View>
                  );
                })
              )}
            </ScrollView>
          </Animated.View>
        </>
      )}

    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
  },
  header: {
    paddingHorizontal: 24,
    paddingVertical: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.background,
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    flex: 1,
  },
  headerRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 16,
  },
  iconBtn: {
    padding: 4,
  },
  headerTitle: {
    fontFamily: fontFamilies.displaySemi,
    fontSize: 24,
    color: '#0A0B11',
    fontWeight: '600',
    fontStyle: 'italic',
  },
  headerDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#4A8268',
    marginLeft: 4,
    marginTop: 4,
  },
  keyboardAvoid: {
    flex: 1,
  },
  scrollArea: {
    flex: 1,
  },
  scrollContent: {
    paddingHorizontal: 20,
    paddingTop: 8,
    // Add extra padding so scroll goes above floating input (input height + safe area)
    paddingBottom: 120,
  },
  welcomeContainer: {
    alignSelf: 'center',
    width: '100%',
    maxWidth: 600,
    marginTop: 32,
  },
  restoreSkeleton: {
    paddingTop: spacing.lg,
    gap: spacing.md,
  },
  skeletonLeft: {
    alignSelf: 'flex-start',
  },
  skeletonRight: {
    alignSelf: 'flex-end',
  },
  welcomeTitleBlock: {
    alignItems: 'center',
    marginBottom: 32,
  },
  welcomeTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 32,
    fontWeight: '700',
    color: '#0A0B11',
  },
  welcomeSubtitle: {
    fontSize: 16,
    color: '#34526B',
    marginTop: 8,
    textAlign: 'center',
  },
  actionGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    gap: 12,
  },
  actionCardWrap: {
    width: '48%',
    marginBottom: 12,
  },
  actionCard: {
    width: '100%',
    backgroundColor: colors.card,
    borderRadius: 24,
    padding: 20,
    shadowColor: 'rgba(0,0,0,0.02)',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 1,
    shadowRadius: 10,
    elevation: 2,
    height: 180,
    justifyContent: 'center',
  },
  actionIconWrap: {
    width: 44,
    height: 44,
    borderRadius: 22,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 16,
  },
  actionCardTitle: {
    color: '#0A0B11',
    fontWeight: '600',
    fontSize: 15,
    marginBottom: 6,
    fontFamily: fontFamilies.sansSemi,
  },
  actionCardSub: {
    color: '#4D463A',
    fontSize: 13,
    lineHeight: 18,
    fontFamily: fontFamilies.sansRegular,
  },
  suggestionsBlock: {
    marginTop: 24,
  },
  suggestionsTitle: {
    fontSize: 13,
    fontWeight: '600',
    color: '#0A0B11',
    letterSpacing: 1,
    marginBottom: 16,
  },
  suggestionsWrap: {
    flexDirection: 'column',
    gap: 12,
  },
  suggestionPill: {
    backgroundColor: colors.card,
    borderColor: 'rgba(208,197,181,0.3)',
    borderWidth: 1,
    borderRadius: 24,
    paddingHorizontal: 16,
    paddingVertical: 14,
    alignSelf: 'flex-start',
    shadowColor: 'rgba(0,0,0,0.01)',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 1,
    shadowRadius: 4,
    elevation: 1,
  },
  suggestionText: {
    fontSize: 14,
    color: '#0A0B11',
    fontFamily: fontFamilies.sansRegular,
  },
  messagesContainer: {
    paddingBottom: 20,
  },
  historyDrawer: {
    position: 'absolute',
    top: 0,
    bottom: 0,
    left: 0,
    width: 300,
    backgroundColor: colors.card,
    borderRightWidth: 1,
    borderRightColor: colors.border,
    zIndex: 101,
  },
  drawerHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  drawerTitle: {
    fontFamily: fontFamilies.displaySemi,
    fontSize: 18,
    fontWeight: '600',
    color: colors.foreground,
    marginLeft: 8,
  },
  newChatBtnDrawer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: dashboardPalette.gold,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 99,
    gap: 4,
  },
  emptyHistory: {
    paddingVertical: 40,
    alignItems: 'center',
  },
  historyItem: {
    paddingVertical: 12,
    paddingHorizontal: 8,
    borderBottomWidth: 1,
    borderBottomColor: colors.surface1,
    // Row layout — content area on the left flexes to fill, delete
    // button parks on the right at fixed size.
    flexDirection: 'row',
    alignItems: 'center',
  },
  // Selection target inside the row — wraps title + timestamp.
  // `flex: 1` lets it absorb all remaining horizontal space so taps
  // anywhere in the title/timestamp region register as "select session"
  // without overlapping the trash button's touch zone.
  historyItemContent: {
    flex: 1,
    paddingRight: 8,
  },
  // Trash button at fixed 32×32 — meets the 32pt minimum touch-target
  // floor (boosted to 48pt effective with hitSlop:8). Visually quiet
  // via Trash2's `opacity={0.4}` set inline so the icon doesn't
  // compete with session titles.
  historyItemDeleteBtn: {
    width: 32,
    height: 32,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radii.sm,
  },
  historyItemDeleteBtnPressed: {
    backgroundColor: colors.errorMuted,
  },
  // Visual treatment for the currently-open conversation in the drawer.
  // Tinted background (primaryTint08 — the canonical 8% gold overlay) plus
  // a 3px gold left rail. Stays inside the existing 8px horizontal padding
  // by using border instead of margin so item heights stay uniform.
  historyItemActive: {
    backgroundColor: colors.primaryTint08,
    borderLeftWidth: 3,
    borderLeftColor: colors.primary,
    paddingLeft: 5, // 8 - 3 to keep the title's text origin aligned
  },
  historyItemTitle: {
    color: colors.foreground,
    fontSize: 14,
    fontWeight: '500',
    marginBottom: 4,
  },
  historyItemTitleActive: {
    color: colors.primary,
    fontWeight: '700',
  },
  historyItemDate: {
    color: colors.soft,
    fontSize: 12,
  }
});
