import React, { useState } from 'react';
import { TopNav, AppPage } from './components/layout/TopNav';
import { FloatingAssistant } from './components/chat/FloatingAssistant';
import { HomePage } from './pages/HomePage';
import { CrystalHUDStudio } from './components/crystal/CrystalHUDStudio';
import { GalleryPage } from './pages/GalleryPage';
import { AssistantPage } from './pages/AssistantPage';
import { ResearchPage } from './pages/ResearchPage';

export function App() {
  const [page, setPage] = useState<AppPage>('home');
  const [studioTarget, setStudioTarget] = useState<string>('TiO2');
  const [assistantPrompt, setAssistantPrompt] = useState<string | null>(null);
  const [assistantConvId, setAssistantConvId] = useState<string | null>(null);
  const [floatingOpen, setFloatingOpen] = useState(false);

  const openMaterialInStudio = (formulaOrId: string) => {
    setStudioTarget(formulaOrId);
    setPage('studio');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const openInAssistant = (prompt: string) => {
    setAssistantPrompt(prompt);
    setPage('assistant');
    setFloatingOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen bg-[#050509] text-[#F6F2EA] flex flex-col">
      <TopNav
        currentPage={page}
        onNavigate={(p) => {
          setPage(p);
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
        onOpenAssistant={() => {
          if (page === 'assistant') return;
          setFloatingOpen((v) => !v);
        }}
      />

      <main className="flex-1">
        {page === 'home' && (
          <HomePage
            onNavigate={setPage}
            onExploreMaterial={openMaterialInStudio}
            onAskPrompt={openInAssistant}
          />
        )}
        {page === 'studio' && (
          <CrystalHUDStudio
            initialMaterialIdOrFormula={studioTarget}
            onAskAboutMaterial={openInAssistant}
          />
        )}
        {page === 'gallery' && <GalleryPage onAskAboutImage={openInAssistant} />}
        {page === 'research' && <ResearchPage />}
        {page === 'assistant' && (
          <AssistantPage
            initialConversationId={assistantConvId}
            initialPrompt={assistantPrompt}
            onClearInitialPrompt={() => setAssistantPrompt(null)}
          />
        )}
      </main>

      {page !== 'assistant' && (
        <FloatingAssistant
          isOpen={floatingOpen}
          onToggle={setFloatingOpen}
          onExpandToFullAssistant={(cid) => {
            setAssistantConvId(cid);
            setPage('assistant');
          }}
        />
      )}
    </div>
  );
}

export default App;
