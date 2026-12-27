import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Mic,
  MicOff,
  Send,
  ShoppingBag,
  Sparkles,
  Volume2,
  VolumeX,
  Wrench,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api, streamGenieChat } from '../services/api';
import { CartPanel } from '../components/CartPanel';
import type { ChatMessage, ToolTrace } from '../types';

const SUGGESTIONS = [
  'Find spicy vegetarian food under ₹300 that arrives in 30 minutes.',
  'Order Jain food without peanuts.',
  'Kuch tasty aur spicy veg dinner dikhao under ₹350.',
  'Show my previous orders.',
];

// XSS-safe inline Markdown renderer for **bold** and `code` spans.
const renderFormattedText = (text: string): React.ReactNode[] => {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-bold text-ink">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={idx} className="rounded bg-orange-100/80 px-1 py-0.5 font-mono text-[12px] text-brand-700">
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
};

export const GenieChatPage: React.FC = () => {
  const { user, cart, setCart, latestOrderUpdate } = useAuth();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [geminiConfigured, setGeminiConfigured] = useState<boolean | null>(null);
  const [mobileTab, setMobileTab] = useState<'chat' | 'cart'>('chat');
  const [expandedTraces, setExpandedTraces] = useState<Record<string, boolean>>({});
  const [language, setLanguage] = useState<'en' | 'hinglish'>('en');
  const [voiceOutput, setVoiceOutput] = useState(false);
  const [listening, setListening] = useState(false);

  const bottomRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);
  const lastOrderStatusRef = useRef<string>('');

  useEffect(() => {
    api.agentStatus().then((s) => setGeminiConfigured(s.gemini_configured)).catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streaming]);

  // G3: Push live order status updates straight into the chat
  useEffect(() => {
    if (!latestOrderUpdate) return;
    const key = `${latestOrderUpdate.order_id}:${latestOrderUpdate.status}`;
    if (lastOrderStatusRef.current === key) return;
    lastOrderStatusRef.current = key;
    setMessages((prev) => [
      ...prev,
      {
        id: `live_${Date.now()}`,
        role: 'system',
        content: `Live Order Update: ${latestOrderUpdate.order_id} (${latestOrderUpdate.restaurant_name}) is now ${latestOrderUpdate.status.replace(/_/g, ' ')}.`,
        tool_traces: [],
        order: latestOrderUpdate,
      },
    ]);
  }, [latestOrderUpdate]);

  const speak = (text: string) => {
    if (!voiceOutput || !('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text.replace(/[*_`#]/g, '').slice(0, 400));
      utter.lang = 'en-IN';
      window.speechSynthesis.speak(utter);
    } catch {
      // ignore
    }
  };

  const toggleVoiceInput = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Speech recognition is not supported in this browser. Try Chrome or Edge.');
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const rec = new SpeechRecognition();
    rec.lang = language === 'hinglish' ? 'hi-IN' : 'en-IN';
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (e: any) => {
      const transcript = e.results?.[0]?.[0]?.transcript;
      if (transcript) setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
    };
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
    setListening(true);
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || streaming) return;
    if (!textOverride) setInput('');

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      content: text,
      tool_traces: [],
    };
    const asstId = `a_${Date.now()}`;
    const asstMsg: ChatMessage = {
      id: asstId,
      role: 'assistant',
      content: '',
      tool_traces: [],
    };

    setMessages((prev) => [...prev, userMsg, asstMsg]);
    setStreaming(true);
    let collectedText = '';

    try {
      await streamGenieChat(text, sessionId, language, (evt) => {
        if (evt.event === 'session' && evt.data.session_id) {
          setSessionId(evt.data.session_id);
        } else if (evt.event === 'text_delta') {
          collectedText += evt.data.text || '';
          setMessages((prev) =>
            prev.map((m) => (m.id === asstId ? { ...m, content: collectedText } : m))
          );
        } else if (evt.event === 'tool_start') {
          const trace: ToolTrace = {
            id: evt.data.id,
            tool: evt.data.tool,
            args: evt.data.args || {},
            status: 'running',
          };
          setMessages((prev) =>
            prev.map((m) => (m.id === asstId ? { ...m, tool_traces: [...m.tool_traces, trace] } : m))
          );
        } else if (evt.event === 'tool_end') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === asstId
                ? {
                    ...m,
                    tool_traces: m.tool_traces.map((t) =>
                      t.id === evt.data.id ? { ...t, ...evt.data } : t
                    ),
                  }
                : m
            )
          );
        } else if (evt.event === 'cart_update') {
          setCart(evt.data);
        } else if (evt.event === 'confirmation_required') {
          setMessages((prev) =>
            prev.map((m) => (m.id === asstId ? { ...m, preview: evt.data } : m))
          );
        } else if (evt.event === 'order_placed') {
          setMessages((prev) =>
            prev.map((m) => (m.id === asstId ? { ...m, order: evt.data } : m))
          );
        }
      });
      if (collectedText) speak(collectedText);
    } catch (err: any) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === asstId
            ? { ...m, content: m.content || `Could not reach Genie backend: ${err.message}` }
            : m
        )
      );
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
      {geminiConfigured === false && (
        <div className="mb-4 flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <strong>GEMINI_API_KEY is not set in backend/.env yet.</strong> Add your Gemini API key to enable live AI chat responses.
            All restaurants, menus, cart guardrails, orders, live SSE tracking, and the <code>/mcp</code> server work right now!
          </div>
        </div>
      )}

      {/* Mobile tab toggle */}
      <div className="mb-3 flex gap-2 lg:hidden">
        <button
          onClick={() => setMobileTab('chat')}
          className={`flex-1 rounded-xl py-2 text-xs font-bold ${mobileTab === 'chat' ? 'bg-brand-500 text-white' : 'bg-white text-stone-700 border border-orange-200'}`}
        >
          Genie Chat
        </button>
        <button
          onClick={() => setMobileTab('cart')}
          className={`flex-1 rounded-xl py-2 text-xs font-bold inline-flex items-center justify-center gap-1.5 ${mobileTab === 'cart' ? 'bg-brand-500 text-white' : 'bg-white text-stone-700 border border-orange-200'}`}
        >
          <ShoppingBag className="h-3.5 w-3.5" />
          Cart ({cart?.item_count ?? 0})
        </button>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left/Main Chat Panel */}
        <section className={`${mobileTab === 'chat' ? 'flex' : 'hidden'} card h-[calc(100vh-140px)] min-h-[540px] flex-col overflow-hidden lg:col-span-8 lg:flex`}>
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-orange-100 bg-white px-4 py-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500 text-white">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h1 className="text-sm font-extrabold text-ink">Twiggy Genie Assistant</h1>
                <p className="text-[11px] text-stone-500">
                  Connected via real MCP (/mcp) · Profile:{' '}
                  <strong className="uppercase text-emerald-700">{user?.profile.diet}</strong>
                  {user?.profile.allergens.length ? ` · No ${user.profile.allergens.join(', ')}` : ''}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as 'en' | 'hinglish')}
                className="rounded-lg border border-orange-200 bg-cream px-2 py-1 text-[11px] font-bold text-ink"
              >
                <option value="en">English</option>
                <option value="hinglish">Hinglish</option>
              </select>
              <button
                onClick={() => setVoiceOutput((v) => !v)}
                title={voiceOutput ? 'Mute voice replies' : 'Speak replies aloud'}
                className={`rounded-lg border p-1.5 ${voiceOutput ? 'border-brand-300 bg-brand-50 text-brand-600' : 'border-orange-200 text-stone-500'}`}
              >
                {voiceOutput ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto px-4 py-5">
            {messages.length === 0 && (
              <div className="mx-auto max-w-lg py-6 text-center">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-500">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h2 className="text-lg font-extrabold text-ink">What are you craving today, {user?.full_name.split(' ')[0]}?</h2>
                <p className="mt-1 text-xs text-stone-500">
                  I search restaurants, check menus, block unsafe allergens, preview totals, and always ask before placing your order.
                </p>
                <div className="mt-5 grid gap-2 sm:grid-cols-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      onClick={() => sendMessage(s)}
                      className="rounded-xl border border-orange-200 bg-cream px-3 py-2.5 text-left text-xs font-semibold text-ink transition hover:border-brand-400 hover:bg-brand-50"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                {m.role === 'system' ? (
                  <div className="flex w-full items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-900">
                    <span>{m.content}</span>
                    {m.order && (
                      <Link to={`/orders/${m.order.order_id}`} className="shrink-0 font-bold text-emerald-700 underline">
                        Track
                      </Link>
                    )}
                  </div>
                ) : m.role === 'user' ? (
                  <div className="max-w-[82%] rounded-2xl rounded-tr-sm bg-brand-500 px-4 py-2.5 text-sm text-white shadow-sm">
                    {m.content}
                  </div>
                ) : (
                  <div className="w-full max-w-[92%] space-y-2">
                    {/* Visible MCP Tool-Call Traces */}
                    {m.tool_traces.length > 0 && (
                      <div className="space-y-1.5">
                        {m.tool_traces.map((tc) => {
                          const exp = expandedTraces[tc.id];
                          return (
                            <div
                              key={tc.id}
                              className={`overflow-hidden rounded-xl border text-xs ${
                                tc.status === 'blocked'
                                  ? 'border-red-200 bg-red-50/70'
                                  : 'border-orange-100 bg-orange-50/60'
                              }`}
                            >
                              <button
                                onClick={() => setExpandedTraces((p) => ({ ...p, [tc.id]: !p[tc.id] }))}
                                className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left"
                              >
                                <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-bold text-ink">
                                  <Wrench className="h-3 w-3 text-brand-500" />
                                  {tc.tool}
                                  {tc.latency_ms !== undefined && (
                                    <span className="font-normal text-stone-400">{tc.latency_ms}ms</span>
                                  )}
                                </span>
                                <span className="inline-flex items-center gap-1.5">
                                  {tc.status === 'running' && <span className="text-[11px] text-brand-600">running...</span>}
                                  {tc.status === 'ok' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />}
                                  {tc.status === 'blocked' && <XCircle className="h-3.5 w-3.5 text-red-600" />}
                                  {exp ? <ChevronDown className="h-3.5 w-3.5 text-stone-400" /> : <ChevronRight className="h-3.5 w-3.5 text-stone-400" />}
                                </span>
                              </button>
                              {(tc.summary || exp) && (
                                <div className="border-t border-orange-100/80 px-3 py-1.5 text-[11px] text-stone-600">
                                  {tc.summary && <p className={tc.status === 'blocked' ? 'font-semibold text-red-700' : ''}>{tc.summary}</p>}
                                  {exp && (
                                    <pre className="mt-1 overflow-x-auto rounded bg-white p-2 font-mono text-[10px] text-stone-700">
                                      {JSON.stringify(tc.args, null, 2)}
                                    </pre>
                                  )}
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {/* Assistant Text */}
                    {(m.content || streaming) && (
                      <div className="whitespace-pre-wrap rounded-2xl rounded-tl-sm border border-orange-100 bg-cream px-4 py-3 text-sm leading-relaxed text-ink">
                        {m.content ? renderFormattedText(m.content) : (
                          <span className="inline-flex items-center gap-1.5 text-xs text-stone-500">
                            <span className="h-2 w-2 animate-pulse rounded-full bg-brand-500" />
                            Thinking with MCP tools...
                          </span>
                        )}
                      </div>
                    )}

                    {/* Inline confirmation button */}
                    {m.preview && (
                      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs">
                        <div>
                          <p className="font-bold text-emerald-900">
                            Preview ready: {m.preview.restaurant_name} · ₹{m.preview.total_amount.toFixed(2)} · ETA {m.preview.eta_minutes}m
                          </p>
                          {m.preview.requires_high_value_confirmation && (
                            <p className="font-semibold text-amber-800">⚠ Above ₹2,000 — requires second explicit confirmation.</p>
                          )}
                        </div>
                        <button
                          onClick={() =>
                            sendMessage(
                              m.preview!.requires_high_value_confirmation
                                ? `Yes, I explicitly re-confirm placing the high-value order of ₹${m.preview!.total_amount.toFixed(2)} with confirmation ID ${m.preview!.confirmation_id}.`
                                : `Yes, please place the order.`
                            )
                          }
                          disabled={streaming}
                          className="btn-primary py-1.5 text-xs"
                        >
                          Yes, Place Order
                        </button>
                      </div>
                    )}

                    {m.order && (
                      <Link
                        to={`/orders/${m.order.order_id}`}
                        className="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2 text-xs font-bold text-white hover:bg-stone-800"
                      >
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                        Track Order {m.order.order_id} ({m.order.status})
                      </Link>
                    )}
                  </div>
                )}
              </div>
            ))}
            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="border-t border-orange-100 bg-white p-3"
          >
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={toggleVoiceInput}
                title="Voice ordering"
                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition ${
                  listening
                    ? 'border-red-400 bg-red-50 text-red-600 animate-pulse'
                    : 'border-orange-200 bg-cream text-stone-600 hover:text-brand-600'
                }`}
              >
                {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <input
                className="input-field flex-1"
                placeholder={language === 'hinglish' ? 'Bolo, kya khana hai? (e.g. spicy veg under 300)' : 'Ask Genie: "spicy veg under ₹300 in 30 mins, no peanuts"'}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={streaming}
              />
              <button type="submit" disabled={streaming || !input.trim()} className="btn-primary h-10 px-4">
                <Send className="h-4 w-4" />
              </button>
            </div>
          </form>
        </section>

        {/* Right Live Cart Panel */}
        <aside className={`${mobileTab === 'cart' ? 'block' : 'hidden'} lg:col-span-4 lg:block`}>
          <div className="lg:sticky lg:top-20">
            <CartPanel />
          </div>
        </aside>
      </div>
    </div>
  );
};
