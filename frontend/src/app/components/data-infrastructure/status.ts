import type { VaultDocument } from "../../../lib/api";

export type DocumentStatusMeta = {
  label: string;
  description: string;
  badgeClassName: string;
  dotClassName: string;
};

export function getDocumentStatusMeta(
  status: VaultDocument["parseStatus"],
  error?: string | null,
): DocumentStatusMeta {
  switch (status) {
    case "uploaded":
    case "pending":
      return {
        label: "Queued",
        description: "Waiting to enter the processing pipeline.",
        badgeClassName: "border-sky-400/20 bg-sky-400/10 text-sky-200",
        dotClassName: "bg-sky-300",
      };
    case "classifying":
      return {
        label: "Classifying",
        description: "Detecting document type and destination collection.",
        badgeClassName: "border-amber-400/20 bg-amber-400/10 text-amber-200",
        dotClassName: "bg-amber-300",
      };
    case "extracting":
      return {
        label: "Extracting",
        description: "Pulling structured fields and raw text from the file.",
        badgeClassName: "border-fuchsia-400/20 bg-fuchsia-400/10 text-fuchsia-200",
        dotClassName: "bg-fuchsia-300",
      };
    case "embedding":
      return {
        label: "Indexing",
        description: "Preparing the document for semantic search and AI retrieval.",
        badgeClassName: "border-indigo-400/20 bg-indigo-400/10 text-indigo-200",
        dotClassName: "bg-indigo-300",
      };
    case "rejected":
      return {
        label: "Rejected",
        description: "The upload was rejected as non-financial or out of scope.",
        badgeClassName: "border-orange-400/20 bg-orange-400/10 text-orange-200",
        dotClassName: "bg-orange-300",
      };
    case "failed":
      return {
        label: "Failed",
        description: error || "Processing failed. Review the file and retry.",
        badgeClassName: "border-rose-400/20 bg-rose-400/10 text-rose-200",
        dotClassName: "bg-rose-300",
      };
    case "completed":
    default:
      return {
        label: "Ready",
        description: "Structured data is available and the document can be searched.",
        badgeClassName: "border-emerald-400/20 bg-emerald-400/10 text-emerald-200",
        dotClassName: "bg-emerald-300",
      };
  }
}

export function formatBytes(bytes?: number): string {
  const value = bytes || 0;
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${Math.round(value / 1024)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatDateTime(value?: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function prettifyKey(key: string): string {
  return key
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/_/g, " ")
    .replace(/^./, (char) => char.toUpperCase());
}

export function formatStructuredValue(value: unknown): string {
  if (value == null || value === "") return "—";
  if (typeof value === "string") return value;
  if (typeof value === "number") return Number.isFinite(value) ? value.toLocaleString() : String(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) return value.map((item) => formatStructuredValue(item)).join(", ");
  return JSON.stringify(value);
}
