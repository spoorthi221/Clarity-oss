/**
 * Returns the API base URL.
 *
 * Priority:
 *  1. VITE_API_URL env var (always wins — lets you point at any backend)
 *  2. If the page is served over HTTPS (production), derive the API origin
 *     from window.location so the browser never makes an http:// call from
 *     an https:// page (mixed-content block).
 *  3. Fall back to http://localhost:8000 for local HTTP dev only.
 */
export function getApiUrl(): string {
  if (import.meta.env.VITE_API_URL) return import.meta.env.VITE_API_URL as string;
  if (typeof window !== "undefined" && window.location.protocol === "https:") {
    // Same-origin HTTPS — works when the API is deployed under the same domain
    // (e.g. /api proxy) or adjust to your specific production API host here.
    return `https://${window.location.host}`;
  }
  return "http://localhost:8000";
}

const API_URL = getApiUrl();

export function clearVaultSession(): void {
  try {
    sessionStorage.removeItem("clarity_vault_token");
  } catch {
    // sessionStorage not available
  }

  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("clarity:vault-locked"));
  }
}

function unwrapPrimaryPayload<T extends Record<string, unknown>>(response: T): T & { data?: unknown } {
  const entries = Object.entries(response).filter(([key]) => !["status", "message", "count", "data"].includes(key));
  if (entries.length === 1) {
    const [, payload] = entries[0];
    return { ...response, data: payload };
  }
  return response;
}

async function request<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const { headers: initHeaders, signal: existingSignal, timeoutMs, ...rest } = init || {};

  // Default 30s timeout; long-running endpoints (workbench) can override
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs ?? 30_000);

  // If the caller already provided a signal, listen to it too
  if (existingSignal) {
    existingSignal.addEventListener("abort", () => controller.abort());
  }

  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...rest,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...((initHeaders as Record<string, string>) || {}),
      },
    });

    if (res.status === 401 && !path.startsWith('/auth/') && !path.startsWith('/vault/pin')) {
      // Token expired — only try Firebase refresh for Firebase-auth users.
      // Email/password users have custom JWTs; refreshing via Firebase would
      // produce a token with a different UID and cause a 403 mismatch.
      const { getAuthMethod, clearCurrentUser } = await import('./auth');
      const method = getAuthMethod();

      if (method === "firebase") {
        const { refreshFirebaseToken, waitForFirebaseAuth } = await import('./firebase');
        await waitForFirebaseAuth();
        const freshToken = await refreshFirebaseToken();
        if (freshToken) {
          localStorage.setItem('clarity_auth_token', freshToken);
          const retryHeaders = { ...((initHeaders as Record<string, string>) || {}) };
          retryHeaders['Authorization'] = `Bearer ${freshToken}`;
          const retryRes = await fetch(`${API_URL}${path}`, {
            ...rest,
            headers: { "Content-Type": "application/json", ...retryHeaders },
          });
          if (retryRes.ok) {
            return retryRes.json() as Promise<T>;
          }
        }
      }
      // Refresh failed, not applicable, or retry failed — clear auth and redirect
      clearCurrentUser();
      window.location.href = '/signin';
      throw new Error('Session expired. Please sign in again.');
    }

    if (res.status === 423 && path.startsWith("/vault/") && !path.startsWith("/vault/pin")) {
      clearVaultSession();
      throw new Error("Vault session expired. Please enter your vault PIN again.");
    }

    if (!res.ok) {
      const text = await res.text();
      // Try to extract detail from JSON error responses
      let message = text;
      try {
        const json = JSON.parse(text);
        const raw = json.detail || json.message || json.error || text;
        // Ensure message is always a string (FastAPI validation errors return detail as an array)
        if (typeof raw === 'string') {
          message = raw;
        } else if (Array.isArray(raw)) {
          message = raw.map((e: any) => e.msg || JSON.stringify(e)).join(', ');
        } else if (raw && typeof raw === 'object') {
          message = JSON.stringify(raw);
        }
      } catch { }
      throw new Error(message || `Request failed (${res.status})`);
    }

    return res.json() as Promise<T>;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error("Request timed out. Please check your connection and try again.");
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export type AppUser = {
  id: string;
  name: string;
  email: string;
  phone: string;
  photoURL: string;
  investor_type: string;
  interests: string[];
  is_verified: boolean;
};

type AuthResponse = {
  success: boolean;
  message: string;
  user?: AppUser;
  token?: string | null;
};

export async function login(email: string, password: string): Promise<AuthResponse> {
  return request<AuthResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function sendOtp(email: string, phone: string): Promise<{ success: boolean; message: string }> {
  return request<{ success: boolean; message: string }>("/auth/send-otp", {
    method: "POST",
    body: JSON.stringify({ email, phone }),
  });
}

export async function verifyOtp(email: string, otp: string): Promise<{ success: boolean; message: string }> {
  return request<{ success: boolean; message: string }>("/auth/verify-otp", {
    method: "POST",
    body: JSON.stringify({ email, otp }),
  });
}

export async function register(payload: {
  name: string;
  email: string;
  phone: string;
  password: string;
  confirm_password: string;
  investor_type: string;
  interests: string[];
  firebase_id_token?: string;
}): Promise<AuthResponse> {
  return request<AuthResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function googleLogin(idToken: string): Promise<AuthResponse> {
  return request<AuthResponse>("/auth/google", {
    method: "POST",
    body: JSON.stringify({ id_token: idToken }),
  });
}

// --- User / Onboarding ---
function userHeaders(userId: string): Record<string, string> {
  const headers: Record<string, string> = { "X-User-Id": userId };
  try {
    const token = localStorage.getItem("clarity_auth_token");
    if (token) headers["Authorization"] = `Bearer ${token}`;
  } catch {
    // localStorage not available
  }
  return headers;
}

export type OnboardingData = {
  answers?: Record<string, string | string[]>;
  // Legacy fields
  interests?: string[];
  experience?: string;
  explanationStyle?: string;
  checkFrequency?: string;
  notifications?: { dailyBrief: boolean; marketAlerts: boolean; weeklyDigest: boolean };
};

export type OnboardingOption = {
  id: string;
  label: string;
  subtitle?: string;
  tier?: string;
  icon?: string;
};

export type OnboardingQuestionItem = {
  id: number;
  question: string;
  description: string;
  type: "single" | "multi";
  options: OnboardingOption[];
  required: boolean;
};

export async function getOnboarding(userId: string): Promise<{ onboarding: OnboardingData | null; completed: boolean }> {
  return request<{ onboarding: OnboardingData | null; completed: boolean }>("/user/onboarding", {
    headers: userHeaders(userId),
  });
}

export async function saveOnboarding(userId: string, data: OnboardingData): Promise<{ status: string; completed: boolean }> {
  return request<{ status: string; completed: boolean }>("/user/onboarding", {
    method: "PUT",
    headers: userHeaders(userId),
    body: JSON.stringify(data),
  });
}

export type UserMe = {
  id: string;
  name: string | null;
  email: string | null;
  onboarding: OnboardingData | null;
  onboardingCompleted: boolean;
};

export async function getUserMe(userId: string): Promise<UserMe> {
  return request<UserMe>("/user/me", { headers: userHeaders(userId) });
}

export async function getPortfolio(userId: string): Promise<{ portfolio: Record<string, unknown> | null; hasPortfolio: boolean }> {
  return request<{ portfolio: Record<string, unknown> | null; hasPortfolio: boolean }>("/user/portfolio", {
    headers: userHeaders(userId),
  });
}

export type ChatRequest = {
  message: string;
  session_id?: string;
  user_id?: string;
  user_context?: {
    experience_level?: string;
    risk_tolerance?: string;
    language_preference?: string;
  };
  document_id?: string;
  document_type?: string;
  document_name?: string;
};

export type ChatResponse = {
  response: string;
  tools_used?: string[];
  session_id?: string;
  timestamp: string;
};

export interface ContextualPrompt {
  label: string;
  query: string;
}

export interface ContextualPromptsResponse {
  greeting: string;
  prompts: ContextualPrompt[];
}

export interface ContextualPromptsRequest {
  page_type: string;
  document_type?: string;
  document_name?: string;
  extracted_data?: Record<string, unknown>;
}

export async function sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/chat/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchContextualPrompts(
  payload: ContextualPromptsRequest
): Promise<ContextualPromptsResponse> {
  const token = localStorage.getItem("clarity_auth_token") || "";
  return request<ContextualPromptsResponse>("/chat/contextual-prompts", {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    body: JSON.stringify(payload),
  });
}

/** Stream chat response via SSE. Yields token chunks, vault actions, and a final done with full response. */
export async function* streamChatMessage(payload: ChatRequest): AsyncGenerator<
  | { type: "token"; content: string }
  | { type: "done"; response: string; session_id?: string; tools_used?: string[] }
  | { type: "vault_action"; tool: string; raw_output: string }
  | { type: "error"; message: string }
> {
  // 60-second timeout for initial connection
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 60_000);

  let res: Response;
  try {
    // Build headers with auth token for proper user ID resolution
    const streamHeaders: Record<string, string> = { "Content-Type": "application/json" };
    try {
      const token = localStorage.getItem("clarity_auth_token");
      if (token) streamHeaders["Authorization"] = `Bearer ${token}`;
    } catch {
      // localStorage not available
    }
    if (payload.user_id) streamHeaders["X-User-Id"] = payload.user_id;

    res = await fetch(`${API_URL}/chat/stream`, {
      method: "POST",
      headers: streamHeaders,
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timeoutId);
    if (err instanceof DOMException && err.name === "AbortError") {
      yield { type: "error" as const, message: "Connection timed out. Please try again." };
      return;
    }
    throw err;
  }
  clearTimeout(timeoutId);
  if (!res.ok) {
    yield { type: "error" as const, message: await res.text().catch(() => "Stream failed") };
    return;
  }
  const reader = res.body?.getReader();
  if (!reader) {
    yield { type: "error" as const, message: "No response body" };
    return;
  }
  const decoder = new TextDecoder();
  let buffer = "";
  let currentEvent = "";
  let currentData = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      for (const line of lines) {
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          currentData = line.slice(5).trim();
        } else if (line === "") {
          // Empty line signals end of SSE message
          if (currentEvent && currentData) {
            try {
              const data = JSON.parse(currentData) as Record<string, unknown>;
              if (currentEvent === "token" && typeof data.content === "string") {
                yield { type: "token", content: data.content };
              } else if (currentEvent === "done") {
                const response = typeof data.full_response === "string" ? data.full_response : "";
                yield {
                  type: "done",
                  response,
                  session_id: data.session_id as string | undefined,
                  tools_used: data.tools_used as string[] | undefined,
                };
              } else if (currentEvent === "vault_action") {
                yield {
                  type: "vault_action" as const,
                  tool: (data.tool as string) || "",
                  raw_output: (data.raw_output as string) || "",
                };
              } else if (currentEvent === "error") {
                yield { type: "error", message: (data.content as string) || "Stream error" };
              }
            } catch (parseErr) {
              console.error("SSE parse error:", parseErr, { currentEvent, currentData });
            }
          }
          currentEvent = "";
          currentData = "";
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export type BriefMarket = {
  price: number;
  change_pct: number;
  direction: string;
};

export type SectorItem = {
  name: string;
  change_percent: number;
};

export type HeadlineItem = {
  title: string;
  source?: string;
  link?: string;
  published?: string;
};

export type MorningBriefResponse = {
  title?: string;
  date?: string;
  market_status?: string;
  executive_summary?: string;
  quick_take?: string;
  market_story?: string;
  so_what_today?: string;
  one_thing_to_watch?: string;
  market_bias?: { direction: string; reasoning: string };
  key_drivers?: string[];
  risk_factors?: string[];
  tactical_plan?: string[];
  disclaimer?: string;
  sections?: Record<string, {
    section?: string;
    data?: Record<string, unknown>;
    interpretation_guide?: string;
    last_updated?: string;
  }>;
  generated_at?: string;
};

export async function fetchMorningBrief(): Promise<MorningBriefResponse> {
  return request<MorningBriefResponse>("/api/brief/", { timeoutMs: 90_000 });
}


// --- Settings ---

export type UserSettings = {
  explanationStyle?: string;
  responseLength?: string;
  languagePreference?: string;
  dailyBriefEnabled?: boolean;
  dailyBriefTime?: string;
  marketAlertsEnabled?: boolean;
  weeklyDigestEnabled?: boolean;
  notificationChannel?: string;
  memoryEnabled?: boolean;
  memoryRetentionDays?: number;
  theme?: string;
  numberFormat?: string;
};

export async function getUserSettings(
  userId: string
): Promise<{ settings: UserSettings }> {
  return request<{ settings: UserSettings }>("/user/settings", {
    headers: userHeaders(userId),
  });
}

export async function updateUserSettings(
  userId: string,
  payload: Partial<UserSettings>
): Promise<{ status: string }> {
  return request<{ status: string }>("/user/settings", {
    method: "PUT",
    headers: userHeaders(userId),
    body: JSON.stringify(payload),
  });
}

// --- Profile ---

export type UpdateProfilePayload = {
  name?: string;
  phone?: string;
  investor_type?: string;
  interests?: string[];
};

export async function updateProfile(
  userId: string,
  payload: UpdateProfilePayload,
): Promise<{ status: string; message: string }> {
  return request<{ status: string; message: string }>("/user/profile", {
    method: "PUT",
    headers: userHeaders(userId),
    body: JSON.stringify(payload),
  });
}

// --- Vault / Document Upload API ---

export type RegisterDocumentPayload = {
  fileName: string;
  fileType: string;
  fileSize: number;
  storageUrl: string;
  isPrivate?: boolean;
};

export type RegisterDocumentResponse = {
  status: string;
  docId: string;
  message: string;
};

export type VaultDocument = {
  id: string;
  fileName: string;
  fileType: string;
  fileSize: number;
  storageUrl: string;
  documentType?: string;
  documentTypeConfidence?: number;
  collectionId?: string;
  folderId?: string;
  autoClassified?: boolean;
  tags?: string[];
  parseStatus: string;
  parsedAt?: string;
  summary?: string;
  structuredData?: Record<string, unknown>;
  parserEngine?: string;
  createdAt?: string;
  updatedAt?: string;
  financialYear?: string;
  relatedDocuments?: { docId: string; relationship: string; type: string }[];
  rejectionReason?: string;
  fileHash?: string;
};

export type GetDocumentResponse = {
  status: string;
  document: VaultDocument;
};

export type ListDocumentsResponse = {
  status: string;
  documents: VaultDocument[];
};

function vaultHeaders(userId: string): Record<string, string> {
  const headers: Record<string, string> = { "X-User-Id": userId };
  // If a Firebase/auth token exists, also send it
  try {
    const token = localStorage.getItem("clarity_auth_token");
    if (token) headers["Authorization"] = `Bearer ${token}`;
  } catch {
    // localStorage not available
  }
  try {
    const vaultToken = sessionStorage.getItem("clarity_vault_token");
    if (vaultToken) headers["X-Vault-Token"] = vaultToken;
  } catch {
    // sessionStorage not available
  }
  return headers;
}

export async function registerDocument(
  userId: string,
  payload: RegisterDocumentPayload,
): Promise<RegisterDocumentResponse> {
  return request<RegisterDocumentResponse>("/vault/document", {
    method: "POST",
    headers: vaultHeaders(userId),
    body: JSON.stringify(payload),
  });
}

/** Upload response from multi-file upload endpoint */
export type UploadDocumentResult = {
  fileName: string;
  docId?: string;
  status: "processing" | "rejected" | "failed";
  reason?: string;
  message?: string;
};

export type UploadDocumentDuplicate = {
  fileName: string;
  existingDocId: string;
  existingFileName: string;
  message: string;
};

export type UploadDocumentsResponse = {
  status: string;
  documents: UploadDocumentResult[];
  duplicates: UploadDocumentDuplicate[];
  totalUploaded: number;
  totalDuplicates: number;
  totalRejected: number;
};

/** Upload one or more files to vault (handles dedup, storage, pipeline). */
export async function uploadDocumentsToVault(
  userId: string,
  files: File[],
): Promise<UploadDocumentsResponse> {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  const res = await fetch(`${API_URL}/vault/upload`, {
    method: "POST",
    headers: vaultHeaders(userId),
    body: formData,
  });
  if (res.status === 423) {
    clearVaultSession();
    throw new Error("Vault session expired. Please enter your vault PIN again.");
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Upload failed (${res.status})`);
  }
  return res.json() as Promise<UploadDocumentsResponse>;
}

/** Legacy single-file upload (wraps multi-file endpoint). */
export async function uploadDocumentToVault(
  userId: string,
  file: File,
): Promise<RegisterDocumentResponse> {
  const result = await uploadDocumentsToVault(userId, [file]);
  const doc = result.documents[0];
  if (result.duplicates.length > 0) {
    throw new Error(`Duplicate: ${result.duplicates[0].message}`);
  }
  if (!doc || doc.status === "rejected" || doc.status === "failed") {
    throw new Error(doc?.reason || doc?.message || "Upload failed");
  }
  return { status: "success", docId: doc.docId!, message: doc.message || "Upload successful" };
}

/** Cross-document intelligence endpoints */
export type CrossDocIntelligenceResponse = {
  status: string;
  [key: string]: unknown;
};

export async function getVaultIntelligence(
  userId: string,
  type: "tds-reconciliation" | "income" | "deductions" | "salary-validation" | "full-report" | "tax-deadlines",
  financialYear?: string,
): Promise<CrossDocIntelligenceResponse> {
  const params = new URLSearchParams();
  if (financialYear) params.set("financialYear", financialYear);
  const qs = params.toString();
  const res = await request<CrossDocIntelligenceResponse>(
    `/vault/intelligence/${type}${qs ? `?${qs}` : ""}`,
    { headers: vaultHeaders(userId) },
  );
  return unwrapPrimaryPayload(res);
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export async function getVaultInsights(userId: string): Promise<any> {
  const res = await request<any>("/vault/insights", {
    headers: vaultHeaders(userId),
  });
  if (res?.insights && typeof res.insights === "object") {
    return { ...res, ...res.insights, data: res.insights };
  }
  return res;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export async function getPortfolioValuation(userId: string): Promise<any> {
  const res = await request<any>("/vault/portfolio-valuation", {
    headers: vaultHeaders(userId),
  });
  if (res?.portfolio && typeof res.portfolio === "object") {
    return { ...res, ...res.portfolio, data: res.portfolio };
  }
  return res;
}

export async function updateDocument(
  userId: string,
  docId: string,
  updates: { documentType?: string; summary?: string; tags?: string[]; collectionId?: string; folderId?: string; structuredData?: Record<string, unknown> },
): Promise<{ status: string; message: string }> {
  return request<{ status: string; message: string }>(`/vault/document/${docId}`, {
    method: "PATCH",
    headers: vaultHeaders(userId),
    body: JSON.stringify(updates),
  });
}

export async function getDocument(
  userId: string,
  docId: string,
): Promise<GetDocumentResponse> {
  return request<GetDocumentResponse>(`/vault/document/${docId}`, {
    headers: vaultHeaders(userId),
  });
}

export type ListDocumentsParams = {
  collectionId?: string;
  folderId?: string;
};

export async function listDocuments(
  userId: string,
  params?: ListDocumentsParams,
): Promise<ListDocumentsResponse> {
  const search = new URLSearchParams();
  if (params?.collectionId) search.set("collectionId", params.collectionId);
  if (params?.folderId) search.set("folderId", params.folderId);
  const qs = search.toString();
  return request<ListDocumentsResponse>(
    `/vault/documents${qs ? `?${qs}` : ""}`,
    { headers: vaultHeaders(userId) },
  );
}

export type VaultStats = {
  totalDocuments: number;
  totalSize: number;
  documentsByType: Record<string, number>;
  documentsByStatus: Record<string, number>;
  collectionsCount: number;
};

export type VaultStatsResponse = {
  status: string;
  stats: VaultStats;
};

export type VaultCollection = {
  id: string;
  name: string;
  icon?: string;
  color?: string;
  documentCount?: number;
  totalSize?: number;
};

export type VaultCollectionsResponse = {
  status: string;
  collections: VaultCollection[];
};

export async function getVaultStats(
  userId: string,
): Promise<VaultStatsResponse> {
  return request<VaultStatsResponse>("/vault/stats", {
    headers: vaultHeaders(userId),
  });
}

export async function deleteDocument(
  userId: string,
  docId: string,
): Promise<{ status: string; message: string }> {
  return request<{ status: string; message: string }>(`/vault/document/${docId}`, {
    method: "DELETE",
    headers: vaultHeaders(userId),
  });
}

export async function reprocessFailedDocuments(
  userId: string,
): Promise<{ status: string; requeued: number; docIds: string[] }> {
  return request<{ status: string; requeued: number; docIds: string[] }>("/vault/reprocess-failed", {
    method: "POST",
    headers: vaultHeaders(userId),
  });
}

export async function getCollections(
  userId: string,
): Promise<VaultCollectionsResponse> {
  return request<VaultCollectionsResponse>("/vault/collections", {
    headers: vaultHeaders(userId),
  });
}

// --- Market List ---

export type MarketIndex = {
  id: string;
  name: string;
  value: number;
  change: number;
  changePercent: number;
};

export type MarketStock = {
  id: string;
  ticker: string;
  name: string;
  price: number;
  change: number;
  changePercent: number;
  sparklineData: { value: number }[];
  isFavorite: boolean;
};

export type MarketListResponse = {
  indices: MarketIndex[];
  stocks: MarketStock[];
  timestamp: string;
};

export async function fetchMarketList(): Promise<MarketListResponse> {
  return request<MarketListResponse>("/api/market/list");
}

// --- Workbench (Workflows) API ---

export type WorkflowStep = {
  id: string;
  title: string;
  description: string;
  requires_input: boolean;
  input_schema?: Record<string, any>;
};

export type WorkflowDefinition = {
  id: string;
  title: string;
  short_description: string;
  long_description: string;
  icon: string;
  color: string;
  status: "available" | "coming_soon" | "beta";
  output_formats: string[];
  steps: WorkflowStep[];
  tags: string[];
  estimated_duration: string;
  data_sources: string[];
};

export type WorkflowListResponse = {
  workflows: WorkflowDefinition[];
  total: number;
};

export type SessionStepState = {
  step_id: string;
  status: string;
  started_at?: string;
  completed_at?: string;
  output?: Record<string, any>;
  error?: string;
  stats?: Array<{ label: string; value: string }>;
  preview_text?: string;
};

export type WorkflowSession = {
  id: string;
  workflow_id: string;
  user_id: string;
  status: "created" | "running" | "awaiting_input" | "completed" | "failed";
  created_at: string;
  updated_at: string;
  current_step_index: number;
  step_states: SessionStepState[];
  inputs: Record<string, any>;
  outputs: Record<string, any>;
  ticker?: string;
  company_name?: string;
  current_price?: number;
  price_change_pct?: number;
  started_at_display?: string;
  estimated_remaining_minutes?: number;
  logs?: Array<{ timestamp: string; message: string; level?: string }>;
};

export type StartSessionResponse = {
  session: WorkflowSession;
  message: string;
};

export type StepExecuteResponse = {
  session: WorkflowSession;
  step_output?: Record<string, any>;
  message: string;
};

export type GenerateOutputResponse = {
  status: string;
  download_url?: string;
  message: string;
};

export async function fetchWorkflows(): Promise<WorkflowListResponse> {
  return request<WorkflowListResponse>("/workbench/workflows");
}

export async function fetchWorkflow(workflowId: string): Promise<WorkflowDefinition> {
  const res = await request<{ workflow: WorkflowDefinition }>(`/workbench/workflows/${workflowId}`);
  return res.workflow;
}

export async function startWorkflowSession(
  userId: string,
  workflowId: string,
  inputs?: Record<string, any>,
): Promise<StartSessionResponse> {
  return request<StartSessionResponse>("/workbench/sessions", {
    method: "POST",
    headers: vaultHeaders(userId),
    body: JSON.stringify({ workflow_id: workflowId, inputs: inputs || {} }),
  });
}

export async function getWorkflowSession(
  userId: string,
  sessionId: string,
): Promise<{ session: WorkflowSession }> {
  return request<{ session: WorkflowSession }>(`/workbench/sessions/${sessionId}`, {
    headers: vaultHeaders(userId),
  });
}

export async function executeWorkflowStep(
  userId: string,
  sessionId: string,
  stepInput?: { step_id: string; data: Record<string, any> },
): Promise<StepExecuteResponse> {
  return request<StepExecuteResponse>(`/workbench/sessions/${sessionId}/step`, {
    method: "POST",
    headers: vaultHeaders(userId),
    body: JSON.stringify(stepInput || null),
    timeoutMs: 5 * 60 * 1000, // 5 minutes — LLM + external API calls take time
  });
}

export async function listWorkflowSessions(
  userId: string,
): Promise<WorkflowSession[]> {
  const res = await request<Array<{ session: WorkflowSession }>>("/workbench/sessions", {
    headers: vaultHeaders(userId),
  });
  return res.map((r) => r.session);
}

export async function generateWorkflowOutput(
  userId: string,
  sessionId: string,
  format: string,
): Promise<GenerateOutputResponse> {
  return request<GenerateOutputResponse>(`/workbench/sessions/${sessionId}/generate`, {
    method: "POST",
    headers: vaultHeaders(userId),
    body: JSON.stringify({ session_id: sessionId, format }),
    timeoutMs: 3 * 60 * 1000, // 3 minutes for report generation
  });
}

// --- Multimodal Chat API ---

export type MultimodalChatRequest = {
  message: string;
  session_id?: string;
  user_id?: string;
  files?: File[];
};

export type MultimodalChatResponse = ChatResponse & {
  media?: { videos?: Array<{ title: string; url: string; thumbnail?: string }> };
};

/**
 * Send a multimodal message with files/images to the chat API.
 * Handles FormData encoding and file uploads with progress tracking.
 */
export async function sendMultimodalChatMessage(
  payload: MultimodalChatRequest,
  onProgress?: (progress: number) => void
): Promise<MultimodalChatResponse> {
  const formData = new FormData();

  // Add text fields
  formData.append("message", payload.message);
  if (payload.session_id) {
    formData.append("session_id", payload.session_id);
  }
  if (payload.user_id) {
    formData.append("user_id", payload.user_id);
  }

  // Add files
  if (payload.files && payload.files.length > 0) {
    payload.files.forEach((file) => {
      formData.append("files", file);
    });
  }

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();

    // Track upload progress
    if (onProgress) {
      xhr.upload.addEventListener("progress", (event) => {
        if (event.lengthComputable) {
          const percentComplete = (event.loaded / event.total) * 100;
          onProgress(Math.round(percentComplete));
        }
      });
    }

    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const response = JSON.parse(xhr.responseText) as MultimodalChatResponse;
          resolve(response);
        } catch (error) {
          reject(new Error("Failed to parse response"));
        }
      } else {
        reject(new Error(`Upload failed (${xhr.status}): ${xhr.responseText}`));
      }
    });

    xhr.addEventListener("error", () => {
      reject(new Error("Network error during upload"));
    });

    xhr.addEventListener("abort", () => {
      reject(new Error("Upload cancelled"));
    });

    xhr.open("POST", `${API_URL}/chat/multimodal`);
    // Add auth headers for proper user ID resolution
    try {
      const token = localStorage.getItem("clarity_auth_token");
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    } catch {
      // localStorage not available
    }
    if (payload.user_id) xhr.setRequestHeader("X-User-Id", payload.user_id);
    xhr.send(formData);
  });
}

/**
 * Stream a multimodal message with files using Server-Sent Events.
 */
export async function* streamMultimodalChatMessage(
  payload: MultimodalChatRequest,
  onProgress?: (progress: number) => void
): AsyncGenerator<
  | { type: "token"; content: string }
  | { type: "done"; response: string; session_id?: string; tools_used?: string[] }
  | { type: "vault_action"; tool: string; raw_output: string }
  | { type: "error"; message: string }
> {
  const formData = new FormData();

  // Add text fields
  formData.append("message", payload.message);
  if (payload.session_id) {
    formData.append("session_id", payload.session_id);
  }
  if (payload.user_id) {
    formData.append("user_id", payload.user_id);
  }

  // Add files
  if (payload.files && payload.files.length > 0) {
    payload.files.forEach((file) => {
      formData.append("files", file);
    });
  }

  // Build headers with auth token (do NOT set Content-Type — browser sets it with boundary for FormData)
  const headers: Record<string, string> = {};
  try {
    const token = localStorage.getItem("clarity_auth_token");
    if (token) headers["Authorization"] = `Bearer ${token}`;
  } catch {
    // localStorage not available
  }
  if (payload.user_id) headers["X-User-Id"] = payload.user_id;

  const res = await fetch(`${API_URL}/chat/multimodal`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (!res.ok) {
    yield { type: "error" as const, message: await res.text().catch(() => "Stream failed") };
    return;
  }

  const reader = res.body?.getReader();
  if (!reader) {
    yield { type: "error" as const, message: "No response body" };
    return;
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let currentEvent = "";
  let currentData = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      for (const line of lines) {
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          currentData = line.slice(5).trim();
        } else if (line === "") {
          // Empty line signals end of SSE message
          if (currentEvent && currentData) {
            try {
              const data = JSON.parse(currentData) as Record<string, unknown>;
              if (currentEvent === "token" && typeof data.content === "string") {
                yield { type: "token", content: data.content };
              } else if (currentEvent === "done") {
                const response = typeof data.full_response === "string" ? data.full_response : "";
                yield {
                  type: "done",
                  response,
                  session_id: data.session_id as string | undefined,
                  tools_used: data.tools_used as string[] | undefined,
                };
              } else if (currentEvent === "vault_action") {
                yield {
                  type: "vault_action" as const,
                  tool: (data.tool as string) || "",
                  raw_output: (data.raw_output as string) || "",
                };
              } else if (currentEvent === "error") {
                yield { type: "error", message: (data.content as string) || "Stream error" };
              }
            } catch (parseErr) {
              console.error("SSE parse error:", parseErr, { currentEvent, currentData });
            }
          }
          currentEvent = "";
          currentData = "";
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

// --- Vault Alerts ---

export type VaultAlert = {
  type: string;
  severity: "critical" | "warning" | "info";
  title: string;
  message: string;
  relatedDocId?: string;
  actionLabel?: string;
};

export type VaultAlertsResponse = {
  status: string;
  alerts: VaultAlert[];
  count: number;
};

export async function getVaultAlerts(userId: string): Promise<VaultAlertsResponse> {
  return request<VaultAlertsResponse>("/vault/alerts", {
    headers: vaultHeaders(userId),
  });
}

// --- Reminders ---

export interface Reminder {
  id: string;
  type: string;
  title: string;
  message: string;
  documentType?: string;
  dueAt: string;
  status: "pending" | "snoozed" | "completed" | "dismissed";
  createdAt: string;
  source: string;
}

export async function getReminders(userId: string, status?: string): Promise<Reminder[]> {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  const qs = params.toString();
  const res = await fetch(
    `${API_URL}/vault/reminders${qs ? `?${qs}` : ""}`,
    { headers: { "X-User-Id": userId } },
  );
  if (!res.ok) return [];
  const data = await res.json();
  return data.reminders || [];
}

export async function snoozeReminder(userId: string, reminderId: string, hours = 24): Promise<boolean> {
  const res = await fetch(
    `${API_URL}/vault/reminders/${reminderId}/snooze?hours=${hours}`,
    { method: "POST", headers: { "X-User-Id": userId } },
  );
  return res.ok;
}

export async function completeReminder(userId: string, reminderId: string): Promise<boolean> {
  const res = await fetch(
    `${API_URL}/vault/reminders/${reminderId}/complete`,
    { method: "POST", headers: { "X-User-Id": userId } },
  );
  return res.ok;
}

export async function dismissReminder(userId: string, reminderId: string): Promise<boolean> {
  const res = await fetch(
    `${API_URL}/vault/reminders/${reminderId}`,
    { method: "DELETE", headers: { "X-User-Id": userId } },
  );
  return res.ok;
}

// --- Vault Export ---

export async function exportVaultData(userId: string): Promise<Blob> {
  const res = await fetch(`${API_URL}/vault/export`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-User-Id": userId,
    },
    body: JSON.stringify({ exportType: "full", documentIds: [], sections: [] }),
  });
  if (!res.ok) {
    throw new Error("Export failed");
  }
  return res.blob();
}

// --- Chat History ---

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export async function listChatSessions(
  userId: string,
): Promise<{ sessions: ChatSession[] }> {
  return request<{ sessions: ChatSession[] }>("/chat/sessions", {
    headers: userHeaders(userId),
  });
}

export async function getChatMessages(
  sessionId: string,
  userId: string,
): Promise<{ messages: ChatMessage[]; session_id: string }> {
  return request<{ messages: ChatMessage[]; session_id: string }>(
    `/chat/sessions/${sessionId}/messages`,
    { headers: userHeaders(userId) },
  );
}

export async function deleteChatSession(
  sessionId: string,
  userId: string,
): Promise<void> {
  await request<{ status: string }>(`/chat/sessions/${sessionId}`, {
    method: "DELETE",
    headers: userHeaders(userId),
  });
}

export async function exportChatSession(
  sessionId: string,
  userId: string,
  format: "pdf" | "html" = "pdf",
): Promise<void> {
  const token = localStorage.getItem("clarity_auth_token");
  const res = await fetch(
    `${API_URL}/chat/sessions/${sessionId}/export?format=${format}`,
    {
      headers: {
        Authorization: token ? `Bearer ${token}` : "",
        "X-User-ID": userId,
      },
    },
  );
  if (!res.ok) throw new Error(`Export failed: ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  const ext = format === "pdf" ? "pdf" : "html";
  a.download = `Clarity_Chat_${sessionId.slice(0, 8)}.${ext}`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// --- Search ---

export type SearchResult = {
  id?: string;
  title?: string;
  snippet?: string;
  fileName?: string;
  documentType?: string;
  summary?: string;
  score?: number;
  vectorScore?: number;
  keywordScore?: number;
  matchType?: "vector" | "keyword" | "hybrid";
  [key: string]: any;
};

export type SearchFilters = {
  documentType?: string;
  collectionId?: string;
  tags?: string[];
  statusOnly?: string;
  dateRange?: { from?: string; to?: string };
};

export type SearchResponse = {
  query: string;
  timestamp: string;
  results: {
    news: SearchResult[];
    vault: SearchResult[];
    market: SearchResult[];
  };
  summary: {
    total: number;
    news_count: number;
    vault_count: number;
    market_count: number;
    semantic_enabled?: boolean;
    filters_applied?: SearchFilters;
  };
  error?: string;
};

// --- Vault Access PIN ---

export async function getVaultPinStatus(
  userId: string,
): Promise<{ pinEnabled: boolean }> {
  return request<{ pinEnabled: boolean }>("/vault/pin/status", {
    headers: vaultHeaders(userId),
  });
}

export async function setupVaultPin(
  userId: string,
  pin: string,
): Promise<{ status: string; message: string }> {
  return request<{ status: string; message: string }>("/vault/pin/setup", {
    method: "POST",
    headers: vaultHeaders(userId),
    body: JSON.stringify({ pin }),
  });
}

export async function verifyVaultPin(
  userId: string,
  pin: string,
): Promise<{ status: string; vaultToken: string; expiresIn: number }> {
  return request<{ status: string; vaultToken: string; expiresIn: number }>("/vault/pin/verify", {
    method: "POST",
    headers: vaultHeaders(userId),
    body: JSON.stringify({ pin }),
  });
}

export async function removeVaultPin(
  userId: string,
): Promise<{ status: string; message: string }> {
  return request<{ status: string; message: string }>("/vault/pin", {
    method: "DELETE",
    headers: vaultHeaders(userId),
  });
}

// --- Clarity AI API ---

export async function getClarityAIAnomalies(
  userId: string,
  financialYear?: string,
): Promise<{ status: string; anomalies: any }> {
  const params = financialYear ? `?financialYear=${financialYear}` : "";
  return request<{ status: string; anomalies: any }>(`/clarity-ai/anomalies${params}`, {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAICalendar(
  userId: string,
): Promise<{ status: string; calendar: any }> {
  return request<{ status: string; calendar: any }>("/clarity-ai/calendar", {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAISmartRequests(
  userId: string,
): Promise<{ status: string; smartRequests: any }> {
  return request<{ status: string; smartRequests: any }>("/clarity-ai/smart-requests", {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAICompareYears(
  userId: string,
  fy1: string,
  fy2: string,
): Promise<{ status: string; comparison: any }> {
  return request<{ status: string; comparison: any }>(`/clarity-ai/compare-years?fy1=${fy1}&fy2=${fy2}`, {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAIExpenses(
  userId: string,
): Promise<{ status: string; expenses: any }> {
  return request<{ status: string; expenses: any }>("/clarity-ai/expenses", {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAIGoals(
  userId: string,
  financialYear?: string,
): Promise<{ status: string; goals: any }> {
  const params = financialYear ? `?financialYear=${financialYear}` : "";
  return request<{ status: string; goals: any }>(`/clarity-ai/goals${params}`, {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAIITRPrefill(
  userId: string,
  financialYear?: string,
): Promise<{ status: string; itrPrefill: any }> {
  const params = financialYear ? `?financialYear=${financialYear}` : "";
  return request<{ status: string; itrPrefill: any }>(`/clarity-ai/itr-prefill${params}`, {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAIFamilyFinance(
  userId: string,
): Promise<{ status: string; familyFinance: any }> {
  return request<{ status: string; familyFinance: any }>("/clarity-ai/family", {
    headers: vaultHeaders(userId),
  });
}

export async function getClarityAIOverview(
  userId: string,
): Promise<{ status: string; overview: any }> {
  return request<{ status: string; overview: any }>("/clarity-ai/overview", {
    headers: vaultHeaders(userId),
  });
}

// --- Research & Market Data ---

export type StockFundamentals = {
  symbol: string;
  company_name: string;
  sector: string;
  industry: string;
  description: string;
  current_price: number;
  previous_close: number;
  day_high: number;
  day_low: number;
  fifty_two_week_high: number;
  fifty_two_week_low: number;
  volume: number;
  avg_volume: number;
  market_cap: number;
  pe_ratio: number;
  forward_pe: number;
  pb_ratio: number;
  ev_ebitda: number;
  dividend_yield: number;
  roe: number;
  net_profit_margin: number;
  operating_margin: number;
  debt_to_equity: number;
  current_ratio: number;
  free_cash_flow: number;
  revenue_growth: number;
  earnings_growth: number;
  revenue: number;
  earnings_per_share: number;
  book_value: number;
  currency: string;
  exchange: string;
  timestamp: string;
  [key: string]: unknown;
};

export type InsiderTrade = {
  insider_name: string;
  transaction: string;
  shares: number;
  value: number;
  date: string;
  ownership: string;
};

export type InsiderTradesResponse = {
  symbol: string;
  trades: InsiderTrade[];
  count: number;
  timestamp: string;
};

export type ShareholdingPattern = {
  promoter_holding: number;
  promoter_change_3m: number;
  fii_holding: number;
  fii_change_3m: number;
  dii_holding: number;
  dii_change_3m: number;
  public_holding: number;
  pledged_shares: number;
  last_updated: string;
};

export type StockNewsItem = {
  title: string;
  snippet: string;
  url: string;
  source: string;
  published_date: string;
};

export type StockNewsResponse = {
  symbol: string;
  news: StockNewsItem[];
  timestamp: string;
};

export type PricePoint = {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

export type PriceHistoryResponse = {
  symbol: string;
  period: string;
  interval: string;
  data: PricePoint[];
  timestamp: string;
};

export type StockComparisonResponse = {
  stock1: Record<string, unknown>;
  stock2: Record<string, unknown>;
  comparison_categories?: Record<string, unknown[]>;
  price_charts?: Record<string, unknown[]>;
  ai_insights?: Record<string, string>;
  recommendation?: string;
  timestamp: string;
};

export type ResearchReportPreview = {
  rating: string;
  target_price: number;
  highlights: string[];
  thesis: string;
};

export type ResearchReportResponse = {
  symbol: string;
  format: string;
  status: string;
  report_id?: string;
  download_url?: string;
  preview?: ResearchReportPreview;
  report?: Record<string, unknown>;
  pages?: number;
  generated_at: string;
  error?: string;
};

export async function fetchStockFundamentals(symbol: string): Promise<StockFundamentals> {
  return request<StockFundamentals>(`/api/market/stock/${encodeURIComponent(symbol)}/fundamentals`);
}

export async function fetchStockInsiders(symbol: string, months = 6): Promise<InsiderTradesResponse> {
  return request<InsiderTradesResponse>(`/api/market/stock/${encodeURIComponent(symbol)}/insiders?months=${months}`);
}

export async function fetchStockShareholding(symbol: string): Promise<ShareholdingPattern> {
  return request<ShareholdingPattern>(`/api/market/stock/${encodeURIComponent(symbol)}/shareholding`);
}

export async function fetchStockNews(symbol: string): Promise<StockNewsResponse> {
  return request<StockNewsResponse>(`/api/market/stock/${encodeURIComponent(symbol)}/news`);
}

export async function fetchStockHistory(
  symbol: string,
  period = "1y",
  interval = "1d",
): Promise<PriceHistoryResponse> {
  return request<PriceHistoryResponse>(
    `/api/market/stock/${encodeURIComponent(symbol)}/history?period=${period}&interval=${interval}`,
  );
}

export async function compareStocks(
  stock1: string,
  stock2: string,
  aiInsights = true,
): Promise<StockComparisonResponse> {
  return request<StockComparisonResponse>(
    `/api/market/compare/v2?stock1=${encodeURIComponent(stock1)}&stock2=${encodeURIComponent(stock2)}&ai_insights=${aiInsights}`,
  );
}

export async function generateResearchReport(
  symbol: string,
  format: "pdf" | "json" = "json",
  reportType = "full",
  userId?: string,
): Promise<ResearchReportResponse> {
  return request<ResearchReportResponse>("/api/research/generate", {
    method: "POST",
    headers: userId ? userHeaders(userId) : undefined,
    body: JSON.stringify({
      symbol,
      format,
      report_type: reportType,
      include_technical: true,
      include_news: true,
      user_id: userId,
    }),
  });
}

export async function fetchResearchPreview(symbol: string): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(`/api/research/preview/${encodeURIComponent(symbol)}`);
}

// --- Search ---

export async function searchGlobal(
  query: string,
  options?: {
    sources?: string[]; // 'news', 'vault', 'market'
    userId?: string;
    semantic?: boolean;
    filters?: SearchFilters;
    topK?: number;
  }
): Promise<SearchResponse> {
  const params = new URLSearchParams({
    q: query,
  });

  if (options?.sources && options.sources.length > 0) {
    params.append("sources", options.sources.join(","));
  }

  if (options?.semantic) {
    params.append("semantic", "true");
  }

  if (options?.topK) {
    params.append("top_k", String(options.topK));
  }

  if (options?.filters) {
    params.append("filters", JSON.stringify(options.filters));
  }

  return request<SearchResponse>(`/api/search?${params}`, {
    method: "GET",
    headers: options?.userId ? userHeaders(options.userId) : undefined,
  });
}
