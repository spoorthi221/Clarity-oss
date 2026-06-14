import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { Bell, Brain, Shield, Check, ChevronRight, Download, Trash2, Eraser, LogOut } from "lucide-react";
import { getCurrentUser } from "../../lib/auth";
import { getUserSettings, updateUserSettings, type UserSettings } from "../../lib/api";

const EXPLANATION_STYLES = [
  { id: "simple", label: "Keep it Simple", desc: "Short, clear answers" },
  { id: "balanced", label: "Balanced", desc: "Good detail with clarity" },
  { id: "detailed", label: "Deep & Detailed", desc: "Full context and analysis" },
];

const NOTIFICATION_CHANNELS = [
  { id: "inapp", label: "In-App only" },
  { id: "email", label: "Email" },
  { id: "push", label: "Push Notifications" },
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

type Section = "ai" | "notifications" | "privacy" | "display";

export function Settings() {
  const navigate = useNavigate();
  const user = getCurrentUser();

  const [settings, setSettings] = useState<UserSettings>(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [activeSection, setActiveSection] = useState<Section>("ai");

  useEffect(() => {
    if (!user?.id) { navigate("/signin"); return; }
    getUserSettings(user.id)
      .then((res) => {
        if (res.settings && Object.keys(res.settings).length > 0) {
          setSettings({ ...DEFAULT_SETTINGS, ...res.settings });
        }
        setLoading(false);
      })
      .catch((err) => { console.warn("Failed to load user settings:", err); setLoading(false); });
  }, [user?.id]);

  async function save(partial: Partial<UserSettings>) {
    if (!user?.id) return;
    const updated = { ...settings, ...partial };
    setSettings(updated);
    setSaving(true);
    try {
      await updateUserSettings(user.id, partial);
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (e) {
      console.warn("Settings save failed:", e);
    } finally {
      setSaving(false);
    }
  }

  const sections: { id: Section; label: string; icon: React.ReactNode }[] = [
    { id: "ai", label: "AI", icon: <Brain className="w-4 h-4" /> },
    { id: "notifications", label: "Alerts", icon: <Bell className="w-4 h-4" /> },
    { id: "privacy", label: "Privacy", icon: <Shield className="w-4 h-4" /> },
    { id: "display", label: "Display", icon: null },
  ];

  if (loading) {
    return (
      <div className="min-h-screen bg-[#FAFAF8] px-5 pt-14 pb-32">
        <div className="max-w-lg mx-auto space-y-4 animate-pulse">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="h-24 rounded-xl bg-white border border-[#C8A96F]/5" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#FAFAF8] px-5 pt-10 pb-32">
      <div className="max-w-lg mx-auto">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-2xl font-serif text-[#1C1917]" style={{ fontFamily: "'Playfair Display', serif" }}>
            Settings
          </h1>
          {saved && (
            <div className="flex items-center justify-center gap-1 text-[#C8A96F] text-sm mt-2">
              <Check className="w-4 h-4" /> Saved
            </div>
          )}
          {saving && <p className="text-xs text-[#78716C] mt-2">Saving...</p>}
        </div>

        {/* All sections stacked vertically */}
        <div className="space-y-8">

          {/* ── AI BEHAVIOR ── */}
          <div>
            <SectionHeader label="AI Behavior" />

            {/* Explanation Style */}
            <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden mb-3">
              <div className="px-4 pt-4 pb-2">
                <p className="text-sm font-semibold text-[#1C1917]">Explanation Style</p>
                <p className="text-xs text-[#78716C] mt-0.5">How Clarity explains markets to you</p>
              </div>
              <div className="px-4 pb-4 space-y-2">
                {EXPLANATION_STYLES.map((style) => {
                  const isActive = settings.explanationStyle === style.id;
                  return (
                    <button
                      key={style.id}
                      onClick={() => save({ explanationStyle: style.id })}
                      className={`w-full flex items-center justify-between p-4 rounded-xl border transition-all ${
                        isActive
                          ? "border-[#C8A96F] bg-[#C8A96F]/10"
                          : "border-[#E7E5E4] hover:border-[#C8A96F]/40"
                      }`}
                    >
                      <div className="text-left">
                        <p className="text-sm font-medium text-[#1C1917]">{style.label}</p>
                        <p className="text-xs text-[#78716C] mt-0.5">{style.desc}</p>
                      </div>
                      {isActive && (
                        <Check className="w-4 h-4 text-[#C8A96F] shrink-0" />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Language */}
            <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden">
              <div className="px-4 pt-4 pb-2">
                <p className="text-sm font-semibold text-[#1C1917]">Language</p>
                <p className="text-xs text-[#78716C] mt-0.5">Preferred language for responses</p>
              </div>
              <div className="px-4 pb-4 flex gap-2">
                {[{ id: "english", label: "English" }, { id: "hinglish", label: "Hinglish" }].map((lang) => {
                  const isActive = settings.languagePreference === lang.id || (!settings.languagePreference && lang.id === "english");
                  return (
                    <button
                      key={lang.id}
                      onClick={() => save({ languagePreference: lang.id })}
                      className={`flex-1 py-2.5 rounded-xl border text-sm font-medium transition-all ${
                        isActive
                          ? "border-[#C8A96F] bg-[#C8A96F]/10 text-[#1C1917]"
                          : "border-[#E7E5E4] text-[#78716C] hover:border-[#C8A96F]/40"
                      }`}
                    >
                      {lang.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* ── NOTIFICATIONS ── */}
          <div>
            <SectionHeader label="Notifications" />

            <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden">
              <ToggleRow
                icon={<Bell className="w-5 h-5 text-[#C8A96F]" />}
                label="Daily Morning Brief"
                desc="Personalized market summary every morning"
                checked={settings.dailyBriefEnabled ?? true}
                onChange={(v) => save({ dailyBriefEnabled: v })}
              />
              {settings.dailyBriefEnabled && (
                <div className="px-4 pb-3 pt-0 pl-14">
                  <label className="text-xs text-[#78716C] block mb-1">Delivery time (IST)</label>
                  <input
                    type="time"
                    value={settings.dailyBriefTime || "08:00"}
                    onChange={(e) => save({ dailyBriefTime: e.target.value })}
                    className="px-3 py-1.5 bg-white border border-[#E7E5E4] rounded-lg text-[#1C1917] text-sm focus:outline-none focus:border-[#C8A96F]"
                  />
                </div>
              )}
              <ToggleRow
                icon={<svg className="w-5 h-5 text-[#EF4444]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>}
                label="Market Alerts"
                desc="Circuit breakers, index swings >1%, major events"
                checked={settings.marketAlertsEnabled ?? false}
                onChange={(v) => save({ marketAlertsEnabled: v })}
              />
              <ToggleRow
                icon={<svg className="w-5 h-5 text-[#8B5CF6]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>}
                label="Weekly Digest"
                desc="Week in review every Sunday"
                checked={settings.weeklyDigestEnabled ?? true}
                onChange={(v) => save({ weeklyDigestEnabled: v })}
                isLast
              />
            </div>
          </div>

          {/* ── PRIVACY ── */}
          <div>
            <SectionHeader label="Privacy" />

            {/* AI Memory toggle */}
            <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden mb-3">
              <ToggleRow
                icon={<Brain className="w-5 h-5 text-[#C8A96F]" />}
                label="AI Memory"
                desc="Clarity learns from your questions to give better answers"
                checked={settings.memoryEnabled ?? true}
                onChange={(v) => save({ memoryEnabled: v })}
                isLast
              />
            </div>

            {/* Memory Retention */}
            {settings.memoryEnabled && (
              <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden mb-3">
                <div className="px-4 pt-4 pb-2">
                  <p className="text-sm font-semibold text-[#1C1917]">Memory Retention</p>
                  <p className="text-xs text-[#78716C] mt-0.5">How long Clarity remembers your preferences</p>
                </div>
                <div className="px-4 pb-4 grid grid-cols-2 gap-2">
                  {MEMORY_RETENTION_OPTIONS.map((opt) => {
                    const isActive = settings.memoryRetentionDays === opt.value;
                    return (
                      <button
                        key={opt.value}
                        onClick={() => save({ memoryRetentionDays: opt.value })}
                        className={`py-2.5 px-3 rounded-xl border text-sm font-medium transition-all ${
                          isActive
                            ? "border-[#C8A96F] bg-[#C8A96F]/10 text-[#1C1917]"
                            : "border-[#E7E5E4] text-[#78716C] hover:border-[#C8A96F]/40"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Data actions */}
            <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden">
              {[
                { label: "Download my data", desc: "Export conversations, profile, vault metadata", icon: <Download className="w-5 h-5 text-[#3B82F6]" /> },
                { label: "Clear conversation history", desc: "Delete all past AI chats", icon: <Trash2 className="w-5 h-5 text-[#F59E0B]" /> },
                { label: "Clear AI memory", desc: "Wipe all learned preferences", icon: <Eraser className="w-5 h-5 text-[#EF4444]" /> },
              ].map((action, idx, arr) => (
                <button
                  key={action.label}
                  onClick={() => {}}
                  className={`w-full flex items-center justify-between p-4 ${
                    idx < arr.length - 1 ? "border-b border-[#C8A96F]/5" : ""
                  } hover:bg-[#FAFAF8] transition-colors`}
                >
                  <div className="flex items-center gap-3">
                    <div className="shrink-0">{action.icon}</div>
                    <div className="text-left">
                      <p className="text-sm font-medium text-[#1C1917]">{action.label}</p>
                      <p className="text-xs text-[#78716C] mt-0.5">{action.desc}</p>
                    </div>
                  </div>
                  <ChevronRight className="w-4 h-4 text-[#A8A29E] shrink-0" />
                </button>
              ))}
            </div>

            <p className="text-xs text-[#78716C] text-center px-4 mt-3">
              Clarity does not sell your data. Conversations are used only to improve your personal experience.
              Compliant with India's DPDP Act 2023.
            </p>
          </div>

          {/* ── DISPLAY ── */}
          <div>
            <SectionHeader label="Display" />

            <div className="bg-white rounded-xl shadow-sm border border-[#C8A96F]/5 overflow-hidden">
              <div className="px-4 pt-4 pb-2">
                <p className="text-sm font-semibold text-[#1C1917]">Number Format</p>
                <p className="text-xs text-[#78716C] mt-0.5">How large numbers are displayed</p>
              </div>
              <div className="px-4 pb-4 space-y-2">
                {NUMBER_FORMATS.map((fmt) => {
                  const isActive = settings.numberFormat === fmt.id;
                  return (
                    <button
                      key={fmt.id}
                      onClick={() => save({ numberFormat: fmt.id })}
                      className={`w-full flex items-center justify-between p-4 rounded-xl border transition-all ${
                        isActive
                          ? "border-[#C8A96F] bg-[#C8A96F]/10"
                          : "border-[#E7E5E4] hover:border-[#C8A96F]/40"
                      }`}
                    >
                      <span className="text-sm font-medium text-[#1C1917]">{fmt.label}</span>
                      {isActive && (
                        <Check className="w-4 h-4 text-[#C8A96F]" />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* ── SIGN OUT ── */}
          <div className="pt-2 pb-4">
            <button
              onClick={() => navigate("/signin")}
              className="w-full flex items-center justify-center gap-2 py-3.5 rounded-xl text-[#EF4444] font-medium text-sm hover:bg-[#EF4444]/5 transition-colors"
            >
              <LogOut className="w-4 h-4" />
              Sign Out
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ── Section Header ── */
function SectionHeader({ label }: { label: string }) {
  return (
    <div className="mb-3">
      <h2 className="text-xs font-bold uppercase tracking-widest text-[#78716C]">{label}</h2>
      <div className="h-0.5 w-8 bg-[#C8A96F] mt-1" />
    </div>
  );
}

/* ── Toggle Row (inside a card) ── */
function ToggleRow({
  icon,
  label,
  desc,
  checked,
  onChange,
  isLast = false,
}: {
  icon: React.ReactNode;
  label: string;
  desc?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  isLast?: boolean;
}) {
  return (
    <div className={`flex items-center justify-between p-4 ${!isLast ? "border-b border-[#C8A96F]/5" : ""}`}>
      <div className="flex items-center gap-3 flex-1 min-w-0">
        <div className="shrink-0">{icon}</div>
        <div className="min-w-0">
          <p className="text-sm font-medium text-[#1C1917]">{label}</p>
          {desc && <p className="text-xs text-[#78716C] mt-0.5">{desc}</p>}
        </div>
      </div>
      <button
        onClick={() => onChange(!checked)}
        className={`relative w-11 h-6 rounded-full transition-colors shrink-0 ${
          checked ? "bg-[#C8A96F]" : "bg-gray-200"
        }`}
      >
        <span
          className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow-sm transition-transform ${
            checked ? "translate-x-5" : "translate-x-0"
          }`}
        />
      </button>
    </div>
  );
}
