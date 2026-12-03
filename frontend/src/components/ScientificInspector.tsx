import React, { useState } from 'react';
import {
  Box,
  BarChart3,
  FileDown,
  FlaskConical,
  Layers,
  ShieldCheck,
  Zap,
  AlertTriangle,
  ExternalLink,
  X,
} from 'lucide-react';
import { MaterialDetail, ScientificPayload } from '../types/crystalgpt';
import { CrystalViewer3D } from './CrystalViewer3D';
import { PlotlyChart } from './PlotlyChart';
import { exportScientificReport, getMaterialDetail } from '../services/crystalgptApi';

interface ScientificInspectorProps {
  payload: ScientificPayload | null;
  activeNarrative?: string;
  darkMode: boolean;
  onSelectMaterial?: (mat: MaterialDetail) => void;
  onClose?: () => void;
}

type TabId = '3d' | 'properties' | 'charts' | 'export';

export const ScientificInspector: React.FC<ScientificInspectorProps> = ({
  payload,
  activeNarrative,
  darkMode,
  onSelectMaterial,
  onClose,
}) => {
  const [tab, setTab] = useState<TabId>('3d');
  const [isUpdatingSc, setIsUpdatingSc] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);

  const mat = payload?.material || null;
  const xrd = payload?.xrd || null;
  const comp = payload?.comparison || null;
  const ml = payload?.ml_prediction || null;

  const handleSupercell = async (sc: [number, number, number]) => {
    if (!mat || mat.material_id.startsWith('ml-') || !onSelectMaterial) return;
    setIsUpdatingSc(true);
    try {
      const updated = await getMaterialDetail(mat.material_id, sc);
      onSelectMaterial(updated);
    } catch {
      // ignore transient supercell errors
    } finally {
      setIsUpdatingSc(false);
    }
  };

  const handlePolymorphSwitch = async (mid: string) => {
    if (!onSelectMaterial) return;
    setIsUpdatingSc(true);
    try {
      const updated = await getMaterialDetail(mid);
      onSelectMaterial(updated);
    } finally {
      setIsUpdatingSc(false);
    }
  };

  const handleExport = async (fmt: 'md' | 'pdf' | 'json') => {
    if (!mat) return;
    setExporting(fmt);
    try {
      await exportScientificReport(mat.material_id.startsWith('ml-') ? mat.formula : mat.material_id, fmt, activeNarrative);
    } finally {
      setExporting(null);
    }
  };

  const propsList = mat ? Object.entries(mat.properties || {}) : [];

  return (
    <div className="flex flex-col h-full bg-white dark:bg-[#0f1523] border-l border-slate-200 dark:border-slate-800/80">
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-sky-500 flex-shrink-0" />
            <h2 className="text-sm font-bold text-slate-900 dark:text-white truncate">
              {mat ? `${mat.formula} (${mat.material_id})` : xrd ? `XRD: ${xrd.filename}` : comp ? `Comparison (${comp.count})` : 'Scientific Inspector'}
            </h2>
          </div>
          {mat && (
            <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-0.5">
              {mat.crystal_system} • {mat.space_group} • {mat.source}
            </p>
          )}
        </div>
        {onClose && (
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400">
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Tabs */}
      <div className="px-3 pt-2 border-b border-slate-200 dark:border-slate-800 flex items-center gap-1">
        {[
          { id: '3d', label: '3D Crystal', icon: Box },
          { id: 'properties', label: 'Properties', icon: Layers },
          { id: 'charts', label: 'Charts', icon: BarChart3 },
          { id: 'export', label: 'Export', icon: FileDown },
        ].map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as TabId)}
              className={`px-3 py-2 text-xs font-medium rounded-t-lg flex items-center gap-1.5 border-b-2 transition ${
                active
                  ? 'border-sky-500 text-sky-600 dark:text-sky-400 bg-sky-500/5'
                  : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {tab === '3d' && (
          <>
            <CrystalViewer3D
              structure={mat?.structure_3d || null}
              materialId={mat?.material_id}
              formula={mat?.formula}
              darkMode={darkMode}
              onSupercellChange={handleSupercell}
              isLoading={isUpdatingSc}
            />

            {mat?.structure_3d?.symmetry && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs space-y-2">
                <div className="font-semibold text-slate-800 dark:text-slate-200 flex items-center justify-between">
                  <span>Crystallographic Symmetry (Pymatgen & ASE)</span>
                  {mat.structure_3d.symmetry.ase_validated && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border border-emerald-500/30">
                      ASE Validated
                    </span>
                  )}
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-600 dark:text-slate-300">
                  <div>Crystal System: <strong className="text-slate-900 dark:text-white">{mat.structure_3d.symmetry.crystal_system}</strong></div>
                  <div>Space Group: <strong className="font-mono text-slate-900 dark:text-white">{mat.structure_3d.symmetry.space_group_symbol} (#{mat.structure_3d.symmetry.space_group_number})</strong></div>
                  <div>Bravais: <strong className="font-mono">{mat.structure_3d.symmetry.bravais_lattice || '—'}</strong></div>
                  <div>Point Group: <strong className="font-mono">{mat.structure_3d.symmetry.point_group || '—'}</strong></div>
                  <div>Mean CN: <strong>{mat.structure_3d.mean_coordination_number ?? '—'}</strong></div>
                  <div>Bonding: <strong>{mat.structure_3d.bonding_character || '—'}</strong></div>
                </div>
                {mat.lattice && (
                  <div className="pt-2 border-t border-slate-200 dark:border-slate-800 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    a={mat.lattice.a} Å, b={mat.lattice.b} Å, c={mat.lattice.c} Å | α={mat.lattice.alpha}°, β={mat.lattice.beta}°, γ={mat.lattice.gamma}° | V={mat.lattice.volume} Å³
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {tab === 'properties' && (
          <div className="space-y-4">
            {!mat && <p className="text-xs text-slate-400">Ask about a material formula or name to inspect provenance-tagged properties.</p>}

            {/* OOD Warning if ML used */}
            {ml?.ood_assessment?.is_ood && (
              <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                <div>
                  <strong>Out-of-Distribution Notice:</strong> {ml.ood_assessment.status} (distance={ml.ood_assessment.distance} &gt; p99={ml.ood_assessment.p99_threshold}). ML uncertainty intervals are widened.
                </div>
              </div>
            )}

            {/* Polymorph Selector */}
            {mat && mat.other_polymorphs && mat.other_polymorphs.length > 0 && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-2">
                <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  Polymorphs Detected ({mat.polymorphs_count} total)
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <span className="px-2.5 py-1 rounded-lg text-[11px] font-mono bg-sky-500 text-white">
                    {mat.material_id} ({mat.space_group})
                  </span>
                  {mat.other_polymorphs.slice(0, 6).map((p) => (
                    <button
                      key={p.material_id}
                      onClick={() => handlePolymorphSwitch(p.material_id)}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-mono bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 hover:border-sky-500 transition"
                    >
                      {p.material_id} ({p.space_group}, E_hull={p.energy_above_hull_eV_atom ?? '?'} eV)
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Property Cards with Strict Provenance */}
            <div className="grid grid-cols-1 gap-2">
              {propsList.map(([key, p]) => (
                <div key={key} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 flex items-start justify-between gap-3">
                  <div>
                    <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">{p.name}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                      {p.source} • {p.conditions || 'Standard'}
                    </div>
                    {p.uncertainty && (
                      <div className="text-[11px] text-amber-600 dark:text-amber-300 mt-0.5">Uncertainty: {p.uncertainty}</div>
                    )}
                  </div>
                  <div className="text-right flex-shrink-0">
                    <div className="text-sm font-bold font-mono text-slate-900 dark:text-white">{p.formatted_value}</div>
                    <span
                      className={`inline-block mt-1 px-2 py-0.5 rounded-full text-[10px] font-medium ${
                        p.is_predicted
                          ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30'
                          : p.method === 'Derived'
                          ? 'bg-purple-500/15 text-purple-700 dark:text-purple-300 border border-purple-500/30'
                          : 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30'
                      }`}
                    >
                      {p.method}
                    </span>
                  </div>
                </div>
              ))}
            </div>

            {/* External Database Cross-References */}
            {mat?.external_references && mat.external_references.length > 0 && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-2">
                <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  Cross-Database References (AFLOW / OQMD / NOMAD)
                </div>
                <div className="space-y-1.5">
                  {mat.external_references.map((ref, idx) => (
                    <div key={idx} className="text-[11px] flex items-center justify-between text-slate-600 dark:text-slate-300 border-b border-slate-200/50 dark:border-slate-800 pb-1">
                      <span className="font-mono">{ref.material_id} ({ref.source_database})</span>
                      <span>
                        {ref.band_gap_eV !== null && ref.band_gap_eV !== undefined ? `Eg=${ref.band_gap_eV} eV` : ''}
                        {ref.url && (
                          <a href={ref.url} target="_blank" rel="noreferrer" className="ml-2 text-sky-500 inline-flex items-center">
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {tab === 'charts' && (
          <div className="space-y-4">
            {/* Band Gap / Electronic Classification Visual */}
            {mat?.properties?.band_gap?.value !== null && mat?.properties?.band_gap?.value !== undefined && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-1.5 text-xs font-semibold">
                    <Zap className="w-3.5 h-3.5 text-amber-500" />
                    <span>Electronic Energy Gap ({mat.properties.band_gap.formatted_value})</span>
                  </div>
                  <span className="text-[10px] text-slate-500">{mat.electronic_assessment?.classification}</span>
                </div>
                <PlotlyChart
                  height={210}
                  darkMode={darkMode}
                  data={[
                    {
                      x: ['Valence Band (Occupied)', 'Forbidden Gap', 'Conduction Band (Unoccupied)'],
                      y: [-2.0, mat.properties.band_gap.value, 2.0],
                      type: 'bar',
                      marker: { color: ['#6366f1', mat.properties.band_gap.value === 0 ? '#f59e0b' : '#0ea5e9', '#10b981'] },
                    },
                  ]}
                  layout={{
                    title: { text: `Band Gap (${mat.properties.band_gap.method})`, font: { size: 12 } },
                    yaxis: { title: 'Energy (eV)' },
                  }}
                />
              </div>
            )}

            {/* XRD Pattern if present */}
            {xrd?.pattern && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div className="text-xs font-semibold mb-2">Diffraction Pattern ({xrd.filename})</div>
                <PlotlyChart
                  height={240}
                  darkMode={darkMode}
                  data={[
                    {
                      x: xrd.pattern.two_theta,
                      y: xrd.pattern.intensity,
                      type: 'scatter',
                      mode: 'lines',
                      line: { color: '#38bdf8', width: 1.8 },
                      name: 'Observed',
                    },
                    {
                      x: xrd.top_peaks.map((p) => p.two_theta_deg),
                      y: xrd.top_peaks.map((p) => p.relative_intensity),
                      type: 'scatter',
                      mode: 'markers',
                      marker: { color: '#f43f5e', size: 7 },
                      name: 'Detected Peaks',
                    },
                  ]}
                  layout={{
                    xaxis: { title: '2θ (degrees)' },
                    yaxis: { title: 'Relative Intensity (%)' },
                    legend: { orientation: 'h', y: 1.15 },
                  }}
                />
              </div>
            )}

            {/* Comparison Chart if present */}
            {comp?.chart_series && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div className="text-xs font-semibold mb-2">Material Property Comparison</div>
                <PlotlyChart
                  height={250}
                  darkMode={darkMode}
                  data={[
                    {
                      x: comp.chart_series.map((c) => c.formula),
                      y: comp.chart_series.map((c) => c.band_gap_eV ?? 0),
                      type: 'bar',
                      name: 'Band Gap (eV)',
                      marker: { color: '#0ea5e9' },
                    },
                    {
                      x: comp.chart_series.map((c) => c.formula),
                      y: comp.chart_series.map((c) => c.density_g_cm3 ?? 0),
                      type: 'bar',
                      name: 'Density (g/cm³)',
                      marker: { color: '#8b5cf6' },
                    },
                  ]}
                  layout={{ barmode: 'group', legend: { orientation: 'h', y: 1.15 } }}
                />
              </div>
            )}

            {/* ML Ensemble Predictions with 90% Conformal Uncertainty Bars */}
            {ml?.predictions && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div className="text-xs font-semibold mb-2 flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" />
                  <span>CrystalGPT ML Ensemble Estimates (90% Conformal CI)</span>
                </div>
                <div className="space-y-1.5 text-[11px]">
                  {Object.entries(ml.predictions).map(([k, p]: [string, any]) => (
                    <div key={k} className="flex items-center justify-between border-b border-slate-200/50 dark:border-slate-800 pb-1">
                      <span className="text-slate-600 dark:text-slate-300">{p.property_name}</span>
                      <span className="font-mono text-slate-900 dark:text-white">
                        {p.formatted_value} <span className="text-amber-500">({p.uncertainty_90ci})</span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {tab === 'export' && (
          <div className="space-y-3">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Download a provenance-verified scientific material dossier including crystal parameters, property tables, uncertainties, and AI synthesis.
            </p>
            {!mat ? (
              <div className="p-4 rounded-xl bg-slate-100 dark:bg-slate-900 text-xs text-slate-500">
                Load or ask about a material first to export its report.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-2.5">
                {(['pdf', 'md', 'json'] as const).map((fmt) => (
                  <button
                    key={fmt}
                    onClick={() => handleExport(fmt)}
                    disabled={exporting !== null}
                    className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 hover:border-sky-500 flex items-center justify-between text-xs font-medium transition"
                  >
                    <span>
                      {fmt === 'pdf' ? 'Download PDF Scientific Report' : fmt === 'md' ? 'Download Markdown Report (.md)' : 'Download Structured JSON (.json)'}
                    </span>
                    <FileDown className="w-4 h-4 text-sky-500" />
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
