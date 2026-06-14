import React from "react";
import { Linking, Pressable, StyleSheet, View } from "react-native";
import { AlertTriangle } from "lucide-react-native";

import { AppText } from "@/src/components/ui";
import { useAuthStore } from "@/src/state/auth-store";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";

const SUPPORT_EMAIL = "support@clarity.app";

type ErrorBoundaryProps = {
  children: React.ReactNode;
};

type ErrorBoundaryState = {
  error: Error | null;
  resetKey: number;
};

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null, resetKey: 0 };

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    if (__DEV__) {
      console.error("[ErrorBoundary]", error, info.componentStack);
    }
  }

  private handleRetry = (): void => {
    this.setState((prev) => ({ error: null, resetKey: prev.resetKey + 1 }));
  };

  private handleSignOut = async (): Promise<void> => {
    try {
      await useAuthStore.getState().signOut();
    } finally {
      this.setState((prev) => ({ error: null, resetKey: prev.resetKey + 1 }));
    }
  };

  private handleContactSupport = (): void => {
    const subject = encodeURIComponent("Clarity mobile — crash report");
    const body = encodeURIComponent(
      `Please describe what you were doing.\n\n---\nError: ${this.state.error?.message ?? "unknown"}\n`,
    );
    void Linking.openURL(`mailto:${SUPPORT_EMAIL}?subject=${subject}&body=${body}`);
  };

  render(): React.ReactNode {
    if (this.state.error) {
      return (
        <View style={styles.container}>
          <View style={styles.iconWrap}>
            <AlertTriangle size={28} color={colors.danger} />
          </View>
          <AppText style={styles.title}>Something went wrong</AppText>
          <AppText style={styles.subtitle}>
            Clarity hit an unexpected error. You can try again, sign out, or reach support.
          </AppText>
          {__DEV__ && this.state.error.message ? (
            <AppText style={styles.devMessage}>{this.state.error.message}</AppText>
          ) : null}

          <View style={styles.actions}>
            <Pressable onPress={this.handleRetry} style={[styles.btn, styles.btnPrimary]}>
              <AppText style={styles.btnPrimaryText}>Try again</AppText>
            </Pressable>
            <Pressable onPress={this.handleSignOut} style={[styles.btn, styles.btnSecondary]}>
              <AppText style={styles.btnSecondaryText}>Sign out</AppText>
            </Pressable>
            <Pressable onPress={this.handleContactSupport} style={[styles.btn, styles.btnGhost]}>
              <AppText style={styles.btnGhostText}>Contact support</AppText>
            </Pressable>
          </View>
        </View>
      );
    }

    return <React.Fragment key={this.state.resetKey}>{this.props.children}</React.Fragment>;
  }
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.xl,
  },
  iconWrap: {
    width: 64,
    height: 64,
    borderRadius: 32,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.errorGlow,
    marginBottom: spacing.lg,
  },
  title: {
    fontSize: 22,
    fontFamily: fontFamilies.displayBold,
    color: colors.foreground,
    marginBottom: spacing.sm,
    textAlign: "center",
  },
  subtitle: {
    fontSize: 14,
    color: colors.mutedForeground,
    textAlign: "center",
    marginBottom: spacing.lg,
    lineHeight: 20,
  },
  devMessage: {
    fontSize: 12,
    color: colors.danger,
    fontFamily: fontFamilies.monoRegular,
    textAlign: "center",
    marginBottom: spacing.lg,
  },
  actions: {
    width: "100%",
    maxWidth: 320,
    gap: spacing.sm,
  },
  btn: {
    height: 48,
    borderRadius: radii.lg,
    alignItems: "center",
    justifyContent: "center",
  },
  btnPrimary: {
    backgroundColor: colors.primary,
  },
  btnPrimaryText: {
    color: colors.inverseText,
    fontSize: 14,
    fontWeight: "600",
  },
  btnSecondary: {
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
  },
  btnSecondaryText: {
    color: colors.foreground,
    fontSize: 14,
    fontWeight: "600",
  },
  btnGhost: {
    backgroundColor: "transparent",
  },
  btnGhostText: {
    color: colors.mutedForeground,
    fontSize: 14,
    fontWeight: "500",
  },
});
