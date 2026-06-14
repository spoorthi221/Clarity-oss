import * as SecureStore from "expo-secure-store";
import * as Sentry from "@sentry/react-native";
import { AppUser, AuthMethod } from "@/src/api/types";

const KEYS = {
  authUser: "clarity_auth_user",
  authToken: "clarity_auth_token",
  authMethod: "clarity_auth_method",
  onboarding: "clarity_onboarding_completed",
  vaultToken: "clarity_vault_token",
  vaultExpiresAt: "clarity_vault_expires_at",
} as const;

// AFTER_FIRST_UNLOCK keeps auth/session items readable while the device is
// locked, as long as the user has unlocked it at least once since boot. This
// is required for background token refresh and push-notification handlers
// that may run before the user foregrounds the app. Android ignores this
// option (expo-secure-store handles encryption uniformly there).
const SECURE_OPTIONS: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK,
};

// iOS Keychain has a practical ~2KB limit per item; expo-secure-store warns
// past 2048 bytes and may reject the write. We check at 1800 bytes to leave
// a safety margin and surface the warning to Sentry before the platform
// rejects the call. This is advisory only — the write is still attempted.
const MAX_SECURE_STORE_BYTES = 1800;

function checkStorageSize(key: string, value: string): boolean {
  const bytes = new TextEncoder().encode(value).length;
  if (bytes > MAX_SECURE_STORE_BYTES) {
    Sentry.captureMessage("SecureStore value approaching size limit", {
      level: "warning",
      extra: { key, bytes },
    });
    return false;
  }
  return true;
}

export type PersistedSession = {
  user: AppUser | null;
  token: string | null;
  authMethod: AuthMethod | null;
  onboardingComplete: boolean;
  vaultToken: string | null;
  vaultExpiresAt: number | null;
};

// Storage failures are non-fatal at the call site (callers fall back to
// in-memory state or treat the user as signed out), but they must not be
// silent — invisible Keychain/EncryptedSharedPreferences errors mask
// jailbroken-device, full-disk, and corruption issues that surface as
// involuntary sign-outs on the next cold start. We surface them to Sentry
// without re-throwing. Only the key name is included in extras; the value
// (which may be a token or PII) is never logged.
function reportStorageError(
  error: unknown,
  operation: "read" | "write" | "delete",
  key: string,
): void {
  Sentry.captureException(error, {
    tags: { storage_operation: operation },
    extra: { key },
  });
}

async function getItem(key: string): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(key, SECURE_OPTIONS);
  } catch (error) {
    reportStorageError(error, "read", key);
    return null;
  }
}

async function setItem(key: string, value: string): Promise<void> {
  // Soft warning when over the iOS Keychain limit; the write proceeds
  // regardless so transient growth doesn't break sign-in for real users.
  checkStorageSize(key, value);
  try {
    await SecureStore.setItemAsync(key, value, SECURE_OPTIONS);
  } catch (error) {
    reportStorageError(error, "write", key);
  }
}

async function deleteItem(key: string): Promise<void> {
  try {
    await SecureStore.deleteItemAsync(key, SECURE_OPTIONS);
  } catch (error) {
    reportStorageError(error, "delete", key);
  }
}

export async function readPersistedSession(): Promise<PersistedSession> {
  const [rawUser, token, rawMethod, rawOnboarding, vaultToken, rawExpiresAt] = await Promise.all([
    getItem(KEYS.authUser),
    getItem(KEYS.authToken),
    getItem(KEYS.authMethod),
    getItem(KEYS.onboarding),
    getItem(KEYS.vaultToken),
    getItem(KEYS.vaultExpiresAt),
  ]);

  let user: AppUser | null = null;
  if (rawUser) {
    try {
      user = JSON.parse(rawUser) as AppUser;
    } catch {
      user = null;
    }
  }

  const authMethod = rawMethod === "firebase" || rawMethod === "jwt" ? rawMethod : null;

  // Parse the persisted expiry; treat unparseable / non-positive values as
  // "no expiry recorded" so a corrupted entry doesn't leave the vault locked
  // forever or unlocked forever — bootstrap will then fall back to the
  // server-enforced 423 path on the next request.
  let vaultExpiresAt: number | null = null;
  if (rawExpiresAt) {
    const parsed = Number(rawExpiresAt);
    if (Number.isFinite(parsed) && parsed > 0) {
      vaultExpiresAt = parsed;
    }
  }

  return {
    user,
    token: token || null,
    authMethod,
    onboardingComplete: rawOnboarding === "true",
    vaultToken: vaultToken || null,
    vaultExpiresAt,
  };
}

export async function persistAuthSession(input: {
  user: AppUser;
  token: string;
  authMethod: AuthMethod;
}): Promise<void> {
  await Promise.all([
    setItem(KEYS.authUser, JSON.stringify(input.user)),
    setItem(KEYS.authToken, input.token),
    setItem(KEYS.authMethod, input.authMethod),
  ]);
}

export async function persistOnboardingComplete(completed: boolean): Promise<void> {
  if (completed) {
    await setItem(KEYS.onboarding, "true");
    return;
  }
  await deleteItem(KEYS.onboarding);
}

export async function persistVaultToken(token: string | null): Promise<void> {
  if (!token) {
    await deleteItem(KEYS.vaultToken);
    return;
  }
  await setItem(KEYS.vaultToken, token);
}

export async function persistVaultExpiry(expiresAt: number | null): Promise<void> {
  if (!expiresAt || expiresAt <= 0) {
    await deleteItem(KEYS.vaultExpiresAt);
    return;
  }
  await setItem(KEYS.vaultExpiresAt, String(expiresAt));
}

export async function persistAuthToken(token: string | null): Promise<void> {
  if (!token) {
    await deleteItem(KEYS.authToken);
    return;
  }
  await setItem(KEYS.authToken, token);
}

export async function clearAuthSession(): Promise<void> {
  await Promise.all([
    deleteItem(KEYS.authUser),
    deleteItem(KEYS.authToken),
    deleteItem(KEYS.authMethod),
    deleteItem(KEYS.onboarding),
    deleteItem(KEYS.vaultToken),
    deleteItem(KEYS.vaultExpiresAt),
  ]);
}
