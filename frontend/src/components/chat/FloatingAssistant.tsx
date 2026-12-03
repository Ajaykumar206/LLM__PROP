import React, { useEffect, useRef, useState } from 'react';
import { Sparkles, X, Send, ImagePlus, Paperclip, Maximize2, Square } from 'lucide-react';
import { ChatMessage } from '../../types/crystalgpt';
import { streamChatMessage } from '../../services/crystalgptApi';
import { MarkdownRenderer } from '../MarkdownRenderer';

interface FloatingAssistantProps {
  isOpen: boolean;
  onToggle: (open: boolean) => void;
  onExpandToFullAssistant: (convId: string | null) => void;
  onInspectMaterialFormula?: (formula: string) => void;
}

const SUGGESTED_QUESTIONS = [
  'Analyze SiO2',
  'Predict the properties of LiFePO4',
  'Explain crystal structures',
  'Compare GaAs and GaN',
  'Explain atomic bonding in TiO2',
];

export const FloatingAssistant: React.FC<FloatingAssistantProps> = ({
  isOpen,
  onToggle,
  onExpandToFullAssistant,
}) => {
  const [convId, setConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: "Hello! I'm **CrystalGPT**. What material would you like to explore today?",
      follow_ups: SUGGESTED_QUESTIONS,
    },
  ]);
  const [input, setInput] = useState('');
  const [images, setImages] = useState<File[]>([]);
  const [dataFile, setDataFile] = useState<File | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isOpen]);

  const send = async (override?: string) => {
    const txt = (override ?? input).trim();
    if (!txt && images.length === 0 && !dataFile) return;
    if (isStreaming) return;

    const imgs = [...images];
    const df = dataFile;
    const uMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: txt || 'Analyze attached scientific file(s).',
      attachments: imgs.map((f) => ({ filename: f.name, type: 'image', previewUrl: URL.createObjectURL(f) })),
    };
    const aId = `a-${Date.now()}`;
    setMessages((prev) => [...prev, uMsg, { id: aId, role: 'assistant', content: '', isStreaming: true }]);
    if (!override) setInput('');
    setImages([]);
    setDataFile(null);
    setIsStreaming(true);

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    let acc = '';
    try {
      await streamChatMessage(
        { message: uMsg.content, conversationId: convId, images: imgs, dataFile: df, signal: ctrl.signal },
        {
          onConversation: (cid) => setConvId(cid),
          onScientificPayload: (payload, followUps) => {
            setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, scientific_payload: payload, follow_ups: followUps } : m)));
          },
          onChunk: (chunk) => {
            acc += chunk;
            setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, content: acc } : m)));
          },
          onDone: (meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === aId ? { ...m, isStreaming: false, model_used: meta.model_used, follow_ups: meta.follow_ups || m.follow_ups } : m
              )
            );
          },
          onError: (err) => {
            setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, isStreaming: false, content: acc || `Error: ${err}` } : m)));
          },
        }
      );
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        setMessages((prev) => prev.map((m) => (m.id === aId ? { ...m, isStreaming: false, content: acc || 'Connection error.' } : m)));
      }
    } finally {
      setIsStreaming(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {!isOpen ? (
        <button
          onClick={() => onToggle(true)}
          className="group flex items-center gap-2.5 px-5 py-3 rounded-full bg-[#111015]/95 border border-[#D5A54A]/60 hover:border-[#F3A340] text-[#F6F2EA] shadow-[0_0_30px_rgba(213,165,74,0.28)] hover:shadow-[0_0_40px_rgba(243,163,64,0.45)] transition-all duration-300"
        >
          <Sparkles className="w-4 h-4 text-[#F3A340] group-hover:rotate-12 transition" />
          <span className="text-xs font-semibold tracking-wide">Ask CrystalGPT</span>
        </button>
      ) : (
        <div className="w-[calc(100vw-2rem)] sm:w-[410px] h-[560px] max-h-[82vh] rounded-2xl obsidian-glass flex flex-col overflow-hidden shadow-2xl">
          {/* Header */}
          <div className="px-4 py-3 border-b border-[#D5A54A]/20 flex items-center justify-between bg-[#0B0A0C]/90">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-[#D5A54A] to-[#F3A340] text-[#050509] flex items-center justify-center font-bold text-xs">
                C
              </div>
              <div>
                <div className="text-xs font-bold text-[#F6F2EA]">CrystalGPT</div>
                <div className="text-[10px] text-[#A6A1A0]">Your materials intelligence assistant.</div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={() => {
                  onToggle(false);
                  onExpandToFullAssistant(convId);
                }}
                className="p-1.5 rounded-lg hover:bg-white/5 text-[#A6A1A0] hover:text-[#F5D08A]"
                title="Expand to full workspace"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => onToggle(false)}
                className="p-1.5 rounded-lg hover:bg-white/5 text-[#A6A1A0] hover:text-[#F6F2EA]"
                title="Minimize"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-4">
            {messages.map((m, idx) => (
              <div key={m.id} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                <div
                  className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 text-xs ${
                    m.role === 'user'
                      ? 'bg-[#D5A54A] text-[#050509] font-medium'
                      : 'bg-[#18161E]/80 border border-[#D5A54A]/20 text-[#F6F2EA]'
                  }`}
                >
                  {m.role === 'user' ? (
                    <div className="space-y-1.5">
                      {m.attachments?.map((a, i) =>
                        a.previewUrl ? <img key={i} src={a.previewUrl} alt={a.filename} className="h-16 rounded-lg object-cover" /> : null
                      )}
                      <p>{m.content}</p>
                    </div>
                  ) : m.content ? (
                    <MarkdownRenderer content={m.content} />
                  ) : (
                    <span className="text-[#D5A54A] animate-pulse">CrystalGPT is thinking...</span>
                  )}
                </div>

                {m.role === 'assistant' && !m.isStreaming && m.follow_ups && idx === messages.length - 1 && (
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {m.follow_ups.slice(0, 4).map((q, i) => (
                      <button
                        key={i}
                        onClick={() => send(q)}
                        className="px-2.5 py-1 rounded-full text-[10px] border border-[#D5A54A]/30 bg-[#111015] hover:border-[#F3A340] text-[#F5D08A] transition text-left"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
            <div ref={endRef} />
          </div>

          {/* Composer */}
          <div className="p-2.5 border-t border-[#D5A54A]/20 bg-[#0B0A0C]/90 space-y-2">
            {(images.length > 0 || dataFile) && (
              <div className="flex flex-wrap gap-1.5">
                {images.map((im, i) => (
                  <span key={i} className="px-2 py-0.5 rounded bg-[#D5A54A]/15 text-[10px] text-[#F5D08A] flex items-center gap-1">
                    {im.name}
                    <button onClick={() => setImages((prev) => prev.filter((_, idx) => idx !== i))}>×</button>
                  </span>
                ))}
                {dataFile && (
                  <span className="px-2 py-0.5 rounded bg-[#D5A54A]/15 text-[10px] text-[#F5D08A] flex items-center gap-1">
                    {dataFile.name}
                    <button onClick={() => setDataFile(null)}>×</button>
                  </span>
                )}
              </div>
            )}

            <div className="flex items-center gap-1.5">
              <label className="p-2 rounded-lg hover:bg-white/5 cursor-pointer text-[#A6A1A0] hover:text-[#F5D08A]" title="Upload scientific image">
                <ImagePlus className="w-4 h-4" />
                <input
                  type="file"
                  accept="image/*"
                  multiple
                  className="hidden"
                  onChange={(e) => {
                    const fs = Array.from(e.target.files || []);
                    setImages((prev) => [...prev, ...fs].slice(0, 4));
                    e.target.value = '';
                  }}
                />
              </label>

              <label className="p-2 rounded-lg hover:bg-white/5 cursor-pointer text-[#A6A1A0] hover:text-[#F5D08A]" title="Attach CIF or XRD CSV">
                <Paperclip className="w-4 h-4" />
                <input
                  type="file"
                  accept=".cif,.csv,.xy,.txt"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) setDataFile(f);
                    e.target.value = '';
                  }}
                />
              </label>

              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && send()}
                placeholder="Ask about any crystal or formula..."
                className="flex-1 bg-transparent text-xs text-[#F6F2EA] placeholder:text-[#A6A1A0] outline-none px-1"
              />

              {isStreaming ? (
                <button onClick={() => abortRef.current?.abort()} className="p-2 rounded-lg bg-rose-600 text-white">
                  <Square className="w-3.5 h-3.5" />
                </button>
              ) : (
                <button
                  onClick={() => send()}
                  className="p-2 rounded-lg gold-glow-btn font-semibold"
                  title="Send"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
