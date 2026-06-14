import { useCallback, useEffect, useMemo, useState } from "react";
import { Alert, Linking, Pressable, StyleSheet, View } from "react-native";
import { router, useLocalSearchParams } from "expo-router";
import { ArrowLeft, FileSearch, Sparkles, Trash2 } from "lucide-react-native";
import Animated from "react-native-reanimated";

import { deleteVaultDocument, getVaultDocument, type VaultDocument } from "@/src/api";
import { fetchContextualPrompts } from "@/src/api/chat";
import { AppButton, AppCard, AppScreen, AppSkeleton, AppText, EmptyState, ErrorState } from "@/src/components/ui";
import { useScreenTelemetry } from "@/src/hooks/useScreenTelemetry";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

const HIDDEN_KEYS = new Set(["type", "extractedText", "rawText", "embeddingId"]);
const CROSS_CHECK_QUERY_TEMPLATE = (docName: string) =>
  `Cross-check ${docName} with my Form 26AS — do the TDS amounts match?`;

// Support email used by the empty-state "Contact support" CTA. Placeholder
// — swap for the real address when one is provisioned.
const SUPPORT_EMAIL = "support@clarity.app";

function formatDate(value?: string): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString();
}

function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function formatLabel(key: string): string {
  return key
    .replace(/([A-Z])/g, " $1")
    .replace(/_/g, " ")
    .replace(/^./, (letter) => letter.toUpperCase())
    .trim();
}

export default function VaultDocumentDetailScreen() {
  const { docId } = useLocalSearchParams<{ docId: string }>();
  useScreenTelemetry("vault_document_detail", { docId: docId || "unknown" });
  const [document, setDocument] = useState<VaultDocument | null>(null);
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const [askingAI, setAskingAI] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Entrance animations — header slides up, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  const headerStyle = useSlideUp({ delay: 0 });
  const docCardStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const fieldsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const actionsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const deleteStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });

  // Extracted from the original useEffect-local closure so the fullscreen
  // ErrorState's retry button can re-invoke it. The previous `mounted`
  // guard is dropped — race-condition risk is negligible at the screen
  // lifetime, and dev-only warnings are preferable to duplicating the
  // body for the retry path.
  const reloadDocument = useCallback(async () => {
    if (!docId) {
      setError("Document id is missing.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await getVaultDocument(docId);
      setDocument(response.document);
    } catch (loadError) {
      const message =
        loadError instanceof Error ? loadError.message : "Unable to load document details.";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, [docId]);

  useEffect(() => {
    void reloadDocument();
  }, [reloadDocument]);

  const extractedFields = useMemo(() => {
    if (!document?.structuredData) return [];
    const fields: { key: string; value: string }[] = [];
    for (const [key, raw] of Object.entries(document.structuredData)) {
      if (HIDDEN_KEYS.has(key)) continue;
      if (raw == null || raw === "") continue;
      if (typeof raw === "object") continue;
      fields.push({ key, value: String(raw) });
    }
    return fields;
  }, [document?.structuredData]);

  const isCompleted = document?.parseStatus === "completed";

  // Extraction is "final" once the pipeline either succeeded, was rejected,
  // or failed. For pending/classifying/extracting statuses, processing
  // is still in flight — we keep the regular layout so the user sees the
  // status badge instead of a misleading "couldn't extract" empty state.
  const isExtractionFinal =
    document?.parseStatus === "completed" ||
    document?.parseStatus === "rejected" ||
    document?.parseStatus === "failed";
  const showExtractionEmpty =
    !loading && !error && !!document && isExtractionFinal && extractedFields.length === 0;

  const handleReupload = () => {
    // No in-screen upload flow — Vault overview is where UploadSheet lives.
    router.push("/(app)/(tabs)/vault");
  };

  const handleContactSupport = () => {
    void Linking.openURL(`mailto:${SUPPORT_EMAIL}`);
  };

  const handleDelete = () => {
    if (!docId || !document) return;
    Alert.alert(
      "Delete Document",
      `Delete "${document.fileName || "this document"}"? This cannot be undone.`,
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Delete",
          style: "destructive",
          onPress: () => {
            void (async () => {
              try {
                setDeleting(true);
                await deleteVaultDocument(docId);
                router.replace("/(app)/(tabs)/vault/collections");
              } catch (deleteError) {
                const message =
                  deleteError instanceof Error
                    ? deleteError.message
                    : "Unable to delete document.";
                setError(message);
              } finally {
                setDeleting(false);
              }
            })();
          },
        },
      ],
    );
  };

  const handleCrossCheck = () => {
    if (!document) return;
    const query = CROSS_CHECK_QUERY_TEMPLATE(
      document.fileName?.split(".")[0] || document.documentType || "this document",
    );
    router.push({
      pathname: "/(app)/(tabs)/ai-chat",
      params: { initialQuery: query },
    });
  };

  const handleAskAI = async () => {
    if (!document || askingAI) return;
    setAskingAI(true);
    try {
      const res = await fetchContextualPrompts({
        page_type: "document",
        document_type: document.documentType,
        document_name: document.fileName || document.summary || undefined,
        extracted_data: document.structuredData,
      });
      const query = res.prompts?.[0]?.query || "";
      router.push({
        pathname: "/(app)/(tabs)/ai-chat",
        params: query ? { initialQuery: query } : {},
      });
    } catch {
      // On failure still take the user to the chat — the welcome prompts
      // on the AI screen cover the fallback case.
      router.push("/(app)/(tabs)/ai-chat");
    } finally {
      setAskingAI(false);
    }
  };

  // Fullscreen error takeover — load failed and there's no cached document
  // for this docId. The retry button replays reloadDocument; go-back pops
  // back to the previous screen (typically Collections).
  if (error && !document && !loading) {
    return (
      <AppScreen scroll>
        <ErrorState
          variant="fullscreen"
          title="Couldn't load this document"
          subtitle="It may have been deleted or moved"
          onRetry={() => void reloadDocument()}
          onGoBack={() => router.back()}
          error={error}
        />
      </AppScreen>
    );
  }

  return (
    <AppScreen scroll>
      <Animated.View style={[{ gap: spacing.sm }, headerStyle]}>
        <View style={styles.headerRow}>
          <Pressable
            onPress={() => router.back()}
            style={styles.backButton}
            accessibilityRole="button"
            accessibilityLabel="Go back"
          >
            <ArrowLeft size={18} color={colors.foreground} />
          </Pressable>
          <AppText variant="displayMd">Document Detail</AppText>
        </View>
        <AppText variant="subtitle" color="muted">
          Classification, extracted fields, and processing status from your secure vault.
        </AppText>
      </Animated.View>

      <Animated.View style={docCardStyle}>
      {loading ? (
        <View
          accessible
          accessibilityLabel="Loading document"
          accessibilityState={{ busy: true }}
          style={{ gap: spacing.md }}
        >
          <AppSkeleton width="100%" height={140} borderRadius={radii.lg} />
          <AppSkeleton width="100%" height={180} borderRadius={radii.lg} />
          <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
        </View>
      ) : (
        <AppCard style={{ gap: spacing.sm }}>
          {error ? (
            // Inline error — rare path: error set but document is still
            // populated from a previous fetch (cache hit). Full-failure-
            // no-cache routes to the fullscreen takeover above.
            <ErrorState
              variant="inline"
              title="Couldn't refresh this document"
              subtitle="Tap to retry"
              onRetry={() => void reloadDocument()}
              error={error}
            />
          ) : (
            <>
              <AppText variant="title">{document?.fileName || "—"}</AppText>
              <View style={styles.metaRow}>
                <AppText variant="bodySm" color="muted">
                  {(document?.documentType || "Unclassified").replace(/_/g, " ")}
                </AppText>
                <AppText
                  variant="bodySm"
                  color={document?.parseStatus === "completed" ? "success" : "warning"}
                >
                  {document?.parseStatus || "—"}
                </AppText>
              </View>
              <AppText variant="bodySm" color="muted">
                Size: {document ? formatBytes(document.fileSize) : "—"}
              </AppText>
              <AppText variant="bodySm" color="muted">
                Created: {formatDate(document?.createdAt)}
              </AppText>
              {document?.financialYear ? (
                <AppText variant="bodySm" color="muted">
                  Financial Year: {document.financialYear}
                </AppText>
              ) : null}
              {document?.summary ? <AppText variant="body">{document.summary}</AppText> : null}
            </>
          )}
        </AppCard>
      )}
      </Animated.View>

      {extractedFields.length > 0 ? (
        <Animated.View style={fieldsStyle}>
        <AppCard style={{ gap: spacing.xs }}>
          <AppText variant="title">Key Information</AppText>
          {extractedFields.map((field) => (
            <View key={field.key} style={styles.fieldRow}>
              <AppText variant="bodySm" color="muted">
                {formatLabel(field.key)}
              </AppText>
              <AppText variant="bodySm">{field.value}</AppText>
            </View>
          ))}
        </AppCard>
        </Animated.View>
      ) : null}

      {/* Empty state — extraction completed but no usable fields, or the
          extraction was rejected/failed. We don't show this for in-flight
          statuses (pending/classifying/extracting) — those still have
          their parseStatus badge in the main card. */}
      {showExtractionEmpty ? (
        <Animated.View style={fieldsStyle}>
          <EmptyState
            compact
            icon={FileSearch}
            title="We couldn't extract this document"
            subtitle="Re-upload a sharper scan or contact support"
            actionLabel="Re-upload"
            onAction={handleReupload}
            secondaryActionLabel="Contact support"
            onSecondaryAction={handleContactSupport}
          />
        </Animated.View>
      ) : null}

      {isCompleted ? (
        <Animated.View style={actionsStyle}>
        <View style={styles.sectionWrap}>
          <AppText style={styles.sectionKicker}>WHAT YOU CAN DO</AppText>
          <View style={styles.actionGrid}>
            <Pressable
              onPress={handleCrossCheck}
              style={({ pressed }) => [
                styles.actionCard,
                { borderLeftColor: colors.accent },
                pressed && styles.actionCardPressed,
              ]}
              accessibilityRole="button"
              accessibilityLabel="Cross-check with 26AS"
            >
              <FileSearch size={20} color={colors.accent} />
              <AppText style={styles.actionTitle}>Cross-check with 26AS</AppText>
              <AppText style={styles.actionSubtitle}>Compare TDS amounts</AppText>
            </Pressable>

            <Pressable
              onPress={handleAskAI}
              disabled={askingAI}
              style={({ pressed }) => [
                styles.actionCard,
                { borderLeftColor: colors.primary },
                pressed && styles.actionCardPressed,
                askingAI && styles.actionCardDisabled,
              ]}
              accessibilityRole="button"
              accessibilityLabel="Ask Clarity AI"
              accessibilityState={{ disabled: askingAI }}
            >
              <Sparkles size={20} color={colors.primary} />
              <AppText style={styles.actionTitle}>
                {askingAI ? "Preparing..." : "Ask Clarity AI"}
              </AppText>
              <AppText style={styles.actionSubtitle}>Ask questions about this doc</AppText>
            </Pressable>
          </View>
        </View>
        </Animated.View>
      ) : null}

      <Animated.View style={[styles.actions, deleteStyle]}>
        <AppButton
          label="Delete Document"
          variant="ghost"
          leftIcon={<Trash2 size={16} color={colors.secondary} />}
          onPress={handleDelete}
          loading={deleting}
          disabled={deleting || !document}
        />
      </Animated.View>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  headerRow: {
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
  metaRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  fieldRow: {
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    paddingVertical: spacing.sm,
    flexDirection: "row",
    justifyContent: "space-between",
    gap: spacing.md,
  },
  sectionWrap: {
    gap: spacing.md,
  },
  sectionKicker: {
    fontSize: 11,
    fontFamily: fontFamilies.sansBold,
    letterSpacing: 2,
    color: colors.mutedForeground,
  },
  actionGrid: {
    flexDirection: "row",
    gap: spacing.sm,
  },
  actionCard: {
    flex: 1,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderLeftWidth: 3,
    borderRadius: radii.lg,
    padding: spacing.md,
    gap: 4,
    shadowColor: shadows.sm.shadowColor,
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.04,
    shadowRadius: 2,
    elevation: 1,
  },
  actionCardPressed: {
    opacity: 0.88,
    transform: [{ scale: 0.98 }],
  },
  actionCardDisabled: {
    opacity: 0.6,
  },
  actionTitle: {
    fontSize: 14,
    fontFamily: fontFamilies.sansBold,
    color: colors.foreground,
    marginTop: 4,
  },
  actionSubtitle: {
    fontSize: 11,
    color: colors.mutedForeground,
  },
  actions: {
    gap: spacing.sm,
    marginTop: spacing.sm,
  },
});
