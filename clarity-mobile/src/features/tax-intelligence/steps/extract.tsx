import { Pressable, StyleSheet, View } from "react-native";
import { CheckCircle2, Loader2, RotateCcw, Sparkles, XCircle } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { AppCard, AppText } from "@/src/components/ui";
import { type VaultDocument } from "@/src/api";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import { StepHeader, StepNav, styles } from "../shared";

export function StepExtraction({
  documents,
  onContinue,
  onBack,
  onUpload,
}: {
  documents: VaultDocument[];
  onContinue: () => void;
  onBack: () => void;
  onUpload: () => void;
}) {
  const completed = documents.filter((d) => d.parseStatus === "completed").length;
  const processing = documents.filter((d) =>
    ["pending", "classifying", "extracting", "embedding"].includes(d.parseStatus || ""),
  ).length;
  const failed = documents.filter((d) => ["failed", "rejected"].includes(d.parseStatus || "")).length;
  const pct = documents.length > 0 ? Math.round((completed / documents.length) * 100) : 0;

  // Entrance animations — header slides up, body sections fade in.
  const headerStyle = useSlideUp({ delay: 0 });
  const progressStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const docListStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const navStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });

  return (
    <View style={styles.stepWrap}>
      <Animated.View style={headerStyle}>
        <StepHeader
          title="Extracting Your Data"
          subtitle={processing === 0 ? "All documents have been processed." : "AI is extracting fields from your files."}
          icon={Sparkles}
        />
      </Animated.View>

      <Animated.View style={progressStyle}>
      <AppCard style={{ gap: spacing.sm }}>
        <View style={styles.rowBetween}>
          <AppText variant="title">Progress</AppText>
          <AppText variant="displayMd">{pct}%</AppText>
        </View>
        <View style={styles.progressTrack}>
          <View style={[styles.progressFill, { width: `${pct}%`, backgroundColor: colors.primary }]} />
        </View>
        <View style={styles.extractionStats}>
          <AppText variant="bodySm" color="success">
            {completed} extracted
          </AppText>
          <AppText variant="bodySm" color="warning">
            {processing} processing
          </AppText>
          <AppText variant="bodySm" color="danger">
            {failed} failed
          </AppText>
        </View>
      </AppCard>
      </Animated.View>

      <Animated.View style={docListStyle}>
      <AppCard style={{ gap: spacing.sm }}>
        {documents.map((doc) => {
          const isDone = doc.parseStatus === "completed";
          const isFailed = ["failed", "rejected"].includes(doc.parseStatus || "");
          const StatusIcon = isDone ? CheckCircle2 : isFailed ? XCircle : Loader2;
          const iconColor = isDone ? colors.accent : isFailed ? colors.danger : colors.warning;

          // Surface a recovery path for failed/rejected docs — without this,
          // users see only an opaque "FAILED" badge with no way out. The
          // re-upload button opens the same UploadSheet as Step 1; the
          // rejection reason (when present) tells the user *why* it bounced.
          const recoveryReason =
            isFailed && doc.rejectionReason ? doc.rejectionReason : null;

          return (
            <View key={doc.id} style={recoveryStyles.row}>
              <View style={styles.docStatusRow}>
                <View style={styles.docStatusMeta}>
                  <AppText variant="subtitle" numberOfLines={1}>
                    {doc.fileName || "Untitled"}
                  </AppText>
                  <AppText variant="bodySm" color="muted">
                    {(doc.documentType || "Document").replace(/_/g, " ")}
                  </AppText>
                </View>
                <View style={styles.docStatusMetaRight}>
                  <StatusIcon size={16} color={iconColor} />
                  <AppText
                    variant="label"
                    color={isDone ? "success" : isFailed ? "danger" : "warning"}
                  >
                    {(doc.parseStatus || "pending").toUpperCase()}
                  </AppText>
                </View>
              </View>
              {isFailed ? (
                <View style={recoveryStyles.recoveryBlock}>
                  {recoveryReason ? (
                    <AppText variant="bodySm" color="mutedForeground">
                      {recoveryReason}
                    </AppText>
                  ) : (
                    <AppText variant="bodySm" color="mutedForeground">
                      {doc.parseStatus === "rejected"
                        ? "This document doesn't appear to be a financial record we can use."
                        : "Processing didn't finish. Re-uploading usually fixes this."}
                    </AppText>
                  )}
                  <Pressable
                    onPress={onUpload}
                    style={recoveryStyles.recoveryButton}
                    accessibilityRole="button"
                    accessibilityLabel={`Re-upload ${doc.fileName || "this document"}`}
                    accessibilityHint="Opens the document upload sheet"
                  >
                    <RotateCcw size={14} color={colors.error} />
                    <AppText variant="label" color="error">
                      Re-upload
                    </AppText>
                  </Pressable>
                </View>
              ) : null}
            </View>
          );
        })}
      </AppCard>
      </Animated.View>

      <Animated.View style={navStyle}>
        <StepNav onBack={onBack} onNext={onContinue} nextLabel={processing === 0 ? "Continue" : "Continue Anyway"} />
      </Animated.View>
    </View>
  );
}

const recoveryStyles = StyleSheet.create({
  row: {
    gap: spacing.sm,
  },
  recoveryBlock: {
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    backgroundColor: colors.errorMuted,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.errorGlow,
  },
  recoveryButton: {
    alignSelf: "flex-start",
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
    minHeight: 44,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.error,
    backgroundColor: colors.card,
  },
});
