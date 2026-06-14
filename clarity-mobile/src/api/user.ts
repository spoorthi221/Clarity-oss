import { apiRequest } from "@/src/api/client";
import { UserMe } from "@/src/api/types";

export async function getUserMe(): Promise<UserMe> {
  return apiRequest<UserMe>("/user/me");
}

/**
 * Fetch the current user with exponential backoff.
 * Used right after sign-in/registration so a transient failure on the
 * first /user/me call does not trap the user in onboarding forever.
 */
export async function getUserMeWithRetry(
  maxAttempts = 3,
  baseDelayMs = 400,
): Promise<UserMe> {
  let lastError: unknown;
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    try {
      return await getUserMe();
    } catch (error) {
      lastError = error;
      if (attempt < maxAttempts - 1) {
        const delay = baseDelayMs * 2 ** attempt;
        await new Promise((resolve) => setTimeout(resolve, delay));
      }
    }
  }
  throw lastError instanceof Error ? lastError : new Error("Failed to fetch user profile.");
}

export async function getOnboarding(): Promise<{
  onboarding: Record<string, unknown> | null;
  completed: boolean;
}> {
  return apiRequest<{ onboarding: Record<string, unknown> | null; completed: boolean }>(
    "/user/onboarding",
  );
}

export async function saveOnboarding(data: Record<string, unknown>): Promise<{
  status: string;
  completed: boolean;
}> {
  return apiRequest<{ status: string; completed: boolean }>("/user/onboarding", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export type UpdateProfilePayload = {
  name?: string;
  phone?: string;
  investor_type?: string;
  interests?: string[];
};

export async function updateProfile(
  payload: UpdateProfilePayload,
): Promise<{ status: string; message: string }> {
  return apiRequest<{ status: string; message: string }>("/user/profile", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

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

export async function getUserSettings(): Promise<{ settings: UserSettings }> {
  return apiRequest<{ settings: UserSettings }>("/user/settings");
}

export async function updateUserSettings(
  payload: Partial<UserSettings>,
): Promise<{ status: string }> {
  return apiRequest<{ status: string }>("/user/settings", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}
