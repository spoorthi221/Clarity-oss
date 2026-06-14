// ─── Clarity Mobile — Hooks Barrel ─────────────────────────────────────
//   Single import point for state-management hooks.
//
//   Prefer:
//     import { useNetworkState, useScreenState } from "@/src/hooks";
//
//   `useScreenTelemetry` is intentionally NOT re-exported here — its
//   existing call sites import it directly via the file path, and the
//   telemetry pipeline is separate concern from screen-state UI.
// ────────────────────────────────────────────────────────────────────────

export { useNetworkState } from "./useNetworkState";
export type { NetworkState } from "./useNetworkState";

export { useScreenState } from "./useScreenState";
export type {
  ScreenState,
  UseScreenStateOptions,
  UseScreenStateResult,
} from "./useScreenState";
