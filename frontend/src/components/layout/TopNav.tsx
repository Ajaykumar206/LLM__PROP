import React, { useState } from 'react';
import { Menu, X, Sparkles } from 'lucide-react';

export type AppPage = 'home' | 'studio' | 'gallery' | 'assistant' | 'research';

interface TopNavProps {
  currentPage: AppPage;
  onNavigate: (page: AppPage) => void;
  onOpenAssistant: () => void;
}

export const TopNav: React.FC<TopNavProps> = ({
  currentPage,
  onNavigate,
  onOpenAssistant,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);

  const links: Array<{ id: AppPage; label: string }> = [
    { id: 'home', label: 'Explore' },
    { id: 'studio', label: 'Crystal Studio' },
    { id: 'gallery', label: 'Image Gallery' },
    { id: 'research', label: 'Research & ML' },
    { id: 'assistant', label: 'AI Assistant' },
  ];

  return (
    <header className="sticky top-0 z-40 w-full bg-[#050509]/80 backdrop-blur-xl border-b border-[#D5A54A]/15">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        {/* CrystalGPT Brand Logo */}
        <button
          onClick={() => onNavigate('home')}
          className="flex items-center gap-2.5 group focus:outline-none"
        >
          <div className="w-8 h-8 rounded-lg border border-[#D5A54A]/50 bg-gradient-to-br from-[#D5A54A]/25 to-[#111015] flex items-center justify-center shadow-[0_0_16px_rgba(213,165,74,0.22)] group-hover:border-[#F3A340] transition">
            <svg viewBox="0 0 24 24" className="w-4 h-4 text-[#F3A340]" fill="none" stroke="currentColor" strokeWidth="1.8">
              <polygon points="12 2 21 7 21 17 12 22 3 17 3 7 12 2" />
              <line x1="12" y1="22" x2="12" y2="12" />
              <line x1="21" y1="7" x2="12" y2="12" />
              <line x1="3" y1="7" x2="12" y2="12" />
            </svg>
          </div>
          <div className="text-left">
            <div className="text-sm font-bold tracking-widest uppercase text-[#F6F2EA]">CrystalGPT</div>
            <div className="text-[10px] tracking-[0.18em] text-[#A87B32] uppercase hidden sm:block">Materials Intelligence</div>
          </div>
        </button>

        {/* Desktop Links */}
        <nav className="hidden md:flex items-center gap-1">
          {links.map((lk) => {
            const active = currentPage === lk.id;
            return (
              <button
                key={lk.id}
                onClick={() => onNavigate(lk.id)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-medium tracking-wide transition ${
                  active
                    ? 'bg-[#D5A54A]/15 text-[#F5D08A] border border-[#D5A54A]/40'
                    : 'text-[#A6A1A0] hover:text-[#F6F2EA] hover:bg-white/5'
                }`}
              >
                {lk.label}
              </button>
            );
          })}
        </nav>

        {/* Right CTA + Mobile Toggle */}
        <div className="flex items-center gap-2">
          <button
            onClick={onOpenAssistant}
            className="hidden sm:flex items-center gap-1.5 px-3.5 py-1.5 rounded-full border border-[#D5A54A]/45 bg-[#111015] hover:border-[#F3A340] text-xs font-medium text-[#F6F2EA] transition shadow-[0_0_18px_rgba(213,165,74,0.16)]"
          >
            <Sparkles className="w-3.5 h-3.5 text-[#F3A340]" />
            <span>Ask CrystalGPT</span>
          </button>

          <button
            onClick={() => setMobileOpen((v) => !v)}
            className="md:hidden p-2 rounded-lg border border-[#D5A54A]/25 text-[#F6F2EA]"
            aria-label="Toggle Menu"
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="md:hidden px-4 pb-4 pt-2 bg-[#0B0A0C] border-b border-[#D5A54A]/20 space-y-1">
          {links.map((lk) => (
            <button
              key={lk.id}
              onClick={() => {
                onNavigate(lk.id);
                setMobileOpen(false);
              }}
              className={`w-full text-left px-3 py-2.5 rounded-xl text-sm font-medium ${
                currentPage === lk.id
                  ? 'bg-[#D5A54A]/15 text-[#F5D08A] border border-[#D5A54A]/35'
                  : 'text-[#A6A1A0] hover:text-[#F6F2EA]'
              }`}
            >
              {lk.label}
            </button>
          ))}
        </div>
      )}
    </header>
  );
};
