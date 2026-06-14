import "react-native-reanimated";

import { AppState, View, type AppStateStatus } from "react-native";
import { Stack, useRouter, type Href } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { BottomSheetModalProvider } from "@gorhom/bottom-sheet";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import * as Sentry from "@sentry/react-native";
import * as Updates from "expo-updates";
import * as SplashScreen from "expo-splash-screen";
import * as SystemUI from "expo-system-ui";
import { useAppFonts } from "@/src/theme/useAppFonts";
import { colors } from "@/src/theme/tokens";
import { PRESETS } from "@/src/animations";
import { useCallback, useEffect, useRef, useState } from "react";
import { useAuthStore, VAULT_BACKGROUND_LOCK_MS } from "@/src/state/auth-store";
import { ErrorBoundary } from "@/src/components/ErrorBoundary";
import { OfflineBanner } from "@/src/components/ui";
import { useNetworkState } from "@/src/hooks";
import { clearFirebaseTokenRefresher, registerFirebaseTokenRefresher } from "@/src/api/firebase-token";
import { registerPushToken, unregisterPushToken } from "@/src/api/notifications";
import { getInitialNotification, onNotificationResponse, registerForPushNotifications } from "@/src/notifications/push";
import { resolveNotificationRoute } from "@/src/notifications/routing";
import { refreshFirebaseIdToken } from "@/src/auth/firebase-auth";

// Keep the native splash visible until fonts + auth bootstrap are ready.
void SplashScreen.preventAutoHideAsync();

// Match the root view background to the splash + theme background. The
// static `expo.backgroundColor` / `expo.ios.backgroundColor` in app.json
// covers iOS at build time; Android requires this runtime call (the
// expo-system-ui plugin reads `userInterfaceStyle` on Android, not the
// static backgroundColor). Without this, brief white flashes appear on
// Android during stack/group transitions because RN's default root view
// background is white. Safe and a no-op on web.
void SystemUI.setBackgroundColorAsync("#FAF8F5");

// Sentry must initialize BEFORE Sentry.wrap is invoked at the bottom of
// this file. The SDK uses init() to set up the App Start span that
// Sentry.wrap closes — calling wrap before init produces the runtime
// warning "App Start Span could not be finished. Sentry.wrap was called
// before Sentry.init." (per @sentry/react-native docs and issue #3848).
//
// When EXPO_PUBLIC_SENTRY_DSN is not configured (e.g. local dev without
// a Sentry project), we skip both init AND wrap rather than half-wiring
// the SDK. The default export at the bottom of this file branches on
// `sentryDsn` so the wrap only runs after a successful init.
const sentryDsn = process.env.EXPO_PUBLIC_SENTRY_DSN;
if (sentryDsn) {
  Sentry.init({
    dsn: sentryDsn,
    enableAutoSessionTracking: true,
    tracesSampleRate: __DEV__ ? 1.0 : 0.2,
    debug: __DEV__,
  });
}

// Owns the app's single NetInfo subscription. Two responsibilities:
//   1. Renders the global offline banner whenever the device is offline.
//   2. Invalidates every active React Query cache the moment connectivity
//      returns, so screens automatically re-fetch their data on reconnect
//      without each screen having to wire its own listener.
//
// Lives in its own component so the frequent network-state updates
// re-render only this small host, not the entire root layout (with all
// its bootstrap effects).
//
// Must mount inside SafeAreaProvider (banner uses `useSafeAreaInsets`)
// AND inside QueryClientProvider (so `useQueryClient` returns the root
// client, not a fresh one).
function NetworkRoot() {
  const { isOnline, wasOffline } = useNetworkState();
  const queryClient = useQueryClient();

  useEffect(() => {
    // `wasOffline` is the one-render edge signal that fires when the
    // device transitions from offline → online. Invalidating all
    // queries here marks them stale; React Query refetches the active
    // ones on its own. We don't need to track which screens are
    // mounted — invalidation is a no-op for unmounted queries.
    if (wasOffline) {
      void queryClient.invalidateQueries();
    }
  }, [wasOffline, queryClient]);

  return <OfflineBanner visible={!isOnline} />;
}

function RootLayout() {
  const router = useRouter();
  const fontsLoaded = useAppFonts();
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            gcTime: 5 * 60_000,
            retry: (failureCount, error: any) =>
              error?.status >= 400 && error?.status < 500 ? false : failureCount < 3,
          },
        },
      }),
  );
  const bootstrap = useAuthStore((s) => s.bootstrap);
  const isHydrated = useAuthStore((s) => s.isHydrated);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const userId = useAuthStore((s) => s.user?.id);
  const registeredPushToken = useRef<string | null>(null);
  const registeredForUser = useRef<string | null>(null);

  const navigateFromNotification = useCallback(
    (route: Href) => {
      router.push(route);
    },
    [router],
  );

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  useEffect(() => {
    if (fontsLoaded && isHydrated) {
      void SplashScreen.hideAsync();
    }
  }, [fontsLoaded, isHydrated]);

  useEffect(() => {
    registerFirebaseTokenRefresher(refreshFirebaseIdToken);
    return () => {
      clearFirebaseTokenRefresher();
    };
  }, []);

  useEffect(() => {
    let backgroundedAt: number | null = null;

    const checkForUpdates = async () => {
      if (__DEV__ || !Updates.isEnabled) return;
      try {
        const result = await Updates.checkForUpdateAsync();
        if (result.isAvailable) {
          await Updates.fetchUpdateAsync();
          await Updates.reloadAsync();
        }
      } catch {
        // OTA failures must never block the app.
      }
    };

    const handleAppStateChange = (next: AppStateStatus) => {
      if (next === "background" || next === "inactive") {
        if (backgroundedAt == null) backgroundedAt = Date.now();
        return;
      }
      if (next === "active" && backgroundedAt != null) {
        const elapsed = Date.now() - backgroundedAt;
        backgroundedAt = null;
        if (elapsed > VAULT_BACKGROUND_LOCK_MS) {
          const { isVaultUnlocked, markVaultLocked } = useAuthStore.getState();
          if (isVaultUnlocked) void markVaultLocked();
        }
        void checkForUpdates();
      }
    };

    void checkForUpdates();
    const subscription = AppState.addEventListener("change", handleAppStateChange);
    return () => subscription.remove();
  }, []);

  useEffect(() => {
    const unsubscribe = onNotificationResponse((notification) => {
      const route = resolveNotificationRoute(notification);
      if (route) navigateFromNotification(route);
    });

    void getInitialNotification().then((notification) => {
      if (!notification) return;
      const route = resolveNotificationRoute(notification);
      if (route) navigateFromNotification(route);
    });

    return unsubscribe;
  }, [navigateFromNotification]);

  useEffect(() => {
    let cancelled = false;

    const syncPushRegistration = async () => {
      if (isAuthenticated && userId) {
        try {
          if (
            registeredForUser.current &&
            registeredForUser.current !== userId &&
            registeredPushToken.current
          ) {
            await unregisterPushToken(registeredPushToken.current);
          }
          const token = await registerForPushNotifications();
          if (!token || cancelled) return;
          await registerPushToken(token);
          if (cancelled) return;
          registeredPushToken.current = token;
          registeredForUser.current = userId;
        } catch {
          // Push registration should never block app boot.
        }
        return;
      }

      const existingToken = registeredPushToken.current;
      const existingUser = registeredForUser.current;
      if (existingToken && existingUser) {
        try {
          await unregisterPushToken(existingToken);
        } catch {
          // Ignore backend failures during local sign-out.
        } finally {
          registeredPushToken.current = null;
          registeredForUser.current = null;
        }
      }
    };

    void syncPushRegistration();

    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, userId]);

  return (
    <QueryClientProvider client={queryClient}>
      <GestureHandlerRootView style={{ flex: 1 }}>
        <BottomSheetModalProvider>
          <SafeAreaProvider>
            <StatusBar style="dark" />
            <ErrorBoundary>
              <View style={{ flex: 1 }}>
                <NetworkRoot />
                <View style={{ flex: 1 }}>
                  <Stack
                    screenOptions={{
                      headerShown: false,
                      contentStyle: { backgroundColor: colors.background },
                      // Default for root-level peer screens (privacy, terms,
                      // +not-found): native iOS-style horizontal slide on both
                      // platforms. Easing is whatever the native compositor
                      // uses — we trade custom easing for native perf + gestures.
                      animation: "slide_from_right",
                      animationDuration: PRESETS.screenEntrance.duration,
                      gestureEnabled: true,
                      gestureDirection: "horizontal",
                    }}
                  >
                    {/*
                      Group-boundary transitions use fade — these are
                      context changes (auth ↔ app), not navigation steps.
                    */}
                    <Stack.Screen name="(auth)" options={{ animation: "fade" }} />
                    <Stack.Screen name="(app)" options={{ animation: "fade" }} />
                  </Stack>
                </View>
              </View>
            </ErrorBoundary>
          </SafeAreaProvider>
        </BottomSheetModalProvider>
      </GestureHandlerRootView>
    </QueryClientProvider>
  );
}

// Only wrap with Sentry when a DSN is configured — see init block above
// for the rationale (avoids the App Start Span warning).
export default sentryDsn ? Sentry.wrap(RootLayout) : RootLayout;
