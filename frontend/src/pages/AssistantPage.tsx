import React, { useEffect, useRef, useState } from 'react';
import {
  MessageSquarePlus,
  MessageSquare,
  Trash2,
  Send,
  Square,
  Paperclip,
  ImagePlus,
  Copy,
  Check,
  RefreshCw,
  PanelLeftOpen,
  PanelLeftClose,
  PanelRightOpen,
  FlaskConical,
  X,
  Sparkles,
} from 'lucide-react';
import { ChatMessage, ConversationSummary, MaterialDetail, ScientificPayload } from '../types/crystalgpt';
import {
  deleteConversation,
  getConversation,
  listConversations,
  streamChatMessage,
} from '../services/crystalgptApi';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { ScientificInspector } from '../components/ScientificInspector';

interface AssistantPageProps {
  initialConversationId?: string | null;
  initialPrompt?: string | null;
  onClearInitialPrompt?: () => void;
}

const STARTERS = [
  'Analyze TiO2 and compare Rutile vs Anatase polymorphs.',
  'Compare Si, GaAs, GaN, and SiC for power electronics.',
  'Predict the band gap, formation energy, and stability of Li7La3Zr2O12.',
  'Explain the crystal structure and Li-ion diffusion of LiFePO4.',
];

export const AssistantPage: React.FC<AssistantPageProps> = ({
  initialConversationId = null,
  initialPrompt = null,
  onClearInitialPrompt,
}) => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(initialConversationId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activePayload, setActivePayload] = useState<ScientificPayload | null>(null);
  const [activeNarrative, setActiveNarrative] = useState('');

  const [input, setInput] = useState('');
  const [preferPro, setPreferPro] = useState(false);
  const [attachedImages, setAttachedImages] = useState<File[]>([]);
  const [attachedDataFile, setAttachedDataFile] = useState<File | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const refreshConversations = async () => {
    try {
      setConversations(await listConversations());
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    refreshConversations();
    if (initialConversationId) {
      loadConv(initialConversationId);
    }
  }, [initialConversationId]);

  useEffect(() => {
    if (initialPrompt && !isStreaming) {
      const p = initialPrompt;
      onClearInitialPrompt?.();
      sendMessage(p);
    }
  }, [initialPrompt]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isStreaming]);

  const loadConv = async (id: string) => {
    try {
      const conv = await getConversation(id);
      setActiveConvId(conv.id);
      setMessages(conv.messages || []);
      const lastP = [...(conv.messages || [])].reverse().find((m) => m.scientific_payload);
      if (lastP?.scientific_payload) {
        setActivePayload(lastP.scientific_payload);
        setActiveNarrative(lastP.content);
        setInspectorOpen(true);
      } else {
        setActivePayload(null);
      }
    } catch {
      // ignore
    }
  };

  const handleNewChat = () => {
    abortRef.current?.abort();
    setActiveConvId(null);
    setMessages([]);
    setActivePayload(null);
    setActiveNarrative('');
    setInspectorOpen(false);
  };

  const sendMessage = async (override?: string) => {
    const text = (override ?? input).trim();
    if (!text && attachedImages.length === 0 && !attachedDataFile) return;
    if (isStreaming) return;

    const imgs = [...attachedImages];
    const df = attachedDataFile;
    const uMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: text || (imgs.length ? 'Analyze uploaded image(s).' : `Analyze ${df?.name}`),
      attachments: [
        ...imgs.map((f) => ({ filename: f.name, type: 'image', previewUrl: URL.createObjectURL(f) })),
        ...(df ? [{ filename: df.name, type: df.name.endsWith('.cif') ? 'cif' : 'xrd' }] : []),
      ],
    };

    const aId = `a-${Date.now()}`;
    setMessages((prev) => [...prev, uMsg, { id: aId, role: 'assistant', content: '', isStreaming: true }]);
    if (!override) setInput('');
    setAttachedImages([]);
    setAttachedDataFile(null);
    setIsStreaming(true);

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    let acc = '';

    try {
      await streamChatMessage(
        {
          message: uMsg.content,
          conversationId: activeConvId,
          preferPro,
          images: imgs,
          dataFile: df,
          signal: ctrl.signal,
        },
        {
          onConversation: (cid) => setActiveConvId(cid),
          onScientificPayload: (payload, followUps) => {
            setActivePayload(payload);
            if (payload?.material || payload?.xrd || payload?.comparison) setInspectorOpen(true);
            setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, scientific_payload: payload, follow_ups: followUps } : m)));
          },
          onChunk: (chunk) => {
            acc += chunk;
            setActiveNarrative(acc);
            setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, content: acc } : m)));
          },
          onDone: (meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aId
                  ? { ...m, isStreaming: false, model_used: meta.model_used, tokens_used: meta.tokens_used, follow_ups: meta.follow_ups || m.follow_ups }
                  : m
              )
            );
            refreshConversations();
          },
          onError: (err) => {
            setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, isStreaming: false, content: acc || `Error: ${err}` } : m)));
          },
        }
      );
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, isStreaming: false, content: acc || 'Request failed.' } : m)));
      }
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
    }
  };

  return (
    <div className="flex h-[calc(100vh-4rem)] w-full overflow-hidden bg-[#050509]">
      {/* Conversation History Sidebar */}
      {sidebarOpen && (
        <aside className="hidden sm:flex w-64 flex-col border-r border-[#D5A54A]/15 bg-[#0B0A0C] p-3 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-[0.18em] text-[#D5A54A]">Sessions</span>
            <button onClick={() => setSidebarOpen(false)} className="p-1 text-[#A6A1A0] hover:text-[#F6F2EA]">
              <PanelLeftClose className="w-4 h-4" />
            </button>
          </div>
          <button onClick={handleNewChat} className="w-full py-2 px-3 rounded-xl gold-glow-btn text-xs font-bold flex items-center justify-center gap-1.5">
            <MessageSquarePlus className="w-4 h-4" />
            <span>New Chat</span>
          </button>
          <div className="flex-1 overflow-y-auto space-y-1">
            {conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => loadConv(c.id)}
                className={`group flex items-center justify-between gap-1 px-2.5 py-2 rounded-xl text-xs cursor-pointer transition ${
                  c.id === activeConvId
                    ? 'bg-[#D5A54A]/15 text-[#F5D08A] border border-[#D5A54A]/35'
                    : 'text-[#A6A1A0] hover:bg-white/5 hover:text-[#F6F2EA]'
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <MessageSquare className="w-3.5 h-3.5 flex-shrink-0" />
                  <span className="truncate">{c.title}</span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteConversation(c.id).then(() => {
                      if (c.id === activeConvId) handleNewChat();
                      refreshConversations();
                    });
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 hover:text-rose-400"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        </aside>
      )}

      {/* Chat Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Toolbar */}
        <div className="px-4 py-2 border-b border-[#D5A54A]/15 flex items-center justify-between bg-[#0B0A0C]/70">
          <div className="flex items-center gap-2">
            {!sidebarOpen && (
              <button onClick={() => setSidebarOpen(true)} className="p-1.5 rounded-lg hover:bg-white/5 text-[#A6A1A0]">
                <PanelLeftOpen className="w-4 h-4" />
              </button>
            )}
            <span className="text-xs font-semibold text-[#F6F2EA]">CrystalGPT Multimodal Assistant</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPreferPro((v) => !v)}
              className={`px-2.5 py-1 rounded-full text-[11px] border ${
                preferPro ? 'border-[#F3A340] bg-[#D5A54A]/15 text-[#F5D08A]' : 'border-[#D5A54A]/25 text-[#A6A1A0]'
              }`}
            >
              {preferPro ? 'Deep Reasoning' : 'Standard Mode'}
            </button>
            {activePayload && (
              <button
                onClick={() => setInspectorOpen((v) => !v)}
                className="px-2.5 py-1 rounded-full text-[11px] border border-[#D5A54A]/40 bg-[#111015] text-[#F5D08A] flex items-center gap-1"
              >
                <PanelRightOpen className="w-3.5 h-3.5" />
                <span>{inspectorOpen ? 'Hide 3D' : '3D & Props'}</span>
              </button>
            )}
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 md:px-8 py-6">
          <div className="max-w-3xl mx-auto space-y-6">
            {messages.length === 0 ? (
              <div className="py-8 text-center space-y-6">
                <div className="w-12 h-12 mx-auto rounded-2xl border border-[#D5A54A]/50 bg-[#111015] flex items-center justify-center text-[#F3A340]">
                  <Sparkles className="w-6 h-6" />
                </div>
                <div>
                  <h2 className="text-2xl font-bold text-[#F6F2EA]">Hello! I&apos;m CrystalGPT.</h2>
                  <p className="font-serif italic text-lg text-[#A6A1A0] mt-1">
                    What crystalline material would you like to explore today?
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-left">
                  {STARTERS.map((s, i) => (
                    <button
                      key={i}
                      onClick={() => sendMessage(s)}
                      className="p-3.5 rounded-2xl obsidian-glass text-xs text-[#F6F2EA] hover:text-[#F5D08A] text-left transition"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, idx) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  {m.role === 'user' ? (
                    <div className="max-w-[82%] rounded-2xl px-4 py-3 bg-[#D5A54A] text-[#050509] text-sm font-medium space-y-2">
                      {m.attachments && m.attachments.length > 0 && (
                        <div className="flex flex-wrap gap-2">
                          {m.attachments.map((a, i) =>
                            a.previewUrl ? (
                              <img key={i} src={a.previewUrl} alt={a.filename} className="h-20 rounded-lg object-cover" />
                            ) : (
                              <span key={i} className="px-2 py-0.5 rounded bg-black/15 text-xs font-mono">{a.filename}</span>
                            )
                          )}
                        </div>
                      )}
                      <p className="whitespace-pre-wrap">{m.content}</p>
                    </div>
                  ) : (
                    <div className="w-full space-y-2">
                      <div className="flex items-start gap-3">
                        <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-[#D5A54A] to-[#F3A340] text-[#050509] flex items-center justify-center font-bold text-xs flex-shrink-0 mt-0.5">
                          C
                        </div>
                        <div className="flex-1 min-w-0 space-y-2">
                          {m.content ? (
                            <MarkdownRenderer content={m.content} />
                          ) : (
                            <div className="text-xs text-[#D5A54A] animate-pulse py-2">
                              CrystalGPT is thinking...
                            </div>
                          )}

                          {!m.isStreaming && m.content && (
                            <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px] text-[#A6A1A0]">
                              <button
                                onClick={() => {
                                  navigator.clipboard.writeText(m.content);
                                  setCopiedId(m.id);
                                  setTimeout(() => setCopiedId(null), 1500);
                                }}
                                className="px-2 py-1 rounded hover:bg-white/5 flex items-center gap-1"
                              >
                                {copiedId === m.id ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                                <span>{copiedId === m.id ? 'Copied' : 'Copy'}</span>
                              </button>
                              {idx === messages.length - 1 && (
                                <button
                                  onClick={() => {
                                    const lastU = [...messages].reverse().find((x) => x.role === 'user');
                                    if (lastU) sendMessage(lastU.content);
                                  }}
                                  className="px-2 py-1 rounded hover:bg-white/5 flex items-center gap-1"
                                >
                                  <RefreshCw className="w-3 h-3" />
                                  <span>Regenerate</span>
                                </button>
                              )}
                              {m.scientific_payload && (m.scientific_payload.material || m.scientific_payload.xrd || m.scientific_payload.comparison) && (
                                <button
                                  onClick={() => {
                                    setActivePayload(m.scientific_payload!);
                                    setActiveNarrative(m.content);
                                    setInspectorOpen(true);
                                  }}
                                  className="px-2.5 py-1 rounded bg-[#D5A54A]/15 text-[#F5D08A] border border-[#D5A54A]/35 flex items-center gap-1"
                                >
                                  <FlaskConical className="w-3 h-3" />
                                  <span>Inspect 3D & Properties</span>
                                </button>
                              )}
                            </div>
                          )}

                          {!m.isStreaming && m.follow_ups && idx === messages.length - 1 && (
                            <div className="flex flex-wrap gap-1.5 pt-2">
                              {m.follow_ups.map((fu, i) => (
                                <button
                                  key={i}
                                  onClick={() => sendMessage(fu)}
                                  className="px-3 py-1 rounded-full text-[11px] bg-[#111015] border border-[#D5A54A]/25 hover:border-[#F3A340] text-[#F5D08A] transition text-left"
                                >
                                  {fu}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </div>
        </div>

        {/* Composer */}
        <div className="px-4 md:px-8 pb-4 pt-2 border-t border-[#D5A54A]/15 bg-[#050509]">
          <div className="max-w-3xl mx-auto rounded-2xl gold-pill-input p-2.5 space-y-2">
            {(attachedImages.length > 0 || attachedDataFile) && (
              <div className="flex flex-wrap gap-2 px-1">
                {attachedImages.map((im, i) => (
                  <div key={i} className="relative">
                    <img src={URL.createObjectURL(im)} alt={im.name} className="h-12 w-12 rounded-lg object-cover border border-[#D5A54A]/40" />
                    <button
                      onClick={() => setAttachedImages((prev) => prev.filter((_, idx) => idx !== i))}
                      className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-500 text-white flex items-center justify-center text-[10px]"
                    >
                      <X className="w-2.5 h-2.5" />
                    </button>
                  </div>
                ))}
                {attachedDataFile && (
                  <span className="px-2 py-1 rounded bg-[#D5A54A]/15 text-xs font-mono text-[#F5D08A] flex items-center gap-1.5">
                    {attachedDataFile.name}
                    <button onClick={() => setAttachedDataFile(null)}>×</button>
                  </span>
                )}
              </div>
            )}

            <div className="flex items-end gap-2">
              <label className="p-2 rounded-xl hover:bg-white/5 cursor-pointer text-[#A6A1A0] hover:text-[#F5D08A]" title="Upload image(s)">
                <ImagePlus className="w-4 h-4" />
                <input
                  type="file"
                  accept="image/*"
                  multiple
                  className="hidden"
                  onChange={(e) => {
                    const fs = Array.from(e.target.files || []);
                    setAttachedImages((prev) => [...prev, ...fs].slice(0, 5));
                    e.target.value = '';
                  }}
                />
              </label>

              <label className="p-2 rounded-xl hover:bg-white/5 cursor-pointer text-[#A6A1A0] hover:text-[#F5D08A]" title="Attach XRD (.csv/.xy) or Crystal (.cif)">
                <Paperclip className="w-4 h-4" />
                <input
                  type="file"
                  accept=".csv,.xy,.txt,.dat,.cif"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) setAttachedDataFile(f);
                    e.target.value = '';
                  }}
                />
              </label>

              <textarea
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    sendMessage();
                  }
                }}
                placeholder="Ask CrystalGPT about any formula, crystal structure, comparison, or attach an image..."
                className="flex-1 resize-none bg-transparent text-sm py-2 px-1 outline-none text-[#F6F2EA] placeholder:text-[#A6A1A0]"
              />

              {isStreaming ? (
                <button onClick={() => abortRef.current?.abort()} className="p-2.5 rounded-xl bg-rose-600 text-white">
                  <Square className="w-4 h-4" />
                </button>
              ) : (
                <button onClick={() => sendMessage()} className="p-2.5 rounded-xl gold-glow-btn font-bold">
                  <Send className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Right Scientific Inspector */}
      {inspectorOpen && (
        <div className="w-full md:w-[440px] lg:w-[480px] flex-shrink-0 h-full">
          <ScientificInspector
            payload={activePayload}
            activeNarrative={activeNarrative}
            darkMode={true}
            onSelectMaterial={(m: MaterialDetail) => setActivePayload((p) => ({ ...(p || {}), material: m }))}
            onClose={() => setInspectorOpen(false)}
          />
        </div>
      )}
    </div>
  );
};
