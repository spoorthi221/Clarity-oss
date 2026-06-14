import { useState, useRef, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router';
import { motion, AnimatePresence } from 'motion/react';
import { Send, Loader2, Paperclip, Image, FileText, Upload, X, Plus, CheckCircle2 } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { renderWithWidgets, type RenderWidgetOptions } from '../chat/ChatWidgets';
import { ClarityAIAvatar, type ClarityAIState } from './ClarityAIAvatar';
import { ClarityAIWelcome } from './ClarityAIWelcome';
import { ClarityAIQuickWorkflows } from './ClarityAIQuickWorkflows';
import { getCurrentUser } from '../../../lib/auth';
import { streamChatMessage, streamMultimodalChatMessage, getChatMessages } from '../../../lib/api';
import type { ClarityAIPageContext } from '../../contexts/ClarityAIContext';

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

interface ClarityAIChatProps {
  onOpenUpload?: () => void;
  loadSessionId?: string;
  onSessionCreated?: (sessionId: string) => void;
  onNewChat?: () => void;
  currentSessionId?: string;
  pageContext?: ClarityAIPageContext;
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

export function ClarityAIChat({ onOpenUpload, loadSessionId, onSessionCreated, onNewChat, currentSessionId, pageContext }: ClarityAIChatProps) {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [assistantState, setAssistantState] = useState<ClarityAIState>('idle');
  const [sessionId, setSessionId] = useState<string | undefined>(currentSessionId);
  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const [nudgeDismissed, setNudgeDismissed] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [dynamicGreeting, setDynamicGreeting] = useState<string | undefined>(undefined);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const photoInputRef = useRef<HTMLInputElement>(null);

  // Widget card click handler — navigates to document in vault
  const widgetOptions: RenderWidgetOptions = {
    onDocumentClick: (docType) => {
      navigate(`/app?doc=${docType}`);
    },
  };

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

    // Snapshot files before clearing state — needed for multimodal upload
    const pendingFilesSnapshot = [...pendingFiles];
    const attachments = pendingFilesSnapshot.map((f) => ({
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
    setAssistantState('thinking');

    const assistantId = `assistant-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: assistantId, role: 'assistant', content: '', timestamp: new Date(), vaultActions: [] },
    ]);

    try {
      const clarityAIPrompt = `[Clarity AI] ${text.trim()}`;

      let fullResponse = '';
      const collectedActions: VaultAction[] = [];

      // Use multimodal endpoint when files are attached so they get uploaded to Firebase Storage
      const hasFiles = pendingFilesSnapshot.length > 0;
      const chatStream = hasFiles
        ? streamMultimodalChatMessage({
            message: clarityAIPrompt,
            session_id: sessionId,
            user_id: user.id,
            files: pendingFilesSnapshot,
          })
        : streamChatMessage({
            message: clarityAIPrompt,
            session_id: sessionId,
            user_id: user.id,
            document_id: pageContext?.documentId,
            document_type: pageContext?.documentType,
            document_name: pageContext?.documentName,
          });

      for await (const chunk of chatStream) {
        if (chunk.type === 'token') {
          fullResponse += chunk.content;
          setAssistantState('speaking');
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
          // Only use done response if it's at least as long as streamed content
          // (backend post-processing can truncate; prefer the longer version)
          if (chunk.response && chunk.response.length >= fullResponse.length) {
            fullResponse = chunk.response;
          }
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
      setAssistantState('idle');
    }
  }, [isLoading, sessionId, pendingFiles, onSessionCreated, pageContext]);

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
              <ClarityAIAvatar size="xs" state={assistantState} />
              <div className="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 bg-accent rounded-full border-2 border-white" />
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-bold text-foreground">Clarity AI</span>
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
            <ClarityAIWelcome state={assistantState} greeting={dynamicGreeting} context={pageContext} />
            <div className="mt-2">
              <ClarityAIQuickWorkflows
                onSelectWorkflow={handleWorkflowSelect}
                compact
                context={pageContext}
                onGreetingLoaded={setDynamicGreeting}
                onFocusInput={() => inputRef.current?.focus()}
              />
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
                    <ClarityAIAvatar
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

                {/* Message bubble — User: cream rounded, AI: white with gold border */}
                <div
                  className={`max-w-[80%] px-5 py-4 shadow-sm ${
                    msg.role === 'user'
                      ? 'rounded-3xl rounded-tr-none'
                      : 'rounded-3xl rounded-tl-none border'
                  }`}
                  style={
                    msg.role === 'user'
                      ? { backgroundColor: '#F5F0E8', color: '#4D463A' }
                      : { backgroundColor: '#FFFFFF', borderColor: 'rgba(200,169,111,0.2)' }
                  }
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
                    <div className="text-sm leading-relaxed prose prose-sm max-w-none prose-p:my-1.5 prose-headings:my-2 prose-headings:text-foreground prose-ul:my-1 prose-li:my-0.5 prose-table:my-2 prose-a:text-primary" style={{ color: '#3D3830' }}>
                      {renderWithWidgets(msg.content, widgetOptions)}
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

      {/* Input area — clean white bg, rounded-3xl input container */}
      <div className="shrink-0 border-t px-4 pt-3 pb-4" style={{ borderColor: '#E8E0D4', backgroundColor: '#FFFFFF' }}>
        {/* Attach menu popover */}
        <div className="relative">
          <AnimatePresence>
            {showAttachMenu && (
              <motion.div
                initial={{ opacity: 0, y: 8, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="absolute bottom-full left-0 mb-2 z-50 rounded-xl shadow-lg overflow-hidden min-w-[170px] pb-1"
                style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
              >
                <div className="px-3 pt-2 pb-1">
                  <p className="text-[10px] font-semibold uppercase tracking-wider" style={{ color: '#78716C' }}>Attach</p>
                </div>
                <button type="button" onClick={() => { photoInputRef.current?.click(); setShowAttachMenu(false); }}
                  className="flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs hover:bg-[#F5F0E8] transition-colors" style={{ color: '#1C1917' }}>
                  <div className="w-6 h-6 rounded-md flex items-center justify-center" style={{ backgroundColor: '#F5F0E8' }}><Image className="w-3.5 h-3.5" style={{ color: '#C8A96F' }} /></div>
                  Photo
                </button>
                <button type="button" onClick={() => { fileInputRef.current?.click(); setShowAttachMenu(false); }}
                  className="flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs hover:bg-[#F5F0E8] transition-colors" style={{ color: '#1C1917' }}>
                  <div className="w-6 h-6 rounded-md flex items-center justify-center" style={{ backgroundColor: '#F5F0E8' }}><FileText className="w-3.5 h-3.5" style={{ color: '#C8A96F' }} /></div>
                  PDF / Document
                </button>
                {onOpenUpload && (
                  <>
                    <div className="mx-3 my-1" style={{ borderTop: '1px solid #E8E0D4' }} />
                    <button type="button" onClick={() => { onOpenUpload(); setShowAttachMenu(false); }}
                      className="flex items-center gap-2.5 w-full px-3.5 py-2.5 text-xs hover:bg-[#F5F0E8] transition-colors" style={{ color: '#1C1917' }}>
                      <div className="w-6 h-6 rounded-md flex items-center justify-center" style={{ backgroundColor: '#F5F0E8' }}><Upload className="w-3.5 h-3.5" style={{ color: '#C8A96F' }} /></div>
                      Upload to Vault
                    </button>
                  </>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <form onSubmit={handleSubmit} className="flex items-end gap-3 rounded-3xl p-2 pl-5" style={{ backgroundColor: '#F5F0E8', border: '1px solid #E8E0D4' }}>
          <div className="flex-1 relative">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about your documents..."
              rows={1}
              disabled={isLoading}
              className="w-full resize-none border-0 bg-transparent px-0 py-2.5 text-sm placeholder:opacity-50 focus:outline-none focus:ring-0 transition-all disabled:opacity-50 max-h-32"
              style={{ minHeight: '40px', color: '#1C1917' }}
              onInput={(e) => {
                const target = e.target as HTMLTextAreaElement;
                target.style.height = 'auto';
                target.style.height = Math.min(target.scrollHeight, 128) + 'px';
              }}
              onFocus={() => setShowAttachMenu(false)}
            />
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {/* Attach button */}
            <button
              type="button"
              onClick={() => setShowAttachMenu((v) => !v)}
              className="w-10 h-10 rounded-xl flex items-center justify-center transition-colors hover:bg-white/60"
              style={{ color: '#78716C' }}
            >
              <Paperclip className="w-5 h-5" />
            </button>

            {/* Send button — gold rounded */}
            <button
              type="submit"
              disabled={(!input.trim() && pendingFiles.length === 0) || isLoading}
              className="w-12 h-12 rounded-2xl text-white flex items-center justify-center disabled:opacity-30 disabled:cursor-not-allowed transition-all hover:shadow-lg active:scale-95"
              style={{
                background: 'linear-gradient(135deg, #C8A96F 0%, #735B28 100%)',
                boxShadow: '0 2px 8px rgba(200,169,111,0.3)',
              }}
            >
              {isLoading ? <Loader2 className="w-4.5 h-4.5 animate-spin" /> : <Send className="w-4.5 h-4.5" />}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
