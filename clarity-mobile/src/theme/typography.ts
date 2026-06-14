import { TextStyle } from "react-native";

/**
 * Canonical font-family names. These MUST match the keys registered in
 * src/theme/useAppFonts.ts — any other string (e.g. "Manrope",
 * "Playfair Display", "PlayfairDisplay-Bold") silently falls back to the
 * system font.
 */
export const fontFamilies = {
  displayBold: "PlayfairDisplay_700Bold",
  displaySemi: "PlayfairDisplay_600SemiBold",
  sansRegular: "Manrope_400Regular",
  sansMedium: "Manrope_500Medium",
  sansSemi: "Manrope_600SemiBold",
  sansBold: "Manrope_700Bold",
  monoRegular: "JetBrainsMono_400Regular",
  monoMedium: "JetBrainsMono_500Medium",
} as const;

/**
 * Numeric weights as RN-compatible strings. TextStyle.fontWeight is a
 * string union — referencing these guarantees the literal type flows
 * through `satisfies Record<string, TextStyle>` below.
 */
export const fontWeights = {
  normal: "400",
  medium: "500",
  semibold: "600",
  bold: "700",
} as const;

/**
 * Typography variants. The h1–h4 / body / bodySm / caption / label /
 * button / input aliases mirror the frontend hierarchy defined in
 * frontend/src/styles/theme.css (@layer base).
 *
 * Sizes: frontend px values → RN dp (same number, drop px).
 * Line heights: frontend multipliers × px → RN absolute dp.
 * Letter spacing: frontend em × px → RN absolute dp.
 * Font weights: CSS numeric → string (TextStyle.fontWeight union).
 *
 * NEVER include color, margin, or padding in these styles — colors go in
 * the component StyleSheet per Rule 5.
 */
export const typography = {
  // ── Frontend-aligned hierarchy ────────────────────────────────────────
  h1: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 24,
    lineHeight: 31,
    letterSpacing: -0.72,
    fontWeight: fontWeights.bold,
  },
  h2: {
    fontFamily: fontFamilies.displaySemi,
    fontSize: 20,
    lineHeight: 27,
    letterSpacing: -0.4,
    fontWeight: fontWeights.semibold,
  },
  h3: {
    fontFamily: fontFamilies.sansSemi,
    fontSize: 18,
    lineHeight: 25,
    fontWeight: fontWeights.semibold,
  },
  h4: {
    fontFamily: fontFamilies.sansMedium,
    fontSize: 16,
    lineHeight: 24,
    fontWeight: fontWeights.medium,
  },
  body: {
    fontFamily: fontFamilies.sansRegular,
    fontSize: 16,
    lineHeight: 24,
    fontWeight: fontWeights.normal,
  },
  bodySm: {
    fontFamily: fontFamilies.sansRegular,
    fontSize: 14,
    lineHeight: 21,
    fontWeight: fontWeights.normal,
  },
  caption: {
    fontFamily: fontFamilies.sansRegular,
    fontSize: 12,
    lineHeight: 18,
    fontWeight: fontWeights.normal,
  },
  label: {
    fontFamily: fontFamilies.sansMedium,
    fontSize: 14,
    lineHeight: 21,
    fontWeight: fontWeights.medium,
  },
  button: {
    fontFamily: fontFamilies.sansMedium,
    fontSize: 14,
    lineHeight: 21,
    fontWeight: fontWeights.medium,
  },
  input: {
    fontFamily: fontFamilies.sansRegular,
    fontSize: 14,
    lineHeight: 21,
    fontWeight: fontWeights.normal,
  },

  // ── Display / legacy aliases ──────────────────────────────────────────
  displayLg: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 30,
    lineHeight: 38,
    letterSpacing: -0.9,
    fontWeight: fontWeights.bold,
  },
  displayMd: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 28,
    lineHeight: 36,
    letterSpacing: -0.84,
    fontWeight: fontWeights.bold,
  },
  title: {
    fontFamily: fontFamilies.sansSemi,
    fontSize: 18,
    lineHeight: 25,
    fontWeight: fontWeights.semibold,
  },
  subtitle: {
    fontFamily: fontFamilies.sansMedium,
    fontSize: 14,
    lineHeight: 21,
    fontWeight: fontWeights.medium,
  },
  mono: {
    fontFamily: fontFamilies.monoRegular,
    fontSize: 12,
    lineHeight: 18,
    fontWeight: fontWeights.normal,
  },
} satisfies Record<string, TextStyle>;
