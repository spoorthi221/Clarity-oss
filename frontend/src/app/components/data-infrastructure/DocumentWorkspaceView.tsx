import React from "react";
import type { VaultCollection, VaultDocument, VaultFolder } from "../../../lib/api";
import {
  formatBytes,
  formatDateTime,
  formatStructuredValue,
  getDocumentStatusMeta,
  prettifyKey,
} from "./status";

interface DocumentWorkspaceViewProps {
  document: VaultDocument | null;
  collection?: VaultCollection | null;
  folder?: VaultFolder | null;
  previewUrl?: string | null;
  previewLoading: boolean;
  onBack: () => void;
  onOpenEditor: () => void;
  onOpenUpload: () => void;
  onDeleteDocument: (docId: string) => Promise<void>;
}

export function DocumentWorkspaceView({
  document,
  collection,
  folder,
  previewUrl,
  previewLoading,
  onBack,
  onOpenEditor,
  onOpenUpload,
  onDeleteDocument,
}: DocumentWorkspaceViewProps) {
  if (!document) {
    return (
      <div className="rounded-2xl border border-border bg-card p-10 text-center text-soft">
        Document not found.
      </div>
    );
  }

  const status = getDocumentStatusMeta(document.parseStatus, document.processingError);
  const fileType = (document.fileType || "").toLowerCase();
  const canPreviewPdf = Boolean(previewUrl && fileType === "application/pdf");
  const canPreviewImage = Boolean(previewUrl && fileType.startsWith("image/"));
  const structuredEntries = Object.entries(document.structuredData || {}).filter(([key]) => key !== "type");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-surface-2 px-6 py-5">
        <div className="min-w-0">
          <button
            type="button"
            onClick={onBack}
            className="mb-3 inline-flex items-center gap-2 rounded-full border border-border bg-surface-3 px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-soft transition hover:bg-surface-3"
          >
            Back to collections
          </button>
          <h1 className="truncate text-2xl font-semibold tracking-[-0.03em] text-foreground md:text-3xl">
            {document.fileName}
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-7 text-soft">
            {document.summary || status.description}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <span className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-semibold ${status.badgeClassName}`}>
            <span className={`h-2.5 w-2.5 rounded-full ${status.dotClassName}`} />
            {status.label}
          </span>
          <button
            type="button"
            onClick={onOpenEditor}
            className="rounded-full border border-border bg-surface-3 px-4 py-2 text-sm font-semibold text-soft transition hover:bg-surface-2"
          >
            Edit metadata
          </button>
          <button
            type="button"
            onClick={onOpenUpload}
            className="rounded-full border border-primary/20 bg-primary-muted px-4 py-2 text-sm font-semibold text-primary transition hover:bg-primary/15"
          >
            Upload another
          </button>
          <button
            type="button"
            onClick={() => void onDeleteDocument(document.id)}
            className="rounded-full border border-loss/20 bg-negative-muted px-4 py-2 text-sm font-semibold text-loss transition hover:bg-loss/15"
          >
            Delete
          </button>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(340px,0.85fr)]">
        <section className="space-y-6">
          <div className="overflow-hidden rounded-2xl border border-border bg-card">
            <div className="flex items-center justify-between border-b border-border px-6 py-4">
              <div>
                <h2 className="text-lg font-semibold text-foreground">Source file</h2>
                <p className="text-sm text-muted-foreground">Preview the original upload alongside extracted data.</p>
              </div>
              {previewUrl && (
                <a
                  href={previewUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-full border border-border bg-surface-3 px-4 py-2 text-sm font-medium text-soft transition hover:bg-surface-2"
                >
                  Open original
                </a>
              )}
            </div>
            <div className="bg-surface-1 p-4">
              {previewLoading && (
                <div className="flex h-[420px] items-center justify-center rounded-xl border border-dashed border-border bg-card text-sm text-muted-foreground">
                  Loading preview...
                </div>
              )}
              {!previewLoading && canPreviewPdf && previewUrl && (
                <iframe
                  title={`Preview for ${document.fileName}`}
                  src={previewUrl}
                  className="h-[520px] w-full rounded-xl border border-border bg-white"
                />
              )}
              {!previewLoading && canPreviewImage && previewUrl && (
                <img
                  src={previewUrl}
                  alt={document.fileName}
                  className="max-h-[520px] w-full rounded-xl border border-border object-contain"
                />
              )}
              {!previewLoading && !canPreviewPdf && !canPreviewImage && (
                <div className="flex h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card text-center text-soft">
                  <p className="text-lg font-medium text-foreground">Preview not available inline</p>
                  <p className="mt-2 max-w-sm text-sm text-muted-foreground">
                    This file type can still be downloaded from the secure signed link above.
                  </p>
                </div>
              )}
            </div>
          </div>

          <div className="overflow-hidden rounded-2xl border border-border bg-card">
            <div className="border-b border-border px-6 py-4">
              <h2 className="text-lg font-semibold text-foreground">Extracted fields</h2>
              <p className="text-sm text-muted-foreground">Backend-derived structured values from the parser pipeline.</p>
            </div>
            <div className="divide-y divide-border">
              {structuredEntries.length === 0 && (
                <div className="px-6 py-8 text-sm text-muted-foreground">
                  Structured data is not available yet for this document.
                </div>
              )}
              {structuredEntries.map(([key, value]) => (
                <div key={key} className="grid gap-2 px-6 py-4 md:grid-cols-[180px_minmax(0,1fr)]">
                  <div className="text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">
                    {prettifyKey(key)}
                  </div>
                  <div className="text-sm leading-7 text-soft">{formatStructuredValue(value)}</div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <aside className="space-y-6">
          <div className="rounded-2xl border border-border bg-card p-6">
            <h2 className="text-lg font-semibold text-foreground">Document metadata</h2>
            <div className="mt-4 space-y-4 text-sm text-soft">
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">Collection</span>
                <span className="text-right text-foreground">{collection?.name || "Unassigned"}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">Folder</span>
                <span className="text-right text-foreground">{folder?.name || "No folder"}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">Type</span>
                <span className="text-right text-foreground">{document.documentType || "Unknown"}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">Size</span>
                <span className="text-right text-foreground">{formatBytes(document.fileSize)}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">Created</span>
                <span className="text-right text-foreground">{formatDateTime(document.createdAt)}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">Tags</span>
                <span className="text-right text-foreground">{document.tags?.length ? document.tags.join(", ") : "None"}</span>
              </div>
              {typeof document.parserMetadata?.chunkCount !== "undefined" && (
                <div className="flex items-start justify-between gap-4">
                  <span className="text-muted-foreground">Chunks</span>
                  <span className="text-right text-foreground">{String(document.parserMetadata.chunkCount)}</span>
                </div>
              )}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
