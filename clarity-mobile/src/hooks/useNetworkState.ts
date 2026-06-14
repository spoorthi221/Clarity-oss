import { useEffect, useRef, useState } from "react";
import NetInfo, { NetInfoState } from "@react-native-community/netinfo";

export interface NetworkState {
  /**
   * `true` when the device reports a network connection (any type).
   * On Android, a `true` value here does NOT guarantee actual internet
   * access — a router-with-no-WAN setup can still report connected.
   * Always prefer `isInternetReachable` for "is the network usable"
   * decisions; treat `isOnline` as "do we even have a radio link".
   *
   * Note: this hook computes `isOnline` as
   *   `isInternetReachable === null ? isConnected : isInternetReachable === true`
   * so consumers get the strongest signal available. While reachability
   * is still being determined (cold start), we fall back to `isConnected`.
   */
  isOnline: boolean;

  /**
   * `true` when the device can actually reach the internet, `false`
   * when it can't, `null` when we haven't determined it yet (initial
   * state on cold start). Consumers should treat `null` as "unknown —
   * optimistically assume online".
   */
  isInternetReachable: boolean | null;

  /**
   * Becomes `true` for the one render where the device transitions
   * from offline → online. Resets to `false` on subsequent renders.
   * Consumers (e.g. the root layout's React Query invalidator) use
   * this to trigger a single refetch when connectivity returns.
   */
  wasOffline: boolean;
}

// Polling fallback. NetInfo's push-based subscription can stop emitting
// when the app is backgrounded on Android, so we re-fetch on a timer to
// catch any state we missed. 10s is the documented Phase 0 default.
const POLL_INTERVAL_MS = 10_000;

/**
 * Returns the current network state, updated live via the NetInfo
 * subscription and a 10s polling fallback. See `NetworkState` for the
 * meaning of each field.
 */
export function useNetworkState(): NetworkState {
  const [state, setState] = useState<NetworkState>({
    // Optimistic defaults until the first fetch resolves. Consumers
    // (e.g. OfflineBanner) will not flash misleading offline UI on
    // cold start — they'll only flip to offline once we've confirmed
    // it.
    isOnline: true,
    isInternetReachable: null,
    wasOffline: false,
  });

  // Tracks the previous "isOnline" value across event callbacks so we
  // can detect the offline → online edge without putting that history
  // in state (which would cause re-render loops).
  const wasOnlineRef = useRef(true);

  useEffect(() => {
    // Tracks unmount so async callbacks don't write into a torn-down
    // component (the classic React 18 "can't update unmounted" warning).
    let cancelled = false;

    const handleNetInfo = (netInfoState: NetInfoState) => {
      if (cancelled) return;

      const reachable = netInfoState.isInternetReachable;
      const connected = netInfoState.isConnected ?? false;
      // Prefer reachability when known. Until it resolves, fall back to
      // raw connectivity. This is the Android router-without-WAN guard
      // called out in the Phase 0 audit.
      const isOnline = reachable === null ? connected : reachable === true;
      const wasOfflineEdge = !wasOnlineRef.current && isOnline;
      wasOnlineRef.current = isOnline;

      setState({
        isOnline,
        isInternetReachable: reachable,
        wasOffline: wasOfflineEdge,
      });
    };

    // 1. Initial state — `addEventListener` only fires on changes, so
    //    without this fetch the hook would report optimistic defaults
    //    until the first OS-level state change.
    NetInfo.fetch().then(handleNetInfo).catch(() => {
      // Swallow: a failed fetch shouldn't take the screen down.
      // The subscription will pick up the next change.
    });

    // 2. Push updates from the OS.
    const unsubscribe = NetInfo.addEventListener(handleNetInfo);

    // 3. Polling fallback. Cheap (NetInfo.fetch is OS-cached) and
    //    catches the Android backgrounded-no-events edge case.
    const interval = setInterval(() => {
      NetInfo.fetch().then(handleNetInfo).catch(() => {});
    }, POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      unsubscribe();
      clearInterval(interval);
    };
  }, []);

  // Auto-reset `wasOffline` after one render. The edge signal must fire
  // exactly once per offline→online transition; consumers watching
  // `[wasOffline]` see `true` on render N, then `false` on render N+1.
  // The functional setState handles the rare race where another NetInfo
  // event fires before this effect runs.
  useEffect(() => {
    if (state.wasOffline) {
      setState((prev) =>
        prev.wasOffline ? { ...prev, wasOffline: false } : prev,
      );
    }
  }, [state.wasOffline]);

  return state;
}
