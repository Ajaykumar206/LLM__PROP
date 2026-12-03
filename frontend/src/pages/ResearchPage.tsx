import React, { useState } from 'react';
import { GitCompare, Activity, ShieldCheck } from 'lucide-react';
import { ComparisonView } from '../components/ComparisonView';
import { XRDAnalyzerView } from '../components/XRDAnalyzerView';
import { MLDiagnosticsView } from '../components/MLDiagnosticsView';

export const ResearchPage: React.FC = () => {
  const [tab, setTab] = useState<'ml' | 'compare' | 'xrd'>('ml');

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#D5A54A]">
            SCIENTIFIC RESEARCH HUB
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-[#F6F2EA] mt-1">
            Model Diagnostics, Material Comparison &amp; XRD Indexing
          </h1>
        </div>

        <div className="flex flex-wrap gap-2">
          {[
            { id: 'ml', label: 'ML Generalization & Anti-Overfitting', icon: ShieldCheck },
            { id: 'compare', label: 'Material Comparison', icon: GitCompare },
            { id: 'xrd', label: 'XRD Pattern Analyzer', icon: Activity },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id as any)}
                className={`px-4 py-2 rounded-full text-xs font-semibold flex items-center gap-2 border transition ${
                  active
                    ? 'bg-[#D5A54A] text-[#050509] border-[#D5A54A]'
                    : 'bg-[#111015] border-[#D5A54A]/25 text-[#A6A1A0] hover:text-[#F6F2EA]'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="obsidian-glass rounded-2xl overflow-hidden">
        {tab === 'ml' ? (
          <MLDiagnosticsView darkMode={true} />
        ) : tab === 'compare' ? (
          <ComparisonView darkMode={true} />
        ) : (
          <XRDAnalyzerView darkMode={true} />
        )}
      </div>
    </div>
  );
};
