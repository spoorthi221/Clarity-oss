import { create } from "zustand";
import { AppUser, AuthMethod } from "@/src/api/types";
import { signOutFirebase } from "@/src/auth/firebase-auth";
import {
  clearAuthSession,
  persistAuthSession,
  persistAuthToken,
  persistOnboardingComplete,
  persistVaultExpiry,
  persistVaultToken,
  readPersistedSession,
} from "@/src/storage/session-storage";

/**
 * Minimum time the app must stay backgrounded before we auto-lock the vault
 * on resume. The auto-lock behavior is also triggered by the server-side
 * vault-session TTL (see setVaultToken / expiresInSec). Exposed as a named
 * constant so it can later be made configurable from Settings.
 */
export const VAULT_BACKGROUND_LOCK_MS = 5 * 60_000;

let vaultExpiryTimer: ReturnType<typeof setTimeout> | null = null;

function clearVaultExpiryTimer(): void {
  if (vaultExpiryTimer) {
    clearTimeout(vaultExpiryTimer);
    vaultExpiryTimer = null;
  }
}

type AuthState = {
  isHydrated: boolean;
  isAuthenticated: boolean;
  isVaultUnlocked: boolean;
  onboardingComplete: boolean;
  user: AppUser | null;
  token: string | null;
  authMethod: AuthMethod | null;
  vaultToken: string | null;
  bootstrap: () => Promise<void>;
  setSession: (payload: {
    user: AppUser;
    token: string;
    authMethod?: AuthMethod;
    onboardingComplete?: boolean;
  }) => Promise<void>;
  signInMock: (options?: { onboardingComplete?: boolean }) => Promise<void>;
  updateToken: (token: string | null) => Promise<void>;
  setOnboardingComplete: (completed: boolean) => Promise<void>;
  completeOnboarding: () => Promise<void>;
  setVaultToken: (token: string | null, expiresInSec?: number) => Promise<void>;
  markVaultLocked: () => Promise<void>;
  signOut: () => Promise<void>;
};

export const useAuthStore = create<AuthState>((set) => ({
  isHydrated: false,
  isAuthenticated: false,
  isVaultUnlocked: false,
  onboardingComplete: false,
  user: null,
  token: null,
  authMethod: null,
  vaultToken: null,
  bootstrap: async () => {
    const persisted = await readPersistedSession();
    const isAuthenticated = Boolean(persisted.token && persisted.user);

    // Rehydrate the vault auto-lock timer. Three cases:
    //  1. No token persisted → vault is locked, nothing to schedule.
    //  2. Token + valid future expiry → schedule the remainder.
    //  3. Token but expiry already passed (or missing) → treat as locked
    //     and clear the stale token from storage so the next foreground
    //     can't read it back. Server enforces TTL via 423; this just keeps
    //     the client UI honest.
    let vaultUnlocked = false;
    if (persisted.vaultToken) {
      const now = Date.now();
      if (persisted.vaultExpiresAt && persisted.vaultExpiresAt > now) {
        vaultUnlocked = true;
        const remainingMs = persisted.vaultExpiresAt - now;
        clearVaultExpiryTimer();
        vaultExpiryTimer = setTimeout(() => {
          void useAuthStore.getState().markVaultLocked();
        }, remainingMs);
      } else {
        await persistVaultToken(null);
        await persistVaultExpiry(null);
      }
    }

    set({
      isHydrated: true,
      isAuthenticated,
      isVaultUnlocked: vaultUnlocked,
      onboardingComplete: persisted.onboardingComplete,
      user: persisted.user,
      token: persisted.token,
      authMethod: persisted.authMethod,
      vaultToken: vaultUnlocked ? persisted.vaultToken : null,
    });
  },
  setSession: async (payload) => {
    const nextAuthMethod = payload.authMethod ?? "jwt";
    await persistAuthSession({
      user: payload.user,
      token: payload.token,
      authMethod: nextAuthMethod,
    });
    const completed = payload.onboardingComplete ?? false;
    await persistOnboardingComplete(completed);
    set({
      isAuthenticated: true,
      onboardingComplete: completed,
      user: payload.user,
      token: payload.token,
      authMethod: nextAuthMethod,
    });
  },
  signInMock: async (options) => {
    if (!__DEV__) {
      // Mock sign-in is a development-only affordance. In production builds
      // the implementation is a no-op so mock credentials can never ship to
      // real users, and the body tree-shakes out under Metro's minifier.
      return;
    }
    const onboardingComplete = options?.onboardingComplete ?? false;
    const mockUser: AppUser = {
      id: "mock-user-id3",
      name: "Clarity Mock User",
      email: "mock@clarity.app",
      phone: "+0000000000",
      photoURL: "",
      investor_type: "individual",
      interests: ["equity", "tax"],
      is_verified: true,
    };
    const mockToken = "mock-token-step5";
    await persistAuthSession({
      user: mockUser,
      token: mockToken,
      authMethod: "jwt",
    });
    await persistOnboardingComplete(onboardingComplete);
    set({
      isAuthenticated: true,
      onboardingComplete,
      user: mockUser,
      token: mockToken,
      authMethod: "jwt",
    });
  },
  updateToken: async (token) => {
    await persistAuthToken(token);
    set((state) => ({
      token,
      isAuthenticated: Boolean(token && state.user),
    }));
  },
  setOnboardingComplete: async (completed) => {
    await persistOnboardingComplete(completed);
    set({ onboardingComplete: completed });
  },
  completeOnboarding: async () => {
    await persistOnboardingComplete(true);
    set({ onboardingComplete: true });
  },
  setVaultToken: async (token, expiresInSec) => {
    clearVaultExpiryTimer();
    await persistVaultToken(token);
    if (token && expiresInSec && expiresInSec > 0) {
      const expiresAt = Date.now() + expiresInSec * 1000;
      await persistVaultExpiry(expiresAt);
      vaultExpiryTimer = setTimeout(() => {
        void useAuthStore.getState().markVaultLocked();
      }, expiresInSec * 1000);
    } else {
      await persistVaultExpiry(null);
    }
    set({
      vaultToken: token,
      isVaultUnlocked: Boolean(token),
    });
  },
  markVaultLocked: async () => {
    clearVaultExpiryTimer();
    await persistVaultToken(null);
    await persistVaultExpiry(null);
    set({
      vaultToken: null,
      isVaultUnlocked: false,
    });
  },
  signOut: async () => {
    clearVaultExpiryTimer();
    await signOutFirebase();
    await clearAuthSession();
    set({
      isAuthenticated: false,
      isVaultUnlocked: false,
      onboardingComplete: false,
      user: null,
      token: null,
      authMethod: null,
      vaultToken: null,
    });
  },
}));
