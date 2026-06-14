import { useEffect } from "react";
import { trackEvent } from "@/src/utils/telemetry";

export function useScreenTelemetry(
  screenName: string,
  properties?: Record<string, unknown>,
): void {
  useEffect(() => {
    trackEvent("screen_view", {
      screen: screenName,
      ...properties,
    });
    // Screen telemetry should fire once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}
