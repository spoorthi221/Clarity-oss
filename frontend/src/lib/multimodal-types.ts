/**
 * Multimodal Chat Types
 * Support for messages containing text, attachments, images, audio, and files
 */

export type MediaType = "image" | "audio" | "file";

export interface MediaAttachment {
  id: string;
  type: MediaType;
  fileName: string;
  fileSize: number;
  mimeType: string;
  url?: string;
  data?: Blob;
  duration?: number; // for audio
  width?: number; // for images
  height?: number; // for images
  thumbnail?: string; // for images/videos
}

export interface MultimodalMessage {
  id: string;
  type: "user" | "ai";
  content: string;
  attachments?: MediaAttachment[];
  timestamp: Date;
  uploadProgress?: number; // 0-100
  isUploading?: boolean;
  error?: string;
}

export interface UploadProgress {
  fileId: string;
  fileName: string;
  progress: number; // 0-100
  status: "pending" | "uploading" | "success" | "error";
  error?: string;
}

export type FileValidationResult = {
  valid: boolean;
  error?: string;
};

export const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"];
export const ALLOWED_AUDIO_TYPES = ["audio/webm", "audio/mpeg", "audio/wav", "audio/ogg"];
export const ALLOWED_DOCUMENT_TYPES = ["application/pdf", "text/plain", "text/csv"];
export const ALLOWED_TYPES = [...ALLOWED_IMAGE_TYPES, ...ALLOWED_AUDIO_TYPES, ...ALLOWED_DOCUMENT_TYPES];

export const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB
export const MAX_IMAGE_SIZE = 10 * 1024 * 1024; // 10MB
export const MAX_AUDIO_SIZE = 30 * 1024 * 1024; // 30MB
export const MAX_ATTACHMENTS_PER_MESSAGE = 5;

export function validateFile(file: File): FileValidationResult {
  if (!file) {
    return { valid: false, error: "No file selected" };
  }

  if (!ALLOWED_TYPES.includes(file.type)) {
    return { valid: false, error: `File type not supported: ${file.type}` };
  }

  const isImage = ALLOWED_IMAGE_TYPES.includes(file.type);
  const maxSize = isImage ? MAX_IMAGE_SIZE : MAX_FILE_SIZE;

  if (file.size > maxSize) {
    const maxMB = Math.round(maxSize / 1024 / 1024);
    return { valid: false, error: `File too large. Max ${maxMB}MB allowed` };
  }

  return { valid: true };
}

export function getMediaType(mimeType: string): MediaType {
  if (ALLOWED_IMAGE_TYPES.includes(mimeType)) return "image";
  if (ALLOWED_AUDIO_TYPES.includes(mimeType)) return "audio";
  return "file";
}

export function formatFileSize(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + " " + sizes[i];
}

export function generateMediaId(): string {
  return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}
