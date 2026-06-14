import { useState, useCallback, useEffect } from 'react';
import { Lock, FileText } from 'lucide-react';
import { YuthiChat } from '../yuthi/YuthiChat';
import { YuthiHistory } from '../yuthi/YuthiHistory';
import { getCurrentUser } from '../../../lib/auth';
import { getVaultStats } from '../../../lib/api';

interface YuthiViewProps {
  onOpenUpload?: () => void;
}

export function YuthiView({ onOpenUpload }: YuthiViewProps) {
  const [currentSessionId, setCurrentSessionId] = useState<string | undefined>(() => {
    try { return localStorage.getItem('yuthi_last_session') || undefined; } catch { return undefined; }
  });
  const [historyCollapsed, setHistoryCollapsed] = useState(() => {
    try { return localStorage.getItem('yuthi_history_collapsed') === 'true'; } catch { return false; }
  });
  const [loadSessionId, setLoadSessionId] = useState<string | undefined>(undefined);
  const [docCount, setDocCount] = useState<number | null>(null);

  // Fetch vault document count
  useEffect(() => {
    const user = getCurrentUser();
    if (!user?.id) return;
    getVaultStats(user.id)
      .then((stats: any) => {
        setDocCount(stats?.totalDocuments ?? stats?.total ?? null);
      })
      .catch((err) => console.warn("Failed to fetch vault stats for Yuthi:", err));
  }, []);

  const handleToggleCollapse = useCallback(() => {
    setHistoryCollapsed((prev) => {
      const next = !prev;
      try { localStorage.setItem('yuthi_history_collapsed', String(next)); } catch (err) { console.warn("Failed to save history collapse state:", err); }
      return next;
    });
  }, []);

  const handleSessionSelect = useCallback((sessionId: string) => {
    setCurrentSessionId(sessionId);
    setLoadSessionId(sessionId);
    try { localStorage.setItem('yuthi_last_session', sessionId); } catch (err) { console.warn("Failed to save last session to localStorage:", err); }
  }, []);

  const handleNewChat = useCallback(() => {
    setCurrentSessionId(undefined);
    setLoadSessionId(undefined);
    try { localStorage.removeItem('yuthi_last_session'); } catch (err) { console.warn("Failed to clear last session from localStorage:", err); }
  }, []);

  const handleSessionCreated = useCallback((sessionId: string) => {
    setCurrentSessionId(sessionId);
    try { localStorage.setItem('yuthi_last_session', sessionId); } catch (err) { console.warn("Failed to save session to localStorage:", err); }
  }, []);

  return (
    <div className="h-full flex flex-col">
      {/* Document Context Bar — Stitch design */}
      <div
        className="flex items-center justify-center gap-2 px-4 py-2.5 border-b border-border/40 shrink-0"
        style={{ backgroundColor: '#F5F0E8' }}
      >
        <Lock className="w-3 h-3 text-primary" />
        <span className="text-[11px] text-muted-foreground">
          Yuthi has access to{' '}
          <span className="font-semibold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
            {docCount !== null ? `${docCount} documents` : 'your vault'}
          </span>
        </span>
        <FileText className="w-3 h-3 text-muted-foreground" />
      </div>

      <div className="flex-1 flex flex-row min-h-0">
        {/* History sidebar — hidden on mobile by default */}
        <div className="hidden md:flex">
          <YuthiHistory
            currentSessionId={currentSessionId}
            onSelectSession={handleSessionSelect}
            onNewChat={handleNewChat}
            collapsed={historyCollapsed}
            onToggleCollapse={handleToggleCollapse}
          />
        </div>

        {/* Chat area */}
        <div className="flex-1 flex flex-col min-w-0">
          <YuthiChat
            onOpenUpload={onOpenUpload}
            loadSessionId={loadSessionId}
            onSessionCreated={handleSessionCreated}
            onNewChat={handleNewChat}
            currentSessionId={currentSessionId}
          />
        </div>
      </div>
    </div>
  );
}
