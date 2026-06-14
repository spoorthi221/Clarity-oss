import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import {
  Sun, AlertCircle, RefreshCw, MessageCircle, TrendingUp, TrendingDown,
  ArrowLeft, Loader2, AlertTriangle, ChevronRight, Activity, BarChart3,
  Globe, Newspaper, Building2, Target, Shield, Calendar
} from "lucide-react";
import { fetchMorningBrief, type MorningBriefResponse, type HeadlineItem, type SectorItem, type BriefMarket } from "../../lib/api";
import { SEBIDisclaimer } from "../components/ui/SEBIDisclaimer";
import { CardSkeleton, TextSkeleton } from "../components/LoadingSkeleton";

/* ── helpers ─────────────────────────────────────────────────────────── */

function fmt(n: number): string {
  return n.toLocaleString("en-IN", { maximumFractionDigits: 1 });
}

function pctColor(pct: number) {
  return pct >= 0 ? "#16A34A" : "#DC2626";
}

function pctBg(pct: number) {
  return pct >= 0 ? "rgba(22,163,74,0.08)" : "rgba(220,38,38,0.08)";
}

function biasColor(dir: string) {
  const d = dir.toLowerCase();
  if (d.includes("bull")) return { bg: "rgba(22,163,74,0.08)", border: "#16A34A", text: "#16A34A" };
  if (d.includes("bear")) return { bg: "rgba(217,119,6,0.08)", border: "#D97706", text: "#D97706" };
  return { bg: "rgba(107,127,113,0.08)", border: "#6B7F71", text: "#6B7F71" };
}

function getSectionIcon(name: string) {
  const n = name.toLowerCase();
  if (n.includes("india")) return <Newspaper className="w-4 h-4" />;
  if (n.includes("fii") || n.includes("dii")) return <Building2 className="w-4 h-4" />;
  if (n.includes("global")) return <Globe className="w-4 h-4" />;
  if (n.includes("sector")) return <BarChart3 className="w-4 h-4" />;
  if (n.includes("key_level") || n.includes("level")) return <Target className="w-4 h-4" />;
  if (n.includes("sentiment")) return <Activity className="w-4 h-4" />;
  if (n.includes("calendar")) return <Calendar className="w-4 h-4" />;
  return <ChevronRight className="w-4 h-4" />;
}

/* ── sub-components ──────────────────────────────────────────────────── */

function MarketPulse({ data }: { data: MorningBriefResponse }) {
  const bias = data.market_bias;
  if (!bias) return null;
  const colors = biasColor(bias.direction);

  return (
    <div className="rounded-2xl p-4 sm:p-5" style={{ background: `linear-gradient(135deg, ${colors.bg}, rgba(251,249,246,0.5))`, border: `1px solid ${colors.border}20` }}>
      <div className="flex items-center gap-2 mb-2">
        <span className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "rgba(28,25,23,0.4)" }}>Market Sentiment</span>
        <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold" style={{ backgroundColor: colors.bg, color: colors.text, border: `1px solid ${colors.border}30` }}>
          {bias.direction}
        </span>
      </div>
      <p className="text-sm leading-relaxed" style={{ color: "rgba(28,25,23,0.75)" }}>
        {data.quick_take || data.executive_summary || bias.reasoning}
      </p>
    </div>
  );
}

function GlobalMarkets({ data }: { data: MorningBriefResponse }) {
  const globalSection = data.sections?.global_cues;
  const markets = (globalSection?.data?.markets || {}) as Record<string, BriefMarket>;
  const entries = Object.entries(markets);
  if (entries.length === 0) return null;

  return (
    <div>
      <h3 className="text-[10px] font-bold uppercase tracking-widest mb-3" style={{ color: "rgba(28,25,23,0.4)" }}>
        Global Markets
      </h3>
      <div className="flex gap-2.5 overflow-x-auto pb-2 -mx-4 px-4 sm:mx-0 sm:px-0 scrollbar-hide">
        {entries.map(([name, m]) => (
          <div
            key={name}
            className="shrink-0 rounded-xl px-3 py-2.5 min-w-[120px]"
            style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}
          >
            <div className="text-[10px] font-medium mb-1" style={{ color: "rgba(28,25,23,0.5)" }}>{name}</div>
            <div className="text-sm font-semibold" style={{ color: "#1C1917" }}>{fmt(m.price)}</div>
            <div className="flex items-center gap-1 mt-0.5">
              {m.change_pct >= 0 ? <TrendingUp className="w-3 h-3" style={{ color: pctColor(m.change_pct) }} /> : <TrendingDown className="w-3 h-3" style={{ color: pctColor(m.change_pct) }} />}
              <span className="text-xs font-medium" style={{ color: pctColor(m.change_pct) }}>
                {m.change_pct >= 0 ? "+" : ""}{m.change_pct.toFixed(1)}%
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function HeadlinesCard({ data }: { data: MorningBriefResponse }) {
  const section = data.sections?.india_today;
  const headlines = (section?.data?.headlines || []) as HeadlineItem[];
  if (headlines.length === 0) return null;

  return (
    <SectionCard title="India Today" icon={<Newspaper className="w-4 h-4" />} sectionKey="india_today">
      <div className="divide-y" style={{ borderColor: "#F0ECE4" }}>
        {headlines.slice(0, 5).map((h, i) => (
          <a
            key={i}
            href={h.link}
            target="_blank"
            rel="noopener noreferrer"
            className="block py-3 first:pt-0 last:pb-0 group"
          >
            <p className="text-sm leading-snug group-hover:underline" style={{ color: "#1C1917" }}>{h.title}</p>
            <div className="flex items-center gap-2 mt-1.5">
              {h.source && (
                <span className="text-[10px] font-medium px-1.5 py-0.5 rounded" style={{ backgroundColor: "#F5F0E8", color: "rgba(28,25,23,0.5)" }}>
                  {h.source}
                </span>
              )}
              {h.published && (
                <span className="text-[10px]" style={{ color: "rgba(28,25,23,0.35)" }}>
                  {new Date(h.published).toLocaleDateString("en-IN", { month: "short", day: "numeric" })}
                </span>
              )}
            </div>
          </a>
        ))}
      </div>
    </SectionCard>
  );
}

function FiiDiiCard({ data }: { data: MorningBriefResponse }) {
  const section = data.sections?.fii_dii;
  const summary = section?.data?.summary as string | undefined;
  if (!summary) return null;

  return (
    <SectionCard title="FII / DII Flows" icon={<Building2 className="w-4 h-4" />} sectionKey="fii_dii">
      <p className="text-sm leading-relaxed" style={{ color: "rgba(28,25,23,0.75)" }}>{summary}</p>
      {!!section?.data?.note && (
        <p className="text-[11px] mt-2 italic" style={{ color: "rgba(28,25,23,0.4)" }}>{section.data.note as string}</p>
      )}
    </SectionCard>
  );
}

function SentimentCard({ data }: { data: MorningBriefResponse }) {
  const section = data.sections?.sentiment;
  const vixData = section?.data?.india_vix as { value: number; prev_close: number; change_pct: number } | undefined;
  if (!vixData) return null;

  const vix = vixData.value;
  const fear = vix > 25 ? "High Fear" : vix > 18 ? "Moderate" : "Low Fear";
  const fearColor = vix > 25 ? "#DC2626" : vix > 18 ? "#D97706" : "#16A34A";
  // Gauge: VIX range 8-40 mapped to 0-100%
  const pct = Math.min(100, Math.max(0, ((vix - 8) / 32) * 100));

  return (
    <SectionCard title="Sentiment" icon={<Activity className="w-4 h-4" />} sectionKey="sentiment">
      <div className="flex items-center gap-4">
        {/* Gauge */}
        <div className="relative w-24 h-14 shrink-0">
          <svg viewBox="0 0 100 55" className="w-full h-full">
            {/* Track */}
            <path d="M10 50 A40 40 0 0 1 90 50" fill="none" stroke="#E8E0D4" strokeWidth="8" strokeLinecap="round" />
            {/* Fill */}
            <path
              d="M10 50 A40 40 0 0 1 90 50"
              fill="none"
              stroke={fearColor}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={`${pct * 1.26} 126`}
              style={{ transition: "stroke-dasharray 0.8s ease" }}
            />
          </svg>
          <div className="absolute inset-x-0 bottom-0 text-center">
            <span className="text-lg font-bold" style={{ color: fearColor }}>{vix.toFixed(1)}</span>
          </div>
        </div>
        <div>
          <div className="text-xs font-medium" style={{ color: "rgba(28,25,23,0.5)" }}>India VIX</div>
          <div className="text-sm font-semibold mt-0.5" style={{ color: fearColor }}>{fear}</div>
          <div className="text-[11px] mt-0.5" style={{ color: "rgba(28,25,23,0.4)" }}>
            Prev: {vixData.prev_close?.toFixed(1)} ({vixData.change_pct >= 0 ? "+" : ""}{vixData.change_pct?.toFixed(1)}%)
          </div>
        </div>
      </div>
    </SectionCard>
  );
}

function SectorCard({ data }: { data: MorningBriefResponse }) {
  const section = data.sections?.sector_rotation;
  const topSectors = (section?.data?.top_sectors || []) as SectorItem[];
  const bottomSectors = (section?.data?.bottom_sectors || []) as SectorItem[];
  if (topSectors.length === 0 && bottomSectors.length === 0) return null;

  const renderBar = (s: SectorItem) => {
    const isPos = s.change_percent >= 0;
    const width = Math.min(100, Math.abs(s.change_percent) * 15);
    return (
      <div key={s.name} className="flex items-center gap-2 py-1.5">
        <span className="text-xs w-20 shrink-0 truncate" style={{ color: "rgba(28,25,23,0.7)" }}>{s.name}</span>
        <div className="flex-1 h-5 rounded-md overflow-hidden" style={{ backgroundColor: pctBg(s.change_percent) }}>
          <div
            className="h-full rounded-md transition-all duration-500"
            style={{ width: `${width}%`, backgroundColor: pctColor(s.change_percent) + "30" }}
          />
        </div>
        <span className="text-xs font-medium w-14 text-right" style={{ color: pctColor(s.change_percent) }}>
          {isPos ? "+" : ""}{s.change_percent.toFixed(1)}%
        </span>
      </div>
    );
  };

  return (
    <SectionCard title="Sector Rotation" icon={<BarChart3 className="w-4 h-4" />} sectionKey="sector_rotation">
      {topSectors.length > 0 && (
        <div className="mb-2">
          <div className="text-[10px] font-bold uppercase tracking-widest mb-1" style={{ color: "#16A34A" }}>Leaders</div>
          {topSectors.slice(0, 3).map(renderBar)}
        </div>
      )}
      {bottomSectors.length > 0 && (
        <div>
          <div className="text-[10px] font-bold uppercase tracking-widest mb-1" style={{ color: "#DC2626" }}>Laggards</div>
          {bottomSectors.slice(0, 3).map(renderBar)}
        </div>
      )}
    </SectionCard>
  );
}

function KeyLevelsCard({ data }: { data: MorningBriefResponse }) {
  const section = data.sections?.key_levels;
  const sectionData = section?.data as Record<string, unknown> | undefined;
  if (!sectionData || sectionData.error) return null;

  const nifty = sectionData.NIFTY as Record<string, number> | undefined;
  const banknifty = sectionData.BANKNIFTY as Record<string, number> | undefined;
  if (!nifty && !banknifty) return null;

  const renderLevel = (label: string, level: Record<string, number>) => (
    <div className="flex-1 min-w-0">
      <div className="text-xs font-semibold mb-2" style={{ color: "#1C1917" }}>{label}</div>
      <div className="space-y-1.5 text-xs">
        {level.resistance_2 != null && <div className="flex justify-between"><span style={{ color: "#16A34A" }}>R2</span><span className="font-medium">{fmt(level.resistance_2)}</span></div>}
        {level.resistance_1 != null && <div className="flex justify-between"><span style={{ color: "#16A34A" }}>R1</span><span className="font-medium">{fmt(level.resistance_1)}</span></div>}
        {level.current != null && <div className="flex justify-between py-1 px-1.5 rounded" style={{ backgroundColor: "#F5F0E8" }}><span className="font-medium">Now</span><span className="font-bold">{fmt(level.current)}</span></div>}
        {level.support_1 != null && <div className="flex justify-between"><span style={{ color: "#DC2626" }}>S1</span><span className="font-medium">{fmt(level.support_1)}</span></div>}
        {level.support_2 != null && <div className="flex justify-between"><span style={{ color: "#DC2626" }}>S2</span><span className="font-medium">{fmt(level.support_2)}</span></div>}
      </div>
    </div>
  );

  return (
    <SectionCard title="Key Levels" icon={<Target className="w-4 h-4" />} sectionKey="key_levels">
      <div className="flex gap-6">
        {nifty && renderLevel("NIFTY", nifty)}
        {banknifty && renderLevel("BANKNIFTY", banknifty)}
      </div>
    </SectionCard>
  );
}

function DriversRisks({ data }: { data: MorningBriefResponse }) {
  const drivers = data.key_drivers;
  const risks = data.risk_factors;
  if (!drivers?.length && !risks?.length) return null;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
      {drivers && drivers.length > 0 && (
        <div className="rounded-2xl p-4" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
          <div className="flex items-center gap-2 mb-3">
            <TrendingUp className="w-4 h-4" style={{ color: "#16A34A" }} />
            <h3 className="text-sm font-semibold" style={{ color: "#1C1917" }}>Key Drivers</h3>
          </div>
          <ul className="space-y-2.5">
            {drivers.map((d, i) => {
              const isPos = d.includes("positive") || d.includes("supports") || d.includes("benefit") || d.includes("+");
              return (
                <li key={i} className="flex items-start gap-2 text-xs leading-relaxed" style={{ color: "rgba(28,25,23,0.75)" }}>
                  <span className="mt-1 w-1.5 h-1.5 rounded-full shrink-0" style={{ backgroundColor: isPos ? "#16A34A" : "#DC2626" }} />
                  {d}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {risks && risks.length > 0 && (
        <div className="rounded-2xl p-4" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle className="w-4 h-4" style={{ color: "#D97706" }} />
            <h3 className="text-sm font-semibold" style={{ color: "#1C1917" }}>Risk Factors</h3>
          </div>
          <ul className="space-y-2.5">
            {risks.map((r, i) => (
              <li key={i} className="flex items-start gap-2 text-xs leading-relaxed" style={{ color: "rgba(28,25,23,0.75)" }}>
                <AlertTriangle className="w-3 h-3 mt-0.5 shrink-0" style={{ color: "#D97706" }} />
                {r}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function CalendarCard({ data }: { data: MorningBriefResponse }) {
  const section = data.sections?.calendar;
  const headlines = (section?.data?.headlines || []) as HeadlineItem[];
  const summary = section?.data?.summary as string | undefined;
  if (!headlines.length && !summary) return null;

  return (
    <SectionCard title="Economic Calendar" icon={<Calendar className="w-4 h-4" />} sectionKey="calendar">
      {headlines.length > 0 ? (
        <div className="space-y-2.5">
          {headlines.slice(0, 3).map((h, i) => (
            <a key={i} href={h.link} target="_blank" rel="noopener noreferrer" className="block group">
              <p className="text-xs leading-snug group-hover:underline" style={{ color: "rgba(28,25,23,0.75)" }}>{h.title}</p>
              {h.source && <span className="text-[10px]" style={{ color: "rgba(28,25,23,0.35)" }}>{h.source}</span>}
            </a>
          ))}
        </div>
      ) : summary ? (
        <p className="text-xs leading-relaxed" style={{ color: "rgba(28,25,23,0.75)" }}>{summary}</p>
      ) : null}
    </SectionCard>
  );
}

function SectionCard({ title, icon, sectionKey, children }: { title: string; icon: React.ReactNode; sectionKey: string; children: React.ReactNode }) {
  const navigate = useNavigate();
  return (
    <div className="rounded-2xl p-4" style={{ backgroundColor: "#FFFFFF", border: "1px solid #E8E0D4" }}>
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <span style={{ color: "rgba(28,25,23,0.4)" }}>{icon}</span>
          <h3 className="text-sm font-semibold" style={{ color: "#1C1917" }}>{title}</h3>
        </div>
        <button
          type="button"
          onClick={() => navigate("/app/ai-chat", { state: { initialMessage: `Explain the "${sectionKey.replace(/_/g, " ")}" section from today's morning brief and what it means for markets.` } })}
          className="flex items-center gap-1 px-2 py-1 rounded-full text-[10px] font-medium transition-colors hover:bg-gray-50"
          style={{ color: "rgba(28,25,23,0.4)" }}
        >
          <MessageCircle className="w-3 h-3" />
          Ask
        </button>
      </div>
      {children}
    </div>
  );
}

/* ── fallback section renderer ───────────────────────────────────────── */

function FallbackSection({ name, value }: { name: string; value: unknown }) {
  const section = value as Record<string, unknown> | undefined;
  if (!section) return null;

  const data = (section.data || section) as Record<string, unknown>;
  const summary = data.summary as string | undefined;
  if (!summary && !data) return null;

  return (
    <SectionCard title={name.replace(/_/g, " ")} icon={getSectionIcon(name)} sectionKey={name}>
      {summary ? (
        <p className="text-sm leading-relaxed" style={{ color: "rgba(28,25,23,0.75)" }}>{summary}</p>
      ) : (
        <p className="text-xs" style={{ color: "rgba(28,25,23,0.4)" }}>No data available</p>
      )}
    </SectionCard>
  );
}

/* ── main component ──────────────────────────────────────────────────── */

export function MorningBrief() {
  const navigate = useNavigate();
  const [data, setData] = useState<MorningBriefResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastGenerateAttempt, setLastGenerateAttempt] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const timeoutPromise = new Promise<never>((_, reject) =>
        setTimeout(() => reject(new Error("Request timed out. Please try again.")), 90000)
      );
      const brief = await Promise.race([fetchMorningBrief(), timeoutPromise]);
      setData(brief);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load morning brief");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  // Sections handled by dedicated components — skip in fallback loop
  const handledSections = new Set(["india_today", "fii_dii", "global_cues", "sector_rotation", "key_levels", "sentiment", "calendar"]);
  const extraSections = useMemo(
    () => Object.entries(data?.sections || {}).filter(([k]) => !handledSections.has(k)),
    [data]
  );

  const today = new Date().toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });

  return (
    <div className="flex flex-col h-full overflow-hidden" style={{ backgroundColor: "#FAF8F5" }}>
      {/* ── Header ─────────────────────────────────────────────────── */}
      <div className="shrink-0" style={{ backgroundColor: "#FFFFFF" }}>
        <div className="h-14 flex items-center justify-between px-4 max-w-4xl mx-auto w-full">
          <div className="flex items-center gap-3">
            <button type="button" onClick={() => navigate("/app")} className="p-1.5 rounded-full" style={{ color: "rgba(28,25,23,0.4)" }}>
              <ArrowLeft className="w-4 h-4" />
            </button>
            <div>
              <h1 className="text-base font-bold tracking-tight" style={{ color: "#1C1917" }}>Morning Brief</h1>
              <span className="text-[10px]" style={{ color: "rgba(28,25,23,0.4)" }}>{data?.date || today}</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {data?.market_status && (
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full" style={{ backgroundColor: data.market_status === "Open" ? "rgba(22,163,74,0.1)" : "rgba(28,25,23,0.06)", color: data.market_status === "Open" ? "#16A34A" : "rgba(28,25,23,0.45)" }}>
                {data.market_status}
              </span>
            )}
            <button
              type="button"
              onClick={() => void load()}
              disabled={loading}
              className="p-2 rounded-full transition-colors disabled:opacity-50 hover:bg-gray-50"
              style={{ color: "rgba(28,25,23,0.4)" }}
            >
              <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            </button>
          </div>
        </div>
        <div className="h-[2px]" style={{ background: "linear-gradient(to right, #16A34A, #D97706, #DC2626)" }} />
      </div>

      {/* ── Content ────────────────────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto">
        <div className="max-w-4xl mx-auto px-4 py-5 space-y-3">
          {/* Loading */}
          {loading && (
            <div className="space-y-3 pt-1">

              {/* Market sentiment card */}
              <CardSkeleton height="h-auto" className="p-4 space-y-2">
                <TextSkeleton height="h-2" className="w-24" />
                <TextSkeleton height="h-2" className="w-full" />
                <TextSkeleton height="h-2" className="w-5/6" />
              </CardSkeleton>

              {/* Global markets */}
              <div className="space-y-2">
                <TextSkeleton height="h-2" className="w-24" />

                <div className="grid grid-cols-4 gap-2">
                  {[0, 1, 2, 3].map(i => (
                    <CardSkeleton key={i} height="h-auto" className="p-2 space-y-1">
                      <TextSkeleton height="h-2" className="w-12" />
                      <TextSkeleton height="h-3" className="w-14" />
                      <TextSkeleton height="h-2" className="w-10 rounded-full" />
                    </CardSkeleton>
                  ))}
                </div>
              </div>

              {/* FII/DII card */}
              <CardSkeleton height="h-auto" className="p-4 space-y-2">
                <TextSkeleton height="h-2" className="w-20" />
                <TextSkeleton height="h-2" className="w-full" />
                <TextSkeleton height="h-2" className="w-5/6" />
                <TextSkeleton height="h-2" className="w-4/6" />
              </CardSkeleton>

              {/* Sentiment + Sector Rotation */}
              <div className="grid grid-cols-2 gap-3">
                
                <CardSkeleton height="h-auto" className="p-3 space-y-2">
                  <TextSkeleton height="h-2" className="w-16" />
                  <TextSkeleton height="h-6" className="w-12 rounded-full" />
                  <TextSkeleton height="h-2" className="w-20" />
                </CardSkeleton>

                <CardSkeleton height="h-auto" className="p-3 space-y-2">
                  <TextSkeleton height="h-2" className="w-20" />
                  <TextSkeleton height="h-2" className="w-full" />
                  <TextSkeleton height="h-2" className="w-4/5" />
                </CardSkeleton>

              </div>

              {/* Key Drivers + Risk Factors */}
              <div className="grid grid-cols-2 gap-3">
                
                <CardSkeleton height="h-auto" className="p-3 space-y-2">
                  <TextSkeleton height="h-2" className="w-20" />
                  <TextSkeleton height="h-2" className="w-full" />
                  <TextSkeleton height="h-2" className="w-5/6" />
                  <TextSkeleton height="h-2" className="w-4/6" />
                </CardSkeleton>

                <CardSkeleton height="h-auto" className="p-3 space-y-2">
                  <TextSkeleton height="h-2" className="w-20" />
                  <TextSkeleton height="h-2" className="w-full" />
                  <TextSkeleton height="h-2" className="w-5/6" />
                  <TextSkeleton height="h-2" className="w-4/6" />
                </CardSkeleton>

              </div>
            </div>
          )}

          {/* Error */}
          {error && (
            <div className="rounded-2xl p-5" style={{ backgroundColor: "#FFFFFF", border: "1px solid rgba(220,38,38,0.15)" }}>
              <div className="flex items-center gap-2 text-sm mb-2" style={{ color: "#DC2626" }}>
                <AlertCircle className="w-4 h-4" />
                <span className="font-medium">Could not load brief</span>
              </div>
              <p className="text-xs mb-3" style={{ color: "rgba(28,25,23,0.5)" }}>{error}</p>
              <button type="button" onClick={() => void load()} className="text-xs font-medium px-4 py-2 rounded-lg" style={{ backgroundColor: "#F5F0E8", color: "#1C1917" }}>
                Try again
              </button>
            </div>
          )}

          {/* Empty state */}
          {!loading && !error && !data?.executive_summary && Object.keys(data?.sections || {}).length === 0 && (
            <div className="flex flex-col items-center justify-center py-20 text-center">
              <Sun className="w-10 h-10 mb-4" style={{ color: "rgba(217,119,6,0.4)" }} />
              <h3 className="text-lg font-bold mb-1" style={{ color: "#1C1917" }}>
                {lastGenerateAttempt ? "Brief isn't ready yet" : "No brief available"}
              </h3>
              <p className="text-sm mb-5 max-w-xs" style={{ color: "rgba(28,25,23,0.45)" }}>
                {lastGenerateAttempt ? "Try again in a few minutes." : "Your daily brief is usually ready by 7 AM."}
              </p>
              <button
                type="button"
                onClick={() => { setLastGenerateAttempt(true); void load(); }}
                className="px-5 py-2.5 rounded-xl text-white font-semibold text-sm"
                style={{ backgroundColor: "#1C1917" }}
              >
                {lastGenerateAttempt ? "Try again" : "Generate now"}
              </button>
            </div>
          )}

          {/* ── Dashboard ──────────────────────────────────────────── */}
          {!loading && !error && data && (data.executive_summary || Object.keys(data.sections || {}).length > 0) && (
            <>
              {/* Market Pulse */}
              <MarketPulse data={data} />

              {/* Global Markets — horizontal scroll */}
              <GlobalMarkets data={data} />

              {/* Two-column on desktop, stacked on mobile */}
              <div className="grid grid-cols-1 sm:grid-cols-5 gap-3">
                {/* Left column — 3/5 */}
                <div className="sm:col-span-3 space-y-3">
                  <HeadlinesCard data={data} />
                  <FiiDiiCard data={data} />
                </div>
                {/* Right column — 2/5 */}
                <div className="sm:col-span-2 space-y-3">
                  <SentimentCard data={data} />
                  <KeyLevelsCard data={data} />
                  <SectorCard data={data} />
                </div>
              </div>

              {/* Key Drivers & Risk Factors */}
              <DriversRisks data={data} />

              {/* Calendar */}
              <CalendarCard data={data} />

              {/* Any other sections not yet handled */}
              {extraSections.map(([name, value]) => (
                <FallbackSection key={name} name={name} value={value} />
              ))}

              {/* SEBI Disclaimer — Required by SEBI RA Regulations 2014 */}
              <SEBIDisclaimer variant="banner" />

              {/* Disclaimer */}
              {data.disclaimer && (
                <p className="text-[10px] text-center py-3" style={{ color: "rgba(28,25,23,0.3)" }}>
                  {data.disclaimer}
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
