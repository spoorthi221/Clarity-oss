import { Platform } from "react-native";
import { apiRequest } from "@/src/api/client";
import { useAuthStore } from "@/src/state/auth-store";

export type VaultStats = {
  totalDocuments: number;
  totalSize: number;
  documentsByType: Record<string, number>;
  documentsByStatus: Record<string, number>;
  collectionsCount: number;
};

export type VaultStatsResponse = {
  status: string;
  stats: VaultStats;
};

export type VaultCollection = {
  id: string;
  name: string;
  icon?: string;
  color?: string;
  documentCount?: number;
  totalSize?: number;
};

export type VaultCollectionsResponse = {
  status: string;
  collections: VaultCollection[];
};

export type VaultAlert = {
  type: string;
  severity: "critical" | "warning" | "info";
  title: string;
  message: string;
  relatedDocId?: string;
  actionLabel?: string;
};

export type VaultAlertsResponse = {
  status: string;
  alerts: VaultAlert[];
  count: number;
};

export type VaultInsightsResponse = {
  netWorth?: {
    netWorth: number;
    totalAssets: number;
    totalLiabilities: number;
    bankBalances: number;
    mutualFunds: number;
    stocks: number;
    fixedDeposits: number;
    otherAssets: number;
  };
  insights?: Record<string, unknown>;
  [key: string]: unknown;
};

export type PortfolioAssetCategory = {
  key: string;
  label: string;
  value: number;
  docCount: number;
  sourceLabel: string;
};

export type PortfolioLiability = {
  key: string;
  label: string;
  value: number;
  provider: string;
  sourceLabel: string;
};

export type PortfolioInsurancePolicy = {
  type: string;
  label: string;
  provider: string;
  sumAssured: number;
  expiryDate: string;
  status: string;
  docId: string;
};

export type PortfolioValuation = {
  netWorth: number;
  totalAssets: number;
  totalLiabilities: number;
  assetCategories: PortfolioAssetCategory[];
  liabilities: PortfolioLiability[];
  insurance: { policies: PortfolioInsurancePolicy[] };
  totalDocuments: number;
};

export type PortfolioValuationResponse = {
  status: string;
  portfolio: PortfolioValuation;
};

export type VaultDocument = {
  id: string;
  fileName: string;
  fileType: string;
  fileSize: number;
  storageUrl: string;
  documentType?: string;
  documentTypeConfidence?: number;
  collectionId?: string;
  folderId?: string;
  autoClassified?: boolean;
  tags?: string[];
  parseStatus: string;
  parsedAt?: string;
  summary?: string;
  structuredData?: Record<string, unknown>;
  parserEngine?: string;
  createdAt?: string;
  updatedAt?: string;
  financialYear?: string;
  rejectionReason?: string;
};

export type GetDocumentResponse = {
  status: string;
  document: VaultDocument;
};

export type ListDocumentsResponse = {
  status: string;
  documents: VaultDocument[];
};

export type ListDocumentsParams = {
  collectionId?: string;
  folderId?: string;
};

export type UploadDocumentResult = {
  fileName: string;
  docId?: string;
  status: "processing" | "rejected" | "failed";
  reason?: string;
  message?: string;
};

export type UploadDocumentDuplicate = {
  fileName: string;
  existingDocId: string;
  existingFileName: string;
  message: string;
};

export type UploadDocumentsResponse = {
  status: string;
  documents: UploadDocumentResult[];
  duplicates: UploadDocumentDuplicate[];
  totalUploaded: number;
  totalDuplicates: number;
  totalRejected: number;
};

export type VaultIntelligenceType =
  | "tds-reconciliation"
  | "income"
  | "deductions"
  | "salary-validation"
  | "full-report"
  | "tax-deadlines";

export type CrossDocIntelligenceResponse = {
  status: string;
  data?: Record<string, unknown>;
  [key: string]: unknown;
};

export type Reminder = {
  id: string;
  type: string;
  title: string;
  message: string;
  documentType?: string;
  dueAt: string;
  status: "pending" | "snoozed" | "completed" | "dismissed";
  createdAt: string;
  source: string;
};

type UploadableFile =
  | File
  | {
      uri: string;
      name: string;
      mimeType?: string | null;
    };

function isNativeUploadFile(
  file: UploadableFile,
): file is { uri: string; name: string; mimeType?: string | null } {
  return typeof file === "object" && file !== null && "uri" in file;
}

export async function getVaultPinStatus(): Promise<{ pinEnabled: boolean }> {
  return apiRequest<{ pinEnabled: boolean }>("/vault/pin/status");
}

export async function setupVaultPin(
  pin: string,
): Promise<{ status: string; message: string }> {
  return apiRequest<{ status: string; message: string }>("/vault/pin/setup", {
    method: "POST",
    body: JSON.stringify({ pin }),
  });
}

export async function verifyVaultPin(
  pin: string,
): Promise<{ status: string; vaultToken: string; expiresIn: number }> {
  const response = await apiRequest<{ status: string; vaultToken: string; expiresIn: number }>(
    "/vault/pin/verify",
    {
      method: "POST",
      body: JSON.stringify({ pin }),
    },
  );
  await useAuthStore.getState().setVaultToken(response.vaultToken, response.expiresIn);
  return response;
}

export async function clearVaultSession(): Promise<void> {
  await useAuthStore.getState().markVaultLocked();
}

export async function getVaultStats(): Promise<VaultStatsResponse> {
  return apiRequest<VaultStatsResponse>("/vault/stats");
}

export async function getVaultCollections(): Promise<VaultCollectionsResponse> {
  return apiRequest<VaultCollectionsResponse>("/vault/collections");
}

export async function getVaultAlerts(): Promise<VaultAlertsResponse> {
  return apiRequest<VaultAlertsResponse>("/vault/alerts");
}

export async function getVaultInsights(): Promise<VaultInsightsResponse> {
  const response = await apiRequest<VaultInsightsResponse>("/vault/insights");
  if (response?.insights && typeof response.insights === "object") {
    return { ...response, ...(response.insights as Record<string, unknown>) };
  }
  return response;
}

export async function getPortfolioValuation(): Promise<PortfolioValuation> {
  const response = await apiRequest<PortfolioValuationResponse>("/vault/portfolio-valuation");
  return response.portfolio;
}

export async function listVaultDocuments(
  params?: ListDocumentsParams,
): Promise<ListDocumentsResponse> {
  const search = new URLSearchParams();
  if (params?.collectionId) search.set("collectionId", params.collectionId);
  if (params?.folderId) search.set("folderId", params.folderId);
  const query = search.toString();
  return apiRequest<ListDocumentsResponse>(`/vault/documents${query ? `?${query}` : ""}`);
}

export async function getVaultDocument(docId: string): Promise<GetDocumentResponse> {
  return apiRequest<GetDocumentResponse>(`/vault/document/${docId}`);
}

export async function deleteVaultDocument(
  docId: string,
): Promise<{ status: string; message: string }> {
  return apiRequest<{ status: string; message: string }>(`/vault/document/${docId}`, {
    method: "DELETE",
  });
}

async function appendUploadFile(formData: FormData, file: UploadableFile): Promise<void> {
  if (typeof File !== "undefined" && file instanceof File) {
    formData.append("files", file);
    return;
  }
  if (!isNativeUploadFile(file)) return;

  // Web FormData doesn't understand RN's { uri, name, type } shim; it calls
  // toString() on the object and sends "[object Object]" as a string field,
  // which the backend rejects. Fetch the URI (blob: or file:) and wrap it in
  // a real File before appending.
  if (Platform.OS === "web") {
    const response = await fetch(file.uri);
    const blob = await response.blob();
    const webFile = new File([blob], file.name, {
      type: file.mimeType || blob.type || "application/octet-stream",
    });
    formData.append("files", webFile);
    return;
  }

  formData.append("files", {
    uri: file.uri,
    name: file.name,
    type: file.mimeType || "application/octet-stream",
  } as unknown as Blob);
}

export async function uploadDocumentsToVault(
  files: UploadableFile[],
): Promise<UploadDocumentsResponse> {
  const formData = new FormData();
  for (const file of files) {
    await appendUploadFile(formData, file);
  }

  return apiRequest<UploadDocumentsResponse>("/vault/upload", {
    method: "POST",
    body: formData,
  });
}

export async function getVaultIntelligence(
  type: VaultIntelligenceType,
  financialYear?: string,
): Promise<CrossDocIntelligenceResponse> {
  const params = new URLSearchParams();
  if (financialYear) params.set("financialYear", financialYear);
  const query = params.toString();
  const response = await apiRequest<CrossDocIntelligenceResponse>(
    `/vault/intelligence/${type}${query ? `?${query}` : ""}`,
  );

  const entries = Object.entries(response).filter(
    ([key]) => !["status", "message", "count", "data"].includes(key),
  );
  if (entries.length === 1) {
    const [, payload] = entries[0];
    if (payload && typeof payload === "object") {
      return { ...response, data: payload as Record<string, unknown> };
    }
  }

  return response;
}

export async function getReminders(status?: string): Promise<Reminder[]> {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  const query = params.toString();
  const response = await apiRequest<{ reminders?: Reminder[] }>(
    `/vault/reminders${query ? `?${query}` : ""}`,
  );
  return response.reminders || [];
}

export async function snoozeReminder(reminderId: string, hours = 24): Promise<boolean> {
  await apiRequest<{ status?: string }>(`/vault/reminders/${reminderId}/snooze?hours=${hours}`, {
    method: "POST",
  });
  return true;
}

export async function completeReminder(reminderId: string): Promise<boolean> {
  await apiRequest<{ status?: string }>(`/vault/reminders/${reminderId}/complete`, {
    method: "POST",
  });
  return true;
}

export async function dismissReminder(reminderId: string): Promise<boolean> {
  await apiRequest<{ status?: string }>(`/vault/reminders/${reminderId}`, {
    method: "DELETE",
  });
  return true;
}
