import { forwardRef } from "react";
import { StyleSheet, TextInput, TextInputProps, View } from "react-native";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { AppText } from "@/src/components/ui/AppText";

type AppInputProps = TextInputProps & {
  label?: string;
  error?: string;
};

export const AppInput = forwardRef<TextInput, AppInputProps>(function AppInput(
  { label, error, style, ...rest },
  ref,
) {
  return (
    <View style={styles.container}>
      {label ? (
        <AppText variant="label" color="muted">
          {label}
        </AppText>
      ) : null}
      <TextInput
        ref={ref}
        accessibilityLabel={rest.accessibilityLabel || label}
        accessibilityHint={error ? error : rest.accessibilityHint}
        placeholderTextColor={colors.mutedSoft}
        style={[styles.input, style]}
        {...rest}
      />
      {error ? (
        <AppText variant="bodySm" color="danger">
          {error}
        </AppText>
      ) : null}
    </View>
  );
});

const styles = StyleSheet.create({
  container: {
    gap: spacing.sm,
  },
  input: {
    minHeight: 44,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    color: colors.foreground,
    fontFamily: fontFamilies.sansMedium,
    fontSize: 14,
  },
});
