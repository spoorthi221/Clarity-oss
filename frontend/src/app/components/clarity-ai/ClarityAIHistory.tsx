import { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { MessageSquare, Plus, Trash2, Clock, ChevronLeft, ChevronRight } from 'lucide-react';
import { listChatSessions, deleteChatSession, type ChatSession } from '../../../lib/api';
import { getCurrentUser } from '../../../lib/auth';

interface ClarityAIHistoryProps {
  currentSessionId?: string;
  onSelectSession: (sessionId: string) => void;
  onNewChat: () => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
}

function timeAgo(dateStr: string): string {
  const now = Date.now();
  const then = new Date(dateStr).getTime();
  const diff = now - then;
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(dateStr).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
}

export function ClarityAIHistory({
  currentSessionId,
  onSelectSession,
  onNewChat,
  collapsed,
  onToggleCollapse,
}: ClarityAIHistoryProps) {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadSessions = useCallback(async () => {
    const user = getCurrentUser();
    if (!user?.id) return;
    try {
      const { sessions: data } = await listChatSessions(user.id);
      setSessions(data || []);
    } catch (err) {
      console.warn('Failed to load chat sessions:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  // Refresh sessions when currentSessionId changes (new session created)
  useEffect(() => {
    if (currentSessionId) {
      loadSessions();
    }
  }, [currentSessionId, loadSessions]);

  const handleDelete = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    const user = getCurrentUser();
    if (!user?.id) return;

    setDeletingId(sessionId);
    try {
      await deleteChatSession(sessionId, user.id);
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      if (currentSessionId === sessionId) {
        onNewChat();
      }
    } catch (err) {
      console.warn('Failed to delete session:', err);
    } finally {
      setDeletingId(null);
    }
  };

  // Collapsed: just show toggle button
  if (collapsed) {
    return (
      <div className="flex flex-col items-center py-3 gap-2 border-r border-border bg-white w-10">
        <button
          onClick={onToggleCollapse}
          className="p-1.5 rounded-lg hover:bg-surface-1 text-muted-foreground hover:text-foreground transition-colors"
          title="Show history"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
        <button
          onClick={onNewChat}
          className="p-1.5 rounded-lg hover:bg-primary/10 text-muted-foreground hover:text-primary transition-colors"
          title="New chat"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col w-[220px] border-r border-border bg-white shrink-0">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2.5 border-b border-border">
        <span className="text-xs font-display font-semibold text-muted-foreground uppercase tracking-wider">History</span>
        <div className="flex items-center gap-1">
          <button
            onClick={onNewChat}
            className="p-1.5 rounded-lg bg-gradient-to-br from-primary to-secondary text-white hover:opacity-90 transition-opacity"
            title="New chat"
          >
            <Plus className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={onToggleCollapse}
            className="p-1 rounded-md hover:bg-surface-1 text-muted-foreground hover:text-foreground transition-colors"
            title="Collapse"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Session list */}
      <div className="flex-1 overflow-y-auto scrollbar-thin scrollbar-track-transparent scrollbar-thumb-border">
        {loading ? (
          <div className="px-4 py-3 space-y-3">
            {[0, 1].map((i) => (
              <div key={i} className="flex items-start gap-2 shimmer">
                <div className="w-4 h-4 mt-1 rounded-sm bg-[rgba(200,169,111,0.25)]" />

                <div className="flex-1 space-y-1.5">
                  <div className="h-2.5 w-3/4 rounded bg-[rgba(200,169,111,0.25)]" />
                  <div className="h-2 w-16 rounded bg-[rgba(200,169,111,0.2)]" />
                </div>

              </div>
            ))}
          </div>
        ) : sessions.length === 0 ? (
          <div className="px-3 py-6 text-center">
            <MessageSquare className="w-5 h-5 text-muted-foreground/40 mx-auto mb-2" />
            <p className="text-[11px] text-muted-foreground">No conversations yet</p>
          </div>
        ) : (
          <div className="py-1">
            <AnimatePresence>
              {sessions.map((session) => (
                <motion.button
                  key={session.id}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -8 }}
                  onClick={() => onSelectSession(session.id)}
                  className={`group w-full text-left px-3 py-2 flex items-start gap-2 transition-colors rounded-r-lg ${
                    currentSessionId === session.id
                      ? 'bg-surface-1 border-l-2 border-primary'
                      : 'hover:bg-surface-1'
                  }`}
                >
                  <MessageSquare className={`w-3.5 h-3.5 mt-0.5 shrink-0 ${
                    currentSessionId === session.id ? 'text-primary' : 'text-muted-foreground'
                  }`} />
                  <div className="flex-1 min-w-0">
                    <p className={`text-xs truncate leading-tight ${
                      currentSessionId === session.id ? 'text-foreground font-medium' : 'text-foreground'
                    }`}>
                      {session.title || 'Untitled'}
                    </p>
                    <div className="flex items-center gap-1 mt-0.5">
                      <Clock className="w-2.5 h-2.5 text-muted-foreground/60" />
                      <span className="text-[10px] text-muted-foreground/60">
                        {timeAgo(session.updated_at || session.created_at)}
                      </span>
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDelete(e, session.id)}
                    disabled={deletingId === session.id}
                    className="opacity-0 group-hover:opacity-100 p-0.5 rounded hover:bg-loss/10 text-muted-foreground hover:text-loss transition-all shrink-0 mt-0.5"
                    title="Delete"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </motion.button>
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>
    </div>
  );
}
