import { API_URL } from "@/src/api/config";
import { refreshFirebaseToken } from "@/src/api/firebase-token";
import { useAuthStore } from "@/src/state/auth-store";

type RequestOptions = RequestInit & {
  timeoutMs?: number;
  skipAuthRefresh?: boolean;
};

function isVaultRoute(path: string): boolean {
  return path.startsWith("/vault/");
}

function canRetry401(path: string): boolean {
  return !path.startsWith("/auth/") && !path.startsWith("/vault/pin");
}

async function performRequest(
  path: string,
  options?: RequestOptions,
  overrideToken?: string,
): Promise<Response> {
  const { timeoutMs, headers: inputHeaders, ...rest } = options || {};
  const state = useAuthStore.getState();

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs ?? 30_000);

  try {
    const headers = new Headers(inputHeaders || undefined);
    const bodyIsFormData = typeof FormData !== "undefined" && rest.body instanceof FormData;

    if (!bodyIsFormData && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const token = overrideToken ?? state.token;
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    if (state.user?.id && !headers.has("X-User-Id")) {
      headers.set("X-User-Id", state.user.id);
    }

    if (isVaultRoute(path) && !path.startsWith("/vault/pin")) {
      if (state.vaultToken && !headers.has("X-Vault-Token")) {
        headers.set("X-Vault-Token", state.vaultToken);
      }
    }

    return await fetch(`${API_URL}${path}`, {
      ...rest,
      headers,
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timeout);
  }
}

async function toApiError(response: Response): Promise<Error> {
  const text = await response.text();
  let message = text || `Request failed (${response.status})`;

  try {
    const json = JSON.parse(text) as {
      detail?: unknown;
      message?: unknown;
      error?: unknown;
    };
    const raw = json.detail ?? json.message ?? json.error;
    if (typeof raw === "string") {
      message = raw;
    } else if (Array.isArray(raw)) {
      message = raw
        .map((entry) => {
          if (
            entry &&
            typeof entry === "object" &&
            "msg" in entry &&
            typeof (entry as { msg?: unknown }).msg === "string"
          ) {
            return (entry as { msg: string }).msg;
          }
          return JSON.stringify(entry);
        })
        .join(", ");
    } else if (raw && typeof raw === "object") {
      message = JSON.stringify(raw);
    }
  } catch {
    // Keep original text when response is not JSON.
  }

  return new Error(message);
}

export async function apiRequest<T>(path: string, options?: RequestOptions): Promise<T> {
  try {
    let response = await performRequest(path, options);

    if (response.status === 401 && canRetry401(path) && !options?.skipAuthRefresh) {
      const { authMethod, updateToken, signOut } = useAuthStore.getState();

      if (authMethod === "firebase") {
        const refreshed = await refreshFirebaseToken();
        if (refreshed) {
          await updateToken(refreshed);
          response = await performRequest(path, { ...options, skipAuthRefresh: true }, refreshed);
          if (response.ok) {
            return (await response.json()) as T;
          }
        }
      }

      await signOut();
      throw new Error("Session expired. Please sign in again.");
    }

    if (response.status === 423 && isVaultRoute(path) && !path.startsWith("/vault/pin")) {
      await useAuthStore.getState().markVaultLocked();
      throw new Error("Vault session expired. Please enter your vault PIN again.");
    }

    if (!response.ok) {
      throw await toApiError(response);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (
      typeof error === "object" &&
      error !== null &&
      "name" in error &&
      (error as { name?: string }).name === "AbortError"
    ) {
      throw new Error("Request timed out. Please check your connection and try again.");
    }

    if (
      error instanceof TypeError ||
      (typeof error === "object" &&
        error !== null &&
        "message" in error &&
        typeof (error as { message?: unknown }).message === "string" &&
        (error as { message: string }).message.includes("Network request failed"))
    ) {
      throw new Error(
        `Network request failed. Verify backend is reachable at ${API_URL} and running on port 8000.`,
      );
    }

    throw error;
  }
}
