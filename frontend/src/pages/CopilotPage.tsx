import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Bot, Loader2, Send, Sparkles } from 'lucide-react';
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
  'Which states have the highest delivery delay rates?',
  'Which product categories have the highest 30-day demand forecast?',
  'Which marketplace sellers are consistently underperforming?',
  'Summarize overall executive supply chain KPIs.',
];

export function CopilotPage() {
  const [status, setStatus] = useState<CopilotStatus | null>(null);
  const [conversations, setConversations] = useState<CopilotConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<CopilotMessageItem[]>([]);
  const [prompt, setPrompt] = useState('');
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  async function selectConversation(id: string) {
    setActiveConvId(id);
    setNotice(null);
    try {
      const msgs = await copilotApi.messages(id);
      setMessages(msgs);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load conversation messages.'));
    }
  }

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    if (!prompt.trim()) return;
    setSending(true);
    setError(null);
    setNotice(null);
    try {
      await copilotApi.chat(prompt.trim(), activeConvId || undefined);
      setPrompt('');
      await loadBase();
    } catch (err) {
      const msg = extractApiError(err, 'AI provider unavailable.');
      // Backend returns HTTP 503 honestly while saving conversation context.
      setNotice(msg);
      await loadBase();
      setPrompt('');
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 shrink-0 text-amber-600" />
          <span>
            <strong>Awaiting Phase 6 Amazon Bedrock integration:</strong>{' '}
            {status?.message || 'No fabricated AI answers are generated while unconfigured.'}
          </span>
        </div>
        <StatusBadge
          label={`Provider: ${status?.provider || 'checking'}`}
          tone={status?.bedrock_configured ? 'success' : 'warning'}
        />
      </div>

      {error && <ErrorBanner message={error} />}
      {notice && (
        <div className="rounded-xl border border-slate-300 bg-slate-100 px-4 py-3 text-xs text-slate-800">
          <strong>Backend 503 (Honest Unavailable State):</strong> {notice}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-4">
        <aside className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#37441E]">
              Conversations
            </h3>
            <button
              type="button"
              onClick={() => {
                setActiveConvId(null);
                setMessages([]);
              }}
              className="text-[11px] font-medium text-sky-600 hover:underline"
            >
              + New
            </button>
          </div>
          {conversations.length === 0 ? (
            <p className="text-xs text-slate-400">No saved conversations yet.</p>
          ) : (
            <div className="space-y-1.5">
              {conversations.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => void selectConversation(c.id)}
                  className={`w-full rounded-lg px-3 py-2 text-left text-xs transition ${
                    activeConvId === c.id
                      ? 'bg-sky-50 font-medium text-sky-800'
                      : 'text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  <p className="truncate">{c.title}</p>
                  <p className="mt-0.5 text-[10px] text-slate-400">{formatDateTime(c.updated_at)}</p>
                </button>
              ))}
            </div>
          )}

          {status && status.available_tools.length > 0 && (
            <div className="mt-5 border-t border-slate-100 pt-3">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                Allowlisted Analytics Tools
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
        </aside>

        <section className="flex min-h-[460px] flex-col rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-3">
          <div className="flex-1 space-y-3 overflow-y-auto p-5">
            {messages.length === 0 ? (
              <div className="space-y-4">
                <EmptyState
                  title="SupplyChainIQ Copilot (Foundation Ready)"
                  description="Prompts are persisted with allowlisted backend analytics context. Live LLM synthesis turns on once Amazon Bedrock is wired in Phase 6."
                />
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => setPrompt(q)}
                      className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[80%] rounded-xl px-4 py-2.5 text-xs ${
                      m.role === 'user'
                        ? 'bg-slate-900 text-white'
                        : 'border border-slate-200 bg-slate-50 text-slate-800'
                    }`}
                  >
                    <div className="mb-1 flex items-center gap-1.5 text-[10px] opacity-70">
                      <Bot className="h-3 w-3" />
                      <span>{m.role}</span> · <span>{formatDateTime(m.created_at)}</span>
                    </div>
                    <p>{m.content}</p>
                  </div>
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleSend} className="flex gap-2 border-t border-slate-200 p-4">
            <input
              type="text"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Ask about delivery delays, category demand, or sellers..."
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
            />
            <button
              type="submit"
              disabled={sending || !prompt.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-700 disabled:opacity-50"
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
