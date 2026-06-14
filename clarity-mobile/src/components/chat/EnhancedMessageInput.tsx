import { useState } from "react";
import {
  Alert,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  TextInput,
  View,
} from "react-native";
import { Camera, Mic, Paperclip, Send } from "lucide-react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";

import { AppText } from "@/src/components/ui";
import { AudioRecorder } from "@/src/components/chat/AudioRecorder";
import { MediaPreview } from "@/src/components/chat/MediaPreview";
import {
  ALLOWED_DOCUMENT_TYPES,
  MAX_ATTACHMENTS_PER_MESSAGE,
  type MediaAttachment,
  type UploadProgress,
} from "@/src/lib/multimodal-types";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";

type EnhancedMessageInputProps = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (message: string, attachments: MediaAttachment[]) => void;
  placeholder?: string;
  isLoading?: boolean;
  attachments: MediaAttachment[];
  uploadProgress: Map<string, UploadProgress>;
  onRemoveAttachment: (id: string) => void;
  onAddAttachment: (input: {
    uri: string;
    fileName: string;
    mimeType: string;
    fileSize: number;
    duration?: number;
    width?: number;
    height?: number;
  }) => { ok: true; attachment: MediaAttachment } | { ok: false; error: string };
  bottomInset?: number;
};

function guessMimeFromFileName(name: string): string {
  const ext = name.split(".").pop()?.toLowerCase();
  switch (ext) {
    case "jpg":
    case "jpeg":
      return "image/jpeg";
    case "png":
      return "image/png";
    case "gif":
      return "image/gif";
    case "webp":
      return "image/webp";
    case "pdf":
      return "application/pdf";
    case "txt":
      return "text/plain";
    case "csv":
      return "text/csv";
    case "m4a":
      return "audio/m4a";
    case "mp3":
      return "audio/mpeg";
    case "wav":
      return "audio/wav";
    default:
      return "application/octet-stream";
  }
}

export function EnhancedMessageInput({
  value,
  onChange,
  onSubmit,
  placeholder = "Ask anything...",
  isLoading = false,
  attachments,
  uploadProgress,
  onRemoveAttachment,
  onAddAttachment,
  bottomInset = 12,
}: EnhancedMessageInputProps) {
  const [showRecorder, setShowRecorder] = useState(false);

  const atCapacity = attachments.length >= MAX_ATTACHMENTS_PER_MESSAGE;
  const canSubmit = (value.trim().length > 0 || attachments.length > 0) && !isLoading;

  const notifyAddResult = (result: { ok: true } | { ok: false; error: string }) => {
    if (!result.ok) {
      Alert.alert("Attachment", result.error);
    }
  };

  const handlePickDocument = async () => {
    if (atCapacity || isLoading) return;
    try {
      const result = await DocumentPicker.getDocumentAsync({
        multiple: true,
        copyToCacheDirectory: true,
        type: [...ALLOWED_DOCUMENT_TYPES, "image/*", "audio/*"],
      });
      if (result.canceled) return;
      for (const asset of result.assets) {
        if (attachments.length >= MAX_ATTACHMENTS_PER_MESSAGE) break;
        const mime = asset.mimeType || guessMimeFromFileName(asset.name || "");
        notifyAddResult(
          onAddAttachment({
            uri: asset.uri,
            fileName: asset.name || `file-${Date.now()}`,
            mimeType: mime,
            fileSize: asset.size ?? 0,
          }),
        );
      }
    } catch (err) {
      Alert.alert("Attachment", err instanceof Error ? err.message : "Failed to pick file.");
    }
  };

  const handleCapturePhoto = async () => {
    if (atCapacity || isLoading) return;
    try {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) {
        Alert.alert("Camera", "Camera permission was denied.");
        return;
      }
      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ["images"],
        quality: 0.85,
        exif: false,
      });
      if (result.canceled || !result.assets?.[0]) return;
      const asset = result.assets[0];
      const mime = asset.mimeType || "image/jpeg";
      notifyAddResult(
        onAddAttachment({
          uri: asset.uri,
          fileName: asset.fileName || `photo-${Date.now()}.jpg`,
          mimeType: mime,
          fileSize: asset.fileSize ?? 0,
          width: asset.width,
          height: asset.height,
        }),
      );
    } catch (err) {
      Alert.alert("Camera", err instanceof Error ? err.message : "Failed to capture photo.");
    }
  };

  const handleAudioSave = (input: { uri: string; durationMs: number; fileSize: number }) => {
    setShowRecorder(false);
    notifyAddResult(
      onAddAttachment({
        uri: input.uri,
        fileName: `recording-${Date.now()}.m4a`,
        mimeType: "audio/m4a",
        fileSize: input.fileSize,
        duration: input.durationMs,
      }),
    );
  };

  const handleSubmit = () => {
    if (!canSubmit) return;
    onSubmit(value, attachments);
  };

  return (
    <View style={[styles.container, { paddingBottom: bottomInset }]}>
      {showRecorder ? (
        <View style={styles.recorderWrap}>
          <AudioRecorder onSave={handleAudioSave} onCancel={() => setShowRecorder(false)} />
        </View>
      ) : null}

      {attachments.length > 0 && !showRecorder ? (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.attachmentsRow}
        >
          {attachments.map((att) => {
            const progress = uploadProgress.get(att.id);
            return (
              <View key={att.id} style={styles.attachmentCell}>
                <MediaPreview
                  attachment={att}
                  onRemove={onRemoveAttachment}
                  isUploading={progress?.status === "uploading"}
                  uploadProgress={progress?.progress || 0}
                  error={progress?.error}
                />
              </View>
            );
          })}
        </ScrollView>
      ) : null}

      <View style={styles.inputWrapper}>
        <View style={styles.iconGroupLeft}>
          <Pressable
            onPress={handlePickDocument}
            disabled={atCapacity || isLoading}
            style={({ pressed }) => [
              styles.iconBtn,
              pressed && styles.iconBtnPressed,
              (atCapacity || isLoading) && styles.iconBtnDisabled,
            ]}
            hitSlop={6}
            accessibilityRole="button"
            accessibilityLabel="Attach file"
          >
            <Paperclip size={20} color={colors.foreground} />
          </Pressable>
          <Pressable
            onPress={handleCapturePhoto}
            disabled={atCapacity || isLoading}
            style={({ pressed }) => [
              styles.iconBtn,
              pressed && styles.iconBtnPressed,
              (atCapacity || isLoading) && styles.iconBtnDisabled,
            ]}
            hitSlop={6}
            accessibilityRole="button"
            accessibilityLabel="Take photo"
          >
            <Camera size={20} color={colors.foreground} />
          </Pressable>
        </View>

        <TextInput
          value={value}
          onChangeText={onChange}
          placeholder={placeholder}
          placeholderTextColor="rgba(28,25,23,0.4)"
          // Cross-platform focus-highlight suppression:
          //  - web (react-native-web): `outlineStyle`/`outlineWidth` remove the
          //    browser's default focus ring. Cast to any because RN's
          //    TextStyle doesn't declare them; native silently ignores.
          //  - android: `underlineColorAndroid="transparent"` removes the
          //    built-in Material underline that flashes on focus.
          //  - ios: has no native focus outline — nothing to disable.
          //
          // Vertical alignment — Slack/WhatsApp pattern:
          //   empty  → center (so the placeholder sits on the icon baseline)
          //   typing → top (so multi-line text grows downward naturally)
          // The switch happens on the first keystroke; a small visual "pop"
          // is the accepted tradeoff for correct centering in both states.
          //  - android: `textAlignVertical` toggled between "center"/"top"
          //  - ios: multiline ignores `textAlignVertical`, so we toggle
          //    `paddingVertical` instead (10 when empty centers the text at
          //    y=20 = midpoint of 40px box; 6 when typing gives room).
          style={[
            styles.textInput,
            Platform.OS === "android" && {
              textAlignVertical: value ? "top" : "center",
            },
            Platform.OS === "ios" && !value && { paddingVertical: 10 },
            { outlineStyle: "none", outlineWidth: 0 } as any,
          ]}
          underlineColorAndroid="transparent"
          selectionColor={colors.primary}
          multiline
          maxLength={2000}
          editable={!isLoading}
        />

        <View style={styles.iconGroupRight}>
          <Pressable
            onPress={() => setShowRecorder((v) => !v)}
            disabled={atCapacity || isLoading}
            style={({ pressed }) => [
              styles.iconBtn,
              showRecorder && styles.iconBtnActive,
              pressed && styles.iconBtnPressed,
              (atCapacity || isLoading) && !showRecorder && styles.iconBtnDisabled,
            ]}
            hitSlop={6}
            accessibilityRole="button"
            accessibilityLabel={showRecorder ? "Close recorder" : "Record voice message"}
            accessibilityState={{ selected: showRecorder }}
          >
            <Mic size={20} color={showRecorder ? colors.danger : colors.foreground} />
          </Pressable>
          <Pressable
            onPress={handleSubmit}
            disabled={!canSubmit}
            style={[
              styles.sendBtn,
              { backgroundColor: canSubmit ? colors.primary : colors.surface3 },
            ]}
            accessibilityRole="button"
            accessibilityLabel="Send message"
            accessibilityState={{ disabled: !canSubmit }}
          >
            <Send size={16} color={colors.inverseText} />
          </Pressable>
        </View>
      </View>

      {atCapacity ? (
        <AppText style={styles.capacityHint}>
          Maximum {MAX_ATTACHMENTS_PER_MESSAGE} attachments per message.
        </AppText>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingHorizontal: 16,
    paddingTop: spacing.sm,
    backgroundColor: colors.background,
    position: "absolute",
    bottom: 0,
    left: 0,
    right: 0,
    borderTopWidth: 1,
    borderTopColor: "rgba(232,224,212,0.6)",
    gap: spacing.sm,
  },
  recorderWrap: {
    paddingBottom: spacing.xs,
  },
  attachmentsRow: {
    gap: spacing.sm,
    paddingHorizontal: 2,
    paddingBottom: 2,
  },
  attachmentCell: {
    marginRight: 0,
  },
  inputWrapper: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: colors.card,
    borderRadius: 28,
    paddingLeft: 12,
    paddingRight: 6,
    paddingVertical: 6,
    borderWidth: 1,
    borderColor: colors.border,
    shadowColor: shadows.sm.shadowColor,
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 6,
    elevation: 2,
  },
  iconGroupLeft: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    marginRight: 6,
  },
  iconGroupRight: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  iconBtn: {
    width: 32,
    height: 32,
    alignItems: "center",
    justifyContent: "center",
    borderRadius: 16,
  },
  iconBtnPressed: {
    backgroundColor: "rgba(200,169,110,0.12)",
  },
  iconBtnActive: {
    backgroundColor: colors.errorGlow,
  },
  iconBtnDisabled: {
    opacity: 0.4,
  },
  textInput: {
    flex: 1,
    minHeight: 40,
    maxHeight: 120,
    // Base padding — applied on all platforms while the user is typing.
    // iOS overrides to 10 when `value` is empty (see TextInput style array
    // above) so the placeholder visually centers; Android centers the same
    // state via `textAlignVertical: "center"` and keeps 6px here.
    paddingVertical: 6,
    paddingHorizontal: 4,
    fontSize: 15,
    lineHeight: 20,
    fontFamily: fontFamilies.sansRegular,
    color: colors.foreground,
  },
  sendBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: "center",
    justifyContent: "center",
  },
  capacityHint: {
    textAlign: "center",
    fontSize: 11,
    color: colors.mutedForeground,
  },
});
