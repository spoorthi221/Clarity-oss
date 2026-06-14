import { router } from "expo-router";
import { StyleSheet, View } from "react-native";
import { FileQuestion } from "lucide-react-native";

import { EmptyState } from "@/src/components/ui";
import { colors } from "@/src/theme/tokens";

export default function NotFoundScreen() {
  // Always route to Dashboard, matching the visible "Go to Dashboard"
  // CTA copy. If the user isn't authenticated, the (app)/_layout auth
  // gate at app/(app)/_layout.tsx:14 catches them and redirects to
  // sign-in automatically — no per-screen branch needed here. The
  // previous auth-aware branch was sending users to "/" (landing) when
  // the auth store hadn't hydrated yet, which is the bug being fixed.
  const handleBackHome = () => {
    router.replace("/(app)/(tabs)");
  };

  return (
    <View style={styles.container}>
      <EmptyState
        variant="error"
        icon={FileQuestion}
        title="Page not found"
        subtitle="The page you're looking for doesn't exist or has been moved"
        actionLabel="Go to Dashboard"
        onAction={handleBackHome}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
    justifyContent: "center",
  },
});
