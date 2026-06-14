import * as Notifications from "expo-notifications";
import type { Href } from "expo-router";

const ALLOWED_BASE_ROUTES = new Set<Href>([
  "/(app)/(tabs)/vault",
  "/(app)/(tabs)/tax-intelligence",
  "/(app)/(tabs)/market",
  "/(app)/(tabs)/alerts",
]);

function getData(notification: Notifications.Notification): Record<string, unknown> {
  const maybeData = notification.request.content.data;
  return maybeData && typeof maybeData === "object"
    ? (maybeData as Record<string, unknown>)
    : {};
}

function sanitizeDocId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  if (!trimmed) return null;
  if (trimmed.includes("/") || trimmed.includes("?") || trimmed.includes("#")) return null;
  return encodeURIComponent(trimmed);
}

function allowedStaticRoute(route: string): Href | null {
  for (const allowed of ALLOWED_BASE_ROUTES) {
    if (allowed === route) return allowed;
  }
  return null;
}

export function resolveNotificationRoute(
  notification: Notifications.Notification,
): Href | null {
  const data = getData(notification);

  const pickFromRaw = (raw: unknown): Href | null => {
    if (typeof raw !== "string" || !raw.startsWith("/")) return null;
    const staticMatch = allowedStaticRoute(raw);
    if (staticMatch) return staticMatch;
    if (raw.startsWith("/(app)/(tabs)/vault/")) {
      const docId = raw.slice("/(app)/(tabs)/vault/".length);
      if (docId && !docId.includes("/")) {
        return { pathname: "/(app)/(tabs)/vault/[docId]", params: { docId } };
      }
    }
    return null;
  };

  const fromRoute = pickFromRaw(data.route);
  if (fromRoute) return fromRoute;
  const fromPath = pickFromRaw(data.path);
  if (fromPath) return fromPath;

  const type = typeof data.type === "string" ? data.type.toLowerCase() : "";
  if (type.includes("vault")) {
    const docId = sanitizeDocId(data.docId);
    if (docId) {
      return { pathname: "/(app)/(tabs)/vault/[docId]", params: { docId } };
    }
    return "/(app)/(tabs)/vault";
  }
  if (type.includes("itr") || type.includes("tax")) {
    return "/(app)/(tabs)/tax-intelligence";
  }
  if (type.includes("market") || type.includes("brief")) {
    return "/(app)/(tabs)/market";
  }
  if (type.includes("workbench")) {
    return "/(app)/(tabs)/alerts";
  }
  return "/(app)/(tabs)/alerts";
}
