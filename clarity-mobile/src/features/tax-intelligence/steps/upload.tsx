import { useMemo } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Award, CheckCircle2, Receipt, Upload } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { AppCard, AppText, EmptyState } from "@/src/components/ui";
import { type VaultDocument } from "@/src/api";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";
import {
  DOC_GROUPS,
  REQUIRED_DOCS,
  StepHeader,
  StepNav,
  styles,
} from "../shared";

export function StepUpload({
  documents,
  onUpload,
  onContinue,
}: {
  documents: VaultDocument[];
  onUpload: () => void;
  onContinue: () => void;
}) {
  const typeMap = useMemo(() => {
    const map = new Map<string, VaultDocument>();
    for (const doc of documents) {
      if (doc.documentType && !map.has(doc.documentType)) map.set(doc.documentType, doc);
    }
    return map;
  }, [documents]);

  const uploadedCount = REQUIRED_DOCS.filter((doc) => typeMap.has(doc.type)).length;
  const missingCount = REQUIRED_DOCS.length - uploadedCount;

  // Entrance animations — header slides up, body sections fade in.
  // Re-fires per step transition since the step component remounts.
  const headerStyle = useSlideUp({ delay: 0 });
  const snapshotStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const groupsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const bannerStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const navStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });

  return (
    <View style={styles.stepWrap}>
      <Animated.View style={headerStyle}>
        <StepHeader
          title="Gather Your Documents"
          subtitle="Upload key Indian tax documents to unlock full intelligence."
          icon={Upload}
        />
      </Animated.View>

      {/* First-time empty state — only when the vault has zero documents.
          The full doc checklist below stays visible so users still see
          what's required, but this hero gives them a clear primary
          action with the approved Phase 0 copy. */}
      {documents.length === 0 ? (
        <Animated.View style={snapshotStyle}>
          <EmptyState
            compact
            icon={Receipt}
            title="We need a few documents first"
            subtitle="Upload Form 16 and Form 26AS to begin"
            actionLabel="Upload Form 16"
            onAction={onUpload}
            secondaryActionLabel="Upload Form 26AS"
            onSecondaryAction={onUpload}
          />
        </Animated.View>
      ) : null}

      <Animated.View style={snapshotStyle}>
      <AppCard style={{ gap: spacing.md }}>
        <View style={styles.rowBetween}>
          <View style={{ flex: 1 }}>
            <AppText variant="label" color="muted">
              Readiness Snapshot
            </AppText>
            <AppText variant="displayMd">{Math.round((uploadedCount / REQUIRED_DOCS.length) * 100)}%</AppText>
            <AppText variant="bodySm" color="muted">
              {uploadedCount} of {REQUIRED_DOCS.length} document types in vault
            </AppText>
          </View>
          <View style={styles.pillBadge}>
            <AppText variant="label" color="primary">
              Missing: {missingCount}
            </AppText>
          </View>
        </View>

        <View style={styles.progressTrack}>
          <View
            style={[
              styles.progressFill,
              {
                width: `${(uploadedCount / REQUIRED_DOCS.length) * 100}%`,
                backgroundColor: uploadedCount === REQUIRED_DOCS.length ? colors.accent : colors.primary,
              },
            ]}
          />
        </View>
      </AppCard>
      </Animated.View>

      <Animated.View style={[{ gap: spacing.md }, groupsStyle]}>
      {DOC_GROUPS.map((group) => {
        const groupDocs = REQUIRED_DOCS.filter((doc) => group.types.includes(doc.type));
        const complete = groupDocs.filter((doc) => typeMap.has(doc.type)).length;

        return (
          <AppCard key={group.title} style={{ gap: spacing.sm }}>
            <View style={styles.rowBetween}>
              <View style={{ flexDirection: "row", gap: spacing.sm, flex: 1 }}>
                <View style={[styles.groupIcon, { backgroundColor: group.background }]}>
                  <group.icon size={16} color={group.accent} />
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="title">{group.title}</AppText>
                  <AppText variant="bodySm" color="muted">
                    {group.subtitle}
                  </AppText>
                </View>
              </View>
              <View style={[styles.groupCount, { backgroundColor: group.background }]}>
                <AppText variant="label" style={{ color: group.accent }}>
                  {complete}/{groupDocs.length}
                </AppText>
              </View>
            </View>

            <View style={{ gap: spacing.sm }}>
              {groupDocs.map((doc) => {
                const uploaded = typeMap.has(doc.type);
                return (
                  <View key={doc.type} style={styles.requirementRow}>
                    <View style={[styles.requirementIcon, { backgroundColor: uploaded ? "rgba(107,143,113,0.12)" : group.background }]}>
                      <doc.icon
                        size={16}
                        color={uploaded ? colors.accent : group.accent}
                      />
                    </View>
                    <View style={{ flex: 1 }}>
                      <View style={localStyles.requirementTitleRow}>
                        <AppText variant="subtitle">{doc.label}</AppText>
                        {!uploaded && doc.tier === "priority" ? (
                          <View
                            style={localStyles.priorityBadge}
                            accessible
                            accessibilityRole="text"
                            accessibilityLabel="Priority document"
                          >
                            <AppText
                              variant="caption"
                              color="primary"
                              style={localStyles.priorityBadgeText}
                            >
                              Priority
                            </AppText>
                          </View>
                        ) : null}
                      </View>
                      <AppText variant="bodySm" color="muted">
                        {doc.description}
                      </AppText>
                    </View>
                    {uploaded ? (
                      <CheckCircle2 size={18} color={colors.accent} />
                    ) : (
                      <Pressable
                        onPress={onUpload}
                        style={[styles.miniUploadButton, { borderColor: `${group.accent}66` }]}
                        accessibilityRole="button"
                        accessibilityLabel={`Upload ${doc.label}`}
                        accessibilityHint="Opens the document upload sheet"
                      >
                        <AppText variant="label" style={{ color: group.accent }}>
                          Upload
                        </AppText>
                      </Pressable>
                    )}
                  </View>
                );
              })}
            </View>
          </AppCard>
        );
      })}
      </Animated.View>

      {/* Recommended-order banner replaced by a "complete" celebration once
          all required docs are in the vault — the order hint is dead UI
          noise after the goal is achieved. */}
      {uploadedCount < REQUIRED_DOCS.length ? (
        <Animated.View style={bannerStyle}>
          <View
            style={localStyles.recOrderCard}
            accessible
            accessibilityRole="none"
            accessibilityLabel="Recommended order: upload Form 16, Form 26AS, and salary slips first. Those three usually unlock the clearest income and TDS picture."
            importantForAccessibility="yes"
          >
            <View style={localStyles.recOrderIcon}>
              <Award size={18} color={colors.primary} />
            </View>
            <View style={localStyles.recOrderText}>
              <AppText variant="subtitle">Recommended order</AppText>
              <AppText variant="bodySm" color="mutedForeground">
                Upload Form 16, Form 26AS, and salary slips first. Those three usually unlock the clearest income and TDS picture.
              </AppText>
            </View>
          </View>
        </Animated.View>
      ) : (
        <Animated.View style={bannerStyle}>
          <View
            style={localStyles.completeCard}
            accessible
            accessibilityRole="none"
            accessibilityLabel="All required documents are in your vault. You're ready to extract data."
            importantForAccessibility="yes"
          >
            <View style={localStyles.completeIcon}>
              <CheckCircle2 size={18} color={colors.accent} />
            </View>
            <View style={localStyles.recOrderText}>
              <AppText variant="subtitle" color="accent">
                All set
              </AppText>
              <AppText variant="bodySm" color="mutedForeground">
                Every recommended document is in your vault. Continue to start extraction.
              </AppText>
            </View>
          </View>
        </Animated.View>
      )}

      <Animated.View style={navStyle}>
        <StepNav onNext={onContinue} nextDisabled={documents.length === 0} showBack={false} />
      </Animated.View>
    </View>
  );
}

const localStyles = StyleSheet.create({
  recOrderCard: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    padding: spacing.md,
  },
  recOrderIcon: {
    width: 40,
    height: 40,
    borderRadius: radii.md,
    backgroundColor: colors.primaryTint12,
    alignItems: "center",
    justifyContent: "center",
  },
  recOrderText: {
    flex: 1,
    gap: 4,
  },
  completeCard: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.accentTint20,
    borderRadius: radii.lg,
    padding: spacing.md,
  },
  completeIcon: {
    width: 40,
    height: 40,
    borderRadius: radii.md,
    backgroundColor: colors.accentTint08,
    alignItems: "center",
    justifyContent: "center",
  },
  requirementTitleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
    flexWrap: "wrap",
  },
  priorityBadge: {
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radii.pill,
    backgroundColor: colors.primaryTint12,
  },
  priorityBadgeText: {
    fontSize: 10,
    lineHeight: 12,
    letterSpacing: 0.4,
    textTransform: "uppercase",
  },
});
