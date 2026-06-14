import { ReactNode } from "react";
import { AccessibilityRole, StyleProp, StyleSheet, Text, TextStyle } from "react-native";
import { colors } from "@/src/theme/tokens";
import { typography } from "@/src/theme/typography";

type TextVariant = keyof typeof typography;
type TextColor = keyof typeof colors;

// Tailwind-style aliases for text semantics. Callers write `color="muted"`
// expecting "muted text color", but `colors.muted` is a *background* token
// (cream, same value as surface1) per the frontend naming. Route those
// aliases to the corresponding *-foreground variant so text stays readable.
const textColorAlias: Partial<Record<TextColor, TextColor>> = {
  muted: "mutedForeground",
  card: "cardForeground",
  popover: "popoverForeground",
};

type AppTextProps = {
  children: ReactNode;
  variant?: TextVariant;
  color?: TextColor;
  align?: "auto" | "left" | "right" | "center" | "justify";
  style?: StyleProp<TextStyle>;
  numberOfLines?: number;
  accessibilityRole?: AccessibilityRole;
  accessibilityLabel?: string;
  // Forwards to RN <Text>'s native long-press copy/select-all menu on
  // iOS and Android. Off by default — chat bubbles opt in explicitly.
  selectable?: boolean;
};

export function AppText({
  children,
  variant = "body",
  color = "foreground",
  align = "left",
  style,
  numberOfLines,
  accessibilityRole,
  accessibilityLabel,
  selectable,
}: AppTextProps) {
  const resolvedColor = textColorAlias[color] ?? color;
  return (
    <Text
      numberOfLines={numberOfLines}
      accessibilityRole={accessibilityRole}
      accessibilityLabel={accessibilityLabel}
      selectable={selectable}
      style={[
        styles.base,
        typography[variant],
        { color: colors[resolvedColor], textAlign: align },
        style,
      ]}
    >
      {children}
    </Text>
  );
}

const styles = StyleSheet.create({
  base: {
    includeFontPadding: false,
  },
});
