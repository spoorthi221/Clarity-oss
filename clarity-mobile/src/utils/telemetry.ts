import { API_URL } from "@/src/api/config";

type TelemetryPayload = {
  event: string;
  timestamp: string;
  properties?: Record<string, unknown>;
};

const TELEMETRY_PATH = process.env.EXPO_PUBLIC_TELEMETRY_PATH?.trim() || "/telemetry/events";

// Network delivery is disabled by default: the backend `POST /telemetry/events`
// route is not implemented yet, so firing on every screen just produces 404s.
// Flip EXPO_PUBLIC_TELEMETRY_ENABLED="true" in a production build once the
// backend endpoint ships. The dev console log below keeps visibility locally.
const TELEMETRY_NETWORK_ENABLED =
  !__DEV__ && process.env.EXPO_PUBLIC_TELEMETRY_ENABLED === "true";

export function trackEvent(event: string, properties?: Record<string, unknown>): void {
  const payload: TelemetryPayload = {
    event,
    timestamp: new Date().toISOString(),
    properties,
  };

  if (__DEV__) {
    // Keep console visibility in development while backend ingestion is optional.
    // eslint-disable-next-line no-console
    console.log("[telemetry]", payload);
  }

  if (!TELEMETRY_NETWORK_ENABLED) {
    // TODO: backend route POST /telemetry/events is not implemented yet.
    // Re-enable by setting EXPO_PUBLIC_TELEMETRY_ENABLED="true" once the
    // backend endpoint ships.
    return;
  }

  fetch(`${API_URL}${TELEMETRY_PATH}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  }).catch(() => {
    // Telemetry should be fire-and-forget.
  });
}
