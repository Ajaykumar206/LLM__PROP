import React from 'react';
import {
  MessageSquarePlus,
  MessageSquare,
  Trash2,
  Box,
  Activity,
  GitCompare,
  ShieldCheck,
  Sun,
  Moon,
  Sparkles,
  PanelLeftClose,
} from 'lucide-react';
import { ConversationSummary } from '../types/crystalgpt';

export type WorkspaceMode = 'chat' | 'crystal' | 'xrd' | 'compare' | 'ml';

interface SidebarProps {
  conversations: ConversationSummary[];
  activeConvId: string | null;
  mode: WorkspaceMode;
  darkMode: boolean;
  health: any;
  onNewChat: () => void;
  onSelectConversation: (id: string) => void;
  onDeleteConversation: (id: string) => void;
  onSelectMode: (mode: WorkspaceMode) => void;
  onToggleTheme: () => void;
  onCollapse?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  conversations,
  activeConvId,
  mode,
  darkMode,
  health,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  onSelectMode,
  onToggleTheme,
  onCollapse,
}) => {
  const navItems: Array<{ id: WorkspaceMode; label: string; icon: any }> = [
    { id: 'chat', label: 'CrystalGPT Assistant', icon: Sparkles },
    { id: 'crystal', label: '3D Crystal Explorer', icon: Box },
    { id: 'xrd', label: 'XRD Pattern Analyzer', icon: Activity },
    { id: 'compare', label: 'Material Compare', icon: GitCompare },
    { id: 'ml', label: 'ML Diagnostics', icon: ShieldCheck },
  ];

  const gemOk = health?.services?.gemini_api?.configured;
  const mpOk = health?.services?.materials_project_api?.configured;
  const mlOk = health?.models?.crystalgpt_ml_ensemble?.loaded;

  return (
    <aside className="w-68 max-w-[270px] flex-shrink-0 flex flex-col h-full bg-slate-100 dark:bg-[#090d16] border-r border-slate-200 dark:border-slate-800/80">
      {/* Brand + New Chat */}
      <div className="p-3 border-b border-slate-200 dark:border-slate-800/80 space-y-2.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-sky-500 to-indigo-500 flex items-center justify-center text-white font-bold shadow-sm">
              C
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900 dark:text-white leading-tight">CrystalGPT</div>
              <div className="text-[10px] text-slate-500 dark:text-slate-400">Multimodal Materials AI</div>
            </div>
          </div>
          {onCollapse && (
            <button onClick={onCollapse} className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-400">
              <PanelLeftClose className="w-4 h-4" />
            </button>
          )}
        </div>

        <button
          onClick={() => {
            onSelectMode('chat');
            onNewChat();
          }}
          className="w-full py-2 px-3 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold flex items-center justify-center gap-2 shadow-sm transition"
        >
          <MessageSquarePlus className="w-4 h-4" />
          <span>New Scientific Chat</span>
        </button>
      </div>

      {/* Scientific Workspaces */}
      <div className="p-2.5 space-y-1 border-b border-slate-200 dark:border-slate-800/80">
        <div className="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">Workspaces</div>
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = mode === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelectMode(item.id)}
              className={`w-full px-2.5 py-2 rounded-xl text-xs font-medium flex items-center gap-2.5 transition ${
                active
                  ? 'bg-sky-500/15 text-sky-600 dark:text-sky-300 border border-sky-500/30'
                  : 'text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800/70'
              }`}
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </div>

      {/* Conversation History */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-1">
        <div className="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
          Conversations
        </div>
        {conversations.length === 0 ? (
          <p className="px-2 py-2 text-[11px] text-slate-400">No saved conversations yet.</p>
        ) : (
          conversations.map((c) => {
            const active = mode === 'chat' && c.id === activeConvId;
            return (
              <div
                key={c.id}
                className={`group flex items-center justify-between gap-1 px-2.5 py-2 rounded-xl text-xs cursor-pointer transition ${
                  active
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm border border-slate-200 dark:border-slate-700'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-200/60 dark:hover:bg-slate-800/50'
                }`}
                onClick={() => {
                  onSelectMode('chat');
                  onSelectConversation(c.id);
                }}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <MessageSquare className="w-3.5 h-3.5 flex-shrink-0 opacity-60" />
                  <span className="truncate">{c.title}</span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteConversation(c.id);
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 rounded hover:text-rose-500 transition"
                  title="Delete conversation"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            );
          })
        )}
      </div>

      {/* System Status + Theme Toggle */}
      <div className="p-3 border-t border-slate-200 dark:border-slate-800/80 space-y-2.5 text-[11px]">
        <div className="flex flex-wrap gap-1.5">
          <span className={`px-2 py-0.5 rounded-full border ${gemOk ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-600 dark:text-emerald-300' : 'bg-rose-500/10 border-rose-500/30 text-rose-400'}`}>
            Gemini {gemOk ? 'Live' : 'Off'}
          </span>
          <span className={`px-2 py-0.5 rounded-full border ${mpOk ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-600 dark:text-emerald-300' : 'bg-amber-500/10 border-amber-500/30 text-amber-400'}`}>
            MP API {mpOk ? 'Live' : 'Local'}
          </span>
          <span className={`px-2 py-0.5 rounded-full border ${mlOk ? 'bg-sky-500/10 border-sky-500/30 text-sky-600 dark:text-sky-300' : 'bg-slate-500/10 border-slate-500/30 text-slate-400'}`}>
            ML {mlOk ? 'Ready' : 'Pending'}
          </span>
        </div>

        <button
          onClick={onToggleTheme}
          className="w-full py-1.5 px-3 rounded-xl border border-slate-300 dark:border-slate-700 hover:border-sky-500 flex items-center justify-between text-xs text-slate-700 dark:text-slate-300"
        >
          <span>{darkMode ? 'Dark Scientific Theme' : 'Light Scientific Theme'}</span>
          {darkMode ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5 text-indigo-500" />}
        </button>
      </div>
    </aside>
  );
};
