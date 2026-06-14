import { X, FileText, Music, AlertCircle } from "lucide-react";
import { MediaAttachment, formatFileSize } from "../../../lib/multimodal-types";
import { AudioPlayer } from "./AudioPlayer";

interface MediaPreviewProps {
  attachment: MediaAttachment;
  onRemove?: (id: string) => void;
  isUploading?: boolean;
  uploadProgress?: number;
  error?: string;
}

export function MediaPreview({
  attachment,
  onRemove,
  isUploading = false,
  uploadProgress = 0,
  error,
}: MediaPreviewProps) {
  return (
    <div className="relative">
      {attachment.type === "image" && attachment.thumbnail ? (
        <div className="relative group">
          <img
            src={attachment.thumbnail}
            alt={attachment.fileName}
            className="max-h-48 max-w-48 rounded-lg border border-primary/20 object-cover"
          />
          {isUploading && (
            <div className="absolute inset-0 bg-black/50 rounded-lg flex items-center justify-center">
              <div className="text-center">
                <div className="w-8 h-8 rounded-full border-2 border-transparent border-t-primary animate-spin mx-auto mb-2" />
                <span className="text-xs text-white">{uploadProgress}%</span>
              </div>
            </div>
          )}
          {!isUploading && onRemove && (
            <button
              onClick={() => onRemove(attachment.id)}
              className="absolute top-1 right-1 opacity-0 group-hover:opacity-100 bg-red-500/90 hover:bg-red-600 text-white rounded-full p-1 transition-opacity"
              aria-label="Remove"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      ) : attachment.type === "audio" ? (
        <div className="w-full">
          <AudioPlayer src={attachment.url || ""} fileName={attachment.fileName} duration={attachment.duration} />
          {isUploading && (
            <div className="mt-2">
              <div className="h-1 bg-primary/20 rounded-full overflow-hidden">
                <div className="h-full bg-primary transition-all" style={{ width: `${uploadProgress}%` }} />
              </div>
              <span className="text-xs text-muted-foreground mt-1 block">{uploadProgress}% uploading</span>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-card border border-card-border rounded-lg p-3 max-w-xs">
          <div className="flex items-center gap-3">
            <div className="flex-shrink-0 w-10 h-10 bg-primary/10 rounded-lg flex items-center justify-center">
              {attachment.type === "file" && attachment.mimeType.includes("pdf") ? (
                <FileText className="w-5 h-5 text-primary" />
              ) : (
                <Music className="w-5 h-5 text-primary" />
              )}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-foreground truncate">{attachment.fileName}</p>
              <p className="text-xs text-muted-foreground">{formatFileSize(attachment.fileSize)}</p>
            </div>
            {onRemove && !isUploading && (
              <button
                onClick={() => onRemove(attachment.id)}
                className="flex-shrink-0 text-muted-foreground hover:text-foreground transition-colors"
                aria-label="Remove"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
          {isUploading && (
            <div className="mt-2">
              <div className="h-1 bg-primary/20 rounded-full overflow-hidden">
                <div className="h-full bg-primary transition-all" style={{ width: `${uploadProgress}%` }} />
              </div>
              <span className="text-xs text-muted-foreground mt-1 block">{uploadProgress}% uploading</span>
            </div>
          )}
        </div>
      )}

      {error && (
        <div className="mt-2 flex items-center gap-2 text-xs text-red-500 bg-red-500/10 border border-red-500/30 rounded p-2">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
