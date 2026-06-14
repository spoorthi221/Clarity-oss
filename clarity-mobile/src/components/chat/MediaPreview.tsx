import { Pressable, StyleSheet, View, useWindowDimensions } from "react-native";
import { Image } from "expo-image";
import { AlertCircle, FileText, Music, X } from "lucide-react-native";

import { AppText } from "@/src/components/ui";
import { formatFileSize, type MediaAttachment } from "@/src/lib/multimodal-types";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";

// Responsive image-thumbnail sizing for chat attachments. The previous
// fixed 96×96 was 25% of an iPhone SE (375pt) screen but only 13% of an
// iPad (744pt). The formula scales linearly with screen width and caps
// at 120pt so tablets don't get awkwardly large thumbnails. Effective
// range across current devices: ~105pt (iPhone SE) → 120pt (iPad+).
const IMAGE_MAX_PT = 120;
const IMAGE_RATIO = 0.28;

type MediaPreviewProps = {
  attachment: MediaAttachment;
  onRemove?: (id: string) => void;
  isUploading?: boolean;
  uploadProgress?: number;
  error?: string;
};

export function MediaPreview({
  attachment,
  onRemove,
  isUploading = false,
  uploadProgress = 0,
  error,
}: MediaPreviewProps) {
  const { width: screenWidth } = useWindowDimensions();
  // Compute once per render; cheap math, scales the thumbnail to ~28% of
  // screen width with an absolute cap. The result is also a square so we
  // pass the same value to width and height below.
  const imgSize = Math.min(IMAGE_MAX_PT, Math.floor(screenWidth * IMAGE_RATIO));

  const RemoveBtn = onRemove ? (
    <Pressable
      onPress={() => onRemove(attachment.id)}
      style={styles.removeBtn}
      hitSlop={6}
      accessibilityRole="button"
      accessibilityLabel="Remove attachment"
    >
      <X size={14} color={colors.inverseText} />
    </Pressable>
  ) : null;

  if (attachment.type === "image") {
    return (
      <View style={styles.imageWrap}>
        <Image
          source={{ uri: attachment.uri }}
          style={[styles.image, { width: imgSize, height: imgSize }]}
          contentFit="cover"
          transition={150}
        />
        {isUploading ? (
          <View style={styles.imageOverlay}>
            <AppText style={styles.overlayText}>{uploadProgress}%</AppText>
          </View>
        ) : null}
        {!isUploading ? RemoveBtn : null}
        {error ? <ErrorRow message={error} /> : null}
      </View>
    );
  }

  // audio / file
  const isPdf = attachment.mimeType.includes("pdf");
  const Icon = attachment.type === "audio" ? Music : isPdf ? FileText : FileText;

  return (
    <View style={styles.fileWrap}>
      <View style={styles.fileRow}>
        <View style={styles.fileIcon}>
          <Icon size={18} color={colors.primary} />
        </View>
        <View style={styles.fileMeta}>
          <AppText
            style={styles.fileName}
            numberOfLines={1}
          >
            {attachment.fileName}
          </AppText>
          <AppText style={styles.fileSize}>
            {formatFileSize(attachment.fileSize)}
            {attachment.type === "audio" && attachment.duration
              ? `  ·  ${Math.round(attachment.duration / 1000)}s`
              : ""}
          </AppText>
        </View>
        {onRemove && !isUploading ? (
          <Pressable
            onPress={() => onRemove(attachment.id)}
            hitSlop={8}
            accessibilityRole="button"
            accessibilityLabel="Remove attachment"
          >
            <X size={16} color={colors.mutedForeground} />
          </Pressable>
        ) : null}
      </View>
      {isUploading ? (
        <View style={styles.progressBarTrack}>
          <View style={[styles.progressBarFill, { width: `${uploadProgress}%` }]} />
        </View>
      ) : null}
      {error ? <ErrorRow message={error} /> : null}
    </View>
  );
}

function ErrorRow({ message }: { message: string }) {
  return (
    <View style={styles.errorRow}>
      <AlertCircle size={14} color={colors.danger} />
      <AppText style={styles.errorText} numberOfLines={2}>
        {message}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  imageWrap: {
    position: "relative",
  },
  image: {
    // width/height applied inline from useWindowDimensions in the
    // component body (responsive scaling — see IMAGE_MAX_PT / IMAGE_RATIO).
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  imageOverlay: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    borderRadius: radii.md,
    backgroundColor: "rgba(0,0,0,0.45)",
    alignItems: "center",
    justifyContent: "center",
  },
  overlayText: {
    color: colors.inverseText,
    fontSize: 12,
    fontFamily: fontFamilies.sansSemi,
  },
  removeBtn: {
    position: "absolute",
    top: -6,
    right: -6,
    width: 22,
    height: 22,
    borderRadius: 11,
    backgroundColor: colors.danger,
    alignItems: "center",
    justifyContent: "center",
  },
  fileWrap: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    minWidth: 200,
    maxWidth: 260,
    gap: 6,
  },
  fileRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  fileIcon: {
    width: 32,
    height: 32,
    borderRadius: radii.md,
    backgroundColor: "rgba(200,169,110,0.12)",
    alignItems: "center",
    justifyContent: "center",
  },
  fileMeta: {
    flex: 1,
  },
  fileName: {
    fontSize: 13,
    fontFamily: fontFamilies.sansMedium,
    color: colors.foreground,
  },
  fileSize: {
    fontSize: 11,
    color: colors.mutedForeground,
    marginTop: 2,
  },
  progressBarTrack: {
    height: 3,
    borderRadius: 2,
    overflow: "hidden",
    backgroundColor: "rgba(200,169,110,0.2)",
  },
  progressBarFill: {
    height: "100%",
    backgroundColor: colors.primary,
  },
  errorRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 6,
    paddingVertical: 4,
    borderRadius: radii.sm,
    backgroundColor: "rgba(220,107,90,0.08)",
    borderWidth: 1,
    borderColor: "rgba(220,107,90,0.3)",
  },
  errorText: {
    flex: 1,
    fontSize: 11,
    color: colors.danger,
  },
});
