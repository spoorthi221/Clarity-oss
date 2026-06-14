import { useState, useRef, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Send, Loader2, Paperclip, Image, FileText, Upload, X, Plus, CheckCircle2 } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { renderWithWidgets } from '../chat/ChatWidgets';
import { YuthiAvatar, type YuthiState } from './YuthiAvatar';
import { YuthiWelcome } from './YuthiWelcome';
import { YuthiQuickWorkflows } from './YuthiQuickWorkflows';
import { getCurrentUser } from '../../../lib/auth';
import { streamChatMessage, getChatMessages } from '../../../lib/api';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  attachments?: { name: string; type: string; size: number }[];
  vaultActions?: VaultAction[];
}

interface VaultAction {
  tool: string;
  action: string;
  status: string;
  message: string;
  docId?: string;
  fileName?: string;
}

interface YuthiChatProps {
  onOpenUpload?: () => void;
  loadSessionId?: string;
  onSessionCreated?: (sessionId: string) => void;
  onNewChat?: () => void;
  currentSessionId?: string;
}

// Only trigger upload nudge on explicit suggestions, not generic mentions
const UPLOAD_NUDGE_PHRASES = [
  'upload your', 'you can upload', 'please upload', 'try uploading',
  'haven\'t uploaded', 'not uploaded', 'upload a ', 'upload the ',
  'add it to your vault', 'add to vault', 'save it to your vault',
  'would you like to upload', 'suggest uploading',
];

function shouldShowUploadNudge(text: string): boolean {
  const lower = text.toLowerCase();
  return UPLOAD_NUDGE_PHRASES.some((phrase) => lower.includes(phrase));
}

const ACCEPTED_TYPES = 'application/pdf,image/png,image/jpeg,image/jpg,image/webp';
const ALLOWED_MIME_TYPES = ['application/pdf', 'image/png', 'image/jpeg', 'image/jpg', 'image/webp'];
const MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024;
const MAX_FILE_COUNT = 5;

// Parse vault action from tool_end raw output
function parseVaultAction(toolName: string, rawOutput: string): VaultAction | null {
  if (!toolName || !rawOutput) return null;
  const vaultTools = ['manage_vault_documents', 'search_user_documents', 'upload_to_document_vault'];
  if (!vaultTools.includes(toolName)) return null;

  try {
    const data = typeof rawOutput === 'string' ? JSON.parse(rawOutput) : rawOutput;
    if (data.status !== 'success') return null;
    return {
      tool: toolName,
      action: data.action || 'search',
      status: data.status,
      message: data.message || `${data.action || 'Action'} completed`,
      docId: data.doc_id,
      fileName: data.fileName,
    };
  } catch {
    return null;
  }
}

export function YuthiChat({ onOpenUpload, loadSessionId, onSessionCreated, onNewChat, currentSessionId }: YuthiChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [yuthiState, setYuthiState] = useState<YuthiState>('idle');
  const [sessionId, setSessionId] = useState<string | undefined>(currentSessionId);
  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const [nudgeDismissed, setNudgeDismissed] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const photoInputRef = useRef<HTMLInputElement>(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Sync sessionId from parent
  useEffect(() => {
    setSessionId(currentSessionId);
  }, [currentSessionId]);

  // Load messages when loadSessionId changes
  useEffect(() => {
    if (!loadSessionId) return;
    const user = getCurrentUser();
    if (!user?.id) return;

    setLoadingHistory(true);
    setNudgeDismissed(false);
    getChatMessages(loadSessionId, user.id)
      .then(({ messages: msgs }) => {
        const loaded: ChatMessage[] = msgs.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          timestamp: new Date(m.created_at),
        }));
        setMessages(loaded);
        setSessionId(loadSessionId);
      })
      .catch((err) => {
        console.warn('Failed to load session messages:', err);
        // Session might be gone — start fresh
        setMessages([]);
        setSessionId(undefined);
      })
      .finally(() => setLoadingHistory(false));
  }, [loadSessionId]);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    setFileError(null);
    if (files.length === 0) { e.target.value = ''; return; }
    const totalCount = pendingFiles.length + files.length;
    if (totalCount > MAX_FILE_COUNT) {
      setFileError(`Maximum ${MAX_FILE_COUNT} files allowed. You already have ${pendingFiles.length}.`);
      e.target.value = ''; return;
    }
    const validFiles: File[] = [];
    for (const file of files) {
      if (!ALLOWED_MIME_TYPES.includes(file.type)) {
        setFileError(`"${file.name}" is not supported. Only PDF, PNG, JPG, and WebP files are allowed.`);
        e.target.value = ''; return;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        const sizeMB = (file.size / (1024 * 1024)).toFixed(1);
        setFileError(`"${file.name}" is too large (${sizeMB} MB). Maximum file size is 25 MB.`);
        e.target.value = ''; return;
      }
      validFiles.push(file);
    }
    setPendingFiles((prev) => [...prev, ...validFiles]);
    setShowAttachMenu(false);
    e.target.value = '';
  };

  const removePendingFile = (index: number) => {
    setPendingFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleNewChat = useCallback(() => {
    setMessages([]);
    setSessionId(undefined);
    setNudgeDismissed(false);
    onNewChat?.();
  }, [onNewChat]);

  const sendMessage = useCallback(async (text: string) => {
    if ((!text.trim() && pendingFiles.length === 0) || isLoading) return;
    const user = getCurrentUser();
    if (!user?.id) return;

    const attachments = pendingFiles.map((f) => ({
      name: f.name, type: f.type, size: f.size,
    }));

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: text.trim(),
      timestamp: new Date(),
      attachments: attachments.length > 0 ? attachments : undefined,
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setPendingFiles([]);
    setIsLoading(true);
    setYuthiState('thinking');

    const assistantId = `assistant-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: assistantId, role: 'assistant', content: '', timestamp: new Date(), vaultActions: [] },
    ]);

    try {
      let yuthiPrompt = `[Yuthi] ${text.trim()}`;
      if (attachments.length > 0) {
        const fileList = attachments.map((a) => a.name).join(', ');
        yuthiPrompt += ` [Attached files: ${fileList}]`;
      }

      let fullResponse = '';
      const collectedActions: VaultAction[] = [];

      for await (const chunk of streamChatMessage({
        message: yuthiPrompt,
        session_id: sessionId,
        user_id: user.id,
      })) {
        if (chunk.type === 'token') {
          fullResponse += chunk.content;
          setYuthiState('speaking');
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: fullResponse } : m
            )
          );
        } else if (chunk.type === 'vault_action') {
          // Vault tool completed — show confirmation card
          const action = parseVaultAction(chunk.tool, chunk.raw_output);
          if (action) {
            collectedActions.push(action);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, vaultActions: [...collectedActions] } : m
              )
            );
          }
        } else if (chunk.type === 'done') {
          fullResponse = chunk.response;
          if (chunk.session_id) {
            setSessionId(chunk.session_id);
            onSessionCreated?.(chunk.session_id);
          }
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: fullResponse, vaultActions: collectedActions.length > 0 ? collectedActions : undefined }
                : m
            )
          );
        }
      }
    } catch {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, content: "Sorry, I couldn't process that right now. Please try again." }
            : m
        )
      );
    } finally {
      setIsLoading(false);
      setYuthiState('idle');
    }
  }, [isLoading, sessionId, pendingFiles, onSessionCreated]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage(input);
    }
  };

  const handleWorkflowSelect = (prompt: string) => {
    sendMessage(prompt);
  };

  const isEmpty = messages.length === 0 && !loadingHistory;

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Hidden file inputs */}
      <input ref={fileInputRef} type="file" accept={ACCEPTED_TYPES} multiple className="hidden" onChange={handleFileSelect} />
      <input ref={photoInputRef} type="file" accept="image/*" multiple capture="environment" className="hidden" onChange={handleFileSelect} />

      {/* Top bar — Stitch style with gold avatar + online indicator */}
      {!isEmpty && (
        <div className="shrink-0 flex items-center justify-between px-4 py-2.5 border-b border-primary/10 bg-white">
          <div className="flex items-center gap-2.5">
            <div className="relative">
              <YuthiAvatar size="xs" state={yuthiState} />
              <div className="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 bg-accent rounded-full border-2 border-white" />
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-bold text-foreground">Yuthi</span>
              <span className="text-[10px] font-medium text-accent">Online</span>
            </div>
          </div>
          <button
            onClick={handleNewChat}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-full text-xs text-muted-foreground hover:text-primary hover:bg-primary/5 transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            New
          </button>
        </div>
      )}

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 pb-4 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-border" style={{ scrollBehavior: 'smooth' }}>
        {loadingHistory ? (
          <div className="flex items-center justify-center h-full">
            <div className="flex items-center gap-2">
              <Loader2 className="w-4 h-4 text-primary animate-spin" />
              <span className="text-sm text-muted-foreground">Loading conversation...</span>
            </div>
          </div>
        ) : isEmpty ? (
          <div className="flex flex-col h-full justify-center">
            <YuthiWelcome state={yuthiState} />
            <div className="mt-2">
              <YuthiQuickWorkflows onSelectWorkflow={handleWorkflowSelect} compact />
            </div>
          </div>
        ) : (
          <div className="space-y-5 pt-4" style={{ scrollBehavior: 'smooth' }}>
            {messages.map((msg, i) => (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
                className={`flex gap-2.5 ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}
              >
                {/* Avatar */}
                {msg.role === 'assistant' ? (
                  <div className="shrink-0 mt-1">
                    <YuthiAvatar
                      size="xs"
                      state={
                        isLoading && i === messages.length - 1
                          ? msg.content ? 'speaking' : 'thinking'
                          : 'idle'
                      }
                    />
                  </div>
                ) : (
                  <div className="shrink-0 mt-1 w-6 h-6 rounded-full bg-secondary/10 flex items-center justify-center border border-secondary/20">
                    <span className="text-[10px] font-semibold text-secondary">
                      {getCurrentUser()?.name?.[0]?.toUpperCase() || 'Y'}
                    </span>
                  </div>
                )}

                {/* Message bubble — Stitch: beige AI, white+gold border user */}
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 shadow-sm ${
                    msg.role === 'user'
                      ? 'bg-white border border-primary/20 rounded-tr-sm'
                      : 'rounded-tl-sm'
                  }`}
                  style={msg.role === 'assistant' ? { backgroundColor: '#F5F0E8' } : undefined}
                >
                  {/* Attachments */}
                  {msg.attachments && msg.attachments.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mb-2">
                      {msg.attachments.map((att, j) => (
                        <div key={j} className="flex items-center gap-1.5 px-2 py-1 rounded-lg bg-white border border-border text-[11px] text-muted-foreground">
                          {att.type.startsWith('image/') ? <Image className="w-3 h-3 text-primary" /> : <FileText className="w-3 h-3 text-primary" />}
                          <span className="truncate max-w-[120px]">{att.name}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  {msg.role === 'assistant' && !msg.content && isLoading ? (
                    <div className="flex items-center gap-2 py-1">
                      <Loader2 className="w-3.5 h-3.5 text-primary animate-spin" />
                      <span className="text-xs text-muted-foreground">Thinking...</span>
                    </div>
                  ) : (
                    <div className="text-sm text-foreground leading-relaxed prose prose-sm max-w-none prose-p:my-1 prose-headings:my-2 prose-headings:text-foreground prose-ul:my-1 prose-li:my-0.5 prose-table:my-2 prose-table:border-border prose-td:border-border prose-th:border-border prose-td:px-3 prose-td:py-2 prose-th:px-3 prose-th:py-2 prose-table:text-sm prose-code:text-primary prose-code:bg-primary/5 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-a:text-primary">
                      {renderWithWidgets(msg.content)}
                    </div>
                  )}

                  {/* Vault action confirmation cards */}
                  {msg.vaultActions && msg.vaultActions.length > 0 && (
                    <div className="mt-2 space-y-1.5">
                      {msg.vaultActions.map((action, j) => (
                        <motion.div
                          key={j}
                          initial={{ opacity: 0, scale: 0.95 }}
                          animate={{ opacity: 1, scale: 1 }}
                          className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-gain/10 border border-gain/20"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5 text-gain shrink-0" />
                          <span className="text-[11px] text-gain font-medium">{action.message}</span>
                        </motion.div>
                      ))}
                    </div>
                  )}

                  {/* Upload nudge — only on explicit upload suggestions, once per convo */}
                  {msg.role === 'assistant' &&
                    msg.content &&
                    !isLoading &&
                    !nudgeDismissed &&
                    shouldShowUploadNudge(msg.content) &&
                    i === messages.length - 1 &&
                    onOpenUpload && (
                      <motion.div
                        initial={{ opacity: 0, scale: 0.9 }}
                        animate={{ opacity: 1, scale: 1 }}
                        transition={{ delay: 0.5 }}
                        className="mt-2 flex items-center gap-2"
                      >
                        <button
                          onClick={onOpenUpload}
                          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-primary/10 border border-primary/20 text-xs font-medium text-primary hover:bg-primary/20 transition-colors"
                        >
                          <Upload className="w-3.5 h-3.5" />
                          Upload Document
                        </button>
                        <button
                          onClick={() => setNudgeDismissed(true)}
                          className="p-1 rounded-md hover:bg-surface-1 text-muted-foreground transition-colors"
                          title="Dismiss"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </motion.div>
                    )}
                </div>
              </motion.div>
            ))}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* File validation error */}
      <AnimatePresence>
        {fileError && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="shrink-0 px-4 py-2 overflow-hidden">
            <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-loss/10 border border-loss/20">
              <p className="text-xs text-loss">{fileError}</p>
              <button onClick={() => setFileError(null)} className="shrink-0 p-1 rounded-lg hover:bg-loss/20 transition-colors">
                <X className="w-3.5 h-3.5 text-loss" />
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Pending files preview */}
      <AnimatePresence>
        {pendingFiles.length > 0 && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="shrink-0 px-4 border-t border-border bg-white overflow-hidden">
            <div className="flex flex-wrap gap-2 py-2">
              {pendingFiles.map((file, i) => (
                <div key={i} className="flex items-center gap-1.5 pl-2.5 pr-1 py-1 rounded-lg bg-surface-1 border border-border text-xs text-foreground">
                  {file.type.startsWith('image/') ? <Image className="w-3.5 h-3.5 text-primary shrink-0" /> : <FileText className="w-3.5 h-3.5 text-primary shrink-0" />}
                  <span className="truncate max-w-[100px]">{file.name}</span>
                  <button onClick={() => removePendingFile(i)} className="ml-0.5 p-0.5 rounded hover:bg-border/50 transition-colors">
                    <X className="w-3 h-3 text-muted-foreground" />
                  </button>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Input area — Stitch: cream bg container, attach + input + gold send */}
      <div className="shrink-0 px-4 py-3" style={{ backgroundColor: '#F4ECE8' }}>
        {/* Attach menu popover */}
        <div className="relative">
          <AnimatePresence>
            {showAttachMenu && (
              <motion.div
                initial={{ opacity: 0, y: 8, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="absolute bottom-full left-0 mb-2 z-50 bg-white border border-border rounded-xl shadow-lg overflow-hidden min-w-[170px] pb-1"
              >
                <div className="px-3 pt-2 pb-1">
                  <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">Attach</p>
                </div>
                <button type="button" onClick={() => { photoInputRef.current?.click(); setShowAttachMenu(false); }}
                  className="flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs text-foreground hover:bg-surface-1 transition-colors">
                  <div className="w-6 h-6 rounded-md bg-accent/10 flex items-center justify-center"><Image className="w-3.5 h-3.5 text-accent" /></div>
                  Photo
                </button>
                <button type="button" onClick={() => { fileInputRef.current?.click(); setShowAttachMenu(false); }}
                  className="flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs text-foreground hover:bg-surface-1 transition-colors">
                  <div className="w-6 h-6 rounded-md bg-primary/10 flex items-center justify-center"><FileText className="w-3.5 h-3.5 text-primary" /></div>
                  PDF / Document
                </button>
                {onOpenUpload && (
                  <>
                    <div className="mx-3 my-1 border-t border-border" />
                    <button type="button" onClick={() => { onOpenUpload(); setShowAttachMenu(false); }}
                      className="flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs text-foreground hover:bg-surface-1 transition-colors">
                      <div className="w-6 h-6 rounded-md bg-secondary/10 flex items-center justify-center"><Upload className="w-3.5 h-3.5 text-secondary" /></div>
                      Upload to Vault
                    </button>
                  </>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <form onSubmit={handleSubmit} className="flex items-end gap-2.5">
          {/* Attach button — Stitch style */}
          <button
            type="button"
            onClick={() => setShowAttachMenu((v) => !v)}
            className="shrink-0 w-10 h-10 rounded-xl flex items-center justify-center transition-colors hover:bg-white/60"
            style={{ color: '#735B28' }}
          >
            <Paperclip className="w-5 h-5" />
          </button>

          <div className="flex-1 relative">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask Yuthi anything..."
              rows={1}
              disabled={isLoading}
              className="w-full resize-none rounded-xl border-0 px-4 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/60 focus:outline-none focus:ring-2 focus:ring-primary/20 transition-all disabled:opacity-50 max-h-32 bg-white/80"
              style={{ minHeight: '40px' }}
              onInput={(e) => {
                const target = e.target as HTMLTextAreaElement;
                target.style.height = 'auto';
                target.style.height = Math.min(target.scrollHeight, 128) + 'px';
              }}
              onFocus={() => setShowAttachMenu(false)}
            />
          </div>

          {/* Send button — Stitch: gold rounded square */}
          <button
            type="submit"
            disabled={(!input.trim() && pendingFiles.length === 0) || isLoading}
            className="shrink-0 w-10 h-10 rounded-xl text-white flex items-center justify-center disabled:opacity-30 disabled:cursor-not-allowed transition-all hover:shadow-lg active:scale-95"
            style={{ backgroundColor: '#C8A96E' }}
          >
            {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </button>
        </form>
      </div>
    </div>
  );
}
