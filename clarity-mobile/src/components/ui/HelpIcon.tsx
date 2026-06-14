import { useState } from "react";
import { Modal, Pressable, StyleSheet, View } from "react-native";
import { HelpCircle, X } from "lucide-react-native";
import { AppText } from "@/src/components/ui/AppText";
import { TAX_GLOSSARY } from "@/src/lib/tax-glossary";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";

/**
 * Tap-to-explain info icon for tax jargon. Renders nothing when the
 * supplied term is not in the glossary so callers can sprinkle it
 * defensively without first checking. The popover is a centred Modal
 * with outside-tap dismissal — works on iOS and Android, no extra
 * libraries required.
 *
 * Audit (H3) called for tooltips next to each section label so first-
 * time filers can decode terms like 80C, 24(b), and Form 26AS without
 * leaving the screen.
 */
export function HelpIcon({
  term,
  size = 14,
  color = colors.mutedForeground,
}: {
  term: string;
  size?: number;
  color?: string;
}) {
  const [open, setOpen] = useState(false);
  const entry = TAX_GLOSSARY[term];
  if (!entry) return null;

  const triggerLabel = `${entry.term}${entry.expansion ? ` (${entry.expansion})` : ""}: tap for explanation`;

  return (
    <>
      <Pressable
        onPress={() => setOpen(true)}
        hitSlop={10}
        accessibilityRole="button"
        accessibilityLabel={triggerLabel}
        accessibilityHint="Opens a brief explanation of this tax term"
      >
        <HelpCircle size={size} color={color} />
      </Pressable>
      <Modal
        visible={open}
        transparent
        animationType="fade"
        onRequestClose={() => setOpen(false)}
        statusBarTranslucent
      >
        {/* Outer Pressable swallows outside taps to dismiss; inner View
            stops propagation so taps on the card itself do not close it. */}
        <Pressable
          style={styles.backdrop}
          onPress={() => setOpen(false)}
          accessibilityLabel={`Close ${entry.term} explanation`}
          accessibilityRole="button"
        >
          <View
            style={styles.card}
            accessible
            accessibilityViewIsModal
            accessibilityLabel={`${entry.term}${entry.expansion ? `, ${entry.expansion}` : ""}. ${entry.description}`}
            // Stop propagation so taps inside the card don't bubble to
            // the backdrop's onPress. RN passes the event object through
            // even though it's typed loosely on Pressable.
            onStartShouldSetResponder={() => true}
          >
            <View style={styles.header}>
              <View style={{ flex: 1, gap: 2 }}>
                <AppText variant="h3">{entry.term}</AppText>
                {entry.expansion ? (
                  <AppText variant="caption" color="mutedForeground">
                    {entry.expansion}
                  </AppText>
                ) : null}
              </View>
              <Pressable
                onPress={() => setOpen(false)}
                hitSlop={10}
                accessibilityRole="button"
                accessibilityLabel="Close"
                style={styles.closeButton}
              >
                <X size={18} color={colors.mutedForeground} />
              </Pressable>
            </View>
            <AppText variant="body" color="foreground">
              {entry.description}
            </AppText>
          </View>
        </Pressable>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    paddingHorizontal: spacing.xl,
    // Subtle scrim so the popover separates from the underlying screen.
    // Inline rgba is acceptable here — there is no dim-backdrop token
    // in the design system; UploadSheet uses BottomSheetBackdrop with a
    // hardcoded opacity for the same reason.
    backgroundColor: "rgba(0,0,0,0.4)",
  },
  card: {
    width: "100%",
    maxWidth: 360,
    backgroundColor: colors.card,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    gap: spacing.sm,
    ...shadows.lg,
  },
  header: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
  },
  closeButton: {
    width: 32,
    height: 32,
    minWidth: 44,
    minHeight: 44,
    alignItems: "center",
    justifyContent: "center",
  },
});
