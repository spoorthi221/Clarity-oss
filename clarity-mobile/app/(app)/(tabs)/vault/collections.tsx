import { useEffect, useMemo, useState } from "react";
import { router } from "expo-router";
import { Pressable, StyleSheet, Switch, TextInput, View } from "react-native";
import { ArrowLeft, ChevronRight, Search, X } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { getVaultCollections, listVaultDocuments, type VaultCollection, type VaultDocument } from "@/src/api";
import { AppScreen, AppSkeleton, AppText, EmptyState, ErrorState, StatusBadge } from "@/src/components/ui";
import { VaultPinGate } from "@/src/features/vault/VaultPinGate";
import { useScreenState } from "@/src/hooks";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { useAuthStore } from "@/src/state/auth-store";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontWeights, typography } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

type GroupedDocs = {
  name: string;
  docs: VaultDocument[];
};

export default function VaultCollectionsScreen() {
  useScreenTelemetry("vault_collections");
  const isVaultUnlocked = useAuthStore((s) => s.isVaultUnlocked);

  const [collections, setCollections] = useState<VaultCollection[]>([]);
  const [documents, setDocuments] = useState<VaultDocument[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const [activeCollection, setActiveCollection] = useState<string>("All");
  const [showRejected, setShowRejected] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setSearchQuery(searchInput), 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const refresh = async () => {
    setLoading(true);
    setError(null);
    try {
      const [collectionRes, docsRes] = await Promise.all([getVaultCollections(), listVaultDocuments()]);
      setCollections(collectionRes.collections || []);
      setDocuments(docsRes.documents || []);
    } catch (loadError) {
      const message =
        loadError instanceof Error ? loadError.message : "Unable to load collections right now.";
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!isVaultUnlocked) return;
    void refresh();
  }, [isVaultUnlocked]);

  const visibleDocuments = useMemo(() => {
    if (showRejected) return documents;
    return documents.filter(
      (doc) => doc.parseStatus !== "rejected" && doc.parseStatus !== "failed",
    );
  }, [documents, showRejected]);

  const rejectedCount = useMemo(
    () =>
      documents.filter(
        (doc) => doc.parseStatus === "rejected" || doc.parseStatus === "failed",
      ).length,
    [documents],
  );

  const extractedPct = useMemo(() => {
    if (visibleDocuments.length === 0) return 0;
    const extracted = visibleDocuments.filter((doc) => doc.parseStatus === "completed").length;
    return Math.round((extracted / visibleDocuments.length) * 100);
  }, [visibleDocuments]);

  const chips = useMemo(() => {
    const names = collections.map((collection) => collection.name);
    return ["All", ...names];
  }, [collections]);

  const grouped = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    let source = visibleDocuments;
    if (activeCollection !== "All") {
      const coll = collections.find((entry) => entry.name === activeCollection);
      source = coll ? visibleDocuments.filter((doc) => doc.collectionId === coll.id) : source;
    }
    if (query) {
      source = source.filter((doc) => {
        const name = (doc.fileName || "").toLowerCase();
        const type = (doc.documentType || "").toLowerCase();
        const summary = (doc.summary || "").toLowerCase();
        return name.includes(query) || type.includes(query) || summary.includes(query);
      });
    }

    const byCollection = new Map<string, GroupedDocs>();
    for (const doc of source) {
      const collectionName =
        collections.find((entry) => entry.id === doc.collectionId)?.name || "Unassigned";
      const existing = byCollection.get(collectionName);
      if (existing) {
        existing.docs.push(doc);
      } else {
        byCollection.set(collectionName, { name: collectionName, docs: [doc] });
      }
    }

    return Array.from(byCollection.values()).sort((a, b) => b.docs.length - a.docs.length);
  }, [visibleDocuments, collections, activeCollection, searchQuery]);

  const totalFiltered = useMemo(
    () => grouped.reduce((sum, group) => sum + group.docs.length, 0),
    [grouped],
  );

  const isInitialLoading = loading && documents.length === 0 && collections.length === 0;

  // Entrance animations — header slides up, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  // Declared before the PIN-locked early return so hook count stays stable.
  const headerStyle = useSlideUp({ delay: 0 });
  const searchStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const chipsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const summaryStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const bodyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });

  // Composite screen state. Hooks declared in the unconditional section
  // so the count stays stable across the PIN-locked / unlocked branches.
  const hasAnyData = collections.length > 0 || documents.length > 0;
  const collectionsErrorObj = error ? new Error(error) : null;
  const screenState = useScreenState({
    data: hasAnyData ? {} : null,
    isLoading: loading,
    error: collectionsErrorObj,
  });

  // Reset all filters (chip, search, show-rejected toggle) — wired to the
  // empty state's "Clear filters" CTA.
  const clearFilters = () => {
    setSearchInput("");
    setActiveCollection("All");
    setShowRejected(false);
  };
  // Are any filters currently narrowing the result set?
  const hasActiveFilters =
    searchInput.length > 0 || activeCollection !== "All" || showRejected;

  if (!isVaultUnlocked) {
    return (
      <AppScreen scroll>
        <AppText variant="displayMd">Collections</AppText>
        <AppText color="muted">Unlock vault to view grouped document collections.</AppText>
        <VaultPinGate onUnlocked={() => void refresh()} />
      </AppScreen>
    );
  }

  // Fullscreen error takeover — fetch failed and there's no cache.
  // With Promise.all both queries fail together, so this is the simple
  // "all-or-nothing" case; partial failures aren't possible here.
  if (screenState.isError) {
    return (
      <AppScreen scroll>
        <ErrorState
          variant="fullscreen"
          title="Couldn't load your vault"
          subtitle="Check your connection and try again"
          onRetry={() => void refresh()}
          onGoBack={() => router.back()}
          error={collectionsErrorObj ?? undefined}
        />
      </AppScreen>
    );
  }

  return (
    <AppScreen scroll keyboardAvoiding>
      <Animated.View style={[styles.header, headerStyle]}>
        <Pressable
          onPress={() => router.back()}
          style={styles.backButton}
          accessibilityRole="button"
          accessibilityLabel="Go back"
        >
          <ArrowLeft size={18} color={colors.foreground} />
        </Pressable>
        <AppText variant="displayMd">Collections</AppText>
      </Animated.View>

      {isInitialLoading ? (
        <>
          <AppSkeleton width="100%" height={48} borderRadius={radii.xl} />
          <View style={styles.chipsSkeletonRow}>
            {[80, 100, 90, 70].map((width, i) => (
              <AppSkeleton key={i} width={width} height={32} borderRadius={radii.pill} />
            ))}
          </View>
          {[0, 1, 2, 3, 4].map((i) => (
            <View key={i} style={styles.documentSkeletonRow}>
              <View style={styles.documentSkeletonLeft}>
                <AppSkeleton width={24} height={24} borderRadius={radii.sm} />
                <View style={styles.documentSkeletonText}>
                  <AppSkeleton width="70%" height={14} borderRadius={radii.sm} />
                  <AppSkeleton
                    width="40%"
                    height={12}
                    borderRadius={radii.sm}
                    style={{ marginTop: spacing.xs }}
                  />
                </View>
              </View>
              <AppSkeleton width={60} height={22} borderRadius={radii.pill} />
            </View>
          ))}
        </>
      ) : null}

      {!isInitialLoading ? (
        <>
          <Animated.View style={[{ gap: spacing.sm }, searchStyle]}>
          <View style={[styles.searchBar, searchFocused && styles.searchBarFocused]}>
            <Search size={20} color={colors.primary} />
            <TextInput
              value={searchInput}
              onChangeText={setSearchInput}
              onFocus={() => setSearchFocused(true)}
              onBlur={() => setSearchFocused(false)}
              placeholder="Search documents, entities, or dates..."
              placeholderTextColor={colors.soft}
              style={styles.searchInput}
              keyboardType="default"
              returnKeyType="search"
              autoCapitalize="none"
              autoCorrect={false}
              clearButtonMode="never"
              underlineColorAndroid="transparent"
              selectionColor={colors.primary}
              accessibilityLabel="Search documents"
            />
            {searchInput.length > 0 ? (
              <Pressable
                onPress={() => setSearchInput("")}
                hitSlop={12}
                style={styles.clearButton}
                accessibilityRole="button"
                accessibilityLabel="Clear search"
              >
                <X size={16} color={colors.mutedForeground} />
              </Pressable>
            ) : null}
          </View>

          {searchQuery ? (
            <AppText variant="bodySm" color="muted">
              {totalFiltered} result{totalFiltered !== 1 ? "s" : ""} for &quot;{searchQuery}&quot;
            </AppText>
          ) : null}
          </Animated.View>

          <Animated.View style={[styles.chipRow, chipsStyle]}>
            {chips.map((chip) => {
              const active = activeCollection === chip;
              return (
                <Pressable
                  key={chip}
                  onPress={() => setActiveCollection(chip)}
                  style={[styles.chip, active && styles.chipActive]}
                >
                  <AppText color={active ? "inverseText" : "foreground"} variant="bodySm">
                    {chip}
                  </AppText>
                </Pressable>
              );
            })}
          </Animated.View>

          <Animated.View style={[styles.summaryStrip, summaryStyle]}>
            <AppText variant="bodySm" style={styles.summaryText}>
              {visibleDocuments.length} docs
            </AppText>
            <View style={styles.summaryDot} />
            <AppText variant="bodySm" style={styles.summaryText}>
              {extractedPct}% extracted
            </AppText>
            <View style={styles.summaryDot} />
            <AppText variant="bodySm" style={styles.summaryText}>
              {collections.length} collections
            </AppText>
          </Animated.View>

          <Animated.View style={[{ gap: spacing.md }, bodyStyle]}>
          {rejectedCount > 0 ? (
            <View style={styles.failedBanner}>
              <View style={styles.failedBannerLeft}>
                <Switch
                  value={showRejected}
                  onValueChange={setShowRejected}
                  trackColor={{ false: colors.surface3, true: colors.secondaryGlow }}
                  thumbColor={showRejected ? colors.secondary : colors.mutedForeground}
                  ios_backgroundColor={colors.surface3}
                  accessibilityLabel="Show failed documents"
                />
                <AppText variant="bodySm" color="secondary" style={styles.failedBannerText}>
                  {showRejected ? "Hide" : "Show"} {rejectedCount} failed document
                  {rejectedCount !== 1 ? "s" : ""}
                </AppText>
              </View>
            </View>
          ) : null}

          {/* Inline error banner — refresh failed but cache is still present.
              Full failures with no cache route to the fullscreen takeover above. */}
          {error && hasAnyData ? (
            <ErrorState
              variant="inline"
              title="Some collections couldn't refresh"
              subtitle="Tap to retry"
              onRetry={() => void refresh()}
            />
          ) : null}

          {grouped.length === 0 && !loading ? (
            <EmptyState
              variant="search"
              icon={Search}
              title="No matches found"
              subtitle="Try a different keyword or clear filters"
              actionLabel={hasActiveFilters ? "Clear filters" : undefined}
              onAction={hasActiveFilters ? clearFilters : undefined}
            />
          ) : (
            grouped.map((group) => (
          <View key={group.name} style={styles.groupBlock}>
            <View style={styles.groupHead}>
              <AppText variant="label" color="muted">
                {group.name.toUpperCase()}
              </AppText>
              <View style={styles.groupCount}>
                <AppText variant="caption" color="primary" style={styles.groupCountText}>
                  {String(group.docs.length).padStart(2, "0")}
                </AppText>
              </View>
            </View>
            <View style={styles.docList}>
              {group.docs.map((doc) => (
                <Pressable
                  key={doc.id}
                  onPress={() =>
                    router.push({
                      pathname: "/(app)/(tabs)/vault/[docId]",
                      params: { docId: doc.id },
                    })
                  }
                  style={styles.docRow}
                >
                  <View style={{ flex: 1 }}>
                    <AppText variant="subtitle">{doc.fileName || "Untitled document"}</AppText>
                    <AppText variant="bodySm" color="muted">
                      {(doc.documentType || "Unclassified").replace(/_/g, " ")}
                    </AppText>
                  </View>
                  <StatusBadge status={doc.parseStatus} size="sm" />
                  <ChevronRight size={18} color={colors.primary} />
                </Pressable>
              ))}
            </View>
          </View>
            ))
          )}
          </Animated.View>
        </>
      ) : null}
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  header: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  backButton: {
    width: 36,
    height: 36,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface1,
  },
  searchBar: {
    flexDirection: "row",
    alignItems: "center",
    minHeight: 48,
    borderRadius: radii.xl,
    backgroundColor: colors.surface1,
    paddingHorizontal: spacing.md,
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: "transparent",
  },
  searchBarFocused: {
    borderColor: colors.focusBorder,
  },
  searchInput: {
    flex: 1,
    ...typography.bodySm,
    color: colors.foreground,
    paddingVertical: spacing.sm,
    includeFontPadding: false,
  },
  clearButton: {
    width: 32,
    height: 32,
    alignItems: "center",
    justifyContent: "center",
  },
  chipRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.sm,
  },
  chip: {
    borderRadius: radii.pill,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
  },
  chipActive: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
  summaryStrip: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    alignSelf: "center",
    gap: spacing.sm,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.lg,
    borderRadius: radii.pill,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    ...shadows.sm,
  },
  summaryText: {
    fontWeight: fontWeights.bold,
  },
  summaryDot: {
    width: 3,
    height: 3,
    borderRadius: 1.5,
    backgroundColor: colors.primary,
  },
  failedBanner: {
    minHeight: 48,
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radii.md,
    backgroundColor: colors.secondaryTint08,
    borderWidth: 1,
    borderColor: colors.secondaryGlow,
  },
  failedBannerLeft: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  failedBannerText: {
    fontWeight: fontWeights.semibold,
    flexShrink: 1,
  },
  groupBlock: {
    gap: spacing.sm,
  },
  groupHead: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingBottom: spacing.xs,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  groupCount: {
    paddingHorizontal: spacing.md,
    paddingVertical: 2,
    borderRadius: radii.pill,
    backgroundColor: colors.primaryTint12,
    overflow: "hidden",
  },
  groupCountText: {
    fontSize: 10,
    lineHeight: 14,
    fontWeight: fontWeights.bold,
  },
  docList: {
    gap: spacing.sm,
  },
  docRow: {
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    padding: spacing.md,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  chipsSkeletonRow: {
    flexDirection: "row",
    gap: spacing.sm,
  },
  documentSkeletonRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: spacing.md,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  documentSkeletonLeft: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    flex: 1,
  },
  documentSkeletonText: {
    flex: 1,
  },
});
