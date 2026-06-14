type FirebaseTokenRefresher = () => Promise<string | null>;

let refresher: FirebaseTokenRefresher | null = null;

export function registerFirebaseTokenRefresher(fn: FirebaseTokenRefresher): void {
  refresher = fn;
}

export function clearFirebaseTokenRefresher(): void {
  refresher = null;
}

export async function refreshFirebaseToken(): Promise<string | null> {
  if (!refresher) return null;
  try {
    return await refresher();
  } catch {
    return null;
  }
}
