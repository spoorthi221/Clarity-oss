export type ScreenState =
  | "loading"
  | "error"
  | "offline"
  | "empty"
  | "success";

export interface UseScreenStateOptions<T> {
  /**
   * The data resolved by your fetcher. `null` or `undefined` means
   * "no usable data yet" (initial mount, or first fetch hasn't returned).
   */
  data: T | null | undefined;

  /** Truthy while a fetch is in flight. */
  isLoading: boolean;

  /** Truthy when the last fetch threw. */
  error: Error | null | undefined;

  /**
   * Optional predicate that decides whether otherwise-present data is
   * "meaningfully empty" — e.g. an empty array, an object with zero
   * items, etc. If omitted, presence of `data` alone counts as
   * non-empty.
   */
  isEmpty?: (data: T) => boolean;

  /**
   * `true` when the device has internet. Defaults to `true` so screens
   * that don't pass this prop still get a sensible result.
   */
  isOnline?: boolean;
}

export interface UseScreenStateResult {
  /** The single state your screen should render against. */
  state: ScreenState;

  // Convenience booleans — each is just `state === "..."`. These exist
  // so callers can write `if (isLoading) return <Skeleton />` without
  // importing the `ScreenState` type.
  isLoading: boolean;
  isError: boolean;
  isEmpty: boolean;
  isOffline: boolean;
  isSuccess: boolean;
}

/**
 * Reduces the four screen-level signals (data, isLoading, error,
 * isOnline) into a single `ScreenState` enum a screen can render
 * against. Generic over `T` so it works with React Query
 * (`useQuery<T>({ ... })`), plain `useState<T | null>` + `useEffect`,
 * or any other fetcher that exposes the four signals.
 *
 * State priority — confirmed in Phase 0:
 *   1. offline — `!isOnline` AND no usable cached data → fullscreen
 *      "You're offline" takeover.
 *   2. loading — `isLoading` AND no usable cached data → skeleton.
 *   3. error   — `error` truthy AND no usable cached data → fullscreen
 *      `ErrorState` with retry.
 *   4. empty   — data is present but the optional `isEmpty()` predicate
 *      returns `true` → `EmptyState`.
 *   5. success — data is present and non-empty → render the screen.
 *
 * When *cached* data is present, state goes straight to
 * `success`/`empty` regardless of offline / loading / error. Those
 * signals should be surfaced as overlays (root `OfflineBanner`, pull-
 * to-refresh spinner, inline error toast) rather than full takeovers
 * — the user already has something usable on screen.
 *
 * This function is named with the `use` prefix by convention so callers
 * get the React lint rules for free, but it contains no hook calls
 * itself — it's a pure derivation of its inputs.
 */
export function useScreenState<T>(
  options: UseScreenStateOptions<T>,
): UseScreenStateResult {
  const {
    data,
    isLoading,
    error,
    isEmpty: isEmptyFn,
    isOnline = true,
  } = options;

  const hasData = data !== null && data !== undefined;
  // `data as T` is safe here — `hasData` proves it's not null/undefined.
  const dataIsEmpty =
    hasData && isEmptyFn !== undefined ? isEmptyFn(data as T) : false;

  let state: ScreenState;
  if (!hasData) {
    // No cached data — pick the most informative blocking state in
    // priority order.
    if (!isOnline) state = "offline";
    else if (isLoading) state = "loading";
    else if (error) state = "error";
    else state = "empty";
  } else if (dataIsEmpty) {
    state = "empty";
  } else {
    state = "success";
  }

  return {
    state,
    isLoading: state === "loading",
    isError: state === "error",
    isEmpty: state === "empty",
    isOffline: state === "offline",
    isSuccess: state === "success",
  };
}
