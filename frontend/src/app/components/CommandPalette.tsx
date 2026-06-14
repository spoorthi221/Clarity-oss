import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router";
import {
  Search,
  Home,
  TrendingUp,
  MessageCircle,
  Archive,
  FlaskConical,
  FileText,
  Newspaper,
  X,
  Loader2,
  ArrowRight,
} from "lucide-react";
import { searchGlobal } from "../../lib/api";
import { getCurrentUser } from "../../lib/auth";

const NAV_ITEMS = [
  { icon: Home, label: "Home", description: "Dashboard & portfolio", path: "/app" },
  { icon: TrendingUp, label: "Markets", description: "Morning brief & market intelligence", path: "/app/morning-brief" },
  { icon: MessageCircle, label: "Chat with AI", description: "Ask about stocks, markets, your documents", path: "/app/ai-chat" },
  { icon: Archive, label: "Document Vault", description: "Your uploaded financial documents", path: "/app/data-edge" },
  { icon: FlaskConical, label: "Research & Workbench", description: "Equity reports, DCF models", path: "/app/workbench" },
];

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

export function CommandPalette({ isOpen, onClose }: Props) {
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<any>(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const user = getCurrentUser();

  useEffect(() => {
    if (isOpen) {
      setQuery("");
      setResults(null);
      setSelectedIdx(0);
      const t = setTimeout(() => inputRef.current?.focus(), 60);
      return () => clearTimeout(t);
    }
  }, [isOpen]);

  // Live search with debounce
  useEffect(() => {
    if (!query.trim()) {
      setResults(null);
      return;
    }
    const t = setTimeout(async () => {
      setSearching(true);
      try {
        const r = await searchGlobal(query, { userId: user?.id, semantic: true, topK: 5 });
        setResults(r);
      } catch {
        // silent
      } finally {
        setSearching(false);
      }
    }, 280);
    return () => clearTimeout(t);
  }, [query, user?.id]);

  // Escape to close
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);

  const go = (path: string) => {
    navigate(path);
    onClose();
  };

  const filtered = NAV_ITEMS.filter(
    (a) =>
      !query ||
      a.label.toLowerCase().includes(query.toLowerCase()) ||
      a.description.toLowerCase().includes(query.toLowerCase()),
  );

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />

      {/* Panel */}
      <div
        className="relative w-full max-w-[520px] rounded-2xl overflow-hidden"
        style={{
          background: "#0f0f17",
          border: "1px solid rgba(255,255,255,0.08)",
          boxShadow: "0 0 0 1px rgba(16,185,129,0.08), 0 32px 64px rgba(0,0,0,0.7)",
        }}
      >
        {/* Input */}
        <div className="flex items-center gap-2.5 px-4 border-b border-white/[0.07]" style={{ height: "52px" }}>
          {searching ? (
            <Loader2 className="w-4 h-4 text-muted-foreground animate-spin shrink-0" />
          ) : (
            <Search className="w-4 h-4 text-muted-foreground shrink-0" />
          )}
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search or navigate…"
            className="flex-1 bg-transparent text-foreground placeholder:text-muted-foreground/60 text-sm outline-none"
          />
          <button
            onClick={onClose}
            className="w-6 h-6 flex items-center justify-center rounded-md text-muted-foreground hover:text-foreground hover:bg-white/[0.06] transition-colors"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Results */}
        <div className="max-h-[360px] overflow-y-auto p-2">
          {/* Navigation section */}
          {filtered.length > 0 && (
            <div className="mb-1">
              <p className="px-2 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/50">
                {query ? "Pages" : "Navigation"}
              </p>
              {filtered.map((item) => (
                <button
                  key={item.path}
                  onClick={() => go(item.path)}
                  className="w-full flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-white/[0.05] transition-colors text-left group"
                >
                  <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center shrink-0">
                    <item.icon className="w-4 h-4 text-primary" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-foreground">{item.label}</p>
                    <p className="text-xs text-muted-foreground">{item.description}</p>
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 text-muted-foreground/40 opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                </button>
              ))}
            </div>
          )}

          {/* Search results */}
          {results && (
            <>
              {results.results.news.length > 0 && (
                <div className="mb-1">
                  <p className="px-2 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/50">
                    News
                  </p>
                  {results.results.news.slice(0, 3).map((r: any, i: number) => (
                    <button
                      key={i}
                      onClick={() => go("/app/morning-brief")}
                      className="w-full flex items-start gap-3 px-2 py-2 rounded-lg hover:bg-white/[0.05] transition-colors text-left"
                    >
                      <div className="w-8 h-8 rounded-lg bg-blue-500/10 flex items-center justify-center shrink-0 mt-0.5">
                        <Newspaper className="w-4 h-4 text-blue-400" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-foreground line-clamp-1">{r.title}</p>
                        <p className="text-xs text-muted-foreground line-clamp-1 mt-0.5">{r.snippet}</p>
                      </div>
                    </button>
                  ))}
                </div>
              )}

              {results.results.vault.length > 0 && (
                <div className="mb-1">
                  <p className="px-2 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/50">
                    Documents
                  </p>
                  {results.results.vault.slice(0, 3).map((r: any, i: number) => (
                    <button
                      key={i}
                      onClick={() => go("/app/data-edge")}
                      className="w-full flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-white/[0.05] transition-colors text-left group"
                    >
                      <div className="w-8 h-8 rounded-lg bg-purple-500/10 flex items-center justify-center shrink-0">
                        <FileText className="w-4 h-4 text-purple-400" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-foreground line-clamp-1">{r.fileName}</p>
                        <p className="text-xs text-muted-foreground">
                          {r.documentType?.replace(/_/g, " ") || "Document"}
                        </p>
                      </div>
                      <ArrowRight className="w-3.5 h-3.5 text-muted-foreground/40 opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                    </button>
                  ))}
                </div>
              )}

              {results.summary.total === 0 && (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  No results for &ldquo;{query}&rdquo;
                </p>
              )}
            </>
          )}

          {!query && (
            <p className="py-5 text-center text-xs text-muted-foreground/40">
              Type to search markets, vault, and news
            </p>
          )}
        </div>

        {/* Footer */}
        <div className="px-4 py-2 border-t border-white/[0.06] flex items-center gap-4 text-[10px] text-muted-foreground/40">
          <span>
            <span className="font-mono bg-white/[0.06] px-1 py-0.5 rounded text-[9px]">↑↓</span> navigate
          </span>
          <span>
            <span className="font-mono bg-white/[0.06] px-1 py-0.5 rounded text-[9px]">↵</span> select
          </span>
          <span>
            <span className="font-mono bg-white/[0.06] px-1 py-0.5 rounded text-[9px]">esc</span> close
          </span>
        </div>
      </div>
    </div>
  );
}
