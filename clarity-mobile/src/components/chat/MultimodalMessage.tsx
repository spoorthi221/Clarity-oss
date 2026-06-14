import React, { useEffect, useState } from "react";
import { AppState, type AppStateStatus, Pressable, StyleSheet, View, useWindowDimensions } from "react-native";
import Animated, {
  Easing,
  FadeInUp,
  useAnimatedStyle,
  useSharedValue,
  withDelay,
  withRepeat,
  withSequence,
  withTiming,
} from "react-native-reanimated";

import { AppText } from "@/src/components/ui/AppText";
import { MediaPreview } from "@/src/components/chat/MediaPreview";
import { renderWithWidgets } from "@/src/components/chat/ChatWidgets";
import type { MultimodalMessage } from "@/src/components/chat/types";
import { colors, shadows } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS } from "@/src/animations";

// The AI chat ScrollView has horizontal padding of 20 on each side; the bubble
// then caps at 85% of that remaining width. Computing in pixels (not %) makes
// the cap hard instead of advisory — RN's percentage maxWidth on a flex child
// is permissive against intrinsic-width content (wide code blocks, tables).
const SCROLL_HPADDING = 20;
// Bubble caps at 80% of the available scroll-area width — matches the
// frontend's `max-w-[80%]` (web ChatWidgets) for cross-platform parity.
// Was 0.85 previously; tightening to 0.80 gives a few extra pt of
// whitespace on the opposite side of the bubble, which reads as
// chat-app convention rather than near-edge-to-edge data.
const BUBBLE_RATIO = 0.80;
// Width threshold below which we drop bubble padding from 20/14 to 16/12.
// 380pt covers iPhone SE (375pt). All current iPhones from 14 onward are
// ≥390pt and stay on the standard padding. The 4pt H / 2pt V reduction
// gives small-screen users ~30 extra pt of content width per bubble.
const COMPACT_BREAKPOINT_PT = 380;

// Cap for screen-reader bubble labels. Long messages hit selectable text
// for the full content; the label is just an "at-a-glance" identifier.
const A11Y_CONTENT_TRUNCATE = 100;

function truncateForA11y(text: string): string {
  return text.length > A11Y_CONTENT_TRUNCATE
    ? `${text.slice(0, A11Y_CONTENT_TRUNCATE)}…`
    : text;
}

// User bubble label: "You said: <content>" when text exists; falls back
// to "You sent N attachment(s)" when the message is attachments-only.
// Returns undefined for the empty-and-no-attachments case so the parent
// View skips marking itself accessible (avoids an empty announcement).
function buildUserA11yLabel(message: MultimodalMessage): string | undefined {
  if (message.content) {
    return `You said: ${truncateForA11y(message.content)}`;
  }
  const count = message.attachments?.length ?? 0;
  if (count > 0) {
    return `You sent ${count} attachment${count === 1 ? "" : "s"}`;
  }
  return undefined;
}

// AI bubble label: only set when content has arrived. While empty,
// TypingIndicator's own accessible/live region handles announcement.
function buildAIA11yLabel(message: MultimodalMessage): string | undefined {
  if (!message.content) return undefined;
  return `Clarity AI said: ${truncateForA11y(message.content)}`;
}
// Hard ceiling to keep bubble width comfortable on tablets (iPad mini and up).
// Without this cap, an iPad in portrait gives the ratio formula ~611pt of bubble
// width — well past the ~70-character readable line length for a fintech data app.
// 520pt keeps lines around 60–65 chars at the current 14pt body type, which
// reads as a focused data surface rather than a stretched-thin chat thread.
const BUBBLE_MAX_ABSOLUTE = 520;

// Rotating typing-indicator strings. Order is intentional (not random) so a
// returning user sees the same progression each request — predictable rhythm.
// At the 2000ms cadence below, a typical 10–25s reply cycles 5–12 messages.
const TYPING_MESSAGES = [
  "Analysing your documents",
  "Cross-referencing your data",
  "Preparing your response",
  "Reviewing relevant sections",
  "Calculating your numbers",
  "Checking your vault",
  "Summarising the details",
  "Connecting the dots",
  "Almost there",
] as const;

// 2000ms hold per message; 200ms each for fade-out and fade-in (400ms total
// crossfade). Keeps the new text fully visible for ~1600ms before the next
// swap, which reads as deliberate rather than restless.
const TYPING_ROTATE_INTERVAL_MS = 2000;
const TYPING_FADE_DURATION_MS = 200;

type MultimodalMessageProps = {
  message: MultimodalMessage;
  // Called when a failed AI bubble is tapped. Only meaningful when
  // `message.type === "ai"` AND `message.error` is set — the bubble
  // becomes a Pressable in that case. Parent (chat screen) is responsible
  // for replaying the user's original submission.
  onRetry?: () => void;
  // Telemetry hook — fires when the in-flight bubble's typing indicator
  // advances to a new rotating message. Chat screen tracks the highest
  // value seen and includes it in the chat_request_completed/failed event
  // so we can correlate response latency with what the user actually saw.
  // Optional: only the in-flight AI bubble passes this; older bubbles
  // skip it (their typing indicator already unmounted).
  onIndexChange?: (index: number) => void;
};

export function MultimodalMessageItem({ message, onRetry, onIndexChange }: MultimodalMessageProps) {
  const isUser = message.type === "user";
  const { width } = useWindowDimensions();
  // Take the tighter of the ratio-based width and the absolute ceiling so
  // phones still get the proportional bubble (smaller than full width) while
  // tablets stop scaling once readability degrades past ~520pt.
  const maxBubbleWidth = Math.min(
    Math.floor((width - SCROLL_HPADDING * 2) * BUBBLE_RATIO),
    BUBBLE_MAX_ABSOLUTE,
  );
  // Compact layout for small phones (iPhone SE class). Computed once per
  // render and passed down so children don't each call useWindowDimensions.
  const isCompact = width < COMPACT_BREAKPOINT_PT;
  return (
    <Animated.View
      style={[styles.row, isUser ? styles.rowEnd : styles.rowStart, isCompact && styles.rowCompact]}
      // Entrance animation only fires for messages appended in the
      // current session via handleSubmit (which sets animateEntrance:
      // true on the optimistic message). loadSession-loaded historical
      // messages omit the flag and mount silently — prevents a slot-
      // machine cascade on session restore. Reanimated's `entering`
      // prop is opacity+translateY (cheap, no layout reflow), so it
      // doesn't fight KeyboardAvoidingView on iOS.
      entering={
        message.animateEntrance
          ? FadeInUp.duration(PRESETS.contentEntrance.duration).easing(
              PRESETS.contentEntrance.easing,
            )
          : undefined
      }
    >
      <View style={[styles.bubbleMax, { maxWidth: maxBubbleWidth }]}>
        {isUser ? (
          <UserBubble message={message} isCompact={isCompact} />
        ) : (
          <AIBubble
            message={message}
            onRetry={onRetry}
            onIndexChange={onIndexChange}
            isCompact={isCompact}
          />
        )}
      </View>
    </Animated.View>
  );
}

function UserBubble({ message, isCompact }: { message: MultimodalMessage; isCompact?: boolean }) {
  // Build a screen-reader label for the bubble. Truncates long messages
  // so VoiceOver / TalkBack don't read 1000-character novels — selectable
  // text from 3.1 covers the full-content copy use case. Attachments-only
  // messages (no text) get an adapted label so the bubble still announces
  // meaningfully instead of "You said: " with nothing after.
  const a11yLabel = buildUserA11yLabel(message);
  return (
    <View
      style={[styles.userBubble, isCompact && styles.userBubbleCompact]}
      accessible={Boolean(a11yLabel)}
      accessibilityRole={a11yLabel ? "text" : undefined}
      accessibilityLabel={a11yLabel}
    >
      {message.content ? (
        // selectable enables the native long-press → copy/select-all menu
        // on iOS and Android. Standard messaging-app convention; no
        // behavior change for taps. Inherited by the underlying RN <Text>.
        <AppText style={styles.userText} selectable>{message.content}</AppText>
      ) : null}

      {message.attachments && message.attachments.length > 0 ? (
        <View style={[styles.attachmentStack, message.content ? { marginTop: 12 } : null]}>
          {message.attachments.map((att) => (
            <View key={att.id} style={styles.attachmentCell}>
              <MediaPreview attachment={att} />
            </View>
          ))}
        </View>
      ) : null}

      {message.isUploading ? (
        <View style={styles.uploadingRow}>
          <Spinner />
          <AppText style={styles.uploadingText}>
            Uploading... {message.uploadProgress ?? 0}%
          </AppText>
        </View>
      ) : null}
    </View>
  );
}

function AIBubble({
  message,
  onRetry,
  onIndexChange,
  isCompact,
}: {
  message: MultimodalMessage;
  onRetry?: () => void;
  onIndexChange?: (index: number) => void;
  isCompact?: boolean;
}) {
  // Only mark the bubble accessible when content has arrived. While the
  // bubble is in its empty/typing/processing state, TypingIndicator owns
  // the live a11y announcement ("Clarity AI is generating a response")
  // — overriding it here would replace the live status with an empty
  // "Clarity AI said:" announcement.
  const a11yLabel = buildAIA11yLabel(message);
  // Live tool status from the streaming SSE pipeline. When set, the
  // typing indicator freezes its canned rotation and shows this label
  // instead — see TypingIndicator below for the exact behavior.
  const toolLabel = message.currentToolLabel;
  const emptyProcessing = message.content === "" && message.isUploading;
  const emptyTyping = message.content === "" && !message.isUploading;
  const isRetryable = Boolean(message.error) && Boolean(onRetry);

  const bubbleContent = (
    <View
      style={styles.aiBubble}
      accessible={Boolean(a11yLabel)}
      accessibilityRole={a11yLabel ? "text" : undefined}
      accessibilityLabel={a11yLabel}
    >
      <View style={[styles.aiBody, isCompact && styles.aiBodyCompact]}>
        {emptyProcessing ? (
          <AppText style={styles.aiTypingText}>Processing media...</AppText>
        ) : emptyTyping ? (
          <TypingIndicator onIndexChange={onIndexChange} toolLabel={toolLabel} />
        ) : (
          <View style={styles.aiContent}>{renderWithWidgets(message.content)}</View>
        )}
      </View>

      {message.attachments && message.attachments.length > 0 ? (
        <View style={[styles.aiAttachments, isCompact && styles.aiAttachmentsCompact]}>
          {message.attachments.map((att) => (
            <View key={att.id} style={styles.attachmentCell}>
              <MediaPreview attachment={att} />
            </View>
          ))}
        </View>
      ) : null}

      {/* Raw error message — gated to __DEV__ only. The user-facing copy
          lives in `message.content` (set by the chat screen's catch block
          to the approved Phase 0 string). Surfacing the raw exception in
          production would leak backend implementation detail. */}
      {message.error && __DEV__ ? (
        <View style={styles.errorBox}>
          <AppText style={styles.errorText}>{message.error}</AppText>
        </View>
      ) : null}
    </View>
  );

  // When the bubble represents a failed message, wrap the whole bubble
  // in a Pressable so a single tap anywhere on it fires the retry. The
  // visible bubble copy ("...tap to retry") promises this interaction.
  if (isRetryable && onRetry) {
    return (
      <Pressable
        onPress={onRetry}
        accessibilityRole="button"
        accessibilityLabel="Tap to retry sending this message"
        accessibilityHint="Resends your last message"
        style={({ pressed }) => (pressed ? styles.bubblePressed : null)}
      >
        {bubbleContent}
      </Pressable>
    );
  }

  return bubbleContent;
}

// Renders the rotating "Analysing your documents…" status text alongside
// the existing TypingDots. Mounted only while the AI bubble is in its
// emptyTyping state — when the response arrives the parent swaps to the
// content branch and this component unmounts. The mount/unmount cycle
// gives us "starts from message[0] on each new request" with no manual
// reset logic; Reanimated values + setInterval are torn down on unmount.
function TypingIndicator({
  onIndexChange,
  toolLabel,
}: {
  onIndexChange?: (index: number) => void;
  // When set, takes precedence over the canned rotation: the rotation
  // interval is torn down and this label renders until it changes or the
  // bubble swaps to its content branch (TypingIndicator unmounts). The
  // chat screen sets this from `tool_status` SSE events; the canned
  // rotation runs only as a fallback when no stream is consuming or
  // before the first event arrives.
  toolLabel?: string;
}) {
  const [index, setIndex] = useState(0);

  // Notify parent on every index change so the chat screen can track the
  // highest value seen for telemetry. Fires on initial mount with index=0
  // too — chat screen's max-tracker handles that as a no-op via Math.max.
  // While `toolLabel` is set the interval is paused → setIndex never fires
  // → onIndexChange is implicitly silent during tool-driven phases, which
  // is correct (the user isn't seeing the rotation anymore).
  useEffect(() => {
    onIndexChange?.(index);
  }, [index, onIndexChange]);

  // Pause flag toggled by AppState. When false, the rotation interval is
  // torn down so backgrounded apps don't burn cycles or accumulate setState
  // calls; on resume we snap opacity to 1 (in case the app was paused mid
  // crossfade) and let the interval start fresh from the held message.
  const [isActive, setIsActive] = useState(true);
  // Crossfade opacity. Starts at 1 so the very first message is visible
  // without a fade-in delay; only subsequent rotations crossfade.
  const opacity = useSharedValue(1);

  useEffect(() => {
    // Skip starting an interval while the app is backgrounded OR while a
    // tool label is driving the display — in both cases the rotation
    // would be invisible/wrong and would just burn cycles. When either
    // condition flips, this effect re-runs and the interval restarts.
    if (!isActive || toolLabel) return;
    const id = setInterval(() => {
      setIndex((prev) => (prev + 1) % TYPING_MESSAGES.length);
    }, TYPING_ROTATE_INTERVAL_MS);
    return () => clearInterval(id);
  }, [isActive, toolLabel]);

  useEffect(() => {
    // Mirrors the codebase's existing AppState pattern in app/_layout.tsx:
    // treat both "background" and "inactive" as paused (the latter catches
    // iOS notification-center pulldown / app switcher). On "active", snap
    // opacity to 1 to guarantee the held message is fully readable in case
    // we paused mid-crossfade, then re-enable rotation.
    const handleAppStateChange = (next: AppStateStatus) => {
      if (next === "background" || next === "inactive") {
        setIsActive(false);
      } else if (next === "active") {
        opacity.value = 1;
        setIsActive(true);
      }
    };
    const sub = AppState.addEventListener("change", handleAppStateChange);
    return () => sub.remove();
  }, [opacity]);

  useEffect(() => {
    // Skip the fade on first paint — the initial message is already at
    // opacity 1 and a synthetic fade-in would just delay legibility.
    // The `!toolLabel && index === 0` guard catches the canned-rotation
    // first paint; tool-driven first paint (toolLabel set on mount) DOES
    // fade, since transitioning from "Analysing your documents…" to
    // "Searching your vault" should crossfade the same as a rotation tick.
    if (!toolLabel && index === 0) return;
    // Same easing class as TypingDots and AppSkeleton's shimmer — ambient
    // duration, not brand timing. PRESETS.shimmer.easing keeps the visual
    // family consistent with the dots animating right next to it.
    opacity.value = withSequence(
      withTiming(0, { duration: TYPING_FADE_DURATION_MS, easing: PRESETS.shimmer.easing }),
      withTiming(1, { duration: TYPING_FADE_DURATION_MS, easing: PRESETS.shimmer.easing }),
    );
  }, [index, toolLabel, opacity]);

  const fadeStyle = useAnimatedStyle(() => ({ opacity: opacity.value }));

  return (
    <View
      style={styles.typingRow}
      // `accessible` makes the View a single a11y target: the rotating
      // child text is rolled up under this parent's static label and is
      // NOT announced independently each rotation. (RN has no equivalent
      // of ARIA's role="status" — accessibilityLiveRegion is the route.)
      accessible
      accessibilityLabel="Clarity AI is generating a response"
      // Android-only; no-op on iOS. Polite so it doesn't interrupt.
      accessibilityLiveRegion="polite"
    >
      <Animated.View style={fadeStyle}>
        {/* Tool-driven label takes precedence over the canned rotation —
            the rotation interval is paused above whenever toolLabel is set,
            so this fallback only renders during pre-stream / non-stream
            paths (existing behavior preserved as designed). */}
        <AppText style={styles.aiTypingText}>{toolLabel ?? TYPING_MESSAGES[index]}</AppText>
      </Animated.View>
      <TypingDots />
    </View>
  );
}

function TypingDots() {
  const a = useSharedValue(0.3);
  const b = useSharedValue(0.3);
  const c = useSharedValue(0.3);

  useEffect(() => {
    // Perpetual typing indicator — opacity pulse 0.3↔1.0 with a wave
    // stagger across three dots. Same exception class as PRESETS.shimmer:
    // duration is ambient content, not brand timing. Easing follows the
    // shimmer preset for semantic consistency.
    // Reanimated cancels animations automatically when this component
    // unmounts (typing dots disappear once the AI message arrives), so
    // no manual cleanup is needed.
    const buildPulse = (delay: number) =>
      withDelay(
        delay,
        withRepeat(
          withSequence(
            withTiming(1, { duration: 400, easing: PRESETS.shimmer.easing }),
            withTiming(0.3, { duration: 400, easing: PRESETS.shimmer.easing }),
          ),
          -1,
          false,
        ),
      );
    a.value = buildPulse(0);
    b.value = buildPulse(150);
    c.value = buildPulse(300);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const dotAStyle = useAnimatedStyle(() => ({ opacity: a.value }));
  const dotBStyle = useAnimatedStyle(() => ({ opacity: b.value }));
  const dotCStyle = useAnimatedStyle(() => ({ opacity: c.value }));

  return (
    <View style={styles.dotsRow}>
      <Animated.View style={[styles.dot, dotAStyle]} />
      <Animated.View style={[styles.dot, dotBStyle]} />
      <Animated.View style={[styles.dot, dotCStyle]} />
    </View>
  );
}

function Spinner() {
  const rot = useSharedValue(0);
  useEffect(() => {
    // Perpetual rotation loop — duration is ambient content, not brand
    // timing. Easing.linear is required (any non-linear curve would
    // visibly accelerate at loop boundaries). Same convention as
    // MandalaWatermark in src/features/onboarding/shared.tsx.
    rot.value = withRepeat(
      withTiming(360, { duration: 900, easing: Easing.linear }),
      -1,
      false,
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const spinnerStyle = useAnimatedStyle(() => ({
    transform: [{ rotate: `${rot.value}deg` }],
  }));
  return <Animated.View style={[styles.spinner, spinnerStyle]} />;
}

const styles = StyleSheet.create({
  row: {
    width: "100%",
    marginBottom: 20,
    flexDirection: "row",
  },
  // Compact override applied on phones below COMPACT_BREAKPOINT_PT (375pt
  // iPhone SE class). Tightens the gap between bubbles from 20→16pt to
  // match the reduced internal padding from 2.2 — keeps the visual rhythm
  // proportional on small screens instead of looking gappy.
  rowCompact: {
    marginBottom: 16,
  },
  rowStart: {
    justifyContent: "flex-start",
  },
  rowEnd: {
    justifyContent: "flex-end",
  },
  bubbleMax: {
    // maxWidth applied inline per-render from useWindowDimensions
    flexShrink: 1,
    minWidth: 0,
  },

  // ── User bubble ────────────────────────────────────────────
  userBubble: {
    backgroundColor: colors.surface1,
    borderRadius: 24,
    borderTopRightRadius: 4,
    paddingHorizontal: 20,
    paddingVertical: 14,
    // Spread the full `shadows.sm` token so the bubble inherits the
    // canonical small-elevation drop shadow. Previously this style
    // partially overrode the token (opacity 0.05, radius 2, elevation 1)
    // — half-strength values that drifted from the design system.
    ...shadows.sm,
    flexShrink: 1,
    minWidth: 0,
  },
  // Compact override applied on phones below COMPACT_BREAKPOINT_PT (375pt
  // iPhone SE class). Overrides only the padding keys; everything else in
  // userBubble (background, radius, shadow) inherits via array-merge.
  userBubbleCompact: {
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  userText: {
    fontSize: 14,
    lineHeight: 23,
    color: colors.chatText,
    fontFamily: fontFamilies.sansMedium,
    flexShrink: 1,
  },

  // ── AI bubble ──────────────────────────────────────────────
  aiBubble: {
    backgroundColor: colors.card,
    borderColor: colors.primaryTint25,
    borderWidth: 1,
    borderRadius: 24,
    borderTopLeftRadius: 4,
    flexShrink: 1,
    minWidth: 0,
    overflow: "hidden",
  },
  aiBody: {
    paddingHorizontal: 20,
    paddingVertical: 14,
    flexShrink: 1,
    minWidth: 0,
  },
  // Mirror of userBubbleCompact for the AI bubble's content area. Kept
  // separate (not a shared style) so the user/AI styling stays parallel
  // and one can drift from the other later without entanglement.
  aiBodyCompact: {
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  aiContent: {
    flexShrink: 1,
    minWidth: 0,
  },
  aiTypingText: {
    fontSize: 13,
    fontStyle: "italic",
    color: colors.chatText,
    fontFamily: fontFamilies.sansMedium,
  },
  typingRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  dotsRow: {
    flexDirection: "row",
    gap: 4,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.primary,
  },

  // ── Attachments ────────────────────────────────────────────
  attachmentStack: {
    gap: 8,
  },
  attachmentCell: {
    // MediaPreview caps its own width (image 96×96 / file 200–260) so no extra bound needed.
  },
  aiAttachments: {
    paddingHorizontal: 20,
    paddingBottom: 14,
    gap: 8,
  },
  // Compact override for the AI bubble's attachment strip. Kept aligned
  // with aiBodyCompact so attachments line up internally with the body.
  aiAttachmentsCompact: {
    paddingHorizontal: 16,
    paddingBottom: 12,
  },

  // ── Upload status ──────────────────────────────────────────
  uploadingRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    marginTop: 8,
  },
  uploadingText: {
    fontSize: 12,
    color: colors.mutedForeground,
    fontFamily: fontFamilies.sansRegular,
  },
  spinner: {
    width: 12,
    height: 12,
    borderRadius: 6,
    borderWidth: 2,
    // Full-opacity gold per the audit. Previously was 60% gold — at
    // 12×12 with a 2px border the difference is subtle but more on-brand
    // and removes the last hardcoded primary-color value in this file.
    borderColor: colors.primary,
    borderTopColor: "transparent",
  },

  // ── Error state ────────────────────────────────────────────
  errorBox: {
    marginHorizontal: 20,
    marginBottom: 14,
    padding: 12,
    borderRadius: 12,
    // Solid `errorMuted` (#FDF0EE) approximates the previous translucent
    // 6% red over white closely enough that the visual diff is near-zero,
    // and now belongs to the design system. `errorGlow` is the canonical
    // 12% translucent error overlay used as a subtle border accent.
    backgroundColor: colors.errorMuted,
    borderColor: colors.errorGlow,
    borderWidth: 1,
  },
  errorText: {
    fontSize: 12,
    color: colors.error,
    fontFamily: fontFamilies.sansRegular,
  },

  // Pressed-state feedback for retryable failed bubbles. Mirrors the
  // press affordance used by AppButton / EmptyState CTAs.
  bubblePressed: {
    opacity: 0.7,
  },
});
