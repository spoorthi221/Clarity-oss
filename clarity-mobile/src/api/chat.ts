import { apiRequest } from "@/src/api/client";

export type ContextualPromptsPageType =
  | "home"
  | "markets"
  | "vault"
  | "document"
  | "workbench"
  | "tax"
  | "research";

export type ContextualPromptsRequest = {
  page_type: ContextualPromptsPageType;
  document_type?: string;
  document_name?: string;
  extracted_data?: Record<string, unknown>;
};

export type ContextualPrompt = {
  label: string;
  query: string;
};

export type ContextualPromptsResponse = {
  greeting: string;
  prompts: ContextualPrompt[];
};

export async function fetchContextualPrompts(
  payload: ContextualPromptsRequest,
): Promise<ContextualPromptsResponse> {
  return apiRequest<ContextualPromptsResponse>("/chat/contextual-prompts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type DeleteChatSessionResponse = {
  success: boolean;
};

/**
 * Delete a chat session and all of its messages. The backend verifies
 * session ownership against the authenticated user (auth headers are
 * attached by `apiRequest` automatically), so no body or extra params
 * are required here. Throws on 4xx/5xx — caller is responsible for
 * rolling back any optimistic UI state on failure.
 */
export async function deleteChatSession(
  sessionId: string,
): Promise<DeleteChatSessionResponse> {
  return apiRequest<DeleteChatSessionResponse>(`/chat/sessions/${sessionId}`, {
    method: "DELETE",
  });
}
