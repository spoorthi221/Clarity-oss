import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from "react";
import { AccessibilityInfo, Pressable, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Animated, {
  Easing,
  FadeInDown,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from "react-native-reanimated";
import {
  BottomSheetBackdrop,
  type BottomSheetBackdropProps,
  BottomSheetModal,
  BottomSheetScrollView,
} from "@gorhom/bottom-sheet";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Calculator,
  Camera,
  CheckCircle2,
  CloudUpload,
  FileSearch,
  FileText,
  Image as ImageIcon,
  Landmark,
  Loader2,
  Plus,
  Shield,
  Upload as UploadIcon,
  X,
  type LucideIcon,
} from "lucide-react-native";
import {
  getVaultDocument,
  uploadDocumentsToVault,
  type VaultDocument,
} from "@/src/api";
import { AppText } from "@/src/components/ui";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontWeights, typography } from "@/src/theme/typography";
import { PRESETS } from "@/src/animations";
import {
  getDestinationForDocumentType,
  type DocumentDestination,
} from "@/src/features/vault/documentTaxonomy";

export type UploadSheetRef = {
  open: () => void;
  close: () => void;
};

type UploadSheetProps = {
  onUploadComplete?: () => void;
  onNavigate?: (path: string) => void;
};

export type UploadStep =
  | "idle"
  | "uploading"
  | "classifying"
  | "extracting"
  | "completed"
  | "rejected"
  | "failed";

export type PickedFile = {
  uri: string;
  name: string;
  mimeType?: string | null;
  size?: number;
};

export type UploadResult = {
  fileName: string;
  docId?: string;
  status: "success" | "duplicate" | "error" | "rejected";
  message?: string;
};

const MAX_FILE_SIZE = 25 * 1024 * 1024;

const ACCEPTED_DOC_TYPES = [
  "application/pdf",
  "image/png",
  "image/jpeg",
  "image/jpg",
  "text/csv",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
];

const PIPELINE_STEPS = [
  {
    key: "uploading",
    label: "Deduplication Check",
    activeLabel: "Checking for duplicates...",
    doneLabel: "No duplicates found",
  },
  {
    key: "classifying",
    label: "Classification",
    activeLabel: "Classifying document...",
    doneLabel: "Document classified",
  },
  {
    key: "extracting",
    label: "Data Extraction",
    activeLabel: "Extracting fields...",
    doneLabel: "Extraction complete",
  },
  {
    key: "completed",
    label: "Smart Filing",
    activeLabel: "Embedding & categorizing...",
    doneLabel: "Filed in vault",
  },
] as const;

const STEP_ORDER: UploadStep[] = ["uploading", "classifying", "extracting", "completed"];

type SuggestionTone = "secondary" | "accent" | "primary";

type NextStepSuggestion = {
  icon: LucideIcon;
  title: string;
  description: string;
  action: "upload" | "navigate";
  path?: string;
  tone: SuggestionTone;
};

// Mirrors the frontend `getNextSteps()` branching. Keep the two most relevant
// suggestions based on what was just uploaded.
function getNextSteps(docTypes: string[]): NextStepSuggestion[] {
  const steps: NextStepSuggestion[] = [];
  const types = new Set(docTypes.filter(Boolean).map((t) => t.toLowerCase()));

  if (types.has("form_16") && !types.has("form_26as")) {
    steps.push({
      icon: UploadIcon,
      title: "Upload Form 26AS",
      description:
        "Reconcile your TDS — cross-check employer deductions with IT department records.",
      action: "upload",
      tone: "secondary",
    });
  }
  if (types.has("form_26as") && !types.has("form_16")) {
    steps.push({
      icon: UploadIcon,
      title: "Upload Form 16",
      description:
        "Add your employer TDS certificate to complete TDS reconciliation.",
      action: "upload",
      tone: "secondary",
    });
  }
  if (types.has("form_16") && types.has("form_26as")) {
    steps.push({
      icon: Calculator,
      title: "View TDS Reconciliation",
      description: "Your Form 16 and 26AS are ready — see if your TDS matches up.",
      action: "navigate",
      path: "/(app)/(tabs)/tax-intelligence",
      tone: "accent",
    });
  }
  const taxDocs = [
    "form_16",
    "form_16a",
    "form_26as",
    "capital_gains_statement",
    "salary_slip",
    "investment_proof",
    "home_loan_interest_certificate",
  ];
  if (
    taxDocs.some((t) => types.has(t)) &&
    !steps.some((s) => s.path === "/(app)/(tabs)/tax-intelligence")
  ) {
    steps.push({
      icon: Calculator,
      title: "Check Tax Readiness",
      description:
        "See your ITR filing score and what documents are still missing.",
      action: "navigate",
      path: "/(app)/(tabs)/tax-intelligence",
      tone: "primary",
    });
  }
  if (
    (types.has("cams_statement") ||
      types.has("cas_statement") ||
      types.has("demat_statement")) &&
    !types.has("capital_gains_statement")
  ) {
    steps.push({
      icon: UploadIcon,
      title: "Upload Capital Gains Statement",
      description:
        "Complete your investment picture — needed for Schedule CG in ITR.",
      action: "upload",
      tone: "secondary",
    });
  }
  if (types.has("insurance_policy")) {
    steps.push({
      icon: FileSearch,
      title: "View Coverage Summary",
      description: "Check if your life and health cover is adequate.",
      action: "navigate",
      path: "/(app)/(tabs)/vault",
      tone: "accent",
    });
  }
  if (types.has("bank_statement")) {
    steps.push({
      icon: BarChart3,
      title: "View Cashflow Analysis",
      description: "See your monthly income vs expenses from bank data.",
      action: "navigate",
      path: "/(app)/(tabs)/vault",
      tone: "accent",
    });
  }
  if (steps.length === 0) {
    steps.push({
      icon: Calculator,
      title: "Check Tax Readiness",
      description: "See your ITR filing score and what's still missing.",
      action: "navigate",
      path: "/(app)/(tabs)/tax-intelligence",
      tone: "primary",
    });
  }
  return steps.slice(0, 2);
}

const SUGGESTED_DOC_TYPES: { icon: LucideIcon; label: string }[] = [
  { icon: Landmark, label: "Bank Statement" },
  { icon: FileText, label: "Form 16 / 26AS" },
  { icon: Shield, label: "Insurance Policy" },
  { icon: BarChart3, label: "Investment Proof" },
];

function toneTextColor(tone: SuggestionTone): string {
  if (tone === "secondary") return colors.secondary;
  if (tone === "accent") return colors.accent;
  return colors.primary;
}

function toneBgColor(tone: SuggestionTone): string {
  if (tone === "secondary") return colors.secondaryTint08;
  if (tone === "accent") return colors.accentTint08;
  return colors.primaryTint08;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function validateFile(file: PickedFile): string | null {
  if (file.size && file.size > MAX_FILE_SIZE) {
    return `File too large (${formatFileSize(file.size)}). Maximum is 25 MB.`;
  }
  const mime = file.mimeType || "";
  const extOk = /\.(pdf|jpg|jpeg|png|csv|xlsx|docx)$/i.test(file.name);
  if (!ACCEPTED_DOC_TYPES.includes(mime) && !extOk) {
    return "Unsupported file type.";
  }
  return null;
}

function Spinner({ size = 16, color }: { size?: number; color: string }) {
  const rotation = useSharedValue(0);
  useEffect(() => {
    rotation.value = withRepeat(
      withTiming(360, { duration: 1000, easing: Easing.linear }),
      -1,
      false,
    );
  }, [rotation]);
  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ rotate: `${rotation.value}deg` }],
  }));
  return (
    <Animated.View style={animatedStyle}>
      <Loader2 size={size} color={color} />
    </Animated.View>
  );
}

function UploadProgressBar({ progress }: { progress: number }) {
  const width = useSharedValue(0);
  useEffect(() => {
    width.value = withTiming(progress, { duration: 300, easing: Easing.out(Easing.quad) });
  }, [progress, width]);
  const animatedStyle = useAnimatedStyle(() => ({ width: `${width.value}%` }));
  return (
    <View
      style={styles.progressTrack}
      accessibilityRole="progressbar"
      accessibilityLabel="Upload progress"
      accessibilityValue={{ now: Math.round(progress), min: 0, max: 100 }}
    >
      <Animated.View style={[styles.progressFillAccent, animatedStyle]} />
    </View>
  );
}

function ExtractionProgressBar() {
  const progress = useSharedValue(20);
  useEffect(() => {
    progress.value = withTiming(75, {
      duration: 2000,
      easing: Easing.inOut(Easing.quad),
    });
  }, [progress]);
  const animatedStyle = useAnimatedStyle(() => ({ width: `${progress.value}%` }));
  return (
    <View
      style={styles.progressTrack}
      accessibilityRole="progressbar"
      accessibilityLabel="Extraction progress"
      accessibilityValue={{ now: 75, min: 0, max: 100 }}
    >
      <Animated.View style={[styles.progressFillPrimary, animatedStyle]} />
    </View>
  );
}

const POLL_INTERVAL_MS = 2000;
const MAX_POLL_ATTEMPTS = 60;

// Success-state primary icon — the "upload complete" CheckCircle that
// sits in the 48×48 accent circle. Pops in via PRESETS.success: scale
// 0 → 1.1 → 1.0 with easing.spring (the ONE allowed spring use per the
// brief — onboarding-complete / upload-complete / success-checkmark).
// Mounts only when uploadStep === "completed" && !allRejectedOrFailed.
function SuccessIcon() {
  const scale = useSharedValue<number>(PRESETS.success.scaleSequence[0]);

  useEffect(() => {
    const peak = PRESETS.success.scaleSequence[1];
    const settle = PRESETS.success.scaleSequence[2];
    scale.value = withSequence(
      withTiming(peak, {
        duration: PRESETS.success.duration,
        easing: PRESETS.success.easing,
      }),
      withTiming(settle, {
        duration: PRESETS.success.duration,
        easing: PRESETS.success.easing,
      }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
  }));

  return (
    <Animated.View style={[styles.successIconWrap, animatedStyle]}>
      <CheckCircle2 size={28} color={colors.accent} />
    </Animated.View>
  );
}

export const UploadSheet = forwardRef<UploadSheetRef, UploadSheetProps>(
  function UploadSheet({ onUploadComplete, onNavigate }, ref) {
    const insets = useSafeAreaInsets();
    const sheetRef = useRef<BottomSheetModal>(null);
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const pendingDocIdsRef = useRef<Set<string>>(new Set());
    const pollCountRef = useRef(0);
    const pollInFlightRef = useRef(false);
    const lastAnnouncedStepRef = useRef<UploadStep | null>(null);

    // Hold the latest onUploadComplete so the long-lived polling interval
    // always fires the current prop (instead of the closure captured at upload
    // start, which can go stale if the parent re-renders).
    const onUploadCompleteRef = useRef(onUploadComplete);
    useEffect(() => {
      onUploadCompleteRef.current = onUploadComplete;
    }, [onUploadComplete]);

    const [uploadStep, setUploadStep] = useState<UploadStep>("idle");
    const [uploadProgress, setUploadProgress] = useState(0);
    const [uploadError, setUploadError] = useState<string | null>(null);
    const [selectedFiles, setSelectedFiles] = useState<PickedFile[]>([]);
    const [uploadResults, setUploadResults] = useState<UploadResult[]>([]);
    const [processedDocs, setProcessedDocs] = useState<VaultDocument[]>([]);
    const [classifiedType, setClassifiedType] = useState<string | null>(null);
    const [classifiedDestination, setClassifiedDestination] =
      useState<DocumentDestination | null>(null);

    const stopPolling = useCallback(() => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      pendingDocIdsRef.current.clear();
      pollCountRef.current = 0;
      pollInFlightRef.current = false;
    }, []);

    const resetState = useCallback(() => {
      stopPolling();
      lastAnnouncedStepRef.current = null;
      setUploadStep("idle");
      setUploadProgress(0);
      setUploadError(null);
      setSelectedFiles([]);
      setUploadResults([]);
      setProcessedDocs([]);
      setClassifiedType(null);
      setClassifiedDestination(null);
    }, [stopPolling]);

    useEffect(() => {
      return () => {
        stopPolling();
      };
    }, [stopPolling]);

    useImperativeHandle(
      ref,
      () => ({
        open: () => {
          resetState();
          sheetRef.current?.present();
        },
        close: () => sheetRef.current?.dismiss(),
      }),
      [resetState],
    );

    const snapPoints = useMemo(() => ["90%"], []);

    const renderBackdrop = useCallback(
      (props: BottomSheetBackdropProps) => (
        <BottomSheetBackdrop
          {...props}
          appearsOnIndex={0}
          disappearsOnIndex={-1}
          opacity={0.5}
          pressBehavior="close"
        />
      ),
      [],
    );

    const revealClassification = useCallback((doc: VaultDocument) => {
      if (!doc.documentType) return;
      setClassifiedType((prev) => prev || doc.documentType!.replace(/_/g, " "));
      setClassifiedDestination((prev) => prev || getDestinationForDocumentType(doc.documentType));
    }, []);

    const startPolling = useCallback(
      (docIds: string[]) => {
        stopPolling();
        pendingDocIdsRef.current = new Set(docIds);
        pollCountRef.current = 0;

        pollRef.current = setInterval(async () => {
          if (pollInFlightRef.current) return;
          pollInFlightRef.current = true;
          try {
            pollCountRef.current += 1;

            if (pollCountRef.current > MAX_POLL_ATTEMPTS) {
              const remaining = Array.from(pendingDocIdsRef.current);
              stopPolling();
              if (remaining.length > 0) {
                setUploadResults((prev) =>
                  prev.map((r) =>
                    r.docId && remaining.includes(r.docId)
                      ? {
                          ...r,
                          status: "error" as const,
                          message:
                            "Processing is taking longer than expected. Check back in a few minutes.",
                        }
                      : r,
                  ),
                );
              }
              setUploadStep("completed");
              onUploadCompleteRef.current?.();
              return;
            }

            const pending = Array.from(pendingDocIdsRef.current);
            if (pending.length === 0) {
              stopPolling();
              return;
            }

            for (const docId of pending) {
              try {
                const res = await getVaultDocument(docId);
                const doc = res.document;
                const status = doc.parseStatus;

                if (status === "classifying") {
                  setUploadStep("classifying");
                } else if (status === "extracting") {
                  setUploadStep("extracting");
                  revealClassification(doc);
                } else if (
                  status === "completed" ||
                  status === "rejected" ||
                  status === "failed"
                ) {
                  pendingDocIdsRef.current.delete(docId);
                  if (status === "completed") {
                    revealClassification(doc);
                    setProcessedDocs((prev) =>
                      prev.some((d) => d.id === doc.id) ? prev : [...prev, doc],
                    );
                  } else {
                    setUploadResults((prev) =>
                      prev.map((r) =>
                        r.docId === docId
                          ? {
                              ...r,
                              status: status === "rejected" ? "rejected" : "error",
                              message:
                                doc.rejectionReason ||
                                (status === "rejected"
                                  ? "This doesn't appear to be a financial document."
                                  : "Processing failed."),
                            }
                          : r,
                      ),
                    );
                  }
                }
              } catch (err: unknown) {
                const msg = err instanceof Error ? err.message : "";
                const is404 =
                  msg.includes("404") || msg.toLowerCase().includes("not found");
                if (is404) {
                  // Backend deletes rejected docs outright, surfacing as 404 on poll.
                  pendingDocIdsRef.current.delete(docId);
                  setUploadResults((prev) =>
                    prev.map((r) =>
                      r.docId === docId
                        ? {
                            ...r,
                            status: "rejected" as const,
                            message:
                              "This document was not accepted. Only financial, tax, and identity documents can be stored in the vault.",
                          }
                        : r,
                    ),
                  );
                }
                // Transient network errors: keep polling until MAX_POLL_ATTEMPTS.
              }
            }

            if (pendingDocIdsRef.current.size === 0) {
              stopPolling();
              setUploadStep("completed");
              onUploadCompleteRef.current?.();
            }
          } finally {
            pollInFlightRef.current = false;
          }
        }, POLL_INTERVAL_MS);
      },
      [revealClassification, stopPolling],
    );

    const handleUpload = useCallback(
      async (files: PickedFile[]) => {
        setSelectedFiles(files);
        setUploadError(null);
        setUploadResults([]);
        setProcessedDocs([]);
        setClassifiedType(null);
        setClassifiedDestination(null);
        setUploadStep("uploading");
        setUploadProgress(30);

        try {
          const payload = files.map((file) => ({
            uri: file.uri,
            name: file.name,
            mimeType: file.mimeType,
          }));
          const response = await uploadDocumentsToVault(payload);
          setUploadProgress(80);

          const results: UploadResult[] = [];
          const docIdsToTrack: string[] = [];

          for (const entry of response.documents || []) {
            if (entry.docId && entry.status === "processing") {
              results.push({ fileName: entry.fileName, docId: entry.docId, status: "success" });
              docIdsToTrack.push(entry.docId);
            } else {
              results.push({
                fileName: entry.fileName,
                status: entry.status === "rejected" ? "rejected" : "error",
                message: entry.reason || entry.message,
              });
            }
          }
          for (const dup of response.duplicates || []) {
            results.push({
              fileName: dup.fileName,
              status: "duplicate",
              message: dup.message || "Already in vault",
            });
          }

          setUploadResults(results);

          if (docIdsToTrack.length > 0) {
            setUploadStep("classifying");
            startPolling(docIdsToTrack);
          } else if (results.length > 0) {
            setUploadStep("completed");
            onUploadCompleteRef.current?.();
          } else {
            setUploadStep("failed");
            setUploadError("No files were uploaded.");
          }
        } catch (error: unknown) {
          setUploadStep("failed");
          setUploadError(
            error instanceof Error ? error.message : "Upload failed. Please try again.",
          );
        }
      },
      [startPolling],
    );

    const handleFilesSelected = useCallback(
      (files: PickedFile[]) => {
        setUploadError(null);
        if (files.length === 0) return;
        for (const file of files) {
          const err = validateFile(file);
          if (err) {
            setUploadError(err);
            return;
          }
        }
        void handleUpload(files);
      },
      [handleUpload],
    );

    const pickFromFiles = useCallback(async () => {
      setUploadError(null);
      const result = await DocumentPicker.getDocumentAsync({
        multiple: true,
        copyToCacheDirectory: true,
        type: ACCEPTED_DOC_TYPES,
      });
      if (result.canceled) return;
      handleFilesSelected(
        result.assets.map((asset) => ({
          uri: asset.uri,
          name: asset.name,
          mimeType: asset.mimeType,
          size: asset.size,
        })),
      );
    }, [handleFilesSelected]);

    const pickFromCamera = useCallback(async () => {
      setUploadError(null);
      const permission = await ImagePicker.requestCameraPermissionsAsync();
      if (!permission.granted) {
        setUploadError("Camera permission denied. Enable it in Settings.");
        return;
      }
      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ["images"],
        quality: 0.9,
      });
      if (result.canceled || !result.assets?.[0]) return;
      const asset = result.assets[0];
      handleFilesSelected([
        {
          uri: asset.uri,
          name: asset.fileName || `photo-${Date.now()}.jpg`,
          mimeType: asset.mimeType || "image/jpeg",
          size: asset.fileSize,
        },
      ]);
    }, [handleFilesSelected]);

    const pickFromGallery = useCallback(async () => {
      setUploadError(null);
      const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!permission.granted) {
        setUploadError("Gallery permission denied. Enable it in Settings.");
        return;
      }
      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ["images"],
        allowsMultipleSelection: true,
        quality: 0.9,
      });
      if (result.canceled) return;
      handleFilesSelected(
        result.assets.map((asset) => ({
          uri: asset.uri,
          name: asset.fileName || `image-${Date.now()}.jpg`,
          mimeType: asset.mimeType || "image/jpeg",
          size: asset.fileSize,
        })),
      );
    }, [handleFilesSelected]);

    const currentStepIdx = STEP_ORDER.indexOf(uploadStep);
    const isProcessing =
      uploadStep === "uploading" ||
      uploadStep === "classifying" ||
      uploadStep === "extracting";

    const successCount = processedDocs.length;
    const duplicateCount = uploadResults.filter((r) => r.status === "duplicate").length;
    const rejectedItems = uploadResults.filter(
      (r) => r.status === "rejected" || r.status === "error",
    );
    const rejectedCount = rejectedItems.length;
    const allRejectedOrFailed = successCount === 0 && rejectedCount > 0;

    const nextSteps = useMemo(() => {
      if (processedDocs.length === 0) return [];
      const docTypes = processedDocs
        .map((d) => d.documentType)
        .filter((t): t is string => typeof t === "string");
      return getNextSteps(docTypes);
    }, [processedDocs]);

    const handleNextStep = useCallback(
      (step: NextStepSuggestion) => {
        if (step.action === "navigate" && step.path) {
          sheetRef.current?.dismiss();
          onNavigate?.(step.path);
        } else if (step.action === "upload") {
          resetState();
        }
      },
      [onNavigate, resetState],
    );

    // Fire a screen-reader announcement on every step transition. The ref
    // guard prevents re-announcements when unrelated deps (counts) change.
    useEffect(() => {
      if (lastAnnouncedStepRef.current === uploadStep) return;
      lastAnnouncedStepRef.current = uploadStep;
      let message: string | null = null;
      switch (uploadStep) {
        case "uploading":
          message = "Upload started. Checking for duplicates.";
          break;
        case "classifying":
          message = "Classifying document.";
          break;
        case "extracting":
          message = "Extracting fields.";
          break;
        case "completed":
          message = allRejectedOrFailed
            ? "Documents not accepted."
            : `Upload complete. ${successCount} document${successCount !== 1 ? "s" : ""} processed.`;
          break;
        case "rejected":
          message = "Document not accepted.";
          break;
        case "failed":
          message = uploadError || "Upload failed.";
          break;
      }
      if (message) AccessibilityInfo.announceForAccessibility(message);
    }, [uploadStep, allRejectedOrFailed, successCount, uploadError]);

    return (
      <BottomSheetModal
        ref={sheetRef}
        snapPoints={snapPoints}
        enableDynamicSizing={false}
        enablePanDownToClose
        backdropComponent={renderBackdrop}
        backgroundStyle={styles.sheetBackground}
        handleIndicatorStyle={styles.handleIndicator}
      >
        <BottomSheetScrollView
          contentContainerStyle={[
            styles.scrollContent,
            { paddingBottom: Math.max(spacing.x2l, insets.bottom + spacing.md) },
          ]}
          showsVerticalScrollIndicator={false}
        >
          <View style={styles.header}>
            <View style={styles.headerSpacer} />
            <View accessibilityRole="header">
              <AppText variant="h2">Upload Document</AppText>
            </View>
            <Pressable
              onPress={() => sheetRef.current?.dismiss()}
              style={styles.closeButton}
              accessibilityRole="button"
              accessibilityLabel="Close upload"
              hitSlop={8}
            >
              <X size={20} color={colors.foreground} />
            </Pressable>
          </View>

          {uploadStep === "idle" ? (
            <View style={styles.body}>
              <Pressable
                onPress={() => void pickFromFiles()}
                style={styles.dropZone}
                accessibilityRole="button"
                accessibilityLabel="Tap to select files to upload"
              >
                <View style={styles.dropZoneIconWrap}>
                  <CloudUpload size={40} color={colors.primary} />
                </View>
                <View style={styles.dropZoneText}>
                  <AppText variant="h4" align="center">
                    Tap to upload
                  </AppText>
                  <AppText variant="bodySm" color="muted" align="center">
                    Supports PDF, JPG, PNG — Max 25MB
                  </AppText>
                </View>
              </Pressable>

              <View style={styles.sourceRow}>
                <Pressable
                  onPress={() => void pickFromCamera()}
                  style={styles.sourceButton}
                  accessibilityRole="button"
                  accessibilityLabel="Take a photo with the camera"
                >
                  <Camera size={16} color={colors.primary} />
                  <AppText variant="bodySm" style={styles.sourceLabel}>
                    Camera
                  </AppText>
                </Pressable>
                <Pressable
                  onPress={() => void pickFromGallery()}
                  style={styles.sourceButton}
                  accessibilityRole="button"
                  accessibilityLabel="Choose images from gallery"
                >
                  <ImageIcon size={16} color={colors.primary} />
                  <AppText variant="bodySm" style={styles.sourceLabel}>
                    Gallery
                  </AppText>
                </Pressable>
              </View>

              <Pressable
                onPress={() => void pickFromFiles()}
                style={styles.primaryButton}
                accessibilityRole="button"
                accessibilityLabel="Choose from files"
              >
                <AppText variant="button" style={styles.primaryButtonLabel}>
                  Choose from Files
                </AppText>
              </Pressable>

              {uploadError ? (
                <View style={styles.errorBanner}>
                  <AlertCircle size={16} color={colors.error} />
                  <AppText variant="bodySm" color="error" style={styles.errorText}>
                    {uploadError}
                  </AppText>
                </View>
              ) : null}
            </View>
          ) : null}

          {isProcessing ? (
            <View style={styles.body}>
              {selectedFiles.map((file) => (
                <View key={file.uri} style={styles.filePreviewCard}>
                  <View style={styles.filePreviewIconWrap}>
                    <FileText size={20} color={colors.primary} />
                  </View>
                  <View style={styles.filePreviewText}>
                    <AppText
                      variant="bodySm"
                      numberOfLines={1}
                      style={styles.filePreviewTitle}
                    >
                      {file.name}
                    </AppText>
                    <AppText variant="caption" color="muted">
                      {file.size ? `${formatFileSize(file.size)} · ` : ""}Processing...
                    </AppText>
                  </View>
                  <Spinner size={18} color={colors.primary} />
                </View>
              ))}

              <View accessibilityRole="header">
                <AppText variant="h3" style={styles.pipelineTitle}>
                  AI Processing Pipeline
                </AppText>
              </View>

              <View style={styles.pipeline}>
                {PIPELINE_STEPS.map((step, i) => {
                  const isDone = i < currentStepIdx;
                  const isActive = i === currentStepIdx;
                  const isPending = i > currentStepIdx;
                  const isLast = i === PIPELINE_STEPS.length - 1;

                  return (
                    <View key={step.key} style={styles.pipelineRow}>
                      <View style={styles.pipelineCircleColumn}>
                        <View
                          style={[
                            styles.pipelineCircle,
                            isDone && styles.pipelineCircleDone,
                            isActive && styles.pipelineCircleActive,
                            isPending && styles.pipelineCirclePending,
                          ]}
                        >
                          {isDone ? (
                            <CheckCircle2 size={16} color={colors.inverseText} />
                          ) : isActive ? (
                            <Spinner size={16} color={colors.primary} />
                          ) : (
                            <View style={styles.pipelineCircleDot} />
                          )}
                        </View>
                        {!isLast ? (
                          <View
                            style={[
                              styles.pipelineConnector,
                              isDone
                                ? styles.pipelineConnectorDone
                                : isActive
                                  ? styles.pipelineConnectorActive
                                  : styles.pipelineConnectorPending,
                            ]}
                          />
                        ) : null}
                      </View>

                      <View style={styles.pipelineContent}>
                        <View style={styles.pipelineTitleRow}>
                          <AppText
                            variant="bodySm"
                            style={[
                              styles.pipelineStepLabel,
                              isPending && styles.pipelineStepLabelPending,
                            ]}
                          >
                            {step.label}
                          </AppText>
                          {i === 1 && isDone && classifiedType ? (
                            <View style={styles.typeBadge}>
                              <AppText
                                variant="caption"
                                color="primary"
                                style={styles.typeBadgeLabel}
                              >
                                {classifiedType}
                              </AppText>
                            </View>
                          ) : null}
                        </View>

                        <AppText
                          variant="caption"
                          style={[
                            styles.pipelineStatusLabel,
                            isDone && styles.pipelineStatusLabelDone,
                            isActive && styles.pipelineStatusLabelActive,
                            isPending && styles.pipelineStatusLabelPending,
                          ]}
                        >
                          {isDone ? step.doneLabel : step.activeLabel}
                        </AppText>

                        {i === 1 && isDone && classifiedDestination ? (
                          <AppText variant="caption" color="muted" style={styles.filedUnder}>
                            Filed under:{" "}
                            <AppText variant="caption" style={styles.filedUnderEmphasis}>
                              {classifiedDestination.collectionName} /{" "}
                              {classifiedDestination.folderName}
                            </AppText>
                          </AppText>
                        ) : null}

                        {i === 0 && isActive ? (
                          <UploadProgressBar progress={uploadProgress} />
                        ) : null}

                        {i === 2 && isActive ? (
                          <View style={styles.extractionBlock}>
                            <View style={styles.extractionHeader}>
                              <AppText variant="caption" color="muted" style={styles.extractionKicker}>
                                Progress
                              </AppText>
                              <AppText variant="caption" color="muted" style={styles.extractionKicker}>
                                75%
                              </AppText>
                            </View>
                            <ExtractionProgressBar />
                          </View>
                        ) : null}
                      </View>
                    </View>
                  );
                })}
              </View>
            </View>
          ) : null}

          {uploadStep === "completed" && !allRejectedOrFailed ? (
            <View style={styles.body}>
              <View style={styles.successCard}>
                <View style={styles.successHeader}>
                  <View style={styles.successKicker}>
                    <CheckCircle2 size={14} color={colors.accent} />
                    <AppText variant="caption" style={styles.successKickerLabel}>
                      Upload Complete
                    </AppText>
                  </View>
                  <SuccessIcon />
                </View>
                <Animated.View
                  accessibilityRole="header"
                  entering={FadeInDown.duration(PRESETS.contentEntrance.duration).easing(PRESETS.contentEntrance.easing).delay(PRESETS.stagger.itemDelay)}
                >
                  <AppText variant="h2" style={styles.successTitle}>
                    Your document is in the vault.
                  </AppText>
                </Animated.View>
                <AppText variant="bodySm" color="muted" style={styles.successSubtitle}>
                  Clarity finished filing the upload and can now use it across document search, tax readiness, and follow-up suggestions.
                </AppText>

                <View style={styles.statStack}>
                  <View style={styles.statTile}>
                    <AppText variant="caption" color="muted" style={styles.statKicker}>
                      Uploaded
                    </AppText>
                    <AppText variant="h3" style={styles.statValueAccent}>
                      {successCount}
                    </AppText>
                    <AppText variant="caption" color="muted">
                      documents successfully processed
                    </AppText>
                  </View>
                  <View style={styles.statTile}>
                    <AppText variant="caption" color="muted" style={styles.statKicker}>
                      Filed Under
                    </AppText>
                    <AppText variant="label" style={styles.statValuePrimary}>
                      {classifiedDestination
                        ? `${classifiedDestination.collectionName} / ${classifiedDestination.folderName}`
                        : "Vault"}
                    </AppText>
                    <AppText variant="caption" color="muted">
                      destination chosen by the classifier
                    </AppText>
                  </View>
                  <View style={styles.statTile}>
                    <AppText variant="caption" color="muted" style={styles.statKicker}>
                      Document Type
                    </AppText>
                    <AppText variant="label" style={styles.statValueSecondary}>
                      {classifiedType || "Financial document"}
                    </AppText>
                    <AppText variant="caption" color="muted">
                      ready for downstream tax and vault workflows
                    </AppText>
                  </View>
                </View>
              </View>

              {processedDocs.map((doc) => {
                const destination = getDestinationForDocumentType(doc.documentType);
                const structuredFieldCount = Object.entries(
                  (doc.structuredData || {}) as Record<string, unknown>,
                ).filter(([key, val]) => {
                  if (val == null || val === "" || typeof val === "object") return false;
                  return !["type", "extractedText", "rawText", "embeddingId"].includes(key);
                }).length;

                return (
                  <View key={doc.id} style={styles.processedDocRow}>
                    <View style={styles.processedDocIconWrap}>
                      <FileText size={20} color={colors.accent} />
                    </View>
                    <View style={styles.processedDocText}>
                      <AppText
                        variant="bodySm"
                        numberOfLines={1}
                        style={styles.processedDocTitle}
                      >
                        {doc.fileName}
                      </AppText>
                      {doc.documentType ? (
                        <AppText variant="caption" color="muted">
                          {doc.documentType.replace(/_/g, " ")}
                          {doc.financialYear ? ` · FY ${doc.financialYear}` : ""}
                        </AppText>
                      ) : null}
                      {destination ? (
                        <AppText variant="caption" color="muted">
                          Filed under {destination.collectionName} / {destination.folderName}
                        </AppText>
                      ) : null}
                    </View>
                    <View style={styles.processedDocTrailing}>
                      {structuredFieldCount > 0 ? (
                        <View style={styles.fieldCountBadge}>
                          <AppText
                            variant="caption"
                            color="primary"
                            style={styles.fieldCountBadgeLabel}
                          >
                            {structuredFieldCount} fields
                          </AppText>
                        </View>
                      ) : null}
                      <CheckCircle2 size={18} color={colors.accent} />
                    </View>
                  </View>
                );
              })}

              {nextSteps.length > 0 ? (
                <View style={styles.nextStepsCard}>
                  <AppText
                    variant="caption"
                    color="muted"
                    style={styles.nextStepsKicker}
                  >
                    Suggested next step
                  </AppText>
                  {nextSteps.map((step) => {
                    const Icon = step.icon;
                    const text = toneTextColor(step.tone);
                    const bg = toneBgColor(step.tone);
                    return (
                      <Pressable
                        key={step.title}
                        onPress={() => handleNextStep(step)}
                        style={[styles.nextStepRow, { backgroundColor: bg }]}
                        accessibilityRole="button"
                        accessibilityLabel={step.title}
                      >
                        <View style={[styles.nextStepIconWrap, { backgroundColor: bg }]}>
                          <Icon size={20} color={text} />
                        </View>
                        <View style={styles.nextStepText}>
                          <AppText variant="bodySm" style={{ color: text, fontWeight: fontWeights.bold }}>
                            {step.title}
                          </AppText>
                          <AppText variant="caption" color="muted">
                            {step.description}
                          </AppText>
                        </View>
                        <ArrowRight size={16} color={text} />
                      </Pressable>
                    );
                  })}
                </View>
              ) : null}

              {duplicateCount > 0 ? (
                <View style={styles.duplicatesCard}>
                  <AppText variant="caption" style={styles.duplicatesTitle}>
                    Duplicates skipped
                  </AppText>
                  {uploadResults
                    .filter((r) => r.status === "duplicate")
                    .map((r) => (
                      <View key={r.fileName}>
                        <AppText variant="caption" style={styles.duplicatesName}>
                          {r.fileName}
                        </AppText>
                        {r.message ? (
                          <AppText variant="caption" color="muted">
                            {r.message}
                          </AppText>
                        ) : null}
                      </View>
                    ))}
                </View>
              ) : null}

              <Pressable
                onPress={() => sheetRef.current?.dismiss()}
                style={styles.primaryFilledButton}
                accessibilityRole="button"
                accessibilityLabel="Done"
              >
                <AppText variant="button" style={styles.primaryFilledLabel}>
                  Done
                </AppText>
              </Pressable>
              <Pressable
                onPress={resetState}
                style={styles.primaryButton}
                accessibilityRole="button"
                accessibilityLabel="Upload another document"
              >
                <Plus size={18} color={colors.primary} />
                <AppText variant="button" style={styles.primaryButtonLabel}>
                  Upload Another Document
                </AppText>
              </Pressable>
            </View>
          ) : null}

          {(uploadStep === "completed" && allRejectedOrFailed) ||
          uploadStep === "rejected" ? (
            <View style={styles.body}>
              <View style={styles.rejectionHeader}>
                <View style={styles.rejectionIconWrap}>
                  <AlertCircle size={32} color={colors.secondary} />
                </View>
                <View accessibilityRole="header">
                  <AppText variant="h2" align="center">
                    Not a supported document
                  </AppText>
                </View>
                <AppText variant="bodySm" color="muted" align="center">
                  Clarity’s vault is designed for financial, tax, and identity documents only.
                </AppText>
              </View>

              {rejectedItems.map((r) => (
                <View key={r.fileName} style={styles.rejectedFileCard}>
                  <View style={styles.rejectedFileIconWrap}>
                    <FileText size={20} color={colors.secondary} />
                  </View>
                  <View style={styles.rejectedFileText}>
                    <AppText
                      variant="bodySm"
                      numberOfLines={1}
                      style={styles.rejectedFileTitle}
                    >
                      {r.fileName}
                    </AppText>
                    <AppText variant="caption" color="muted">
                      {r.message || "Not accepted"}
                    </AppText>
                  </View>
                </View>
              ))}

              <View style={styles.tryUploadingCard}>
                <AppText
                  variant="caption"
                  color="muted"
                  style={styles.tryUploadingKicker}
                >
                  Try uploading
                </AppText>
                <View style={styles.tryUploadingGrid}>
                  {SUGGESTED_DOC_TYPES.map((item) => {
                    const Icon = item.icon;
                    return (
                      <View key={item.label} style={styles.tryUploadingTile}>
                        <Icon size={16} color={colors.primary} />
                        <AppText variant="caption" style={styles.tryUploadingLabel}>
                          {item.label}
                        </AppText>
                      </View>
                    );
                  })}
                </View>
              </View>

              <Pressable
                onPress={resetState}
                style={styles.primaryFilledButton}
                accessibilityRole="button"
                accessibilityLabel="Try another document"
              >
                <Plus size={18} color={colors.inverseText} />
                <AppText variant="button" style={styles.primaryFilledLabel}>
                  Try Another Document
                </AppText>
              </Pressable>
              <Pressable
                onPress={() => sheetRef.current?.dismiss()}
                style={styles.ghostButton}
                accessibilityRole="button"
                accessibilityLabel="Close"
              >
                <AppText variant="button" color="muted" style={styles.ghostButtonLabel}>
                  Close
                </AppText>
              </Pressable>
            </View>
          ) : null}

          {uploadStep === "failed" ? (
            <View
              style={styles.body}
              accessible
              accessibilityRole="alert"
              accessibilityLiveRegion="polite"
              accessibilityLabel="Error: Something went wrong. We couldn't finish the upload. Tap Try again to retry."
            >
              <View style={styles.failedHeader}>
                <View style={styles.failedIconWrap}>
                  <AlertCircle size={32} color={colors.error} />
                </View>
                <View accessibilityRole="header">
                  <AppText variant="h2" align="center">
                    Something went wrong
                  </AppText>
                </View>
                {/* User-facing copy stays generic per the rest of the app's
                    pattern. Raw uploadError (potentially `error.message`
                    from an API exception) is gated to __DEV__ only so
                    production users don't see backend implementation detail. */}
                <AppText variant="bodySm" color="muted" align="center">
                  We couldn’t finish the upload — tap Try again to retry
                </AppText>
                {uploadError && __DEV__ ? (
                  <AppText
                    variant="caption"
                    color="muted"
                    align="center"
                    style={{ opacity: 0.6 }}
                  >
                    {uploadError}
                  </AppText>
                ) : null}
              </View>

              <Pressable
                onPress={resetState}
                style={styles.primaryFilledButton}
                accessibilityRole="button"
                accessibilityLabel="Try again"
                accessibilityHint="Resets the upload flow and lets you try again"
              >
                <AppText variant="button" style={styles.primaryFilledLabel}>
                  Try again
                </AppText>
              </Pressable>
            </View>
          ) : null}
        </BottomSheetScrollView>
      </BottomSheetModal>
    );
  },
);

const styles = StyleSheet.create({
  sheetBackground: {
    backgroundColor: colors.background,
    borderTopLeftRadius: radii.x2l,
    borderTopRightRadius: radii.x2l,
  },
  handleIndicator: {
    backgroundColor: colors.surface3,
    width: 40,
    height: 4,
  },
  scrollContent: {
    paddingHorizontal: spacing.xl,
    paddingTop: spacing.sm,
    paddingBottom: spacing.x2l,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    marginBottom: spacing.lg,
  },
  headerSpacer: {
    width: 36,
    height: 36,
  },
  closeButton: {
    width: 36,
    height: 36,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.surface1,
  },
  body: {
    gap: spacing.md,
  },
  dropZone: {
    borderWidth: 2,
    borderStyle: "dashed",
    borderColor: colors.primary,
    borderRadius: radii.xl,
    backgroundColor: colors.surface1,
    paddingVertical: spacing.x2l,
    paddingHorizontal: spacing.xl,
    alignItems: "center",
    gap: spacing.md,
  },
  dropZoneIconWrap: {
    width: 72,
    height: 72,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.primaryTint12,
  },
  dropZoneText: {
    gap: spacing.xs,
    alignItems: "center",
  },
  sourceRow: {
    flexDirection: "row",
    gap: spacing.md,
  },
  sourceButton: {
    flex: 1,
    minHeight: 44,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: spacing.sm,
    borderRadius: radii.pill,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    paddingHorizontal: spacing.md,
    ...shadows.sm,
  },
  sourceLabel: {
    fontWeight: fontWeights.semibold,
  },
  primaryButton: {
    minHeight: 48,
    borderRadius: radii.xl,
    borderWidth: 2,
    borderColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: spacing.sm,
    paddingHorizontal: spacing.lg,
  },
  primaryButtonLabel: {
    ...typography.button,
    color: colors.primary,
    fontWeight: fontWeights.bold,
  },
  errorBanner: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.errorGlow,
    backgroundColor: colors.errorMuted,
    padding: spacing.md,
  },
  errorText: {
    flex: 1,
  },
  // ── Processing view ────────────────────────────────────────────
  filePreviewCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    padding: spacing.md,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    ...shadows.sm,
  },
  filePreviewIconWrap: {
    width: 44,
    height: 44,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.primaryTint12,
  },
  filePreviewText: {
    flex: 1,
    minWidth: 0,
    gap: 2,
  },
  filePreviewTitle: {
    fontWeight: fontWeights.bold,
  },
  pipelineTitle: {
    marginTop: spacing.md,
  },
  pipeline: {
    gap: 0,
  },
  pipelineRow: {
    flexDirection: "row",
    gap: spacing.md,
  },
  pipelineCircleColumn: {
    alignItems: "center",
    width: 36,
  },
  pipelineCircle: {
    width: 36,
    height: 36,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.card,
    borderWidth: 2,
    borderColor: colors.border,
  },
  pipelineCircleDone: {
    backgroundColor: colors.accent,
    borderColor: colors.accent,
  },
  pipelineCircleActive: {
    backgroundColor: colors.card,
    borderColor: colors.primary,
  },
  pipelineCirclePending: {
    backgroundColor: colors.card,
    borderColor: colors.border,
  },
  pipelineCircleDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.soft,
  },
  pipelineConnector: {
    width: 2,
    flex: 1,
    minHeight: 32,
  },
  pipelineConnectorDone: {
    backgroundColor: colors.accent,
  },
  pipelineConnectorActive: {
    backgroundColor: colors.primary,
  },
  pipelineConnectorPending: {
    backgroundColor: colors.border,
  },
  pipelineContent: {
    flex: 1,
    paddingBottom: spacing.lg,
    gap: spacing.xs,
  },
  pipelineTitleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
  },
  pipelineStepLabel: {
    fontWeight: fontWeights.bold,
    color: colors.foreground,
  },
  pipelineStepLabelPending: {
    color: colors.soft,
  },
  pipelineStatusLabel: {
    color: colors.mutedForeground,
  },
  pipelineStatusLabelDone: {
    color: colors.accent,
    fontWeight: fontWeights.medium,
  },
  pipelineStatusLabelActive: {
    color: colors.primary,
    fontWeight: fontWeights.medium,
    fontStyle: "italic",
  },
  pipelineStatusLabelPending: {
    color: colors.soft,
    fontStyle: "italic",
  },
  typeBadge: {
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radii.pill,
    backgroundColor: colors.primaryTint12,
    overflow: "hidden",
  },
  typeBadgeLabel: {
    fontSize: 10,
    lineHeight: 14,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.4,
  },
  filedUnder: {
    marginTop: 2,
  },
  filedUnderEmphasis: {
    color: colors.foreground,
    fontWeight: fontWeights.medium,
  },
  extractionBlock: {
    marginTop: spacing.xs,
    gap: spacing.xs,
  },
  extractionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
  },
  extractionKicker: {
    fontSize: 10,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.4,
  },
  progressTrack: {
    width: "100%",
    height: 6,
    borderRadius: radii.pill,
    backgroundColor: colors.surface2,
    overflow: "hidden",
  },
  progressFillAccent: {
    height: "100%",
    backgroundColor: colors.accent,
    borderRadius: radii.pill,
  },
  progressFillPrimary: {
    height: "100%",
    backgroundColor: colors.primary,
    borderRadius: radii.pill,
  },
  // ── Success view ───────────────────────────────────────────────
  successCard: {
    borderRadius: radii.x2l,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    padding: spacing.lg,
    gap: spacing.md,
    ...shadows.sm,
  },
  successHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
  },
  successKicker: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.xs,
    borderRadius: radii.pill,
    backgroundColor: colors.accentMuted,
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
    overflow: "hidden",
  },
  successKickerLabel: {
    fontSize: 10,
    lineHeight: 14,
    color: colors.accent,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.4,
  },
  successIconWrap: {
    width: 48,
    height: 48,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.accentMuted,
  },
  successTitle: {
    marginTop: spacing.xs,
  },
  successSubtitle: {
    lineHeight: 22,
  },
  statStack: {
    gap: spacing.sm,
  },
  statTile: {
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.background,
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.md,
    gap: 2,
  },
  statKicker: {
    fontSize: 10,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.4,
  },
  statValueAccent: {
    color: colors.accent,
  },
  statValuePrimary: {
    color: colors.primary,
    fontWeight: fontWeights.semibold,
  },
  statValueSecondary: {
    color: colors.secondary,
    fontWeight: fontWeights.semibold,
  },
  processedDocRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    padding: spacing.md,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    ...shadows.sm,
  },
  processedDocIconWrap: {
    width: 44,
    height: 44,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.accentMuted,
  },
  processedDocText: {
    flex: 1,
    minWidth: 0,
    gap: 2,
  },
  processedDocTitle: {
    fontWeight: fontWeights.bold,
  },
  processedDocTrailing: {
    alignItems: "flex-end",
    gap: spacing.xs,
  },
  fieldCountBadge: {
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radii.pill,
    backgroundColor: colors.primaryTint12,
    overflow: "hidden",
  },
  fieldCountBadgeLabel: {
    fontSize: 10,
    lineHeight: 14,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.4,
  },
  nextStepsCard: {
    gap: spacing.sm,
    borderRadius: radii.x2l,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    padding: spacing.md,
  },
  nextStepsKicker: {
    fontSize: 10,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  nextStepRow: {
    minHeight: 56,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    padding: spacing.md,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.border,
  },
  nextStepIconWrap: {
    width: 40,
    height: 40,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  nextStepText: {
    flex: 1,
    minWidth: 0,
    gap: 2,
  },
  duplicatesCard: {
    padding: spacing.md,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.primaryMuted,
    gap: 2,
  },
  duplicatesTitle: {
    fontSize: 11,
    fontWeight: fontWeights.bold,
    color: colors.warn,
  },
  duplicatesName: {
    color: colors.warn,
    fontWeight: fontWeights.medium,
  },
  // ── Rejection view ─────────────────────────────────────────────
  rejectionHeader: {
    alignItems: "center",
    gap: spacing.sm,
    paddingTop: spacing.md,
  },
  rejectionIconWrap: {
    width: 64,
    height: 64,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.secondaryTint08,
    marginBottom: spacing.xs,
  },
  rejectedFileCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    padding: spacing.md,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.secondaryGlow,
    backgroundColor: colors.secondaryTint08,
  },
  rejectedFileIconWrap: {
    width: 40,
    height: 40,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.secondaryTint20,
  },
  rejectedFileText: {
    flex: 1,
    minWidth: 0,
    gap: 2,
  },
  rejectedFileTitle: {
    fontWeight: fontWeights.semibold,
  },
  tryUploadingCard: {
    padding: spacing.md,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface1,
    gap: spacing.sm,
  },
  tryUploadingKicker: {
    fontSize: 10,
    fontWeight: fontWeights.bold,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  tryUploadingGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.sm,
  },
  tryUploadingTile: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radii.md,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    flexBasis: "47%",
    flexGrow: 1,
  },
  tryUploadingLabel: {
    fontWeight: fontWeights.medium,
  },
  // ── Failed view ────────────────────────────────────────────────
  failedHeader: {
    alignItems: "center",
    gap: spacing.sm,
    paddingTop: spacing.md,
  },
  failedIconWrap: {
    width: 64,
    height: 64,
    borderRadius: radii.pill,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.errorMuted,
    marginBottom: spacing.xs,
  },
  // ── Shared action buttons ──────────────────────────────────────
  primaryFilledButton: {
    minHeight: 52,
    borderRadius: radii.xl,
    backgroundColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: spacing.sm,
    paddingHorizontal: spacing.lg,
  },
  primaryFilledLabel: {
    ...typography.button,
    color: colors.inverseText,
    fontWeight: fontWeights.bold,
  },
  ghostButton: {
    minHeight: 48,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.lg,
  },
  ghostButtonLabel: {
    fontWeight: fontWeights.medium,
  },
});
