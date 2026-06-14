import { AlertTriangle, ArrowRight, UploadCloud } from "lucide-react";
import type { VaultAlert } from "../../../lib/api";
import {
  findCollectionIdByDestination,
  getDestinationForDocumentType,
  humanizeDocumentType,
} from "./documentTaxonomy";
import type { VaultCollection } from "../../../lib/api";

type MissingDocumentItem = {
  key: string;
  title: string;
  detail: string;
  documentType?: string;
  collectionName?: string;
  folderName?: string;
  severity: "info" | "warning" | "critical";
};

interface MissingDocumentsBannerProps {
  collections: VaultCollection[];
  missingDocTypes: string[];
  alerts: VaultAlert[];
  onOpenUpload: () => void;
  onOpenCollection: (collectionId: string | null) => void;
}

function buildItems(missingDocTypes: string[], alerts: VaultAlert[]): MissingDocumentItem[] {
  const items = new Map<string, MissingDocumentItem>();

  for (const documentType of missingDocTypes) {
    const destination = getDestinationForDocumentType(documentType);
    items.set(`type:${documentType}`, {
      key: `type:${documentType}`,
      title: humanizeDocumentType(documentType),
      detail: destination
        ? `Suggested destination: ${destination.collectionName} / ${destination.folderName}`
        : "Upload this document to complete the missing requirement.",
      documentType,
      collectionName: destination?.collectionName,
      folderName: destination?.folderName,
      severity: "warning",
    });
  }

  for (const alert of alerts.filter((item) => item.type === "missing_document" || item.type === "tax_deadline")) {
    const normalizedKey = alert.title.toLowerCase().replace(/\s+/g, "-");
    if (items.has(`alert:${normalizedKey}`)) continue;
    items.set(`alert:${normalizedKey}`, {
      key: `alert:${normalizedKey}`,
      title: alert.title,
      detail: alert.message,
      severity: alert.severity || "info",
    });
  }

  return [...items.values()].sort((left, right) => {
    const score = { critical: 0, warning: 1, info: 2 };
    return score[left.severity] - score[right.severity];
  });
}

export function MissingDocumentsBanner({
  collections,
  missingDocTypes,
  alerts,
  onOpenUpload,
  onOpenCollection,
}: MissingDocumentsBannerProps) {
  const allItems = buildItems(missingDocTypes, alerts);
  const items = allItems.slice(0, 3);
  const remainingCount = Math.max(allItems.length - items.length, 0);

  if (items.length === 0) return null;

  return (
    <section className="rounded-2xl border border-warn/20 bg-surface-2 p-5 text-foreground">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-warn/20 bg-warn/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] text-warn">
            <AlertTriangle className="h-3.5 w-3.5" />
            Missing documents detected
          </div>
          <h2 className="mt-3 text-2xl font-semibold tracking-[-0.03em] text-foreground">
            {allItems.length} document gap{allItems.length > 1 ? "s" : ""} need attention.
          </h2>
          <p className="mt-2 text-sm leading-6 text-soft">
            Upload these next to complete your profile. Each file is auto-organised into the right folder.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenUpload}
          className="inline-flex items-center gap-2 rounded-full bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition hover:-translate-y-0.5"
        >
          <UploadCloud className="h-4 w-4" />
          Upload missing docs
        </button>
      </div>

      <div className="mt-5 grid gap-3 lg:grid-cols-2">
        {items.map((item) => {
          const collectionId = findCollectionIdByDestination(collections, item.documentType);
          return (
            <div key={item.key} className="rounded-xl border border-border bg-surface-3 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-foreground">{item.title}</div>
                  <p className="mt-1 text-sm leading-6 text-soft">{item.detail}</p>
                </div>
                {collectionId && (
                  <button
                    type="button"
                    onClick={() => onOpenCollection(collectionId)}
                    className="inline-flex items-center gap-2 rounded-full border border-border bg-surface-2 px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.14em] text-soft transition hover:bg-surface-3"
                  >
                    Open destination
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {remainingCount > 0 && (
        <div className="mt-4 rounded-xl border border-border bg-surface-3 px-4 py-3 text-sm text-soft">
          +{remainingCount} more missing item{remainingCount > 1 ? "s" : ""} are still flagged by the backend.
        </div>
      )}
    </section>
  );
}
