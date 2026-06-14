import { Platform } from "react-native";
import { apiRequest } from "@/src/api/client";

const DEFAULT_TOKEN_ENDPOINT = "/notifications/device-tokens";

function getTokenEndpoint(): string {
  const configured = process.env.EXPO_PUBLIC_PUSH_TOKEN_ENDPOINT?.trim();
  if (configured && configured.startsWith("/")) return configured;
  if (configured) return `/${configured}`;
  return DEFAULT_TOKEN_ENDPOINT;
}

type PushTokenPayload = {
  token: string;
  platform: string;
  appVersion?: string;
  active?: boolean;
};

export async function registerPushToken(token: string): Promise<void> {
  const endpoint = getTokenEndpoint();
  const payload: PushTokenPayload = {
    token,
    platform: Platform.OS,
    active: true,
  };
  await apiRequest<{ status?: string }>(endpoint, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function unregisterPushToken(token: string): Promise<void> {
  const endpoint = getTokenEndpoint();
  await apiRequest<{ status?: string }>(endpoint, {
    method: "DELETE",
    body: JSON.stringify({
      token,
      platform: Platform.OS,
      active: false,
    }),
  });
}
