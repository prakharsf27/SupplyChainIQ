import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Bot,
  Check,
  Database,
  Loader2,
  Pencil,
  Plus,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { EmptyState, ErrorBanner, StatusBadge } from '../components/ui';
import { extractApiError } from '../services/apiClient';
import { copilotApi } from '../services/supplyChainApi';
import type {
  CopilotConversationSummary,
  CopilotMessageItem,
  CopilotStatus,
} from '../types/api';
import { formatDateTime } from '../utils/formatters';

const SUGGESTED_QUESTIONS = [
  'Why are shipments getting delayed?',
  'Which product categories have the highest demand forecast?',
  'Which marketplace sellers have poor delivery performance?',
  'Summarize our supply chain performance.',
  'What inventory decisions should I make based on forecasts?',
  'Compare delivery performance across states.',
  'What are the biggest operational risks?',
  'Generate recommendations to improve delivery performance.',
];

const ORIGIN_LABELS: Record<string, { label: string; tone: 'info' | 'warning' | 'purple' | 'success' }> = {
  historical_olist_2016_2018: { label: 'Historical Olist (2016–2018)', tone: 'info' },
  ml_prediction_xgboost_v1: { label: 'ML Prediction (XGBoost v1)', tone: 'success' },
  simulated_inventory: { label: 'Simulated Inventory', tone: 'purple' },
  pipeline_metadata: { label: 'Pipeline Status', tone: 'warning' },
};

export function CopilotPage() {
  const [status, setStatus] = useState<CopilotStatus | null>(null);
  const [conversations, setConversations] = useState<CopilotConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<CopilotMessageItem[]>([]);
  const [prompt, setPrompt] = useState('');
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [expandedToolMsgId, setExpandedToolMsgId] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  const loadBase = useCallback(async () => {
    try {
      const [st, convs] = await Promise.all([copilotApi.status(), copilotApi.conversations()]);
      setStatus(st);
      setConversations(convs);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load AI Copilot status.'));
    }
  }, []);

  useEffect(() => {
    void loadBase();
  }, [loadBase]);

  useEffect(() => {
    scrollToBottom();
  }, [messages, sending, scrollToBottom]);

  async function selectConversation(id: string) {
    setActiveConvId(id);
    setError(null);
    setLastFailedPrompt(null);
    setLoadingMsgs(true);
    try {
      const msgs = await copilotApi.messages(id);
      setMessages(msgs);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load conversation messages.'));
    } finally {
      setLoadingMsgs(false);
    }
  }

  async function handleNewConversation() {
    setActiveConvId(null);
    setMessages([]);
    setError(null);
    setLastFailedPrompt(null);
  }

  async function handleSaveRename(id: string) {
    const trimmed = editingTitle.trim();
    if (!trimmed) return;
    try {
      const updated = await copilotApi.renameConversation(id, trimmed);
      setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)));
      setEditingId(null);
      setEditingTitle('');
    } catch (err) {
      setError(extractApiError(err, 'Failed to rename conversation.'));
    }
  }

  async function handleDeleteConversation(id: string) {
    try {
      await copilotApi.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to delete conversation.'));
    }
  }

  async function sendQuestion(text: string) {
    const clean = text.trim();
    if (!clean || sending) return;
    setSending(true);
    setError(null);
    setLastFailedPrompt(null);
    setPrompt('');

    try {
      const res = await copilotApi.chat(clean, activeConvId || undefined);
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      await loadBase();
    } catch (err) {
      setError(extractApiError(err, 'AI request failed. Please retry.'));
      setLastFailedPrompt(clean);
      setPrompt(clean);
      await loadBase();
    } finally {
      setSending(false);
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    await sendQuestion(prompt);
  }

  const isGeminiReady = status?.provider === 'gemini' && status.gemini_configured;

  return (
    <div className="space-y-5">
      <div
        className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-xs ${
          isGeminiReady
            ? 'border-[#37441E]/25 bg-[#37441E]/5 text-[#37441E]'
            : 'border-amber-200 bg-amber-50 text-amber-900'
        }`}
      >
        <div className="flex items-center gap-2">
          <Sparkles className={`h-4 w-4 shrink-0 ${isGeminiReady ? 'text-[#B5921E]' : 'text-amber-600'}`} />
          <span>
            {isGeminiReady ? (
              <>
                <strong>Gemini Copilot Active ({status.model_name}):</strong> Grounded in read-only
                analytics tools. Historical Olist data covers <strong>2016–2018</strong>; ML
                predictions and simulated inventory are clearly tagged.
              </>
            ) : (
              <>
                <strong>AI Provider Unavailable:</strong>{' '}
                {status?.message || 'Configure GEMINI_API_KEY in backend/.env to enable AI replies.'}
              </>
            )}
          </span>
        </div>
        <StatusBadge
          label={isGeminiReady ? `Gemini · ${status.model_name}` : `Provider: ${status?.provider || 'checking'}`}
          tone={isGeminiReady ? 'success' : 'warning'}
        />
      </div>

      {error && (
        <ErrorBanner
          message={error}
          onRetry={lastFailedPrompt ? () => void sendQuestion(lastFailedPrompt) : undefined}
        />
      )}

      <div className="grid gap-5 lg:grid-cols-4">
        <aside className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between bg-[#37441E] px-4 py-3 text-white">
            <h3 className="text-xs font-semibold uppercase tracking-wide">Conversations</h3>
            <button
              type="button"
              onClick={() => void handleNewConversation()}
              className="inline-flex items-center gap-1 rounded-md bg-[#D4AF37] px-2 py-1 text-[11px] font-semibold text-slate-950 hover:bg-[#c49f2f]"
            >
              <Plus className="h-3 w-3" /> New
            </button>
          </div>

          <div className="p-3">
            {conversations.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-400">No saved conversations yet.</p>
            ) : (
              <div className="max-h-72 space-y-1.5 overflow-y-auto">
                {conversations.map((c) => {
                  const isEditing = editingId === c.id;
                  const isActive = activeConvId === c.id;
                  return (
                    <div
                      key={c.id}
                      className={`group rounded-lg border px-2.5 py-2 text-xs transition ${
                        isActive
                          ? 'border-[#37441E]/30 bg-[#37441E]/10 text-[#37441E]'
                          : 'border-transparent text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {isEditing ? (
                        <div className="flex items-center gap-1">
                          <input
                            type="text"
                            value={editingTitle}
                            onChange={(e) => setEditingTitle(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') void handleSaveRename(c.id);
                              if (e.key === 'Escape') setEditingId(null);
                            }}
                            className="w-full rounded border border-slate-300 bg-white px-1.5 py-0.5 text-xs text-slate-900"
                            autoFocus
                          />
                          <button
                            type="button"
                            onClick={() => void handleSaveRename(c.id)}
                            aria-label="Save title"
                            className="rounded p-1 text-emerald-700 hover:bg-emerald-50"
                          >
                            <Check className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
                            aria-label="Cancel rename"
                            className="rounded p-1 text-slate-500 hover:bg-slate-100"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-start justify-between gap-1">
                          <button
                            type="button"
                            onClick={() => void selectConversation(c.id)}
                            className="min-w-0 flex-1 text-left"
                          >
                            <p className="truncate font-medium">{c.title}</p>
                            <p className="mt-0.5 text-[10px] text-slate-400">
                              {formatDateTime(c.updated_at)}
                            </p>
                          </button>
                          <div className="flex shrink-0 items-center gap-0.5 opacity-60 group-hover:opacity-100">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingId(c.id);
                                setEditingTitle(c.title);
                              }}
                              aria-label={`Rename ${c.title}`}
                              className="rounded p-1 text-slate-500 hover:bg-white hover:text-[#37441E]"
                            >
                              <Pencil className="h-3 w-3" />
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleDeleteConversation(c.id)}
                              aria-label={`Delete ${c.title}`}
                              className="rounded p-1 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {status && status.available_tools.length > 0 && (
              <div className="mt-4 border-t border-slate-100 pt-3">
                <p className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wide text-[#37441E]">
                  <Database className="h-3 w-3" /> Read-Only Analytics Tools
                </p>
                <ul className="mt-1.5 space-y-1">
                  {status.available_tools.map((t) => (
                    <li key={t} className="truncate font-mono text-[10px] text-slate-600">
                      • {t}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </aside>

        <section className="flex min-h-[540px] flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-3">
          <div className="flex items-center justify-between bg-[#D4AF37] px-5 py-3 text-slate-950">
            <div className="flex items-center gap-2">
              <Bot className="h-4 w-4" />
              <h3 className="text-sm font-semibold">SupplyChainIQ Copilot</h3>
            </div>
            <span className="text-[11px] font-medium text-slate-900/80">
              Read-only DB tools · Markdown responses
            </span>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {loadingMsgs ? (
              <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin text-[#37441E]" />
                Loading conversation history...
              </div>
            ) : messages.length === 0 ? (
              <div className="space-y-4 py-4">
                <EmptyState
                  title="Ask SupplyChainIQ Copilot"
                  description="Get grounded answers using real 2016–2018 Olist metrics, XGBoost v1 forecasts & delay risk scores, marketplace seller reliability, simulated inventory scenarios, and pipeline health."
                />
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void sendQuestion(q)}
                      disabled={sending}
                      className="rounded-full border border-[#37441E]/25 bg-slate-50 px-3 py-1.5 text-xs text-[#37441E] transition hover:bg-[#37441E] hover:text-white disabled:opacity-50"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => {
                const isUser = m.role === 'user';
                const origins = m.response_metadata?.data_origins || [];
                const toolsUsed = m.response_metadata?.tools_used || [];
                const showTools = expandedToolMsgId === m.id;
                return (
                  <div
                    key={m.id}
                    className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs shadow-sm ${
                        isUser
                          ? 'bg-[#37441E] text-white'
                          : 'border border-slate-200 bg-slate-50 text-slate-800'
                      }`}
                    >
                      <div className="mb-1.5 flex flex-wrap items-center gap-2 text-[10px] opacity-80">
                        <span className="inline-flex items-center gap-1 font-semibold">
                          {!isUser && <Bot className="h-3 w-3 text-[#B5921E]" />}
                          {isUser ? 'You' : `Copilot${m.model_name ? ` (${m.model_name})` : ''}`}
                        </span>
                        <span>· {formatDateTime(m.created_at)}</span>
                        {!isUser && m.response_metadata?.latency_ms !== undefined && (
                          <span>· {m.response_metadata.latency_ms} ms</span>
                        )}
                      </div>

                      {isUser ? (
                        <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                      ) : (
                        <div className="prose prose-xs max-w-none space-y-2 leading-relaxed text-slate-800 [&_h1]:text-sm [&_h1]:font-semibold [&_h2]:text-xs [&_h2]:font-semibold [&_h3]:text-xs [&_h3]:font-semibold [&_li]:my-0.5 [&_ol]:list-decimal [&_ol]:pl-4 [&_strong]:text-[#37441E] [&_table]:w-full [&_table]:border-collapse [&_table]:text-[11px] [&_td]:border [&_td]:border-slate-200 [&_td]:px-2 [&_td]:py-1 [&_th]:border [&_th]:border-slate-200 [&_th]:bg-slate-100 [&_th]:px-2 [&_th]:py-1 [&_th]:text-left [&_ul]:list-disc [&_ul]:pl-4">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                        </div>
                      )}

                      {!isUser && (origins.length > 0 || toolsUsed.length > 0) && (
                        <div className="mt-2.5 border-t border-slate-200/80 pt-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            {origins.map((orig) => {
                              const meta = ORIGIN_LABELS[orig] || { label: orig, tone: 'info' as const };
                              return <StatusBadge key={orig} label={meta.label} tone={meta.tone} />;
                            })}
                            {toolsUsed.length > 0 && (
                              <button
                                type="button"
                                onClick={() => setExpandedToolMsgId(showTools ? null : m.id)}
                                className="ml-auto text-[10px] font-medium text-[#37441E] hover:underline"
                              >
                                {showTools ? 'Hide tools' : `${toolsUsed.length} tool(s) used`}
                              </button>
                            )}
                          </div>
                          {showTools && (
                            <p className="mt-1.5 font-mono text-[10px] text-slate-500">
                              Sources: {toolsUsed.join(', ')}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex justify-start">
                <div className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#B5921E]" />
                  Retrieving read-only supply chain metrics &amp; thinking with Gemini...
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <form onSubmit={handleSubmit} className="flex gap-2 border-t border-slate-200 bg-white p-4">
            <input
              type="text"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Ask about delivery delays, category demand, sellers, or inventory..."
              disabled={sending}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-[#37441E] focus:outline-none focus:ring-2 focus:ring-[#37441E]/20 disabled:opacity-60"
            />
            {lastFailedPrompt && (
              <button
                type="button"
                onClick={() => void sendQuestion(lastFailedPrompt)}
                disabled={sending}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Retry
              </button>
            )}
            <button
              type="submit"
              disabled={sending || !prompt.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#37441E] px-4 py-2 text-xs font-medium text-white hover:bg-[#2B3517] disabled:opacity-50"
            >
              {sending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
              Send
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
