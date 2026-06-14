/**
 * Multimodal Chat Types (React Native)
 * Support for messages containing text, images, audio, and file attachments.
 * Mirrors frontend/src/lib/multimodal-types.ts, adapted for local file URIs
 * (no Blob / FileReader on native).
 */

export type MediaType = "image" | "audio" | "file";

export interface MediaAttachment {
  id: string;
  type: MediaType;
  fileName: string;
  fileSize: number;
  mimeType: string;
  uri: string; // local file:// URI returned by picker / recorder
  duration?: number; // for audio (milliseconds)
  width?: number; // for images
  height?: number; // for images
}

export interface UploadProgress {
  fileId: string;
  fileName: string;
  progress: number; // 0-100
  status: "pending" | "uploading" | "success" | "error";
  error?: string;
}

export type FileValidationResult = { valid: true } | { valid: false; error: string };

export const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"];
export const ALLOWED_AUDIO_TYPES = [
  "audio/webm",
  "audio/mpeg",
  "audio/wav",
  "audio/ogg",
  "audio/mp4",
  "audio/m4a",
  "audio/x-m4a",
];
export const ALLOWED_DOCUMENT_TYPES = ["application/pdf", "text/plain", "text/csv"];
export const ALLOWED_TYPES = [
  ...ALLOWED_IMAGE_TYPES,
  ...ALLOWED_AUDIO_TYPES,
  ...ALLOWED_DOCUMENT_TYPES,
];

export const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50 MB
export const MAX_IMAGE_SIZE = 10 * 1024 * 1024; // 10 MB
export const MAX_AUDIO_SIZE = 30 * 1024 * 1024; // 30 MB
export const MAX_ATTACHMENTS_PER_MESSAGE = 5;

export function getMediaType(mimeType: string): MediaType {
  if (ALLOWED_IMAGE_TYPES.includes(mimeType)) return "image";
  if (ALLOWED_AUDIO_TYPES.includes(mimeType)) return "audio";
  return "file";
}

export function validateAttachment(input: {
  mimeType: string;
  fileSize: number;
}): FileValidationResult {
  const { mimeType, fileSize } = input;
  if (!ALLOWED_TYPES.includes(mimeType)) {
    return { valid: false, error: `File type not supported: ${mimeType}` };
  }
  const type = getMediaType(mimeType);
  const maxSize =
    type === "image" ? MAX_IMAGE_SIZE : type === "audio" ? MAX_AUDIO_SIZE : MAX_FILE_SIZE;
  if (fileSize > maxSize) {
    const maxMB = Math.round(maxSize / 1024 / 1024);
    return { valid: false, error: `File too large. Max ${maxMB}MB allowed.` };
  }
  return { valid: true };
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

export function generateMediaId(): string {
  return `media_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
}
