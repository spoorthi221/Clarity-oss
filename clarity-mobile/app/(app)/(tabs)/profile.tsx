import React, { useState, useEffect } from "react";
import { KeyboardAvoidingView, Platform, View, TextInput, TouchableOpacity, ScrollView, StyleSheet, Alert } from "react-native";
import { router } from "expo-router";
import { User, Phone, Mail, Shield, ChevronRight, Check, Pencil, X, LogOut, Settings, FileText, TrendingUp, BarChart3, Download, ArrowLeft, Tag } from "lucide-react-native";
import Animated from "react-native-reanimated";
import { getUserMe, updateProfile, type UpdateProfilePayload } from "@/src/api/user";
import { useAuthStore } from "@/src/state/auth-store";
import { AppSkeleton, AppText, EmptyState, ErrorState, SEBIDisclaimer } from "@/src/components/ui";
import { colors, radii, shadows, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";
import { PRESETS, useFadeIn, useSlideUp } from "@/src/animations";

const INVESTOR_TYPES = [
  { id: "beginner", label: "Beginner", desc: "New to markets, learning" },
  { id: "intermediate", label: "Intermediate", desc: "Know the basics" },
  { id: "advanced", label: "Advanced", desc: "Experienced investor" },
  { id: "professional", label: "Professional", desc: "Full-time market participant" },
];

const INTERESTS = [
  { id: "indices", label: "Indices", emoji: "📈", color: { bg: "rgba(107,143,113,0.1)", text: colors.accent, border: colors.accentTint20 } },
  { id: "banking", label: "Banking", emoji: "🏦", color: { bg: "rgba(200,169,110,0.1)", text: colors.primary, border: colors.primaryTint20 } },
  { id: "it", label: "IT & Tech", emoji: "💻", color: { bg: "rgba(107,143,113,0.1)", text: colors.accent, border: colors.accentTint20 } },
  { id: "auto", label: "Automobile", emoji: "🚗", color: { bg: "rgba(184,92,56,0.1)", text: colors.secondary, border: colors.secondaryTint20 } },
  { id: "pharma", label: "Pharma", emoji: "💊", color: { bg: "rgba(107,143,113,0.1)", text: colors.accent, border: colors.accentTint20 } },
  { id: "energy", label: "Energy", emoji: "⚡", color: { bg: "rgba(200,169,110,0.1)", text: colors.primary, border: colors.primaryTint20 } },
  { id: "fmcg", label: "FMCG", emoji: "🛒", color: { bg: "rgba(184,92,56,0.1)", text: colors.secondary, border: colors.secondaryTint20 } },
  { id: "macro", label: "Macro & Policy", emoji: "🏛️", color: { bg: "rgba(200,169,110,0.1)", text: colors.primary, border: colors.primaryTint20 } },
  { id: "global", label: "Global Markets", emoji: "🌍", color: { bg: "rgba(107,143,113,0.1)", text: colors.accent, border: colors.accentTint20 } },
  { id: "ipo", label: "IPOs", emoji: "🎯", color: { bg: "rgba(184,92,56,0.1)", text: colors.secondary, border: colors.secondaryTint20 } },
];

type EditField = "name" | "phone" | "investor_type" | "interests" | null;

export default function ProfileScreen() {
  const { user, signOut, markVaultLocked } = useAuthStore();

  const [profile, setProfile] = useState({
    name: "", email: "", phone: "", investor_type: "", interests: [] as string[], is_verified: false
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editField, setEditField] = useState<EditField>(null);
  const [draft, setDraft] = useState<UpdateProfilePayload>({});
  const [saved, setSaved] = useState(false);
  // Inline save-error state. Replaces the previous Alert.alert popup so
  // the user can retry without losing their edit context. Cleared by
  // startEdit, cancelEdit, and the happy path of saveEdit.
  const [saveError, setSaveError] = useState<string | null>(null);

  // Entrance animations — hero slides up, body sections fade in
  // staggered by stagger.itemDelay (50ms) increments.
  // Declared before the loading early return so hook count stays stable.
  const heroStyle = useSlideUp({ delay: 0 });
  const overviewStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay });
  const personalStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 2 });
  const investorStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 3 });
  const interestsStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 4 });
  const accountStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 5 });
  const legalStyle = useFadeIn({ delay: PRESETS.stagger.itemDelay * 6 });

  useEffect(() => {
    let mounted = true;
    if (!user?.id) return;

    getUserMe().then((me) => {
      if (!mounted) return;
      setProfile({
        name: me.name || user.name || "",
        email: me.email || user.email || "",
        phone: me.phone || user.phone || "",
        investor_type: me.investor_type || user.investor_type || "",
        interests: me.interests || user.interests || [],
        is_verified: me.is_verified || user.is_verified || false,
      });
      setLoading(false);
    }).catch(() => {
      if (!mounted) return;
      setProfile({
        name: user.name || "",
        email: user.email || "",
        phone: user.phone || "",
        investor_type: user.investor_type || "",
        interests: user.interests || [],
        is_verified: user.is_verified || false,
      });
      setLoading(false);
    });

    return () => { mounted = false; };
  }, [user]);

  function handleExport() {
    Alert.alert("Export Unavailable", "Data exporting is currently unavailable on mobile. Please access Clarity web to export your documents into a PDF.");
  }

  function startEdit(field: EditField) {
    setDraft({
      name: profile.name,
      phone: profile.phone,
      investor_type: profile.investor_type,
      interests: [...profile.interests],
    });
    setEditField(field);
    setSaveError(null);
  }

  function cancelEdit() {
    setEditField(null);
    setDraft({});
    setSaveError(null);
  }

  async function saveEdit() {
    if (!user?.id || !editField) return;
    const payload: UpdateProfilePayload = {};
    if (editField === "name" && draft.name !== profile.name) payload.name = draft.name;
    if (editField === "phone" && draft.phone !== profile.phone) payload.phone = draft.phone;
    if (editField === "investor_type") payload.investor_type = draft.investor_type;
    if (editField === "interests") payload.interests = draft.interests;

    if (!Object.keys(payload).length) { cancelEdit(); return; }
    setSaving(true);
    setSaveError(null);
    try {
      await updateProfile(payload);
      setProfile((p) => ({ ...p, ...payload }));
      setEditField(null);
      setDraft({});
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      // Log raw exception for dev / Sentry but surface only the approved
      // user-facing copy via the inline ErrorState below.
      console.warn("Profile save failed:", e);
      const msg = e instanceof Error ? e.message : "Profile save failed";
      setSaveError(msg);
    } finally {
      setSaving(false);
    }
  }

  function toggleInterest(id: string) {
    const current = draft.interests || [];
    setDraft((d) => ({
      ...d,
      interests: current.includes(id) ? current.filter((x) => x !== id) : [...current, id],
    }));
  }

  async function handleSignOut() {
    await markVaultLocked();
    await signOut();
    router.replace("/");
  }

  if (loading) {
    return (
      <ScrollView
        style={{ flex: 1, backgroundColor: colors.background }}
        contentContainerStyle={{ paddingBottom: 100 }}
        accessible
        accessibilityLabel="Loading profile"
        accessibilityState={{ busy: true }}
      >
        {/* Hero skeleton — mirrors the avatar / name / email layout */}
        <View style={{ alignItems: "center", paddingTop: 40, paddingBottom: 24, paddingHorizontal: 24, gap: spacing.md }}>
          <AppSkeleton width={88} height={88} borderRadius={44} />
          <AppSkeleton width={180} height={20} borderRadius={radii.sm} />
          <AppSkeleton width={220} height={14} borderRadius={radii.sm} />
        </View>
        {/* Section card skeletons — match the four scrollable sections */}
        <View style={{ paddingHorizontal: 20, gap: spacing.lg }}>
          <AppSkeleton width="100%" height={140} borderRadius={radii.x2l} />
          <AppSkeleton width="100%" height={180} borderRadius={radii.x2l} />
          <AppSkeleton width="100%" height={140} borderRadius={radii.x2l} />
          <AppSkeleton width="100%" height={120} borderRadius={radii.x2l} />
        </View>
      </ScrollView>
    );
  }

  const initials = (profile.name || profile.email || "U")[0].toUpperCase();
  const investorLabel = INVESTOR_TYPES.find((t) => t.id === profile.investor_type)?.label || profile.investor_type;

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
      {/* Profile Hero — Centered */}
      <Animated.View style={[{ alignItems: "center", paddingBottom: 24, paddingHorizontal: 24, paddingTop: 40 }, heroStyle]}>
        <View style={styles.avatarBorder}>
          <View style={styles.avatarInner}>
            <AppText style={styles.initialText}>{initials}</AppText>
          </View>
        </View>

        <AppText style={styles.nameText}>{profile.name || "Your Profile"}</AppText>
        <AppText style={styles.emailText}>{profile.email}</AppText>
        {profile.phone ? <AppText style={styles.phoneText}>{profile.phone}</AppText> : null}

        <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginTop: 8 }}>
          {investorLabel ? (
            <View style={styles.badgeInvestor}>
              <AppText style={styles.badgeInvestorText}>{investorLabel} Investor</AppText>
            </View>
          ) : null}
          {profile.is_verified ? (
            <View style={styles.badgeVerified}>
              <Shield color={colors.accent} size={12} strokeWidth={3} />
              <AppText style={styles.badgeVerifiedText}> Verified</AppText>
            </View>
          ) : null}
        </View>

        {saved && (
          <View style={{ flexDirection: "row", alignItems: "center", marginTop: 12, gap: 4 }}>
            <Check color={colors.accent} size={16} />
            <AppText style={{ color: colors.accent, fontSize: 14 }}>Saved</AppText>
          </View>
        )}
      </Animated.View>

      <View style={{ paddingHorizontal: 20, gap: 24 }}>
        {/* Inline save-error banner — visible on save failures regardless
            of which field was being edited. Retry calls saveEdit() again;
            the existing code preserves `draft` and `editField` on error
            so the retry has all the context it needs. */}
        {saveError ? (
          <ErrorState
            variant="inline"
            title="Couldn't save changes"
            subtitle="Your changes are still local — tap to retry"
            onRetry={() => void saveEdit()}
            error={saveError}
          />
        ) : null}

        {/* Financial Overview Card */}
        <Animated.View style={[styles.overviewCard, overviewStyle]}>
          <View style={styles.sectionNotch} />
          <AppText style={styles.sectionHeader}>FINANCIAL OVERVIEW</AppText>

          <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
            <View style={{ alignItems: "center", flex: 1 }}>
              <FileText color={colors.primary} size={20} style={{ marginBottom: 8 }} />
              <AppText style={styles.overviewVal}>--</AppText>
              <AppText style={styles.overviewLabel}>Documents</AppText>
            </View>
            <View style={{ alignItems: "center", flex: 1 }}>
              <TrendingUp color={colors.primary} size={20} style={{ marginBottom: 8 }} />
              <AppText style={styles.overviewVal}>--</AppText>
              <AppText style={styles.overviewLabel}>Net Worth</AppText>
            </View>
            <View style={{ alignItems: "center", flex: 1 }}>
              <BarChart3 color={colors.primary} size={20} style={{ marginBottom: 8 }} />
              <AppText style={styles.overviewVal}>--</AppText>
              <AppText style={styles.overviewLabel}>Reports</AppText>
            </View>
          </View>
        </Animated.View>

        {/* Personal Info */}
        <Animated.View style={personalStyle}>
          <View style={{ marginBottom: 12 }}>
            <AppText style={styles.sectionHeader}>PERSONAL INFO</AppText>
            <View style={styles.sectionNotch} />
          </View>

          <View style={styles.sectionGroup}>
            {/* Name */}
            <View style={[styles.fieldRowContainer, { borderBottomWidth: 1, borderBottomColor: colors.primaryTint08 }]}>
              {editField === "name" ? (
                <View style={{ width: "100%", gap: 12 }}>
                  <AppText style={styles.editLabel}>Full Name</AppText>
                  <TextInput
                    autoFocus
                    value={draft.name || ""}
                    onChangeText={(v) => setDraft((d) => ({ ...d, name: v }))}
                    style={styles.inputField}
                    placeholder="Your name"
                    placeholderTextColor="#D6D3D1"
                  />
                  <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
                </View>
              ) : (
                <FieldRow
                  icon={<User color={colors.mutedForeground} size={16} />}
                  label="Name"
                  value={profile.name || "---"}
                  onEdit={() => startEdit("name")}
                />
              )}
            </View>

            {/* Email - read only */}
            <View style={[styles.fieldRowContainer, { borderBottomWidth: 1, borderBottomColor: colors.primaryTint08 }]}>
              <FieldRow icon={<Mail color={colors.mutedForeground} size={16} />} label="Email" value={profile.email || "---"} />
            </View>

            {/* Phone */}
            <View style={styles.fieldRowContainer}>
              {editField === "phone" ? (
                <View style={{ width: "100%", gap: 12 }}>
                  <AppText style={styles.editLabel}>Phone Number</AppText>
                  <TextInput
                    autoFocus
                    keyboardType="phone-pad"
                    value={draft.phone || ""}
                    onChangeText={(v) => setDraft((d) => ({ ...d, phone: v }))}
                    style={styles.inputField}
                    placeholder="10-digit mobile number"
                    placeholderTextColor="#D6D3D1"
                  />
                  <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
                </View>
              ) : (
                <FieldRow
                  icon={<Phone color={colors.mutedForeground} size={16} />}
                  label="Phone"
                  value={profile.phone || "---"}
                  onEdit={() => startEdit("phone")}
                />
              )}
            </View>
          </View>
        </Animated.View>

        {/* Investor Identity */}
        <Animated.View style={investorStyle}>
          <View style={{ marginBottom: 12 }}>
            <AppText style={styles.sectionHeader}>INVESTOR IDENTITY</AppText>
            <View style={styles.sectionNotch} />
          </View>

          <View style={styles.sectionGroup}>
            <View style={{ padding: 16 }}>
              {editField === "investor_type" ? (
                <View style={{ gap: 12 }}>
                  <AppText style={styles.editLabel}>Investor Type</AppText>
                  <View style={{ flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", gap: 8 }}>
                    {INVESTOR_TYPES.map((t) => {
                      const isSelected = draft.investor_type === t.id;
                      return (
                        <TouchableOpacity
                          key={t.id}
                          onPress={() => setDraft((d) => ({ ...d, investor_type: t.id }))}
                          style={[
                            styles.investorTypeBox,
                            isSelected ? styles.investorTypeBoxActive : null,
                            { width: '48%' }
                          ]}
                        >
                          <AppText style={{ fontSize: 14, fontWeight: "600", color: colors.foreground }}>{t.label}</AppText>
                          <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginTop: 2 }}>{t.desc}</AppText>
                        </TouchableOpacity>
                      );
                    })}
                  </View>
                  <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
                </View>
              ) : (
                <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                  <View>
                    <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginBottom: 4 }}>Investor Type</AppText>
                    <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }}>{investorLabel || "Not set"}</AppText>
                  </View>
                  <TouchableOpacity onPress={() => startEdit("investor_type")} style={styles.pencilBtn}>
                    <Pencil color={colors.mutedForeground} size={16} />
                  </TouchableOpacity>
                </View>
              )}
            </View>
          </View>
        </Animated.View>

        {/* Your Interests */}
        <Animated.View style={interestsStyle}>
          <View style={{ marginBottom: 12 }}>
            <AppText style={styles.sectionHeader}>YOUR INTERESTS</AppText>
            <View style={styles.sectionNotch} />
          </View>

          <View style={styles.sectionGroup}>
            <View style={{ padding: 16 }}>
              {editField === "interests" ? (
                <View style={{ gap: 12 }}>
                  <AppText style={styles.editLabel}>Select all that apply</AppText>
                  <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                    {INTERESTS.map((interest) => {
                      const active = (draft.interests || []).includes(interest.id);
                      return (
                        <TouchableOpacity
                          key={interest.id}
                          onPress={() => toggleInterest(interest.id)}
                          style={[
                            styles.interestPillBase,
                            active
                              ? { backgroundColor: interest.color.bg, borderColor: interest.color.border }
                              : styles.interestPillInactive
                          ]}
                        >
                          <AppText>{interest.emoji}</AppText>
                          <AppText style={[{ fontSize: 14, marginLeft: 4 }, active ? { color: interest.color.text, fontWeight: '500' } : { color: colors.mutedForeground }]}>
                            {interest.label}
                          </AppText>
                        </TouchableOpacity>
                      );
                    })}
                  </View>
                  <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
                </View>
              ) : (
                profile.interests.length > 0 ? (
                  <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
                    <View style={{ flex: 1, flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
                      {profile.interests.map((id) => {
                        const interest = INTERESTS.find((i) => i.id === id);
                        return interest ? (
                          <View key={id} style={[styles.interestPillBase, { backgroundColor: interest.color.bg, borderColor: interest.color.border, paddingVertical: 4, paddingHorizontal: 10 }]}>
                            <AppText style={{ fontSize: 12 }}>{interest.emoji}</AppText>
                            <AppText style={{ fontSize: 12, fontWeight: "500", marginLeft: 4, color: interest.color.text }}>
                              {interest.label}
                            </AppText>
                          </View>
                        ) : null;
                      })}
                    </View>
                    <TouchableOpacity onPress={() => startEdit("interests")} style={styles.pencilBtn}>
                      <Pencil color={colors.mutedForeground} size={16} />
                    </TouchableOpacity>
                  </View>
                ) : (
                  <EmptyState
                    compact
                    icon={Tag}
                    title="No interests selected"
                    subtitle="Tell Clarity what you follow — IT, banking, midcap, etc."
                    actionLabel="Add interests"
                    onAction={() => startEdit("interests")}
                  />
                )
              )}
            </View>
          </View>
        </Animated.View>

        {/* Actions */}
        <Animated.View style={accountStyle}>
          <View style={{ marginBottom: 12 }}>
            <AppText style={styles.sectionHeader}>ACCOUNT</AppText>
            <View style={styles.sectionNotch} />
          </View>

          <View style={{ gap: 12 }}>
            {/* App Settings */}
            <TouchableOpacity
              style={[styles.sectionGroup, { flexDirection: "row", alignItems: "center", padding: 16 }]}
              onPress={() => router.push("/(app)/(tabs)/settings")}
            >
              <Settings color={colors.mutedForeground} size={16} />
              <View style={{ flex: 1, marginLeft: 12 }}>
                <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }}>App Settings</AppText>
                <AppText style={{ fontSize: 12, color: colors.mutedForeground }}>Notifications, AI behavior, privacy</AppText>
              </View>
              <ChevronRight color={colors.mutedForeground} size={16} />
            </TouchableOpacity>

            {/* Export All Data */}
            <TouchableOpacity
              style={styles.exportBtn}
              onPress={handleExport}
            >
              <Download color={colors.primary} size={16} />
              <AppText style={{ fontSize: 14, fontWeight: "600", color: colors.primary, marginLeft: 8 }}>Export All Data</AppText>
            </TouchableOpacity>

            {/* Sign Out */}
            <TouchableOpacity
              style={styles.signOutBtn}
              onPress={handleSignOut}
            >
              <LogOut color={colors.secondary} size={16} />
              <AppText style={{ fontSize: 14, fontWeight: "600", color: colors.secondary, marginLeft: 8 }}>Sign Out</AppText>
            </TouchableOpacity>
          </View>
        </Animated.View>

        {/* Legal */}
        <Animated.View style={legalStyle}>
          <View style={{ marginBottom: 12 }}>
            <AppText style={styles.sectionHeader}>LEGAL</AppText>
            <View style={styles.sectionNotch} />
          </View>

          <View style={styles.sectionGroup}>
            {["Privacy Policy", "Terms of Service", "Disclaimer"].map((item, idx) => (
              <TouchableOpacity
                key={item}
                style={{
                  flexDirection: "row",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: 16,
                  borderBottomWidth: idx < 2 ? 1 : 0,
                  borderBottomColor: colors.primaryTint08,
                }}
              >
                <AppText style={{ fontSize: 14, color: colors.mutedForeground }}>{item}</AppText>
                <ChevronRight color="#D6D3D1" size={16} />
              </TouchableOpacity>
            ))}
          </View>
          <SEBIDisclaimer variant="inline" style={{ marginTop: 16 }} />
        </Animated.View>
      </View>
    </ScrollView>
    </KeyboardAvoidingView>
  );
}

// ---- Helper Components ----

function FieldRow({ icon, label, value, onEdit }: { icon: React.ReactNode, label: string, value: string, onEdit?: () => void }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 12, width: "100%" }}>
      {icon}
      <View style={{ flex: 1 }}>
        <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginBottom: 2 }}>{label}</AppText>
        <AppText style={{ fontSize: 14, fontWeight: "500", color: colors.foreground }} numberOfLines={1}>{value}</AppText>
      </View>
      {onEdit && (
        <TouchableOpacity onPress={onEdit} style={styles.pencilBtn}>
          <Pencil color={colors.mutedForeground} size={16} />
        </TouchableOpacity>
      )}
    </View>
  );
}

function EditActions({ saving, onSave, onCancel }: { saving: boolean, onSave: () => void, onCancel: () => void }) {
  return (
    <View style={{ flexDirection: "row", gap: 8, marginTop: 4 }}>
      <TouchableOpacity
        style={[styles.saveBtn, saving && { opacity: 0.5 }]}
        onPress={onSave}
        disabled={saving}
      >
        <AppText style={{ color: colors.inverseText, fontSize: 14, fontWeight: "600" }}>{saving ? "Saving..." : "Save"}</AppText>
      </TouchableOpacity>
      <TouchableOpacity style={styles.cancelBtn} onPress={onCancel}>
        <X color={colors.mutedForeground} size={16} />
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  avatarBorder: {
    width: 96,
    height: 96,
    borderRadius: 48,
    padding: 3,
    backgroundColor: colors.primary,
    marginBottom: 16,
    shadowColor: shadows.sm.shadowColor,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.1,
    shadowRadius: 8,
    elevation: 3,
  },
  avatarInner: {
    width: "100%",
    height: "100%",
    borderRadius: 48,
    backgroundColor: colors.background,
    justifyContent: "center",
    alignItems: "center"
  },
  initialText: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 36,
    fontWeight: "bold",
    color: colors.primary,
  },
  nameText: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 24,
    fontWeight: "bold",
    color: colors.foreground,
    marginBottom: 4,
  },
  emailText: {
    fontSize: 14,
    color: colors.mutedForeground,
    marginBottom: 8,
  },
  phoneText: {
    fontSize: 12,
    color: colors.mutedForeground,
    marginBottom: 8,
  },
  badgeInvestor: {
    backgroundColor: "rgba(200,169,110,0.1)",
    borderWidth: 1,
    borderColor: colors.primaryTint20,
    paddingVertical: 4,
    paddingHorizontal: 12,
    borderRadius: 16,
  },
  badgeInvestorText: {
    fontSize: 12,
    fontWeight: "500",
    color: colors.primary,
  },
  badgeVerified: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "rgba(107,143,113,0.1)",
    borderWidth: 1,
    borderColor: colors.accentTint20,
    paddingVertical: 4,
    paddingHorizontal: 10,
    borderRadius: 16,
  },
  badgeVerifiedText: {
    fontSize: 12,
    fontWeight: "500",
    color: colors.accent,
  },
  overviewCard: {
    backgroundColor: colors.surface1,
    borderWidth: 1,
    borderColor: "rgba(200,169,110,0.05)",
    borderRadius: 16,
    padding: 20,
  },
  sectionHeader: {
    fontSize: 10,
    fontWeight: "700",
    color: colors.mutedForeground,
    letterSpacing: 2,
  },
  sectionNotch: {
    height: 2,
    width: 32,
    backgroundColor: colors.primary,
    borderRadius: 1,
    marginTop: 4,
    marginBottom: 16,
  },
  overviewVal: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 24,
    fontWeight: "bold",
    color: colors.foreground,
  },
  overviewLabel: {
    fontSize: 12,
    color: colors.mutedForeground,
    marginTop: 4,
  },
  sectionGroup: {
    backgroundColor: colors.inverseText,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "rgba(200,169,110,0.05)",
    overflow: "hidden",
  },
  fieldRowContainer: {
    padding: 16,
  },
  editLabel: {
    fontSize: 12,
    fontWeight: "500",
    color: colors.mutedForeground,
  },
  inputField: {
    backgroundColor: colors.inverseText,
    borderWidth: 1,
    borderColor: "rgba(200,169,110,0.3)",
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.foreground,
  },
  pencilBtn: {
    padding: 8,
    borderRadius: 8,
  },
  saveBtn: {
    flex: 1,
    backgroundColor: colors.primary,
    paddingVertical: 12,
    borderRadius: 12,
    alignItems: "center",
  },
  cancelBtn: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.primaryTint20,
    alignItems: "center",
    justifyContent: "center",
  },
  investorTypeBox: {
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.primaryGlow,
    backgroundColor: "transparent",
    marginBottom: 8,
  },
  investorTypeBoxActive: {
    borderColor: colors.primary,
    backgroundColor: colors.primaryTint08,
  },
  interestPillBase: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 6,
    paddingHorizontal: 12,
    borderRadius: 16,
    borderWidth: 1,
  },
  interestPillInactive: {
    backgroundColor: "rgba(120,113,108,0.04)",
    borderColor: "rgba(120,113,108,0.12)",
  },
  exportBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 16,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.primary,
  },
  signOutBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 16,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.secondaryTint20,
  }
});
