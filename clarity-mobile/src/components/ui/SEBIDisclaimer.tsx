/**
 * SEBIDisclaimer — Required by SEBI RA Regulations 2014
 *
 * Must be visible on all pages that display research, market data, stock
 * details, morning briefs, tax intelligence outputs, and workbench outputs.
 *
 * Mirrors frontend/src/app/components/ui/SEBIDisclaimer.tsx. Two variants:
 *  - "banner" — prominent card with icon, uppercase label, full disclaimer
 *  - "inline" — compact strip with small icon, single condensed paragraph
 */

import { StyleProp, StyleSheet, View, ViewStyle } from "react-native";
import { Shield } from "lucide-react-native";

import { AppText } from "./AppText";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";

type Variant = "banner" | "inline";

type SEBIDisclaimerProps = {
  variant?: Variant;
  style?: StyleProp<ViewStyle>;
};

export function SEBIDisclaimer({ variant = "inline", style }: SEBIDisclaimerProps) {
  if (variant === "banner") {
    return (
      <View style={[styles.banner, style]}>
        <View style={styles.bannerIconCircle}>
          <Shield size={14} color={colors.primary} />
        </View>
        <View style={styles.bannerBody}>
          <AppText style={styles.bannerLabel}>
            SEBI Disclaimer — RA Regulations 2014
          </AppText>
          <AppText style={styles.bannerText}>
            Clarity Technologies Private Limited is{" "}
            <AppText style={styles.bannerStrong}>NOT</AppText> a SEBI‑registered Investment
            Adviser, Portfolio Manager, or Research Analyst. All content — including market
            data, stock analysis, research outputs, morning briefs, and tax intelligence — is
            provided solely for{" "}
            <AppText style={styles.bannerStrong}>educational and informational purposes</AppText>
            {" "}and does{" "}
            <AppText style={styles.bannerStrong}>NOT</AppText> constitute investment advice, a
            solicitation to buy or sell any security, or a recommendation of any financial
            instrument. Past performance is not indicative of future results. Consult a
            SEBI‑registered adviser before making any investment decision.
          </AppText>
        </View>
      </View>
    );
  }

  // Default: inline / compact strip
  return (
    <View style={[styles.inline, style]}>
      <Shield size={12} color={colors.primary} style={styles.inlineIcon} />
      <AppText style={styles.inlineText}>
        <AppText style={styles.inlineLabel}>
          SEBI Disclaimer — RA Regulations 2014
        </AppText>
        {" "}Clarity is not a SEBI‑registered Investment Adviser or Research Analyst. All
        content is for informational purposes only and does not constitute investment advice.
        Please consult a SEBI‑registered professional before investing.
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  // ── Banner variant ─────────────────────────────────────────────────────
  banner: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.md,
    padding: spacing.lg,
    borderRadius: radii.xl,
    // Frontend uses rgba(200,169,111,0.05) + rgba(200,169,111,0.1) which have
    // no canonical tint-token matches (existing are 0.08/0.12/0.20). Kept
    // literal with typo-corrected (200,169,110) to preserve visual fidelity.
    backgroundColor: "rgba(200,169,110,0.05)",
    borderWidth: 1,
    borderColor: colors.primaryTint20,
  },
  bannerIconCircle: {
    width: 32,
    height: 32,
    borderRadius: radii.md,
    alignItems: "center",
    justifyContent: "center",
    marginTop: 2,
    backgroundColor: "rgba(200,169,110,0.1)",
  },
  bannerBody: {
    flex: 1,
  },
  bannerLabel: {
    fontSize: 11,
    fontFamily: fontFamilies.sansBold,
    letterSpacing: 0.55,
    textTransform: "uppercase",
    color: colors.primary,
    marginBottom: spacing.xs,
  },
  bannerText: {
    fontSize: 11,
    lineHeight: 17,
    color: colors.mutedForeground,
  },
  bannerStrong: {
    fontSize: 11,
    fontFamily: fontFamilies.sansBold,
    color: colors.foreground,
  },

  // ── Inline variant ─────────────────────────────────────────────────────
  inline: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: 10,
    borderRadius: radii.lg,
    backgroundColor: "rgba(200,169,110,0.04)",
    borderWidth: 1,
    borderColor: colors.primaryGlow,
  },
  inlineIcon: {
    marginTop: 2,
  },
  inlineText: {
    flex: 1,
    fontSize: 10,
    lineHeight: 15,
    color: colors.soft,
  },
  inlineLabel: {
    fontFamily: fontFamilies.sansSemi,
    color: colors.mutedForeground,
  },
});
