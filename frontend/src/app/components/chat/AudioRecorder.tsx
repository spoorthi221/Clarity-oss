import { useEffect, useState } from "react";
import { Mic, Square, RotateCcw, Send, Pause, Play } from "lucide-react";
import { useAudioRecorder } from "../../../lib/hooks/useAudioRecorder";

interface AudioRecorderProps {
  onSave: (blob: Blob) => void;
  onCancel: () => void;
}

export function AudioRecorder({ onSave, onCancel }: AudioRecorderProps) {
  const recorder = useAudioRecorder();
  const [isInitialized, setIsInitialized] = useState(false);

  useEffect(() => {
    setIsInitialized(true);
  }, []);

  const handleStart = async () => {
    await recorder.startRecording();
  };

  const handleStop = async () => {
    const attachment = await recorder.stopRecording();
    if (attachment?.data) {
      onSave(attachment.data);
    }
  };

  if (!isInitialized) {
    return null;
  }

  return (
    <div className="bg-gradient-to-r from-primary/5 to-primary/10 border border-primary/20 rounded-lg p-4 w-full">
      <div className="flex items-center gap-3">
        <div className={`w-3 h-3 rounded-full ${recorder.isRecording ? "animate-pulse bg-red-500" : "bg-muted-foreground"}`} />

        <div className="flex-1">
          <p className="text-sm font-medium text-foreground">
            {!recorder.isRecording ? "Ready to record" : `Recording... ${recorder.formatDuration()}`}
          </p>
          <p className="text-xs text-muted-foreground">
            {recorder.error ? `Error: ${recorder.error}` : "Tap microphone to start"}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!recorder.isRecording ? (
            <button
              onClick={handleStart}
              className="w-10 h-10 bg-red-500 hover:bg-red-600 text-white rounded-full flex items-center justify-center transition-colors"
              aria-label="Start recording"
            >
              <Mic className="w-5 h-5" />
            </button>
          ) : (
            <>
              {!recorder.isPaused ? (
                <button
                  onClick={recorder.pauseRecording}
                  className="w-10 h-10 bg-yellow-500 hover:bg-yellow-600 text-white rounded-full flex items-center justify-center transition-colors"
                  aria-label="Pause recording"
                >
                  <Pause className="w-5 h-5" />
                </button>
              ) : (
                <button
                  onClick={recorder.resumeRecording}
                  className="w-10 h-10 bg-blue-500 hover:bg-blue-600 text-white rounded-full flex items-center justify-center transition-colors"
                  aria-label="Resume recording"
                >
                  <Play className="w-5 h-5" />
                </button>
              )}

              <button
                onClick={handleStop}
                className="w-10 h-10 bg-primary hover:bg-primary/90 text-white rounded-full flex items-center justify-center transition-colors"
                aria-label="Stop recording"
              >
                <Send className="w-5 h-5" />
              </button>

              <button
                onClick={recorder.cancelRecording}
                className="w-10 h-10 bg-muted-foreground/20 hover:bg-muted-foreground/30 text-foreground rounded-full flex items-center justify-center transition-colors"
                aria-label="Cancel recording"
              >
                <RotateCcw className="w-5 h-5" />
              </button>
            </>
          )}

          <button
            onClick={onCancel}
            className="px-3 py-2 text-sm font-medium text-muted-foreground hover:text-foreground transition-colors"
          >
            Dismiss
          </button>
        </div>
      </div>
    </div>
  );
}
