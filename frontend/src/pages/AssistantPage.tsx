import React, { useState } from 'react';
import { Send, Sparkles } from 'lucide-react';
import { api, ApiError } from '../services/api';
import { useWorkspace, type ChatMessageItem } from '../context/WorkspaceContext';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';

const SAMPLE_PROMPTS = [
  'How should I read CGHS procedure rates?',
  'List empaneled public hospitals in Bhopal',
  'What is the PMBI MRP for Paracetamol 500mg?',
];

export const AssistantPage: React.FC = () => {
  const { chatHistory, setChatHistory } = useWorkspace();
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (trimmed.length < 2 || sending) return;

    const userMsg: ChatMessageItem = {
      id: `u_${Date.now()}`,
      role: 'user',
      text: trimmed,
      timestamp: new Date().toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
      }),
    };

    setChatHistory((prev) => [...prev, userMsg]);
    setInput('');
    setSending(true);

    try {
      const res = await api.chatAssistant({ message: trimmed, language: 'en' });
      const botMsg: ChatMessageItem = {
        id: `a_${Date.now()}`,
        role: 'assistant',
        text: res.assistant_message,
        timestamp: new Date().toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
        }),
        response: res,
      };
      setChatHistory((prev) => [...prev, botMsg]);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? `[${err.code}] ${err.message}${
              err.retryAfterSeconds
                ? ` (Retry after ${err.retryAfterSeconds}s)`
                : ''
            }`
          : 'Unable to reach the AI assistant right now.';
      const errMsg: ChatMessageItem = {
        id: `e_${Date.now()}`,
        role: 'assistant',
        text: message,
        timestamp: new Date().toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
        }),
        error: message,
      };
      setChatHistory((prev) => [...prev, errMsg]);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="DATABASE-GROUNDED NAVIGATION"
        title="Care assistant"
        description="Stateless AI assistant grounded strictly in ArogyaOne PostgreSQL records via POST /api/v1/assistant/chat. Never diagnoses or prescribes."
        badge={<Badge tone="teal">Stateless · Grounded</Badge>}
      />

      <div className="max-w-4xl mx-auto bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
        <div className="min-h-[320px] max-h-[480px] overflow-y-auto bg-[#f7fafb] border border-[#edf1f2] rounded-xl p-4 space-y-3">
          <div className="bg-white border border-[#e3ecef] rounded-xl p-3.5 max-w-[85%] text-xs text-[#172b3a]">
            Hello. I can help you look up ArogyaOne hospitals, ABDM
            professionals, diagnostic reference prices, CGHS Bhopal tariffs,
            and PMBI medicines. I do not provide medical diagnosis or treatment
            advice.
          </div>

          {chatHistory.map((msg) => (
            <div
              key={msg.id}
              className={`rounded-xl p-3.5 max-w-[85%] text-xs space-y-2 ${
                msg.role === 'user'
                  ? 'ml-auto bg-[#eaf4fb] border border-[#d0e5ef] text-[#172b3a]'
                  : msg.error
                    ? 'bg-rose-50 border border-rose-200 text-rose-900'
                    : 'bg-white border border-[#e3ecef] text-[#172b3a]'
              }`}
            >
              <div className="whitespace-pre-wrap leading-relaxed">
                {msg.text}
              </div>

              {msg.response && (
                <div className="pt-2 border-t border-[#edf1f2] space-y-2 text-[11px]">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone="blue">{msg.response.request_status}</Badge>
                    {msg.response.provider_metadata?.model_used && (
                      <Badge tone="teal">
                        Model: {msg.response.provider_metadata.model_used}
                      </Badge>
                    )}
                    {msg.response.sources.map((s) => (
                      <Badge key={s.source_id}>{s.source_id}</Badge>
                    ))}
                  </div>

                  {msg.response.pricing_scopes.length > 0 && (
                    <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-lg p-2.5 space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-bold text-[#172b3a]">
                          Pricing scope:
                        </span>
                        {msg.response.pricing_scopes.map((scope) => (
                          <Badge key={scope} tone="teal">
                            {scope}
                          </Badge>
                        ))}
                      </div>
                      <p className="text-[10px] text-[#4f6872] m-0">
                        Reference rates and MRPs only — not confirmed
                        hospital-specific patient bills.
                      </p>
                    </div>
                  )}

                  {msg.response.referenced_records.length > 0 && (
                    <div className="bg-[#f9fbfc] border border-[#e1e9ec] rounded-lg p-2.5 space-y-1.5">
                      <span className="font-bold text-[#172b3a] block">
                        Referenced records (
                        {msg.response.referenced_records.length})
                      </span>
                      <ul className="m-0 pl-0 list-none space-y-1.5">
                        {msg.response.referenced_records.map((rec) => (
                          <li
                            key={`${rec.entity_type}-${rec.entity_id}`}
                            className="border-b border-[#edf1f2] last:border-0 pb-1.5 last:pb-0"
                          >
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge tone="blue" className="uppercase text-[9px]">
                                {rec.entity_type}
                              </Badge>
                              <b className="text-[#172b3a]">{rec.label}</b>
                              <span className="font-mono text-[10px] text-[#75858c]">
                                ({rec.entity_id})
                              </span>
                            </div>
                            {(rec.source_id || rec.pricing_scope) && (
                              <div className="text-[10px] text-[#75858c] mt-0.5">
                                {rec.source_name ?? rec.source_id}
                                {rec.pricing_scope
                                  ? ` · ${rec.pricing_scope}`
                                  : ''}
                              </div>
                            )}
                            {rec.notes.length > 0 && (
                              <div className="text-[10px] text-[#4f6872] mt-0.5">
                                {rec.notes.join(' · ')}
                              </div>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {msg.response.tool_operations.length > 0 && (
                    <details className="text-[10px] text-[#4f6872]">
                      <summary className="cursor-pointer font-semibold text-[#1673b9] hover:underline">
                        Database lookups ({msg.response.tool_operations.length})
                      </summary>
                      <ul className="mt-1.5 mb-0 pl-4 space-y-0.5">
                        {msg.response.tool_operations.map((op, idx) => (
                          <li key={`${op.tool_name}-${idx}`}>
                            <span className="font-mono text-[#172b3a]">
                              {op.tool_name}
                            </span>{' '}
                            · {op.result_count}{' '}
                            {op.result_count === 1 ? 'record' : 'records'} (
                            {op.status})
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}

                  {msg.response.unavailable_data_notices.length > 0 && (
                    <div className="bg-amber-50 border border-amber-200 rounded-lg p-2 text-amber-900">
                      {msg.response.unavailable_data_notices.join(' ')}
                    </div>
                  )}

                  <p className="text-[10px] text-[#75858c] m-0">
                    {msg.response.disclaimer}
                  </p>
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="bg-white border border-[#e3ecef] rounded-xl p-3.5 max-w-[60%] text-xs text-[#75858c] flex items-center gap-2">
              <Sparkles className="w-3.5 h-3.5 text-[#10a6a3] animate-spin" />
              Querying grounded database records…
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              disabled={sending}
              onClick={() => void sendMessage(p)}
              className="rounded-lg border border-[#dae5e8] bg-[#f9fbfc] hover:border-[#10a6a3] px-3 py-1.5 text-[11px] font-semibold text-[#4f6872] transition cursor-pointer"
            >
              {p}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="flex gap-2.5">
          <input
            type="text"
            value={input}
            maxLength={1000}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about directories, CGHS tariffs, or PMBI medicines…"
            className="flex-1 border border-[#dae5e8] rounded-lg px-3.5 py-2.5 text-xs text-[#172b3a] bg-white"
          />
          <button
            type="submit"
            disabled={sending || input.trim().length < 2}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] disabled:opacity-45 text-white px-4 py-2.5 text-xs font-bold transition cursor-pointer"
          >
            Send <Send className="w-3.5 h-3.5" />
          </button>
        </form>

        <p className="text-[11px] text-[#75858c] m-0">
          Avoid entering personal health details. For emergencies in India, call
          112.
        </p>
      </div>
    </div>
  );
};
