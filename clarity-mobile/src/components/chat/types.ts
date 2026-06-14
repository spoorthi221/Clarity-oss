import type { MediaAttachment } from "@/src/lib/multimodal-types";

export interface MultimodalMessage {
  id: string;
  type: "user" | "ai";
  content: string;
  timestamp: Date;
  isUploading?: boolean;
  uploadProgress?: number;
  attachments?: MediaAttachment[];
  error?: string;
  // Live agent-tool status for the in-flight AI bubble. Patched onto the
  // optimistic message by the chat screen as `tool_status` SSE events
  // arrive from /chat/stream. When set, TypingIndicator freezes its
  // canned rotation and renders this label instead. Cleared (or just
  // ignored) when content arrives — the bubble swaps to the rendered
  // markdown branch and TypingIndicator unmounts.
  currentToolLabel?: string;
  // True only for messages appended in the current session via the
  // composer (handleSubmit). Drives the bubble entrance animation in
  // MultimodalMessage. Historical messages loaded via loadSession do
  // NOT carry this flag, so they mount silently — without it a session
  // restore would cascade-animate every message at once.
  animateEntrance?: boolean;
}
