import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { User, Phone, Mail, Shield, ChevronRight, Check, Pencil, X, LogOut, Settings, FileText, TrendingUp, BarChart3, Download } from "lucide-react";
import { getCurrentUser, clearCurrentUser } from "../../lib/auth";
import { getUserMe, updateProfile, exportVaultData, clearVaultSession, type UpdateProfilePayload } from "../../lib/api";

const INVESTOR_TYPES = [
  { id: "beginner", label: "Beginner", desc: "New to markets, learning" },
  { id: "intermediate", label: "Intermediate", desc: "Know the basics" },
  { id: "advanced", label: "Advanced", desc: "Experienced investor" },
  { id: "professional", label: "Professional", desc: "Full-time market participant" },
];

const INTERESTS = [
  { id: "indices", label: "Indices", emoji: "📈", color: "bg-[#6B8F71]/10 text-[#6B8F71] border-[#6B8F71]/20" },
  { id: "banking", label: "Banking", emoji: "🏦", color: "bg-[#C8A96F]/10 text-[#C8A96F] border-[#C8A96F]/20" },
  { id: "it", label: "IT & Tech", emoji: "💻", color: "bg-[#6B8F71]/10 text-[#6B8F71] border-[#6B8F71]/20" },
  { id: "auto", label: "Automobile", emoji: "🚗", color: "bg-[#B85C38]/10 text-[#B85C38] border-[#B85C38]/20" },
  { id: "pharma", label: "Pharma", emoji: "💊", color: "bg-[#6B8F71]/10 text-[#6B8F71] border-[#6B8F71]/20" },
  { id: "energy", label: "Energy", emoji: "⚡", color: "bg-[#C8A96F]/10 text-[#C8A96F] border-[#C8A96F]/20" },
  { id: "fmcg", label: "FMCG", emoji: "🛒", color: "bg-[#B85C38]/10 text-[#B85C38] border-[#B85C38]/20" },
  { id: "macro", label: "Macro & Policy", emoji: "🏛️", color: "bg-[#C8A96F]/10 text-[#C8A96F] border-[#C8A96F]/20" },
  { id: "global", label: "Global Markets", emoji: "🌍", color: "bg-[#6B8F71]/10 text-[#6B8F71] border-[#6B8F71]/20" },
  { id: "ipo", label: "IPOs", emoji: "🎯", color: "bg-[#B85C38]/10 text-[#B85C38] border-[#B85C38]/20" },
];

type EditField = "name" | "phone" | "investor_type" | "interests" | null;

export function Profile() {
  const navigate = useNavigate();
  const user = getCurrentUser();

  const [profile, setProfile] = useState({ name: "", email: "", phone: "", investor_type: "", interests: [] as string[], is_verified: false });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editField, setEditField] = useState<EditField>(null);
  const [draft, setDraft] = useState<UpdateProfilePayload>({});
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!user?.id) { navigate("/signin"); return; }
    getUserMe(user.id).then((me) => {
      setProfile({
        name: me.name || user.name || "",
        email: me.email || user.email || "",
        phone: (user as any).phone || "",
        investor_type: (user as any).investor_type || "",
        interests: (user as any).interests || [],
        is_verified: (user as any).is_verified || false,
      });
      setLoading(false);
    }).catch(() => {
      // Fallback to localStorage user data when backend is unreachable
      setProfile({
        name: user.name || "",
        email: user.email || "",
        phone: (user as any).phone || "",
        investor_type: (user as any).investor_type || "",
        interests: (user as any).interests || [],
        is_verified: (user as any).is_verified || false,
      });
      setLoading(false);
    });
  }, [user?.id]);

  const [exporting, setExporting] = useState(false);

  async function handleExport() {
    if (!user?.id) return;
    setExporting(true);
    try {
      const blob = await exportVaultData(user.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `clarity_export_${new Date().toISOString().slice(0, 10)}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (e) {
      console.warn("Export failed:", e);
      alert("Export is currently unavailable. Please try again later.");
    } finally {
      setExporting(false);
    }
  }

  function startEdit(field: EditField) {
    setDraft({
      name: profile.name,
      phone: profile.phone,
      investor_type: profile.investor_type,
      interests: [...profile.interests],
    });
    setEditField(field);
  }

  function cancelEdit() {
    setEditField(null);
    setDraft({});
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
    try {
      await updateProfile(user.id, payload);
      setProfile((p) => ({ ...p, ...payload }));
      setEditField(null);
      setDraft({});
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      console.warn("Profile save failed:", e);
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

  function signOut() {
    clearVaultSession();
    clearCurrentUser();
    navigate("/", { replace: true });
  }

  if (loading) {
    return (
      <div className="space-y-4 animate-pulse" style={{ backgroundColor: "#FAF8F5", minHeight: "100vh", padding: "24px" }}>
        {[...Array(4)].map((_, i) => (
          <div key={i} className="h-20 rounded-xl" style={{ backgroundColor: "white", border: "1px solid rgba(200,169,111,0.05)" }} />
        ))}
      </div>
    );
  }

  const initials = (profile.name || profile.email || "U")[0].toUpperCase();
  const investorLabel = INVESTOR_TYPES.find((t) => t.id === profile.investor_type)?.label || profile.investor_type;

  return (
    <div className="pb-28" style={{ backgroundColor: "#FAF8F5", minHeight: "100vh" }}>
      {/* Profile Hero — Centered */}
      <div className="flex flex-col items-center pt-8 pb-6 px-6">
        {/* Gradient-bordered avatar */}
        <div
          className="w-24 h-24 rounded-full p-[3px] shadow-lg mb-4"
          style={{ background: "linear-gradient(135deg, #C8A96F, #E8D5B0, #C8A96F)" }}
        >
          <div
            className="w-full h-full rounded-full flex items-center justify-center"
            style={{ backgroundColor: "#FAF8F5" }}
          >
            <span
              className="font-bold text-3xl"
              style={{ fontFamily: "'Playfair Display', serif", color: "#C8A96F" }}
            >
              {initials}
            </span>
          </div>
        </div>

        {/* Name */}
        <h1
          className="text-2xl font-bold mb-1"
          style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
        >
          {profile.name || "Your Profile"}
        </h1>

        {/* Email */}
        <p className="text-sm mb-2" style={{ color: "#78716C" }}>{profile.email}</p>

        {/* Phone if present */}
        {profile.phone && (
          <p className="text-xs mb-2" style={{ color: "#78716C" }}>{profile.phone}</p>
        )}

        {/* Investor badge pill + verified badge */}
        <div className="flex items-center gap-2">
          {investorLabel && (
            <span
              className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium border"
              style={{ backgroundColor: "rgba(200,169,111,0.1)", color: "#C8A96F", borderColor: "rgba(200,169,111,0.2)" }}
            >
              {investorLabel} Investor
            </span>
          )}
          {profile.is_verified && (
            <span
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium border"
              style={{ backgroundColor: "rgba(107,143,113,0.1)", color: "#6B8F71", borderColor: "rgba(107,143,113,0.2)" }}
            >
              <Shield className="w-3 h-3" /> Verified
            </span>
          )}
        </div>

        {saved && (
          <div className="flex items-center gap-1 text-sm mt-3" style={{ color: "#6B8F71" }}>
            <Check className="w-4 h-4" /> Saved
          </div>
        )}
      </div>

      <div className="px-5 space-y-6">
        {/* Financial Overview Card */}
        <div
          className="rounded-xl p-5 shadow-sm"
          style={{ backgroundColor: "#F5F0E8", border: "1px solid rgba(200,169,111,0.05)" }}
        >
          <div className="h-0.5 w-8 rounded-full mb-3" style={{ backgroundColor: "#C8A96F" }} />
          <h2
            className="text-xs font-bold uppercase tracking-widest mb-4"
            style={{ color: "#78716C" }}
          >
            Financial Overview
          </h2>
          <div className="grid grid-cols-3 gap-4">
            <div className="text-center">
              <div className="flex justify-center mb-2">
                <FileText className="w-5 h-5" style={{ color: "#C8A96F" }} />
              </div>
              <p
                className="text-2xl font-bold"
                style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
              >
                --
              </p>
              <p className="text-xs mt-0.5" style={{ color: "#78716C" }}>Documents</p>
            </div>
            <div className="text-center">
              <div className="flex justify-center mb-2">
                <TrendingUp className="w-5 h-5" style={{ color: "#C8A96F" }} />
              </div>
              <p
                className="text-2xl font-bold"
                style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
              >
                --
              </p>
              <p className="text-xs mt-0.5" style={{ color: "#78716C" }}>Net Worth</p>
            </div>
            <div className="text-center">
              <div className="flex justify-center mb-2">
                <BarChart3 className="w-5 h-5" style={{ color: "#C8A96F" }} />
              </div>
              <p
                className="text-2xl font-bold"
                style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}
              >
                --
              </p>
              <p className="text-xs mt-0.5" style={{ color: "#78716C" }}>Reports</p>
            </div>
          </div>
        </div>

        {/* Personal Info */}
        <section>
          <div className="px-1 mb-3">
            <h2
              className="text-xs font-bold uppercase tracking-widest"
              style={{ color: "#78716C" }}
            >
              Personal Info
            </h2>
            <div className="h-0.5 w-8 rounded-full mt-1" style={{ backgroundColor: "#C8A96F" }} />
          </div>
          <div
            className="rounded-xl divide-y overflow-hidden shadow-sm"
            style={{ backgroundColor: "white", border: "1px solid rgba(200,169,111,0.05)", divideColor: "rgba(200,169,111,0.08)" }}
          >
            {/* Name */}
            <div className="p-4" style={{ borderBottom: "1px solid rgba(200,169,111,0.08)" }}>
              {editField === "name" ? (
                <div className="space-y-3">
                  <label className="text-xs font-medium" style={{ color: "#78716C" }}>Full Name</label>
                  <input
                    autoFocus
                    value={draft.name || ""}
                    onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
                    className="w-full px-3 py-2 rounded-xl text-sm focus:outline-none"
                    style={{
                      backgroundColor: "white",
                      border: "1px solid rgba(200,169,111,0.2)",
                      color: "#1C1917",
                    }}
                    onFocus={(e) => (e.target.style.borderColor = "#C8A96F")}
                    onBlur={(e) => (e.target.style.borderColor = "rgba(200,169,111,0.2)")}
                    placeholder="Your name"
                  />
                  <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
                </div>
              ) : (
                <FieldRow icon={<User className="w-4 h-4" />} label="Name" value={profile.name || "---"} onEdit={() => startEdit("name")} />
              )}
            </div>

            {/* Email -- read only */}
            <div className="p-4" style={{ borderBottom: "1px solid rgba(200,169,111,0.08)" }}>
              <FieldRow icon={<Mail className="w-4 h-4" />} label="Email" value={profile.email || "---"} />
            </div>

            {/* Phone */}
            <div className="p-4">
              {editField === "phone" ? (
                <div className="space-y-3">
                  <label className="text-xs font-medium" style={{ color: "#78716C" }}>Phone Number</label>
                  <input
                    autoFocus
                    type="tel"
                    value={draft.phone || ""}
                    onChange={(e) => setDraft((d) => ({ ...d, phone: e.target.value }))}
                    className="w-full px-3 py-2 rounded-xl text-sm focus:outline-none"
                    style={{
                      backgroundColor: "white",
                      border: "1px solid rgba(200,169,111,0.2)",
                      color: "#1C1917",
                    }}
                    onFocus={(e) => (e.target.style.borderColor = "#C8A96F")}
                    onBlur={(e) => (e.target.style.borderColor = "rgba(200,169,111,0.2)")}
                    placeholder="10-digit mobile number"
                  />
                  <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
                </div>
              ) : (
                <FieldRow icon={<Phone className="w-4 h-4" />} label="Phone" value={profile.phone || "---"} onEdit={() => startEdit("phone")} />
              )}
            </div>
          </div>
        </section>

        {/* Investor Identity */}
        <section>
          <div className="px-1 mb-3">
            <h2
              className="text-xs font-bold uppercase tracking-widest"
              style={{ color: "#78716C" }}
            >
              Investor Identity
            </h2>
            <div className="h-0.5 w-8 rounded-full mt-1" style={{ backgroundColor: "#C8A96F" }} />
          </div>
          <div
            className="rounded-xl p-4 shadow-sm"
            style={{ backgroundColor: "white", border: "1px solid rgba(200,169,111,0.05)" }}
          >
            {editField === "investor_type" ? (
              <div className="space-y-3">
                <label className="text-xs font-medium" style={{ color: "#78716C" }}>Investor Type</label>
                <div className="grid grid-cols-2 gap-2">
                  {INVESTOR_TYPES.map((t) => {
                    const isSelected = draft.investor_type === t.id;
                    return (
                      <button
                        key={t.id}
                        onClick={() => setDraft((d) => ({ ...d, investor_type: t.id }))}
                        className="p-3 rounded-xl text-left transition-all"
                        style={{
                          border: isSelected ? "1px solid #C8A96F" : "1px solid rgba(200,169,111,0.15)",
                          backgroundColor: isSelected ? "rgba(200,169,111,0.08)" : "transparent",
                          boxShadow: isSelected ? "0 1px 2px rgba(200,169,111,0.1)" : "none",
                        }}
                      >
                        <p className="text-sm font-medium" style={{ color: "#1C1917" }}>{t.label}</p>
                        <p className="text-xs mt-0.5" style={{ color: "#78716C" }}>{t.desc}</p>
                      </button>
                    );
                  })}
                </div>
                <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
              </div>
            ) : (
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs mb-1" style={{ color: "#78716C" }}>Investor Type</p>
                  <p className="text-sm font-medium" style={{ color: "#1C1917" }}>{investorLabel || "Not set"}</p>
                </div>
                <button
                  onClick={() => startEdit("investor_type")}
                  className="p-2 rounded-lg transition-colors"
                  style={{ color: "#78716C" }}
                  onMouseEnter={(e) => { e.currentTarget.style.color = "#C8A96F"; e.currentTarget.style.backgroundColor = "rgba(200,169,111,0.06)"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.color = "#78716C"; e.currentTarget.style.backgroundColor = "transparent"; }}
                >
                  <Pencil className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        </section>

        {/* Your Interests — Colored pills */}
        <section>
          <div className="px-1 mb-3">
            <h2
              className="text-xs font-bold uppercase tracking-widest"
              style={{ color: "#78716C" }}
            >
              Your Interests
            </h2>
            <div className="h-0.5 w-8 rounded-full mt-1" style={{ backgroundColor: "#C8A96F" }} />
          </div>
          <div
            className="rounded-xl p-4 shadow-sm"
            style={{ backgroundColor: "white", border: "1px solid rgba(200,169,111,0.05)" }}
          >
            {editField === "interests" ? (
              <div className="space-y-3">
                <label className="text-xs font-medium" style={{ color: "#78716C" }}>Select all that apply</label>
                <div className="flex flex-wrap gap-2">
                  {INTERESTS.map((interest) => {
                    const active = (draft.interests || []).includes(interest.id);
                    return (
                      <button
                        key={interest.id}
                        onClick={() => toggleInterest(interest.id)}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm border transition-all ${
                          active ? interest.color : ""
                        }`}
                        style={
                          active
                            ? {}
                            : { backgroundColor: "rgba(120,113,108,0.04)", border: "1px solid rgba(120,113,108,0.12)", color: "#78716C" }
                        }
                      >
                        <span>{interest.emoji}</span>
                        <span>{interest.label}</span>
                      </button>
                    );
                  })}
                </div>
                <EditActions saving={saving} onSave={saveEdit} onCancel={cancelEdit} />
              </div>
            ) : (
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1">
                  {profile.interests.length > 0 ? (
                    <div className="flex flex-wrap gap-1.5">
                      {profile.interests.map((id) => {
                        const interest = INTERESTS.find((i) => i.id === id);
                        return interest ? (
                          <span
                            key={id}
                            className={`flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium border ${interest.color}`}
                          >
                            {interest.emoji} {interest.label}
                          </span>
                        ) : null;
                      })}
                    </div>
                  ) : (
                    <p className="text-sm" style={{ color: "#78716C" }}>No interests selected</p>
                  )}
                </div>
                <button
                  onClick={() => startEdit("interests")}
                  className="p-2 rounded-lg shrink-0 transition-colors"
                  style={{ color: "#78716C" }}
                  onMouseEnter={(e) => { e.currentTarget.style.color = "#C8A96F"; e.currentTarget.style.backgroundColor = "rgba(200,169,111,0.06)"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.color = "#78716C"; e.currentTarget.style.backgroundColor = "transparent"; }}
                >
                  <Pencil className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        </section>

        {/* Actions */}
        <section>
          <div className="px-1 mb-3">
            <h2
              className="text-xs font-bold uppercase tracking-widest"
              style={{ color: "#78716C" }}
            >
              Account
            </h2>
            <div className="h-0.5 w-8 rounded-full mt-1" style={{ backgroundColor: "#C8A96F" }} />
          </div>
          <div className="space-y-3">
            {/* App Settings */}
            <button
              onClick={() => navigate("/app/settings")}
              className="w-full flex items-center gap-3 px-4 py-3.5 rounded-xl shadow-sm text-left transition-colors"
              style={{ backgroundColor: "white", border: "1px solid rgba(200,169,111,0.05)" }}
              onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = "#FDFCFA")}
              onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = "white")}
            >
              <Settings className="w-4 h-4" style={{ color: "#78716C" }} />
              <div className="flex-1">
                <p className="text-sm font-medium" style={{ color: "#1C1917" }}>App Settings</p>
                <p className="text-xs" style={{ color: "#78716C" }}>Notifications, AI behavior, privacy</p>
              </div>
              <ChevronRight className="w-4 h-4" style={{ color: "#78716C" }} />
            </button>

            {/* Export All Data */}
            <button
              onClick={handleExport}
              disabled={exporting}
              className="w-full flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-medium transition-colors disabled:opacity-50"
              style={{ border: "1px solid #C8A96F", color: "#C8A96F", backgroundColor: "transparent" }}
              onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = "rgba(200,169,111,0.04)")}
              onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = "transparent")}
            >
              <Download className="w-4 h-4" />
              {exporting ? "Exporting..." : "Export All Data"}
            </button>

            {/* Sign Out */}
            <button
              onClick={signOut}
              className="w-full flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-medium transition-colors"
              style={{ border: "1px solid rgba(185,92,56,0.2)", color: "#B85C38", backgroundColor: "transparent" }}
              onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = "rgba(185,92,56,0.04)")}
              onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = "transparent")}
            >
              <LogOut className="w-4 h-4" />
              Sign Out
            </button>
          </div>
        </section>

        {/* Legal */}
        <section>
          <div className="px-1 mb-3">
            <h2
              className="text-xs font-bold uppercase tracking-widest"
              style={{ color: "#78716C" }}
            >
              Legal
            </h2>
            <div className="h-0.5 w-8 rounded-full mt-1" style={{ backgroundColor: "#C8A96F" }} />
          </div>
          <div
            className="rounded-xl overflow-hidden shadow-sm text-sm"
            style={{ backgroundColor: "white", border: "1px solid rgba(200,169,111,0.05)" }}
          >
            {["Privacy Policy", "Terms of Service", "Disclaimer"].map((item, idx) => (
              <div
                key={item}
                className="flex items-center justify-between px-4 py-3 cursor-pointer transition-colors"
                style={{
                  color: "#78716C",
                  borderBottom: idx < 2 ? "1px solid rgba(200,169,111,0.08)" : "none",
                }}
                onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = "#FDFCFA")}
                onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = "transparent")}
              >
                <span>{item}</span>
                <ChevronRight className="w-4 h-4" />
              </div>
            ))}
          </div>
          <p className="text-xs text-center mt-4" style={{ color: "#78716C" }}>
            Clarity is not SEBI registered. Content is educational only -- not investment advice.
          </p>
        </section>
      </div>
    </div>
  );
}

/* ---- Helper Components ---- */

function FieldRow({
  icon, label, value, onEdit,
}: { icon: React.ReactNode; label: string; value: string; onEdit?: () => void }) {
  return (
    <div className="flex items-center gap-3">
      <span style={{ color: "#78716C" }}>{icon}</span>
      <div className="flex-1 min-w-0">
        <p className="text-xs" style={{ color: "#78716C" }}>{label}</p>
        <p className="text-sm font-medium truncate" style={{ color: "#1C1917" }}>{value}</p>
      </div>
      {onEdit && (
        <button
          onClick={onEdit}
          className="p-2 rounded-lg transition-colors"
          style={{ color: "#78716C" }}
          onMouseEnter={(e) => { e.currentTarget.style.color = "#C8A96F"; e.currentTarget.style.backgroundColor = "rgba(200,169,111,0.06)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.color = "#78716C"; e.currentTarget.style.backgroundColor = "transparent"; }}
        >
          <Pencil className="w-4 h-4" />
        </button>
      )}
    </div>
  );
}

function EditActions({ saving, onSave, onCancel }: { saving: boolean; onSave: () => void; onCancel: () => void }) {
  return (
    <div className="flex gap-2">
      <button
        onClick={onSave}
        disabled={saving}
        className="flex-1 py-2 text-white text-sm font-medium rounded-xl transition-colors disabled:opacity-50"
        style={{ backgroundColor: "#C8A96F" }}
      >
        {saving ? "Saving..." : "Save"}
      </button>
      <button
        onClick={onCancel}
        className="px-4 py-2 text-sm rounded-xl transition-colors"
        style={{ border: "1px solid rgba(200,169,111,0.2)", color: "#78716C" }}
        onMouseEnter={(e) => (e.currentTarget.style.borderColor = "#C8A96F")}
        onMouseLeave={(e) => (e.currentTarget.style.borderColor = "rgba(200,169,111,0.2)")}
      >
        <X className="w-4 h-4" />
      </button>
    </div>
  );
}
