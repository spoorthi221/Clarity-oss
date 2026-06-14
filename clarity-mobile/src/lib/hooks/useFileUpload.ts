import { useCallback, useState } from "react";
import {
  generateMediaId,
  getMediaType,
  MAX_ATTACHMENTS_PER_MESSAGE,
  MediaAttachment,
  UploadProgress,
  validateAttachment,
} from "@/src/lib/multimodal-types";

/**
 * Mobile file-upload state.
 * Attachments are local file URIs (from document/image pickers or the audio
 * recorder) — no Blob buffering. Validation + capacity checks happen here;
 * the actual multipart POST is driven by the chat screen.
 */
export type AddAttachmentInput = {
  uri: string;
  fileName: string;
  mimeType: string;
  fileSize: number;
  duration?: number;
  width?: number;
  height?: number;
};

export type AddResult =
  | { ok: true; attachment: MediaAttachment }
  | { ok: false; error: string };

export function useFileUpload() {
  const [attachments, setAttachments] = useState<MediaAttachment[]>([]);
  const [uploadProgress, setUploadProgress] = useState<Map<string, UploadProgress>>(new Map());

  const addAttachment = useCallback(
    (input: AddAttachmentInput): AddResult => {
      if (attachments.length >= MAX_ATTACHMENTS_PER_MESSAGE) {
        return { ok: false, error: `Maximum ${MAX_ATTACHMENTS_PER_MESSAGE} attachments per message.` };
      }
      const validation = validateAttachment({
        mimeType: input.mimeType,
        fileSize: input.fileSize,
      });
      if (!validation.valid) {
        return { ok: false, error: validation.error };
      }
      const attachment: MediaAttachment = {
        id: generateMediaId(),
        type: getMediaType(input.mimeType),
        fileName: input.fileName,
        fileSize: input.fileSize,
        mimeType: input.mimeType,
        uri: input.uri,
        duration: input.duration,
        width: input.width,
        height: input.height,
      };
      setAttachments((prev) => [...prev, attachment]);
      setUploadProgress((prev) => {
        const next = new Map(prev);
        next.set(attachment.id, {
          fileId: attachment.id,
          fileName: attachment.fileName,
          progress: 0,
          status: "pending",
        });
        return next;
      });
      return { ok: true, attachment };
    },
    [attachments.length],
  );

  const removeAttachment = useCallback((id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id));
    setUploadProgress((prev) => {
      const next = new Map(prev);
      next.delete(id);
      return next;
    });
  }, []);

  const clearAttachments = useCallback(() => {
    setAttachments([]);
    setUploadProgress(new Map());
  }, []);

  const setAttachmentError = useCallback((id: string, error: string) => {
    setUploadProgress((prev) => {
      const next = new Map(prev);
      const current = next.get(id);
      if (current) {
        next.set(id, { ...current, status: "error", error });
      }
      return next;
    });
  }, []);

  return {
    attachments,
    uploadProgress,
    addAttachment,
    removeAttachment,
    clearAttachments,
    setAttachmentError,
  };
}
