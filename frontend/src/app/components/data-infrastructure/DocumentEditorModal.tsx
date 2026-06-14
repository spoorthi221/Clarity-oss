import { useEffect, useMemo, useState } from "react";
import type { VaultCollection, VaultDocument, VaultFolder } from "../../../lib/api";

type SavePayload = {
  documentType?: string;
  summary?: string;
  tags?: string[];
  collectionId?: string | null;
  folderId?: string | null;
};

interface DocumentEditorModalProps {
  isOpen: boolean;
  document: VaultDocument | null;
  collections: VaultCollection[];
  foldersByCollection: Record<string, VaultFolder[]>;
  saving: boolean;
  onClose: () => void;
  onSave: (payload: SavePayload) => Promise<void>;
  onCreateCollection: (name: string) => Promise<string | undefined>;
  onCreateFolder: (name: string, collectionId: string) => Promise<string | undefined>;
  onLoadFolders: (collectionId: string) => Promise<void> | void;
}

export function DocumentEditorModal({
  isOpen,
  document,
  collections,
  foldersByCollection,
  saving,
  onClose,
  onSave,
  onCreateCollection,
  onCreateFolder,
  onLoadFolders,
}: DocumentEditorModalProps) {
  const [documentType, setDocumentType] = useState("");
  const [summary, setSummary] = useState("");
  const [tags, setTags] = useState("");
  const [collectionId, setCollectionId] = useState<string>("");
  const [folderId, setFolderId] = useState<string>("");
  const [newCollectionName, setNewCollectionName] = useState("");
  const [newFolderName, setNewFolderName] = useState("");
  const [busyAction, setBusyAction] = useState<"collection" | "folder" | null>(null);

  useEffect(() => {
    if (!document || !isOpen) return;
    setDocumentType(document.documentType || "");
    setSummary(document.summary || "");
    setTags((document.tags || []).join(", "));
    setCollectionId(document.collectionId || "");
    setFolderId(document.folderId || "");
    setNewCollectionName("");
    setNewFolderName("");
    setBusyAction(null);
  }, [document, isOpen]);

  const availableFolders = useMemo(() => {
    if (!collectionId) return [];
    return foldersByCollection[collectionId] || [];
  }, [collectionId, foldersByCollection]);

  if (!isOpen || !document) return null;

  return (
    <div className="fixed inset-0 z-[500] bg-black/60">
      <div className="flex min-h-full items-end justify-center p-0 sm:items-center sm:p-6">
        <div className="w-full max-w-2xl rounded-t-2xl border border-card-border bg-card shadow-xl sm:rounded-2xl">
          <div className="flex items-center justify-between border-b border-border px-6 py-5">
            <div>
              <div className="text-xs font-semibold uppercase tracking-[0.24em] text-primary/70">Document editor</div>
              <h3 className="mt-1 text-xl font-semibold text-foreground">Review and correct metadata</h3>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-full border border-border bg-surface-3 px-3 py-1.5 text-sm text-soft transition hover:bg-surface-2"
            >
              Close
            </button>
          </div>

          <div className="grid gap-6 px-6 py-6 lg:grid-cols-[minmax(0,1fr)_300px]">
            <div className="space-y-5">
              <label className="block">
                <span className="mb-2 block text-sm font-medium text-soft">Document type</span>
                <input
                  value={documentType}
                  onChange={(event) => setDocumentType(event.target.value)}
                  placeholder="insurance_policy, bank_statement, tax_return..."
                  className="w-full rounded-2xl border border-border bg-surface-2 px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-muted-foreground focus:border-primary/40"
                />
              </label>

              <label className="block">
                <span className="mb-2 block text-sm font-medium text-soft">Summary</span>
                <textarea
                  value={summary}
                  onChange={(event) => setSummary(event.target.value)}
                  rows={5}
                  placeholder="Short description of what this document contains."
                  className="w-full rounded-2xl border border-border bg-surface-2 px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-muted-foreground focus:border-primary/40"
                />
              </label>

              <label className="block">
                <span className="mb-2 block text-sm font-medium text-soft">Tags</span>
                <input
                  value={tags}
                  onChange={(event) => setTags(event.target.value)}
                  placeholder="comma, separated, tags"
                  className="w-full rounded-2xl border border-border bg-surface-2 px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-muted-foreground focus:border-primary/40"
                />
              </label>
            </div>

            <div className="space-y-5 rounded-2xl border border-border bg-surface-2 p-5">
              <label className="block">
                <span className="mb-2 block text-sm font-medium text-soft">Collection</span>
                <select
                  value={collectionId}
                  onChange={(event) => {
                    setCollectionId(event.target.value);
                    setFolderId("");
                    if (event.target.value) {
                      void onLoadFolders(event.target.value);
                    }
                  }}
                  className="w-full rounded-2xl border border-border bg-surface-1 px-4 py-3 text-sm text-foreground outline-none transition focus:border-primary/40"
                >
                  <option value="">Unassigned</option>
                  {collections.map((collection) => (
                    <option key={collection.id} value={collection.id}>
                      {collection.name}
                    </option>
                  ))}
                </select>
              </label>

              <div className="space-y-2">
                <span className="block text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">New collection</span>
                <div className="flex gap-2">
                  <input
                    value={newCollectionName}
                    onChange={(event) => setNewCollectionName(event.target.value)}
                    placeholder="Create collection"
                    className="flex-1 rounded-2xl border border-border bg-surface-1 px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-muted-foreground focus:border-primary/40"
                  />
                  <button
                    type="button"
                    disabled={!newCollectionName.trim() || busyAction === "collection"}
                    onClick={async () => {
                      setBusyAction("collection");
                      try {
                        const createdCollectionId = await onCreateCollection(newCollectionName.trim());
                        if (createdCollectionId) {
                          setCollectionId(createdCollectionId);
                          setFolderId("");
                          void onLoadFolders(createdCollectionId);
                        }
                        setNewCollectionName("");
                      } finally {
                        setBusyAction(null);
                      }
                    }}
                    className="rounded-2xl border border-primary/20 bg-primary-muted px-4 py-3 text-sm font-semibold text-primary transition hover:bg-primary/15 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    Add
                  </button>
                </div>
              </div>

              <label className="block">
                <span className="mb-2 block text-sm font-medium text-soft">Folder</span>
                <select
                  value={folderId}
                  onChange={(event) => setFolderId(event.target.value)}
                  disabled={!collectionId}
                  className="w-full rounded-2xl border border-border bg-surface-1 px-4 py-3 text-sm text-foreground outline-none transition disabled:cursor-not-allowed disabled:opacity-40 focus:border-primary/40"
                >
                  <option value="">No folder</option>
                  {availableFolders.map((folder) => (
                    <option key={folder.id} value={folder.id}>
                      {folder.name}
                    </option>
                  ))}
                </select>
              </label>

              <div className="space-y-2">
                <span className="block text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">New folder</span>
                <div className="flex gap-2">
                  <input
                    value={newFolderName}
                    onChange={(event) => setNewFolderName(event.target.value)}
                    placeholder={collectionId ? "Create folder" : "Choose collection first"}
                    disabled={!collectionId}
                    className="flex-1 rounded-2xl border border-border bg-surface-1 px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-40 focus:border-primary/40"
                  />
                  <button
                    type="button"
                    disabled={!collectionId || !newFolderName.trim() || busyAction === "folder"}
                    onClick={async () => {
                      setBusyAction("folder");
                      try {
                        const createdFolderId = await onCreateFolder(newFolderName.trim(), collectionId);
                        if (createdFolderId) {
                          setFolderId(createdFolderId);
                        }
                        setNewFolderName("");
                      } finally {
                        setBusyAction(null);
                      }
                    }}
                    className="rounded-2xl border border-border bg-surface-3 px-4 py-3 text-sm font-semibold text-soft transition hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    Add
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-border px-6 py-5">
            <p className="text-sm text-muted-foreground">Changes are written through the real vault API.</p>
            <button
              type="button"
              disabled={saving}
              onClick={() =>
                void onSave({
                  documentType: documentType.trim() || undefined,
                  summary: summary.trim() || undefined,
                  tags: tags
                    .split(",")
                    .map((item) => item.trim())
                    .filter(Boolean),
                  collectionId: collectionId || null,
                  folderId: folderId || null,
                })
              }
              className="rounded-full bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground shadow-lg transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save metadata"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
