import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Check, Mic, Square, X } from "lucide-react-native";
import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
  useAudioRecorderState,
} from "expo-audio";

import { AppText } from "@/src/components/ui";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";

type AudioRecorderProps = {
  onSave: (input: { uri: string; durationMs: number; fileSize: number }) => void;
  onCancel: () => void;
};

function formatDuration(ms: number): string {
  const totalSeconds = Math.floor(ms / 1000);
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function AudioRecorder({ onSave, onCancel }: AudioRecorderProps) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(recorder);

  const [permissionError, setPermissionError] = useState<string | null>(null);
  const [elapsedMs, setElapsedMs] = useState(0);
  const startedAt = useRef<number | null>(null);
  const tickTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  // Reset the AVAudioSession back to playback-only after recording. On
  // iOS, leaving allowsRecording=true keeps the session in PlayAndRecord
  // category, which routes any subsequent audio playback through the
  // earpiece (receiver) at low volume instead of the loudspeaker. The
  // call is safe and a near no-op on Android. Errors are swallowed —
  // failing to reset must never block the unmount path.
  const releaseAudioSession = async () => {
    try {
      await setAudioModeAsync({ allowsRecording: false });
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    let cancelled = false;
    const start = async () => {
      try {
        const perm = await requestRecordingPermissionsAsync();
        if (!perm.granted) {
          if (!cancelled) setPermissionError("Microphone permission denied.");
          return;
        }
        await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
        await recorder.prepareToRecordAsync();
        if (cancelled) return;
        recorder.record();
        startedAt.current = Date.now();
        tickTimer.current = setInterval(() => {
          if (startedAt.current) {
            setElapsedMs(Date.now() - startedAt.current);
          }
        }, 200);
      } catch (err) {
        if (!cancelled) {
          setPermissionError(err instanceof Error ? err.message : "Unable to start recording.");
        }
      }
    };
    void start();
    return () => {
      cancelled = true;
      if (tickTimer.current) clearInterval(tickTimer.current);
      // Best-effort stop on unmount — ignore errors if already stopped.
      recorder.stop().catch(() => undefined);
      // Restore the audio session so other surfaces (chat playback, video
      // attachments, ringtones) play through the loudspeaker again.
      void releaseAudioSession();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleStop = async () => {
    try {
      if (tickTimer.current) {
        clearInterval(tickTimer.current);
        tickTimer.current = null;
      }
      await recorder.stop();
      await releaseAudioSession();
      const uri = recorder.uri;
      const durationMs = startedAt.current ? Date.now() - startedAt.current : elapsedMs;
      if (!uri) {
        setPermissionError("Recording failed — no file produced.");
        return;
      }
      // Size is best-effort: expo-audio doesn't surface it, so leave at 0 —
      // the chat screen will fall back to reading it from FileSystem at send time.
      onSave({ uri, durationMs, fileSize: 0 });
    } catch (err) {
      setPermissionError(err instanceof Error ? err.message : "Unable to stop recording.");
    }
  };

  const handleCancel = async () => {
    if (tickTimer.current) {
      clearInterval(tickTimer.current);
      tickTimer.current = null;
    }
    try {
      await recorder.stop();
    } catch {
      // ignore
    }
    await releaseAudioSession();
    onCancel();
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <View style={styles.indicator}>
          <View style={styles.indicatorDot} />
          <AppText style={styles.indicatorText}>
            {recorderState.isRecording ? "Recording" : "Preparing…"}
          </AppText>
        </View>
        <AppText style={styles.duration}>{formatDuration(elapsedMs)}</AppText>
      </View>

      {permissionError ? (
        <AppText style={styles.errorText}>{permissionError}</AppText>
      ) : (
        <AppText style={styles.hint}>Tap stop when you&apos;re done.</AppText>
      )}

      <View style={styles.controls}>
        <Pressable
          onPress={handleCancel}
          style={[styles.btn, styles.btnGhost]}
          accessibilityRole="button"
          accessibilityLabel="Cancel recording"
        >
          <X size={18} color={colors.mutedForeground} />
          <AppText style={styles.btnGhostText}>Cancel</AppText>
        </Pressable>

        <Pressable
          onPress={handleStop}
          disabled={!recorderState.isRecording || Boolean(permissionError)}
          style={({ pressed }) => [
            styles.btn,
            styles.btnPrimary,
            pressed && styles.btnPressed,
            (!recorderState.isRecording || Boolean(permissionError)) && styles.btnDisabled,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Stop and attach recording"
        >
          {recorderState.isRecording ? (
            <Square size={14} color={colors.inverseText} fill={colors.inverseText} />
          ) : (
            <Check size={16} color={colors.inverseText} />
          )}
          <AppText style={styles.btnPrimaryText}>Stop &amp; attach</AppText>
        </Pressable>
      </View>
    </View>
  );
}

// Used by the enhanced input button to show the mic icon state externally.
export const AudioRecorderIcon = Mic;

const styles = StyleSheet.create({
  container: {
    padding: spacing.md,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    gap: spacing.sm,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  indicator: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  indicatorDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: colors.danger,
  },
  indicatorText: {
    fontSize: 12,
    fontFamily: fontFamilies.sansMedium,
    color: colors.foreground,
  },
  duration: {
    fontSize: 14,
    fontFamily: fontFamilies.monoRegular,
    color: colors.mutedForeground,
  },
  hint: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
  errorText: {
    fontSize: 12,
    color: colors.danger,
  },
  controls: {
    flexDirection: "row",
    gap: spacing.sm,
    justifyContent: "flex-end",
    marginTop: 4,
  },
  btn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    height: 40,
    paddingHorizontal: spacing.lg,
    borderRadius: radii.lg,
  },
  btnGhost: {
    backgroundColor: colors.surface1,
    borderWidth: 1,
    borderColor: colors.border,
  },
  btnGhostText: {
    fontSize: 13,
    fontFamily: fontFamilies.sansMedium,
    color: colors.mutedForeground,
  },
  btnPrimary: {
    backgroundColor: colors.primary,
  },
  btnPrimaryText: {
    fontSize: 13,
    fontFamily: fontFamilies.sansSemi,
    color: colors.inverseText,
  },
  btnPressed: {
    opacity: 0.85,
  },
  btnDisabled: {
    opacity: 0.5,
  },
});
