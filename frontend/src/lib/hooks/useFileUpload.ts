import { useState, useCallback } from "react";
import {
  MediaAttachment,
  UploadProgress,
  validateFile,
  getMediaType,
  generateMediaId,
  MAX_ATTACHMENTS_PER_MESSAGE,
} from "../multimodal-types";

export function useFileUpload() {
  const [attachments, setAttachments] = useState<MediaAttachment[]>([]);
  const [uploadProgress, setUploadProgress] = useState<Map<string, UploadProgress>>(new Map());

  const addFile = useCallback(
    (file: File): string | null => {
      const validation = validateFile(file);
      if (!validation.valid) {
        alert(validation.error);
        return null;
      }

      if (attachments.length >= MAX_ATTACHMENTS_PER_MESSAGE) {
        alert(`Maximum ${MAX_ATTACHMENTS_PER_MESSAGE} attachments per message`);
        return null;
      }

      const mediaId = generateMediaId();
      const mediaType = getMediaType(file.type);

      const reader = new FileReader();
      reader.onload = (e) => {
        const blob = new Blob([e.target?.result as ArrayBuffer], { type: file.type });
        const attachment: MediaAttachment = {
          id: mediaId,
          type: mediaType,
          fileName: file.name,
          fileSize: file.size,
          mimeType: file.type,
          data: blob,
        };

        // Generate thumbnail for images
        if (mediaType === "image") {
          const img = new Image();
          img.onload = () => {
            attachment.width = img.width;
            attachment.height = img.height;
            attachment.thumbnail = img.src;
            setAttachments((prev) => [...prev, attachment]);
          };
          img.src = URL.createObjectURL(blob);
        } else {
          setAttachments((prev) => [...prev, attachment]);
        }

        // Initialize upload progress
        setUploadProgress((prev) => {
          const updated = new Map(prev);
          updated.set(mediaId, {
            fileId: mediaId,
            fileName: file.name,
            progress: 0,
            status: "pending",
          });
          return updated;
        });
      };

      reader.readAsArrayBuffer(file);
      return mediaId;
    },
    [attachments.length]
  );

  const removeAttachment = useCallback((mediaId: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== mediaId));
    setUploadProgress((prev) => {
      const updated = new Map(prev);
      updated.delete(mediaId);
      return updated;
    });
  }, []);

  const updateProgress = useCallback((mediaId: string, progress: number) => {
    setUploadProgress((prev) => {
      const updated = new Map(prev);
      const current = updated.get(mediaId);
      if (current) {
        updated.set(mediaId, {
          ...current,
          progress: Math.min(100, Math.max(0, progress)),
          status: progress >= 100 ? "success" : "uploading",
        });
      }
      return updated;
    });
  }, []);

  const setError = useCallback((mediaId: string, error: string) => {
    setUploadProgress((prev) => {
      const updated = new Map(prev);
      const current = updated.get(mediaId);
      if (current) {
        updated.set(mediaId, {
          ...current,
          status: "error",
          error,
        });
      }
      return updated;
    });
  }, []);

  const clearAttachments = useCallback(() => {
    setAttachments([]);
    setUploadProgress(new Map());
  }, []);

  return {
    attachments,
    uploadProgress,
    addFile,
    removeAttachment,
    updateProgress,
    setError,
    clearAttachments,
  };
}
