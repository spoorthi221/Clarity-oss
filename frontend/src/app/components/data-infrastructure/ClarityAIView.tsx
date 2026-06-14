import { useState, useCallback, useEffect } from 'react';
import { Lock, FileText } from 'lucide-react';
import { ClarityAIChat } from '../clarity-ai/ClarityAIChat';
import { ClarityAIHistory } from '../clarity-ai/ClarityAIHistory';
import { getCurrentUser } from '../../../lib/auth';
import { getVaultStats } from '../../../lib/api';
import { useClarityAIContext } from '../../contexts/ClarityAIContext';

const LAST_SESSION_KEY = 'clarity_ai_last_session';
const HISTORY_COLLAPSED_KEY = 'clarity_ai_history_collapsed';

interface ClarityAIViewProps {
  onOpenUpload?: () => void;
}

export function ClarityAIView({ onOpenUpload }: ClarityAIViewProps) {
  const [currentSessionId, setCurrentSessionId] = useState<string | undefined>(() => {
    try {
      return localStorage.getItem(LAST_SESSION_KEY) || undefined;
    } catch {
      return undefined;
    }
  });
  const [historyCollapsed, setHistoryCollapsed] = useState(() => {
    try {
      const stored = localStorage.getItem(HISTORY_COLLAPSED_KEY);
      return stored === 'true';
    } catch {
      return false;
    }
  });
  const [loadSessionId, setLoadSessionId] = useState<string | undefined>(undefined);
  const [docCount, setDocCount] = useState<number | null>(null);
  const { context: pageContext } = useClarityAIContext();

  // Fetch vault document count
  useEffect(() => {
    const user = getCurrentUser();
    if (!user?.id) return;
    getVaultStats(user.id)
      .then((stats: any) => {
        setDocCount(stats?.totalDocuments ?? stats?.total ?? null);
      })
      .catch((err) => console.warn("Failed to fetch vault stats for Clarity AI:", err));
  }, []);

  const handleToggleCollapse = useCallback(() => {
    setHistoryCollapsed((prev) => {
      const next = !prev;
      try { localStorage.setItem(HISTORY_COLLAPSED_KEY, String(next)); } catch (err) { console.warn("Failed to save history collapse state:", err); }
      return next;
    });
  }, []);

  const handleSessionSelect = useCallback((sessionId: string) => {
    setCurrentSessionId(sessionId);
    setLoadSessionId(sessionId);
    try { localStorage.setItem(LAST_SESSION_KEY, sessionId); } catch (err) { console.warn("Failed to save last session to localStorage:", err); }
  }, []);

  const handleNewChat = useCallback(() => {
    setCurrentSessionId(undefined);
    setLoadSessionId(undefined);
    try { localStorage.removeItem(LAST_SESSION_KEY); } catch (err) { console.warn("Failed to clear last session from localStorage:", err); }
  }, []);

  const handleSessionCreated = useCallback((sessionId: string) => {
    setCurrentSessionId(sessionId);
    try { localStorage.setItem(LAST_SESSION_KEY, sessionId); } catch (err) { console.warn("Failed to save session to localStorage:", err); }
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
          Clarity AI has access to{' '}
          <span className="font-semibold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
            {docCount !== null ? `${docCount} documents` : 'your vault'}
          </span>
        </span>
        <FileText className="w-3 h-3 text-muted-foreground" />
      </div>

      <div className="flex-1 flex flex-row min-h-0">
        {/* History sidebar — hidden on mobile by default */}
        <div className="hidden md:flex">
          <ClarityAIHistory
            currentSessionId={currentSessionId}
            onSelectSession={handleSessionSelect}
            onNewChat={handleNewChat}
            collapsed={historyCollapsed}
            onToggleCollapse={handleToggleCollapse}
          />
        </div>

        {/* Chat area */}
        <div className="flex-1 flex flex-col min-w-0">
          <ClarityAIChat
            onOpenUpload={onOpenUpload}
            loadSessionId={loadSessionId}
            onSessionCreated={handleSessionCreated}
            onNewChat={handleNewChat}
            currentSessionId={currentSessionId}
            pageContext={pageContext}
          />
        </div>
      </div>
    </div>
  );
}
