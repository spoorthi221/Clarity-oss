// SSE consumer for POST /chat/stream.
//
// Uses `expo/fetch` (NOT the global fetch) because React Native's stock
// fetch is XHR-based and exposes neither `Response.body` nor a real
// `ReadableStream` — facebook/react-native#37505 and #27741, both still
// open as of RN 0.81.5. `expo/fetch` is WinterCG-compliant, ships with
// Expo SDK 54, and exposes a working `body.getReader()` on iOS + Android.
//
// Single-shot: no auto-reconnect. The chat agent is stateful, so a silent
// retry would re-run reasoning steps and double-charge LLM tokens. If the
// socket drops mid-stream we surface as an error and let the caller decide.
//
// The StreamEvent union mirrors the SSE event types emitted by
// backend/routes/chat.py — keep both files in sync when adding event types.

import { fetch as expoFetch } from "expo/fetch";

import { API_URL } from "@/src/api/config";
import { useAuthStore } from "@/src/state/auth-store";

export type StreamEvent =
  | { type: "token"; content: string }
  | { type: "tool_status"; tool: string; label: string }
  | { type: "tool_end"; tool: string }
  | { type: "vault_action"; tool: string; raw_output: string }
  | { type: "replace"; content: string }
  | { type: "retry"; reason: string }
  | { type: "image"; [k: string]: unknown }
  | {
      type: "done";
      tools_used?: string[];
      full_response?: string;
      session_id?: string;
      report_download_options?: unknown;
      [k: string]: unknown;
    }
  | { type: "error"; content?: string; [k: string]: unknown };

export type ChatStreamRequest = {
  message: string;
  session_id?: string;
  user_id?: string;
  signal?: AbortSignal;
};

/**
 * Stream a chat response from the backend. Yields parsed SSE events as
 * they arrive. Throws on transport failure (non-2xx response, missing
 * body) or on AbortError when the caller-supplied signal aborts.
 *
 * Usage:
 *   try {
 *     for await (const ev of streamChat({ message })) {
 *       if (ev.type === "token") setContent(prev => prev + ev.content);
 *       else if (ev.type === "tool_status") setStatus(ev.label);
 *       else if (ev.type === "done") setSessionId(ev.session_id);
 *     }
 *   } catch (err) { ... }
 */
export async function* streamChat(req: ChatStreamRequest): AsyncGenerator<StreamEvent> {
  const state = useAuthStore.getState();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  // Match apiRequest's behavior for non-vault routes: send X-User-Id when
  // we have one. Chat stream is not under /vault/* so no X-Vault-Token.
  if (state.user?.id) headers["X-User-Id"] = state.user.id;

  const body = JSON.stringify({
    message: req.message,
    session_id: req.session_id,
    user_id: req.user_id ?? state.user?.id,
    stream: true,
  });

  const response = await expoFetch(`${API_URL}/chat/stream`, {
    method: "POST",
    headers,
    body,
    signal: req.signal,
  });

  if (!response.ok) {
    throw new Error(`Chat stream failed: ${response.status}`);
  }
  if (!response.body) {
    throw new Error("Chat stream returned no response body");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");

  // Partial buffer — a single SSE event may straddle multiple network
  // chunks. We buffer raw bytes (decoded as UTF-8) and split on the
  // event terminator (\n\n). The last fragment may be incomplete and
  // gets carried into the next iteration.
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      // `stream: true` keeps decoder state across chunks so multi-byte
      // UTF-8 sequences split across reads decode correctly.
      buffer += decoder.decode(value, { stream: true });

      let sepIdx: number;
      while ((sepIdx = buffer.indexOf("\n\n")) !== -1) {
        const rawEvent = buffer.slice(0, sepIdx);
        buffer = buffer.slice(sepIdx + 2);
        const parsed = parseSSEEvent(rawEvent);
        if (parsed) yield parsed;
      }
    }
    // Flush any final event the server didn't terminate with \n\n.
    // Defensive — FastAPI's StreamingResponse always terminates, but
    // leaving the last event behind would silently drop the `done`.
    if (buffer.trim()) {
      const parsed = parseSSEEvent(buffer);
      if (parsed) yield parsed;
    }
  } finally {
    // Releases native resources if the consumer breaks out of the loop
    // early (e.g. user navigates away). Best-effort — cancel() can throw
    // on already-closed streams; we don't care about that here.
    try {
      await reader.cancel();
    } catch {
      // ignore
    }
  }
}

// SSE event format per the WHATWG spec:
//   event: <name>\n
//   data: <payload>\n
//   \n
// We accept events that have a `data:` line; everything else is dropped.
// The backend always JSON-encodes its payload, so we parse and trust the
// `type` discriminator inside (falling back to the event name if missing).
function parseSSEEvent(raw: string): StreamEvent | null {
  let eventName: string | null = null;
  const dataLines: string[] = [];

  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      // Per spec, multiple data: lines join with \n.
      dataLines.push(line.slice(5).trimStart());
    }
    // Ignore comments (lines starting with `:`) and unknown SSE fields
    // (id:, retry:) — we don't need them for single-shot streaming.
  }

  if (dataLines.length === 0) return null;

  try {
    const parsed = JSON.parse(dataLines.join("\n"));
    if (parsed && typeof parsed === "object") {
      if (!("type" in parsed) && eventName) {
        (parsed as { type?: string }).type = eventName;
      }
      return parsed as StreamEvent;
    }
  } catch {
    // Drop malformed payloads rather than throw — backend is permissive
    // about transient JSON issues, we mirror that here.
  }
  return null;
}
