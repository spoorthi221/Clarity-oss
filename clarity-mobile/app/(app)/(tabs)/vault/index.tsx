import { useEffect, useMemo, useRef, useState } from "react";
import { router } from "expo-router";
import { Platform, Pressable, StyleSheet, View } from "react-native";
import { FlashList } from "@shopify/flash-list";
import Animated from "react-native-reanimated";
import { UploadSheet, type UploadSheetRef } from "@/src/features/vault/UploadSheet";
import {
  getVaultCollections,
  getVaultInsights,
  getVaultStats,
  listVaultDocuments,
  type VaultCollection,
  type VaultDocument,
  type VaultStats,
} from "@/src/api";
import { AppButton, AppCard, AppScreen, AppSkeleton, AppText, EmptyState, ErrorState, StatusBadge } from "@/src/components/ui";
import {
  ArrowRight,
  ChevronRight,
  FolderOpen,
  FolderPlus,
  RefreshCw,
  TrendingUp,
  Upload,
} from "lucide-react-native";
import { VaultPinGate } from "@/src/features/vault/VaultPinGate";
import { useScreenState } from "@/src/hooks";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { useAuthStore } from "@/src/state/auth-store";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { dashboardPalette } from "@/src/theme/dashboard-palette";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

type NetWorthData = {
  netWorth: number;
  totalAssets: number;
  totalLiabilities: number;
  bankBalances: number;
  mutualFunds: number;
  stocks: number;
  fixedDeposits: number;
  otherAssets: number;
};

function formatINR(value: number): string {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value);
}

function formatINRCompact(value: number): string {
  if (value >= 10000000) return `${(value / 10000000).toFixed(2)} Cr`;
  if (value >= 100000) return `${(value / 100000).toFixed(1)} L`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)} K`;
  return formatINR(value);
}

function formatBytes(totalSize: number): string {
  if (!totalSize) return "0 B";
  if (totalSize < 1024) return `${totalSize} B`;
  if (totalSize < 1024 * 1024) return `${(totalSize / 1024).toFixed(1)} KB`;
  if (totalSize < 1024 * 1024 * 1024) return `${(totalSize / (1024 * 1024)).toFixed(1)} MB`;
  return `${(totalSize / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export default function VaultOverviewScreen() {
  useScreenTelemetry("vault_overview");
  const isVaultUnlocked = useAuthStore((s) => s.isVaultUnlocked);

  const [stats, setStats] = useState<VaultStats | null>(null);
  const [collections, setCollections] = useState<VaultCollection[]>([]);
  const [documents, setDocuments] = useState<VaultDocument[]>([]);
  const [netWorth, setNetWorth] = useState<NetWorthData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const uploadSheetRef = useRef<UploadSheetRef>(null);

  const refreshVault = async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsRes, collectionsRes, docsRes, insightsRes] = await Promise.allSettled([
        getVaultStats(),
        getVaultCollections(),
        listVaultDocuments(),
        getVaultInsights(),
      ]);

      if (statsRes.status === "fulfilled") setStats(statsRes.value.stats);
      if (collectionsRes.status === "fulfilled") setCollections(collectionsRes.value.collections || []);
      if (docsRes.status === "fulfilled") setDocuments(docsRes.value.documents || []);
      if (insightsRes.status === "fulfilled") {
        setNetWorth((insightsRes.value.netWorth as NetWorthData | undefined) || null);
      }

      const failures = [statsRes, collectionsRes, docsRes, insightsRes].filter(
        (entry) => entry.status === "rejected",
      );
      if (failures.length === 4) {
        const reason = failures[0] as PromiseRejectedResult;
        setError(reason.reason instanceof Error ? reason.reason.message : "Failed to load vault.");
      }
    } catch (vaultError) {
      const message = vaultError instanceof Error ? vaultError.message : "Failed to load vault.";
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!isVaultUnlocked) return;
    void refreshVault();
  }, [isVaultUnlocked]);

  const recentDocs = useMemo(() => documents.slice(0, 5), [documents]);
  const completedCount = useMemo(
    () => documents.filter((doc) => doc.parseStatus === "completed").length,
    [documents],
  );

  const hasNetWorth = Boolean(netWorth && netWorth.netWorth > 0);
  const investments = hasNetWorth
    ? (netWorth?.mutualFunds || 0) +
      (netWorth?.stocks || 0) +
      (netWorth?.fixedDeposits || 0) +
      (netWorth?.otherAssets || 0)
    : 0;
  const savings = hasNetWorth ? netWorth?.bankBalances || 0 : 0;
  const liabilities = hasNetWorth ? netWorth?.totalLiabilities || 0 : 0;
  const totalValue = netWorth?.netWorth || 0;
  const segmentTotal = Math.max(investments + savings + liabilities, 1);

  // Entrance animations — header slides up, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  // Declared before the PIN-locked early return so hook count stays stable.
  const headerStyle = useSlideUp({ delay: 0 });
  const heroStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const healthStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const actionsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const collectionsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });
  const recentStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 5 });

  // Composite screen state. Vault has 4 independent sources; the
  // fullscreen "we couldn't load" takeover fires only when every fetch
  // failed AND no cache exists — partial successes still render with
  // their own per-section skeletons and empty states. Declared in the
  // unconditional hook section so the hook count stays stable across
  // the PIN-locked / unlocked branches.
  const hasAnyData = Boolean(
    stats || collections.length > 0 || documents.length > 0 || netWorth,
  );
  const vaultErrorObj = error ? new Error(error) : null;
  const screenState = useScreenState({
    data: hasAnyData ? {} : null,
    isLoading: loading,
    error: vaultErrorObj,
  });

  // The /vault/collections endpoint returns zero counts/size for empty-at-creation
  // collections; derive live totals from documents that reference each collection.
  const enrichedCollections = useMemo(() => {
    const byCollection = new Map<string, { count: number; size: number }>();
    for (const doc of documents) {
      if (!doc.collectionId) continue;
      const entry = byCollection.get(doc.collectionId) ?? { count: 0, size: 0 };
      entry.count += 1;
      entry.size += doc.fileSize || 0;
      byCollection.set(doc.collectionId, entry);
    }
    return collections.map((c) => {
      const derived = byCollection.get(c.id);
      return {
        ...c,
        documentCount: derived?.count ?? c.documentCount ?? 0,
        totalSize: derived?.size ?? c.totalSize ?? 0,
      };
    });
  }, [collections, documents]);

  if (!isVaultUnlocked) {
    return (
      <AppScreen scroll>
        <AppText variant="displayMd">Document Vault</AppText>
        <AppText color="muted">
          PIN-protected access keeps your financial records secure across devices.
        </AppText>
        <VaultPinGate onUnlocked={() => void refreshVault()} />
      </AppScreen>
    );
  }

  // Fullscreen error takeover — every query failed and there's no cache.
  // Partial failures fall through to the normal render path below.
  if (screenState.isError) {
    return (
      <AppScreen scroll>
        <ErrorState
          variant="fullscreen"
          title="Couldn't load your vault"
          subtitle="Check your connection and try again"
          onRetry={() => void refreshVault()}
          onGoBack={() => router.back()}
          error={vaultErrorObj ?? undefined}
        />
      </AppScreen>
    );
  }

  return (
    <AppScreen scroll>
      <Animated.View style={[{ gap: spacing.md }, headerStyle]}>
        <AppText variant="displayMd">Document Vault</AppText>
        <AppText color="muted">
          Structured storage for your financial documents, with extraction and intelligent filing.
        </AppText>
      </Animated.View>

      {/* ─── Portfolio Valuation Hero ─────────────────────── */}
      <Animated.View style={heroStyle}>
      {loading && !netWorth ? (
        <AppSkeleton width="100%" height={180} borderRadius={radii.x2l} />
      ) : (
        <Pressable
          onPress={() => router.push("/(app)/(tabs)/vault/portfolio-valuation")}
          style={styles.heroCard}
          accessibilityRole="button"
          accessibilityLabel="Open detailed portfolio report"
        >
          <AppText style={styles.heroLabel}>PORTFOLIO VALUATION</AppText>
          <View style={styles.heroValueRow}>
            <AppText style={styles.heroValue}>
              {hasNetWorth ? `₹${formatINRCompact(totalValue)}` : "₹--"}
            </AppText>
          </View>
          {hasNetWorth ? (
            <View style={styles.heroEstimateRow}>
              <TrendingUp size={14} color={dashboardPalette.sage} />
              <AppText style={styles.heroEstimateText}>Vault-derived estimate</AppText>
            </View>
          ) : (
            <AppText style={styles.heroSubText}>Upload documents to see your net worth</AppText>
          )}

          {hasNetWorth && (
            <View style={styles.assetBarContainer}>
              <View style={styles.assetBar}>
                {investments > 0 && (
                  <View
                    style={[
                      styles.assetSegment,
                      { width: `${(investments / segmentTotal) * 100}%`, backgroundColor: dashboardPalette.sage },
                    ]}
                  />
                )}
                {savings > 0 && (
                  <View
                    style={[
                      styles.assetSegment,
                      { width: `${(savings / segmentTotal) * 100}%`, backgroundColor: dashboardPalette.gold },
                    ]}
                  />
                )}
                {liabilities > 0 && (
                  <View
                    style={[
                      styles.assetSegment,
                      { width: `${(liabilities / segmentTotal) * 100}%`, backgroundColor: dashboardPalette.terracotta },
                    ]}
                  />
                )}
              </View>
              <View style={styles.assetBarLabels}>
                <AppText style={[styles.assetLabel, { color: dashboardPalette.sage }]}>
                  ₹{formatINRCompact(investments)}
                </AppText>
                <AppText style={[styles.assetLabel, { color: dashboardPalette.gold }]}>
                  ₹{formatINRCompact(savings)}
                </AppText>
                <AppText style={[styles.assetLabel, { color: dashboardPalette.terracotta }]}>
                  ₹{formatINRCompact(liabilities)}
                </AppText>
              </View>
            </View>
          )}

          <View style={styles.heroCta}>
            <AppText style={styles.heroCtaText}>View Detailed Report</AppText>
            <ArrowRight size={16} color={colors.inverseText} />
          </View>
        </Pressable>
      )}
      </Animated.View>

      <Animated.View style={healthStyle}>
      <AppCard style={{ gap: spacing.md }}>
        <View style={styles.badge}>
          <AppText variant="label" color="primary">
            Vault Health
          </AppText>
        </View>
        <View style={styles.statsRow}>
          <View style={styles.statCol}>
            <AppText variant="label" color="muted">
              Documents
            </AppText>
            <AppText variant="displayMd">{stats?.totalDocuments ?? documents.length}</AppText>
          </View>
          <View style={styles.statCol}>
            <AppText variant="label" color="muted">
              Collections
            </AppText>
            <AppText variant="displayMd">{stats?.collectionsCount ?? collections.length}</AppText>
          </View>
          <View style={styles.statCol}>
            <AppText variant="label" color="muted">
              Extracted
            </AppText>
            <AppText variant="displayMd">{completedCount}</AppText>
          </View>
        </View>
        <AppText variant="bodySm" color="muted">
          Total storage: {formatBytes(stats?.totalSize ?? 0)}
        </AppText>
      </AppCard>
      </Animated.View>

      <Animated.View style={[styles.actionRow, actionsStyle]}>
        <View style={[styles.actionCol, { width: "40%" }]}>
          <AppButton
            label="Upload"
            leftIcon={<Upload size={16} color={colors.inverseText} />}
            onPress={() => uploadSheetRef.current?.open()}
          />
        </View>
        {/* <View style={styles.actionCol}>
          <AppButton
            label="Collections"
            variant="secondary"
            onPress={() => router.push("/(app)/(tabs)/vault/collections")}
          />
        </View> */}
        <Pressable
          onPress={() => void refreshVault()}
          style={styles.refreshButton}
          accessibilityRole="button"
          accessibilityLabel="Refresh vault"
        >
          <RefreshCw size={18} color={colors.inverseText} />
        </Pressable>
      </Animated.View>

      <Animated.View style={collectionsStyle}>
      <AppCard style={{ gap: spacing.sm }}>
        <View style={styles.sectionHead}>
          <AppText variant="title">Collections</AppText>
          <Pressable onPress={() => router.push("/(app)/(tabs)/vault/collections")}>
            <AppText variant="bodySm" color="primary">
              View all
            </AppText>
          </Pressable>
        </View>
        {collections.length === 0 ? (
          loading ? (
            <View style={{ gap: spacing.sm }}>
              <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
              <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
            </View>
          ) : (
            <EmptyState
              icon={FolderPlus}
              title="No collections yet"
              subtitle="Group related documents — ITR, insurance, investments"
            />
          )
        ) : (
          <FlashList
            scrollEnabled={false}
            data={enrichedCollections
              .filter((collection) => (collection.documentCount ?? 0) > 0)
              .slice(0, 4)}
            keyExtractor={(collection) => collection.id}
            ItemSeparatorComponent={() => <View style={{ height: spacing.sm }} />}
            renderItem={({ item: collection }) => (
              <View style={styles.collectionRow}>
                <View style={styles.rowText}>
                  <AppText variant="subtitle" numberOfLines={1}>
                    {collection.name}
                  </AppText>
                  <AppText variant="bodySm" color="muted">
                    {collection.documentCount ?? 0} documents
                  </AppText>
                </View>
                <AppText variant="bodySm" color="muted">
                  {formatBytes(collection.totalSize || 0)}
                </AppText>
              </View>
            )}
          />
        )}
      </AppCard>
      </Animated.View>

      <Animated.View style={recentStyle}>
      <AppCard style={{ gap: spacing.sm }}>
        <AppText variant="title">Recent Documents</AppText>
        {recentDocs.length === 0 ? (
          loading ? (
            <View style={{ gap: spacing.sm }}>
              <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
              <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
              <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
            </View>
          ) : (
            <EmptyState
              icon={FolderOpen}
              title="Your vault is empty"
              subtitle="Upload documents to extract financial insights automatically"
              actionLabel="Upload your first document"
              onAction={() => uploadSheetRef.current?.open()}
            />
          )
        ) : (
          <FlashList
            scrollEnabled={false}
            data={recentDocs}
            keyExtractor={(doc) => doc.id}
            ItemSeparatorComponent={() => <View style={{ height: spacing.sm }} />}
            renderItem={({ item: doc }) => (
              <Pressable
                onPress={() =>
                  router.push({
                    pathname: "/(app)/(tabs)/vault/[docId]",
                    params: { docId: doc.id },
                  })
                }
                style={styles.documentRow}
              >
                <View style={styles.rowText}>
                  <AppText variant="subtitle" numberOfLines={1}>
                    {doc.fileName || "Untitled document"}
                  </AppText>
                  <AppText variant="bodySm" color="muted" numberOfLines={1}>
                    {(doc.documentType || "Unclassified").replace(/_/g, " ")}
                  </AppText>
                </View>
                <StatusBadge status={doc.parseStatus} size="sm" />
                <ChevronRight size={18} color={colors.primary} />
              </Pressable>
            )}
          />
        )}
      </AppCard>
      </Animated.View>

      {/* Inline error banner — partial failures (some queries succeeded,
          some failed). Full failures route to the fullscreen takeover
          above; this only fires when we DO have cached data alongside
          a fresh error. */}
      {error && hasAnyData ? (
        <ErrorState
          variant="inline"
          title="Some vault data couldn't refresh"
          subtitle="Tap to retry"
          onRetry={() => void refreshVault()}
        />
      ) : null}

      <UploadSheet ref={uploadSheetRef} onUploadComplete={() => void refreshVault()} />
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  badge: {
    alignSelf: "flex-start",
    borderRadius: radii.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: 4,
    backgroundColor: "rgba(200,169,110,0.14)",
  },
  statsRow: {
    flexDirection: "row",
    gap: spacing.md,
  },
  statCol: {
    flex: 1,
    gap: 2,
  },
  actionRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  actionCol: {
    width: "80%",
  },
  refreshButton: {
    width: 44,
    height: 44,
    borderRadius: radii.xl,
    backgroundColor: colors.primary,
    borderWidth: 1,
    borderColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
  },
  sectionHead: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  collectionRow: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    backgroundColor: colors.surface1,
    padding: spacing.md,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    // gap: spacing.lg,
  },
  documentRow: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    padding: spacing.md,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: spacing.md,
  },
  rowText: {
    flex: 1,
    minWidth: 0,
    gap: 2,
  },
  heroCard: {
    backgroundColor: colors.card,
    borderRadius: 24,
    padding: 24,
    borderWidth: 1,
    borderColor: dashboardPalette.outline,
    ...Platform.select({
      ios: {
        shadowColor: dashboardPalette.primary,
        shadowOffset: { width: 0, height: 8 },
        shadowOpacity: 0.08,
        shadowRadius: 20,
      },
      android: { elevation: 3 },
    }),
  },
  heroLabel: {
    fontSize: 10,
    fontWeight: "bold",
    letterSpacing: 2,
    color: dashboardPalette.onSurfaceVariant,
    marginBottom: 8,
  },
  heroValueRow: {
    flexDirection: "row",
    alignItems: "baseline",
    marginBottom: 4,
  },
  heroValue: {
    fontSize: 36,
    fontFamily: fontFamilies.displayBold,
    color: dashboardPalette.onSurface,
  },
  heroEstimateRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    marginBottom: 16,
  },
  heroEstimateText: {
    fontSize: 12,
    fontWeight: "bold",
    color: dashboardPalette.sage,
  },
  heroSubText: {
    fontSize: 12,
    color: dashboardPalette.onSurfaceVariant,
    marginBottom: 16,
  },
  assetBarContainer: {
    gap: 10,
  },
  assetBar: {
    flexDirection: "row",
    height: 10,
    borderRadius: 5,
    overflow: "hidden",
    backgroundColor: "rgba(208,197,181,0.2)",
  },
  assetSegment: {
    height: "100%",
  },
  assetBarLabels: {
    flexDirection: "row",
    justifyContent: "space-between",
  },
  assetLabel: {
    fontSize: 10,
    fontWeight: "bold",
  },
  heroCta: {
    marginTop: 20,
    backgroundColor: dashboardPalette.primaryContainer,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    paddingVertical: 12,
    borderRadius: 16,
  },
  heroCtaText: {
    color: colors.inverseText,
    fontSize: 14,
    fontWeight: "bold",
  },
});
