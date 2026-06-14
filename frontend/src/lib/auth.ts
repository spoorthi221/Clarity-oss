import type { AppUser } from "./api";

const AUTH_USER_KEY = "clarity_auth_user";
const AUTH_TOKEN_KEY = "clarity_auth_token";
const AUTH_METHOD_KEY = "clarity_auth_method";
const ONBOARDING_KEY = "clarity_onboarding_completed";

export function getCurrentUser(): AppUser | null {
  const raw = localStorage.getItem(AUTH_USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AppUser;
  } catch {
    return null;
  }
}

export function getAuthToken(): string | null {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function isOnboardingCompleted(): boolean {
  return localStorage.getItem(ONBOARDING_KEY) === "true";
}

export function setOnboardingCompleted(completed: boolean) {
  if (completed) {
    localStorage.setItem(ONBOARDING_KEY, "true");
  } else {
    localStorage.removeItem(ONBOARDING_KEY);
  }
}

export function getAuthMethod(): "jwt" | "firebase" | null {
  return localStorage.getItem(AUTH_METHOD_KEY) as "jwt" | "firebase" | null;
}

export function setCurrentUser(user: AppUser, token?: string | null, method: "jwt" | "firebase" = "jwt") {
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
  localStorage.setItem(AUTH_METHOD_KEY, method);
  if (token) {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
  }
}

export function clearCurrentUser() {
  localStorage.removeItem(AUTH_USER_KEY);
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem(AUTH_METHOD_KEY);
  localStorage.removeItem(ONBOARDING_KEY);
}

/**
 * Decode the JWT payload (middle segment) and return the `exp` claim
 * as milliseconds since epoch, or null if the token is missing/malformed.
 */
export function getTokenExpiryMs(): number | null {
  const token = getAuthToken();
  if (!token) return null;
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const payload = JSON.parse(atob(parts[1]));
    if (typeof payload.exp !== "number") return null;
    return payload.exp * 1000; // JWT exp is in seconds
  } catch {
    return null;
  }
}

/**
 * Returns true if the stored JWT token's `exp` claim is in the past
 * (or if there is no token at all).
 */
export function isTokenExpired(): boolean {
  const expiryMs = getTokenExpiryMs();
  if (expiryMs === null) return true;
  return Date.now() >= expiryMs;
}
