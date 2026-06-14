import React, { useState, useEffect } from "react";
import { KeyboardAvoidingView, Platform, View, ScrollView, StyleSheet, TouchableOpacity, TextInput, Alert, Switch } from "react-native";
import { router } from "expo-router";
import { Brain, Bell, Shield, Check, ChevronRight, Download, Trash2, Eraser, LogOut, ArrowLeft } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { getUserSettings, updateUserSettings, type UserSettings } from "@/src/api/user";
import { useAuthStore } from "@/src/state/auth-store";
import { AppSkeleton, AppText, ErrorState } from "@/src/components/ui";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

const EXPLANATION_STYLES = [
  { id: "simple", label: "Keep it Simple", desc: "Short, clear answers" },
  { id: "balanced", label: "Balanced", desc: "Good detail with clarity" },
  { id: "detailed", label: "Deep & Detailed", desc: "Full context and analysis" },
];

const MEMORY_RETENTION_OPTIONS = [
  { value: 30, label: "30 days" },
  { value: 90, label: "90 days" },
  { value: 365, label: "1 year" },
  { value: -1, label: "Forever" },
];

const NUMBER_FORMATS = [
  { id: "indian", label: "Indian (\u20B91,23,456)" },
  { id: "international", label: "International (\u20B9123,456)" },
];

const DEFAULT_SETTINGS: UserSettings = {
  explanationStyle: "balanced",
  dailyBriefEnabled: true,
  dailyBriefTime: "08:00",
  marketAlertsEnabled: false,
  weeklyDigestEnabled: true,
  notificationChannel: "inapp",
  memoryEnabled: true,
  memoryRetentionDays: 90,
  theme: "light",
  numberFormat: "indian",
};

export default function SettingsScreen() {
  const { user, signOut } = useAuthStore();
  const [settings, setSettings] = useState<UserSettings>(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  // Inline save-error state. Replaces the previous Alert.alert popup so the
  // user gets a retry affordance without losing context.
  //
  // `pendingSaves` is a QUEUE of partials that have not yet committed to the
  // server. Each failed save() call appends to the queue. Each subsequent
  // save() call AUTO-FLUSHES the queue (the new partial is merged with the
  // backlog and sent in a single API call). The manual retry button on the
  // inline ErrorState calls `flushQueue()` to attempt the backlog without a
  // new partial.
  //
  // This replaces the previous single-slot `pendingSave` which had a
  // data-loss bug: if change A failed and the user made change B before
  // retrying, B's save() would overwrite pendingSave and A would never reach
  // the server. The queue + auto-flush pattern preserves every change
  // until it's confirmed committed.
  const [saveError, setSaveError] = useState<string | null>(null);
  const [pendingSaves, setPendingSaves] = useState<Partial<UserSettings>[]>([]);

  // Entrance animations — header slides up, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  // Declared before the loading early return so hook count stays stable.
  const headerStyle = useSlideUp({ delay: 0 });
  const aiStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const notifStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const privacyStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const displayStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });
  const signOutStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 5 });

  useEffect(() => {
    let mounted = true;
    if (!user?.id) return;

    getUserSettings()
      .then((res) => {
        if (!mounted) return;
        if (res.settings && Object.keys(res.settings).length > 0) {
          setSettings({ ...DEFAULT_SETTINGS, ...res.settings });
        }
        setLoading(false);
      })
      .catch((err) => {
        console.warn("Failed to load user settings:", err);
        if (mounted) setLoading(false);
      });

    return () => { mounted = false; };
  }, [user]);

  // Merge a list of partials into one (later entries win on overlapping
  // keys). Used to collapse the queue + new partial into a single API call.
  function mergePartials(parts: Partial<UserSettings>[]): Partial<UserSettings> {
    return parts.reduce<Partial<UserSettings>>((acc, p) => ({ ...acc, ...p }), {});
  }

  async function save(partial: Partial<UserSettings>) {
    if (!user?.id) return;
    const updated = { ...settings, ...partial };
    setSettings(updated);
    setSaving(true);
    setSaveError(null);

    // Auto-flush: combine any backlog with the new partial and send as
    // ONE API call. If the call succeeds, the entire queue commits; if it
    // fails, the new partial joins the queue for next time.
    const combined = mergePartials([...pendingSaves, partial]);

    try {
      await updateUserSettings(combined);
      setPendingSaves([]);
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (e) {
      // Log the raw exception for dev / Sentry but surface only the
      // approved user-facing copy via the inline ErrorState below.
      console.warn("Settings save failed:", e);
      const msg = e instanceof Error ? e.message : "Settings save failed";
      setSaveError(msg);
      setPendingSaves((prev) => [...prev, partial]);
    } finally {
      setSaving(false);
    }
  }

  // Manual retry handler invoked from the inline ErrorState chip. Sends
  // ONE API call with the merged queue. On success the queue clears; on
  // failure it stays intact for another attempt.
  async function flushQueue() {
    if (!user?.id || pendingSaves.length === 0) return;
    const combined = mergePartials(pendingSaves);
    setSaving(true);
    setSaveError(null);
    try {
      await updateUserSettings(combined);
      setPendingSaves([]);
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (e) {
      console.warn("Settings flush failed:", e);
      const msg = e instanceof Error ? e.message : "Settings save failed";
      setSaveError(msg);
      // Queue intact — user can retry again.
    } finally {
      setSaving(false);
    }
  }

  function handleComingSoon(feature: string) {
    Alert.alert("Feature unavailable", `${feature} will be supported in upcoming native platform updates.`);
  }

  if (loading) {
    return (
      <ScrollView
        style={{ flex: 1, backgroundColor: colors.background }}
        contentContainerStyle={{ paddingBottom: 100 }}
        accessible
        accessibilityLabel="Loading settings"
        accessibilityState={{ busy: true }}
      >
        <View style={{ paddingHorizontal: 20, paddingTop: 40 }}>
          {/* Header skeleton — mirrors the centered "Settings" title */}
          <View style={{ alignItems: "center", marginBottom: 32 }}>
            <AppSkeleton width={140} height={28} borderRadius={radii.sm} />
          </View>
          {/* Section card skeletons — AI / Notifications / Privacy / Display / Sign Out */}
          <View style={{ gap: spacing.x2l }}>
            <AppSkeleton width="100%" height={200} borderRadius={radii.x2l} />
            <AppSkeleton width="100%" height={180} borderRadius={radii.x2l} />
            <AppSkeleton width="100%" height={120} borderRadius={radii.x2l} />
            <AppSkeleton width="100%" height={140} borderRadius={radii.x2l} />
            <AppSkeleton width="100%" height={56} borderRadius={radii.lg} />
          </View>
        </View>
      </ScrollView>
    );
  }

  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
    <ScrollView
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{ paddingBottom: 100 }}
      keyboardShouldPersistTaps="handled"
    >
      <View style={{ paddingHorizontal: 20, paddingTop: 40 }}>
        {/* Header */}
        <Animated.View style={[{ alignItems: "center", marginBottom: 32 }, headerStyle]}>
          <AppText style={styles.headerTitle}>Settings</AppText>
          {saved && (
            <View style={{ flexDirection: "row", alignItems: "center", gap: 4, marginTop: 8 }}>
              <Check color={colors.primary} size={16} />
              <AppText style={{ color: colors.primary, fontSize: 14 }}>Saved</AppText>
            </View>
          )}
          {saving && !saved && <AppText style={{ color: colors.mutedForeground, fontSize: 12, marginTop: 8 }}>Saving...</AppText>}
        </Animated.View>

        {/* Inline save-error banner — visible whenever the queue has
            unsaved changes. Tapping retry calls flushQueue() to send the
            backlog in a single merged API call. Any subsequent successful
            save() also auto-flushes the queue, so the chip will hide on
            its own once the next change goes through. */}
        {pendingSaves.length > 0 ? (
          <View style={{ marginBottom: spacing.lg }}>
            <ErrorState
              variant="inline"
              title={
                pendingSaves.length === 1
                  ? "1 unsaved change"
                  : `${pendingSaves.length} unsaved changes`
              }
              subtitle="Tap to retry"
              onRetry={() => void flushQueue()}
              error={saveError ?? undefined}
            />
          </View>
        ) : null}

        <View style={{ gap: 32 }}>
          {/* ── AI BEHAVIOR ── */}
          <Animated.View style={aiStyle}>
            <SectionHeader label="AI Behavior" />

            <View style={styles.cardGroup}>
              <View style={{ padding: 16 }}>
                <AppText style={styles.label}>Explanation Style</AppText>
                <AppText style={styles.subtext}>How Clarity explains markets to you</AppText>

                <View style={{ gap: 8, marginTop: 12 }}>
                  {EXPLANATION_STYLES.map((style) => {
                    const isActive = settings.explanationStyle === style.id;
                    return (
                      <TouchableOpacity
                        key={style.id}
                        onPress={() => save({ explanationStyle: style.id })}
                        style={[styles.boxItem, isActive ? styles.boxItemActive : null]}
                      >
                        <View style={{ flex: 1 }}>
                          <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }}>{style.label}</AppText>
                          <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginTop: 2 }}>{style.desc}</AppText>
                        </View>
                        {isActive && <Check color={colors.primary} size={16} />}
                      </TouchableOpacity>
                    );
                  })}
                </View>
              </View>

              <View style={styles.divider} />

              <View style={{ padding: 16 }}>
                <AppText style={styles.label}>Language</AppText>
                <AppText style={styles.subtext}>Preferred language for responses</AppText>

                <View style={{ flexDirection: "row", gap: 8, marginTop: 12 }}>
                  {[{ id: "english", label: "English" }, { id: "hinglish", label: "Hinglish" }].map((lang) => {
                    const isActive = settings.languagePreference === lang.id || (!settings.languagePreference && lang.id === "english");
                    return (
                      <TouchableOpacity
                        key={lang.id}
                        onPress={() => save({ languagePreference: lang.id })}
                        style={[styles.pillItem, isActive ? styles.pillItemActive : null]}
                      >
                        <AppText style={{ fontSize: 14, fontWeight: "500", color: isActive ? colors.foreground : colors.mutedForeground }}>
                          {lang.label}
                        </AppText>
                      </TouchableOpacity>
                    );
                  })}
                </View>
              </View>
            </View>
          </Animated.View>

          {/* ── NOTIFICATIONS ── */}
          <Animated.View style={notifStyle}>
            <SectionHeader label="Notifications" />

            <View style={styles.cardGroup}>
              <ToggleRow
                icon={<Bell color={colors.primary} size={20} />}
                label="Daily Morning Brief"
                desc="Personalized market summary every morning"
                checked={settings.dailyBriefEnabled ?? true}
                onChange={(v) => save({ dailyBriefEnabled: v })}
              />

              {settings.dailyBriefEnabled && (
                <View style={{ paddingLeft: 56, paddingRight: 16, paddingBottom: 12 }}>
                  <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginBottom: 4 }}>Delivery time (IST)</AppText>
                  <TextInput
                    value={settings.dailyBriefTime || "08:00"}
                    onChangeText={(v) => save({ dailyBriefTime: v })} // For simplicity over complex pickers
                    maxLength={5}
                    keyboardType="numeric"
                    style={styles.timeInput}
                  />
                </View>
              )}

              <View style={styles.divider} />
              <ToggleRow
                icon={<Shield color="#EF4444" size={20} />} // Replacing generic stroke with Shield or generic matching
                label="Market Alerts"
                desc="Circuit breakers, index swings >1%, major events"
                checked={settings.marketAlertsEnabled ?? false}
                onChange={(v) => save({ marketAlertsEnabled: v })}
              />

              <View style={styles.divider} />
              <ToggleRow
                icon={<Bell color="#8B5CF6" size={20} />}
                label="Weekly Digest"
                desc="Week in review every Sunday"
                checked={settings.weeklyDigestEnabled ?? true}
                onChange={(v) => save({ weeklyDigestEnabled: v })}
              />
            </View>
          </Animated.View>

          {/* ── PRIVACY ── */}
          <Animated.View style={privacyStyle}>
            <SectionHeader label="Privacy" />

            <View style={styles.cardGroup}>
              <ToggleRow
                icon={<Brain color={colors.primary} size={20} />}
                label="AI Memory"
                desc="Clarity learns from your questions to give better answers"
                checked={settings.memoryEnabled ?? true}
                onChange={(v) => save({ memoryEnabled: v })}
              />
            </View>

            {settings.memoryEnabled && (
              <View style={[styles.cardGroup, { marginTop: 12 }]}>
                <View style={{ padding: 16 }}>
                  <AppText style={styles.label}>Memory Retention</AppText>
                  <AppText style={styles.subtext}>How long Clarity remembers your preferences</AppText>

                  <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 12 }}>
                    {MEMORY_RETENTION_OPTIONS.map((opt) => {
                      const isActive = settings.memoryRetentionDays === opt.value;
                      return (
                        <TouchableOpacity
                          key={opt.value}
                          onPress={() => save({ memoryRetentionDays: opt.value })}
                          style={[styles.pillItem, isActive ? styles.pillItemActive : null, { width: '48%' }]}
                        >
                          <AppText style={{ fontSize: 13, fontWeight: "500", color: isActive ? colors.foreground : colors.mutedForeground, textAlign: 'center' }}>
                            {opt.label}
                          </AppText>
                        </TouchableOpacity>
                      );
                    })}
                  </View>
                </View>
              </View>
            )}

            <View style={[styles.cardGroup, { marginTop: 12 }]}>
              {[
                { id: "download", label: "Download my data", desc: "Export conversations, profile, vault metadata", icon: <Download color="#3B82F6" size={20} /> },
                { id: "clear_chat", label: "Clear conversation history", desc: "Delete all past AI chats", icon: <Trash2 color="#F59E0B" size={20} /> },
                { id: "clear_memory", label: "Clear AI memory", desc: "Wipe all learned preferences", icon: <Eraser color="#EF4444" size={20} /> },
              ].map((action, idx, arr) => (
                <TouchableOpacity
                  key={action.id}
                  onPress={() => handleComingSoon(action.label)}
                  style={{
                    flexDirection: "row",
                    alignItems: "center",
                    padding: 16,
                    borderBottomWidth: idx < arr.length - 1 ? 1 : 0,
                    borderBottomColor: "rgba(200,169,110,0.05)",
                  }}
                >
                  <View style={{ marginRight: 12 }}>{action.icon}</View>
                  <View style={{ flex: 1 }}>
                    <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }}>{action.label}</AppText>
                    <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginTop: 2 }}>{action.desc}</AppText>
                  </View>
                  <ChevronRight color={colors.soft} size={16} />
                </TouchableOpacity>
              ))}
            </View>

            <AppText style={{ fontSize: 12, color: colors.mutedForeground, textAlign: "center", marginTop: 12, paddingHorizontal: 16 }}>
              Clarity does not sell your data. Conversations are used only to improve your personal experience.
              Compliant with India’s DPDP Act 2023.
            </AppText>
          </Animated.View>

          {/* ── DISPLAY ── */}
          <Animated.View style={displayStyle}>
            <SectionHeader label="Display" />

            <View style={styles.cardGroup}>
              <View style={{ padding: 16 }}>
                <AppText style={styles.label}>Number Format</AppText>
                <AppText style={styles.subtext}>How large numbers are displayed</AppText>

                <View style={{ gap: 8, marginTop: 12 }}>
                  {NUMBER_FORMATS.map((fmt) => {
                    const isActive = settings.numberFormat === fmt.id;
                    return (
                      <TouchableOpacity
                        key={fmt.id}
                        onPress={() => save({ numberFormat: fmt.id })}
                        style={[styles.boxItem, isActive ? styles.boxItemActive : null]}
                      >
                        <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }}>{fmt.label}</AppText>
                        {isActive && <Check color={colors.primary} size={16} />}
                      </TouchableOpacity>
                    );
                  })}
                </View>
              </View>
            </View>
          </Animated.View>

          {/* ── SIGN OUT ── */}
          <Animated.View style={[{ paddingBottom: 24 }, signOutStyle]}>
            <TouchableOpacity
              onPress={() => {
                signOut();
                router.replace("/");
              }}
              style={styles.signOutBtn}
            >
              <LogOut color="#EF4444" size={16} />
              <AppText style={{ color: "#EF4444", fontSize: 14, fontWeight: "500", marginLeft: 8 }}>Sign Out</AppText>
            </TouchableOpacity>
          </Animated.View>
        </View>
      </View>
    </ScrollView>
    </KeyboardAvoidingView>
  );
}

// ---- Helpers ----

function SectionHeader({ label }: { label: string }) {
  return (
    <View style={{ marginBottom: 12 }}>
      <AppText style={{ fontSize: 10, fontWeight: "700", textTransform: "uppercase", color: colors.mutedForeground, letterSpacing: 2 }}>
        {label}
      </AppText>
      <View style={{ height: 2, width: 32, backgroundColor: colors.primary, borderRadius: 1, marginTop: 4 }} />
    </View>
  );
}

function ToggleRow({ icon, label, desc, checked, onChange }: { icon: React.ReactNode, label: string, desc?: string, checked: boolean, onChange: (v: boolean) => void }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", padding: 16 }}>
      <View style={{ marginRight: 12 }}>{icon}</View>
      <View style={{ flex: 1, marginRight: 16 }}>
        <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }}>{label}</AppText>
        {desc && <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginTop: 2 }}>{desc}</AppText>}
      </View>
      <Switch
        value={checked}
        onValueChange={onChange}
        trackColor={{ false: "#E7E5E4", true: colors.primary }}
        thumbColor={colors.inverseText}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  headerTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 24,
    fontWeight: "bold",
    color: colors.foreground,
  },
  cardGroup: {
    backgroundColor: colors.card,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "rgba(200,169,110,0.05)",
    overflow: "hidden",
  },
  divider: {
    height: 1,
    backgroundColor: "rgba(200,169,110,0.05)",
  },
  label: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.foreground,
  },
  subtext: {
    fontSize: 12,
    color: colors.mutedForeground,
    marginTop: 2,
  },
  boxItem: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    padding: 16,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#E7E5E4",
  },
  boxItemActive: {
    borderColor: colors.primary,
    backgroundColor: "rgba(200,169,110,0.1)",
  },
  pillItem: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#E7E5E4",
    alignItems: "center",
  },
  pillItemActive: {
    borderColor: colors.primary,
    backgroundColor: "rgba(200,169,110,0.1)",
  },
  timeInput: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: "#E7E5E4",
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 6,
    fontSize: 14,
    color: colors.foreground,
    width: 100,
  },
  signOutBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 14,
    borderRadius: 12,
    backgroundColor: "rgba(239, 68, 68, 0.05)",
  }
});
