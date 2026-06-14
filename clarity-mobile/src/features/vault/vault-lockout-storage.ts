import AsyncStorage from "@react-native-async-storage/async-storage";

export type VaultLockoutState = {
  failedAttempts: number;
  lockedUntil: number | null;
};

const EMPTY_STATE: VaultLockoutState = { failedAttempts: 0, lockedUntil: null };

function keyFor(userId: string): string {
  return `clarity_vault_lockout_${userId}`;
}

export async function readVaultLockout(userId: string): Promise<VaultLockoutState> {
  try {
    const raw = await AsyncStorage.getItem(keyFor(userId));
    if (!raw) return EMPTY_STATE;
    const parsed = JSON.parse(raw) as Partial<VaultLockoutState> | null;
    const failedAttempts =
      typeof parsed?.failedAttempts === "number" && Number.isFinite(parsed.failedAttempts) && parsed.failedAttempts >= 0
        ? Math.floor(parsed.failedAttempts)
        : 0;
    const lockedUntil =
      typeof parsed?.lockedUntil === "number" && Number.isFinite(parsed.lockedUntil) && parsed.lockedUntil > 0
        ? parsed.lockedUntil
        : null;
    return { failedAttempts, lockedUntil };
  } catch {
    // Corrupt or unreadable state defaults to "fresh" — best-effort UX guard,
    // not an auth boundary, so we never block the user on a storage error.
    return EMPTY_STATE;
  }
}

export async function writeVaultLockout(userId: string, state: VaultLockoutState): Promise<void> {
  try {
    await AsyncStorage.setItem(keyFor(userId), JSON.stringify(state));
  } catch {
    // Intentionally swallowed — see readVaultLockout.
  }
}
