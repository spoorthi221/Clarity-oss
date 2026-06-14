import Constants from "expo-constants";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import { Platform } from "react-native";
import { colors } from "@/src/theme/tokens";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

function resolveProjectId(): string | undefined {
  const easProjectId =
    Constants.expoConfig?.extra?.eas?.projectId ||
    Constants.easConfig?.projectId;
  if (typeof easProjectId === "string") return easProjectId;
  return undefined;
}

export async function registerForPushNotifications(): Promise<string | null> {
  if (Platform.OS === "web") return null;
  if (!Device.isDevice) return null;

  // Android 13+ (API 33) requires the POST_NOTIFICATIONS runtime
  // permission, and the system dialog is reliably shown only when at
  // least one notification channel exists at the moment the request is
  // made. setNotificationChannelAsync is also a documented prerequisite
  // for getExpoPushTokenAsync. Creating the channel before the
  // permission prompt is a no-op on iOS (the function returns null on
  // non-Android platforms) so this ordering is safe cross-platform.
  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync("default", {
      name: "default",
      importance: Notifications.AndroidImportance.MAX,
      vibrationPattern: [0, 250, 250, 250],
      lightColor: colors.primary,
    });
  }

  const current = await Notifications.getPermissionsAsync();
  let finalStatus = current.status;
  if (finalStatus !== "granted") {
    const requested = await Notifications.requestPermissionsAsync();
    finalStatus = requested.status;
  }
  if (finalStatus !== "granted") return null;

  const token = await Notifications.getExpoPushTokenAsync({
    projectId: resolveProjectId(),
  });
  return token.data;
}

export function onNotificationResponse(
  handler: (notification: Notifications.Notification) => void,
): () => void {
  if (Platform.OS === "web") {
    return () => {};
  }
  const sub = Notifications.addNotificationResponseReceivedListener((response) => {
    handler(response.notification);
  });
  return () => sub.remove();
}

export async function getInitialNotification(): Promise<Notifications.Notification | null> {
  if (Platform.OS === "web") return null;
  const response = await Notifications.getLastNotificationResponseAsync();
  return response?.notification ?? null;
}
