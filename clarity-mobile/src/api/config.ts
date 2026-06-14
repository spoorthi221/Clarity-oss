import Constants from "expo-constants";

const DEFAULT_PORT = "8000";
const DEFAULT_API_URL = `http://localhost:${DEFAULT_PORT}`;

function normalizeHostUri(hostUri: string): string | null {
  const [host] = hostUri.split(":");
  if (!host) return null;
  if (host === "localhost" || host === "127.0.0.1") return null;
  return host;
}

function getExpoHost(): string | null {
  const candidates = [
    (Constants as { expoConfig?: { hostUri?: string } }).expoConfig?.hostUri,
    (Constants as { expoGoConfig?: { debuggerHost?: string } }).expoGoConfig
      ?.debuggerHost,
  ];

  for (const candidate of candidates) {
    if (!candidate) continue;
    const normalized = normalizeHostUri(candidate);
    if (normalized) return normalized;
  }
  return null;
}

export function getApiUrl(): string {
  const configured = process.env.EXPO_PUBLIC_API_URL?.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }

  const expoHost = getExpoHost();
  if (expoHost) {
    return `http://${expoHost}:${DEFAULT_PORT}`;
  }

  return DEFAULT_API_URL;
}

export const API_URL = getApiUrl();
