import { useRef, useState } from "react";
import { Send, Paperclip, Camera, Mic, X } from "lucide-react";
import { MediaPreview } from "./MediaPreview";
import { AudioRecorder } from "./AudioRecorder";
import { useFileUpload } from "../../../lib/hooks/useFileUpload";
import { MediaAttachment } from "../../../lib/multimodal-types";

interface EnhancedMessageInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (message: string, attachments: MediaAttachment[]) => void;
  isLoading?: boolean;
  placeholder?: string;
  attachments: MediaAttachment[];
  uploadProgress: Map<string, any>;
  onRemoveAttachment: (id: string) => void;
  onAddAttachment: (file: File) => void;
}

export function EnhancedMessageInput({
  value,
  onChange,
  onSubmit,
  isLoading = false,
  placeholder = "Ask me anything about markets...",
  attachments,
  uploadProgress,
  onRemoveAttachment,
  onAddAttachment,
}: EnhancedMessageInputProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const [showRecorder, setShowRecorder] = useState(false);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.currentTarget.files;
    if (files) {
      Array.from(files).forEach((file) => onAddAttachment(file));
    }
    // Reset input
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleCameraCapture = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.currentTarget.files;
    if (files && files[0]) {
      onAddAttachment(files[0]);
    }
    if (cameraInputRef.current) {
      cameraInputRef.current.value = "";
    }
  };

  const handleAudioSave = (blob: Blob) => {
    const file = new File([blob], `recording-${Date.now()}.webm`, { type: "audio/webm" });
    onAddAttachment(file);
    setShowRecorder(false);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!value.trim() && attachments.length === 0) return;
    onSubmit(value, attachments);
  };

  const canSubmit = (value.trim() || attachments.length > 0) && !isLoading;

  return (
    <div className="flex flex-col gap-3 p-4 shrink-0" style={{ borderTop: '1px solid #E8E0D4', backgroundColor: '#FFFFFF' }}>
      {/* Audio Recorder */}
      {showRecorder && (
        <AudioRecorder onSave={handleAudioSave} onCancel={() => setShowRecorder(false)} />
      )}

      {/* Attachments Preview Grid */}
      {attachments.length > 0 && !showRecorder && (
        <div className="flex flex-wrap gap-3 p-3 rounded-xl" style={{ backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}>
          {attachments.map((attachment) => (
            <div key={attachment.id} className="flex-shrink-0">
              <MediaPreview
                attachment={attachment}
                onRemove={onRemoveAttachment}
                isUploading={uploadProgress.get(attachment.id)?.status === "uploading"}
                uploadProgress={uploadProgress.get(attachment.id)?.progress || 0}
                error={uploadProgress.get(attachment.id)?.error}
              />
            </div>
          ))}
        </div>
      )}

      {/* Message Input */}
      <form onSubmit={handleSubmit} className="flex gap-3">
        {/* Attachment Buttons */}
        <div className="flex items-center gap-2">
          {/* File Upload */}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={isLoading}
            className="w-10 h-10 flex items-center justify-center rounded-full transition-all disabled:opacity-50"
            style={{ color: '#B85C38' }}
            onMouseEnter={(e) => { e.currentTarget.style.color = 'rgba(184,92,56,0.8)'; e.currentTarget.style.backgroundColor = '#FBF0EB'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#B85C38'; e.currentTarget.style.backgroundColor = 'transparent'; }}
            title="Upload files (PDF, images, documents)"
          >
            <Paperclip className="w-5 h-5" />
          </button>

          {/* Camera Capture */}
          <button
            type="button"
            onClick={() => cameraInputRef.current?.click()}
            disabled={isLoading}
            className="w-10 h-10 flex items-center justify-center rounded-full transition-all disabled:opacity-50"
            style={{ color: '#78716C' }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#C8A96F'; e.currentTarget.style.backgroundColor = '#F5F0E8'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#78716C'; e.currentTarget.style.backgroundColor = 'transparent'; }}
            title="Capture photo"
          >
            <Camera className="w-5 h-5" />
          </button>

          {/* Audio Recording */}
          <button
            type="button"
            onClick={() => setShowRecorder(!showRecorder)}
            disabled={isLoading}
            className="w-10 h-10 flex items-center justify-center rounded-full transition-all disabled:opacity-50"
            style={
              showRecorder
                ? { backgroundColor: 'rgba(220,107,90,0.1)', color: '#DC6B5A' }
                : { color: '#78716C' }
            }
            onMouseEnter={(e) => { if (!showRecorder) { e.currentTarget.style.color = '#C8A96F'; e.currentTarget.style.backgroundColor = '#F5F0E8'; } }}
            onMouseLeave={(e) => { if (!showRecorder) { e.currentTarget.style.color = '#78716C'; e.currentTarget.style.backgroundColor = 'transparent'; } }}
            title="Record voice message"
          >
            <Mic className="w-5 h-5" />
          </button>

          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="image/*,audio/*,.pdf,.txt,.csv"
            onChange={handleFileSelect}
            className="hidden"
            aria-label="Upload files"
          />

          <input
            ref={cameraInputRef}
            type="file"
            accept="image/*"
            capture="environment"
            onChange={handleCameraCapture}
            className="hidden"
            aria-label="Capture camera"
          />
        </div>

        {/* Text Input */}
        <div className="flex-1 relative">
          <input
            type="text"
            placeholder={placeholder}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            disabled={isLoading}
            className="w-full pl-5 pr-14 py-4 md:py-5 rounded-full focus:outline-none transition-all disabled:opacity-50"
            style={{
              backgroundColor: '#F5F0E8',
              border: '1px solid #E8E0D4',
              color: '#1C1917',
            }}
            onFocus={(e) => { e.currentTarget.style.borderColor = '#C8A96F'; e.currentTarget.style.boxShadow = '0 0 0 1px rgba(200,169,111,0.3)'; }}
            onBlur={(e) => { e.currentTarget.style.borderColor = '#E8E0D4'; e.currentTarget.style.boxShadow = 'none'; }}
          />

          {/* Send Button — gold gradient */}
          <button
            type="submit"
            disabled={!canSubmit}
            className="absolute right-2 top-1/2 -translate-y-1/2 w-10 h-10 md:w-12 md:h-12 rounded-full flex items-center justify-center disabled:opacity-30 disabled:cursor-not-allowed hover:scale-105 active:scale-95 transition-all shadow-md"
            style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
            aria-label="Send message"
          >
            <Send className="w-5 h-5 text-white" />
          </button>
        </div>
      </form>
    </div>
  );
}
