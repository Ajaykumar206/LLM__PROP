import React, { useEffect, useState } from 'react';
import {
  Box,
  Search,
  Upload,
  FileDown,
  Sparkles,
  ShieldCheck,
  AlertTriangle,
  Layers,
} from 'lucide-react';
import { MaterialDetail } from '../../types/crystalgpt';
import {
  exportScientificReport,
  getMaterialDetail,
  searchMaterials,
  uploadCifStructure,
} from '../../services/crystalgptApi';
import { CrystalViewer3D } from '../CrystalViewer3D';
import { PlotlyChart } from '../PlotlyChart';

interface CrystalHUDStudioProps {
  initialMaterialIdOrFormula?: string;
  onAskAboutMaterial?: (formula: string) => void;
}

export const CrystalHUDStudio: React.FC<CrystalHUDStudioProps> = ({
  initialMaterialIdOrFormula = 'TiO2',
  onAskAboutMaterial,
}) => {
  const [query, setQuery] = useState(initialMaterialIdOrFormula);
  const [material, setMaterial] = useState<MaterialDetail | null>(null);
  const [viewMode, setViewMode] = useState<'3d' | '2d'>('3d');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadQuery = async (q: string) => {
    const clean = q.trim();
    if (!clean) return;
    setLoading(true);
    setError(null);
    try {
      const res = await searchMaterials(clean);
      if (res.selected_material) {
        setMaterial(res.selected_material);
      } else {
        setError(res.message || `No crystal found for '${clean}'.`);
      }
    } catch (err: any) {
      setError(err.message || 'Search failed');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuery(initialMaterialIdOrFormula);
  }, [initialMaterialIdOrFormula]);

  const handleCifUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const s3d = await uploadCifStructure(file);
      setMaterial({
        material_id: s3d.material_id,
        formula: s3d.formula,
        composition: s3d.formula,
        elements: s3d.elements,
        chemical_system: s3d.elements.join('-'),
        crystal_system: s3d.symmetry?.crystal_system || 'Unknown',
        space_group: s3d.symmetry?.space_group_symbol || 'Unknown',
        space_group_number: s3d.symmetry?.space_group_number || 0,
        properties: {},
        lattice: s3d.lattice,
        structure_3d: s3d,
        polymorphs_count: 1,
        other_polymorphs: [],
        source: `User CIF (${file.name})`,
      });
    } catch (err: any) {
      setError(err.message || 'CIF parsing error');
    } finally {
      setLoading(false);
    }
  };

  const props = material?.properties || {};
  const bgVal = props.band_gap?.value ?? 0;
  const densVal = props.density?.value ?? 0;
  const feVal = Math.abs(props.formation_energy?.value ?? 0);
  const ehullVal = props.energy_above_hull?.value ?? 0;
  const bulkVal = props.bulk_modulus?.value ?? 0;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-5">
      {/* Studio Controls Header */}
      <div className="obsidian-glass rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadQuery(query);
          }}
          className="flex flex-1 min-w-[240px] gap-2"
        >
          <div className="flex-1 flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#050509] border border-[#D5A54A]/30 focus-within:border-[#F3A340]">
            <Search className="w-4 h-4 text-[#D5A54A]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter formula, material name, or ID (e.g. TiO2, LiFePO4, BaTiO3, mp-149)"
              className="w-full bg-transparent text-xs sm:text-sm text-[#F6F2EA] placeholder:text-[#A6A1A0] outline-none"
            />
          </div>
          <button type="submit" disabled={loading} className="px-4 py-2 rounded-xl gold-glow-btn text-xs font-bold">
            {loading ? 'Loading...' : 'Analyze'}
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2">
          {/* 3D / 2D Switch inspired by Reference Image 4 */}
          <div className="flex rounded-xl bg-[#050509] border border-[#D5A54A]/30 p-0.5 text-xs">
            <button
              onClick={() => setViewMode('3d')}
              className={`px-3 py-1.5 rounded-lg font-medium transition ${
                viewMode === '3d' ? 'bg-[#D5A54A] text-[#050509]' : 'text-[#A6A1A0]'
              }`}
            >
              3D Lattice
            </button>
            <button
              onClick={() => setViewMode('2d')}
              className={`px-3 py-1.5 rounded-lg font-medium transition ${
                viewMode === '2d' ? 'bg-[#D5A54A] text-[#050509]' : 'text-[#A6A1A0]'
              }`}
            >
              2D Electronic
            </button>
          </div>

          <label className="px-3 py-2 rounded-xl border border-[#D5A54A]/35 bg-[#111015] hover:border-[#F3A340] text-xs font-medium cursor-pointer flex items-center gap-1.5">
            <Upload className="w-3.5 h-3.5 text-[#F3A340]" />
            <span>Upload .CIF</span>
            <input type="file" accept=".cif" onChange={handleCifUpload} className="hidden" />
          </label>

          {material && (
            <>
              <button
                onClick={() => exportScientificReport(material.material_id.startsWith('ml-') ? material.formula : material.material_id, 'pdf')}
                className="px-3 py-2 rounded-xl border border-[#D5A54A]/35 bg-[#111015] hover:border-[#F3A340] text-xs font-medium flex items-center gap-1.5"
              >
                <FileDown className="w-3.5 h-3.5 text-[#D5A54A]" />
                <span>PDF</span>
              </button>
              {onAskAboutMaterial && (
                <button
                  onClick={() => onAskAboutMaterial(`Analyze ${material.formula} (${material.material_id}) crystal structure, electronic properties, and stability.`)}
                  className="px-3 py-2 rounded-xl border border-[#D5A54A]/45 bg-[#D5A54A]/15 text-[#F5D08A] text-xs font-semibold flex items-center gap-1.5"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Ask AI</span>
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4" />
          <span>{error}</span>
        </div>
      )}

      {/* Main 3-Column HUD Layout inspired by Reference Image 4 */}
      {material && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Left HUD Column: Formula & Crystallographic Symmetry */}
          <div className="lg:col-span-3 space-y-4">
            <div className="obsidian-glass rounded-2xl p-4 space-y-3">
              <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#D5A54A]">
                Material Identity
              </div>
              <div>
                <div className="text-2xl font-extrabold text-[#F6F2EA]">{material.formula}</div>
                <div className="text-xs font-mono text-[#A6A1A0] mt-0.5">{material.material_id} • {material.chemical_system}</div>
              </div>
              <div className="text-[11px] text-[#A6A1A0] border-t border-[#D5A54A]/15 pt-2.5 space-y-1">
                <div>Source: <span className="text-[#F6F2EA]">{material.source}</span></div>
                <div>Crystal System: <span className="text-[#F5D08A] font-semibold">{material.crystal_system}</span></div>
                <div>Space Group: <span className="font-mono text-[#F6F2EA]">{material.space_group} (#{material.space_group_number})</span></div>
                {material.structure_3d?.symmetry?.bravais_lattice && (
                  <div>Bravais: <span className="font-mono text-[#F6F2EA]">{material.structure_3d.symmetry.bravais_lattice}</span></div>
                )}
                {material.structure_3d?.symmetry?.ase_validated && (
                  <div className="inline-flex items-center gap-1 mt-1 px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[10px]">
                    <ShieldCheck className="w-3 h-3" /> Pymatgen & ASE Validated
                  </div>
                )}
              </div>
            </div>

            {material.lattice && (
              <div className="obsidian-glass rounded-2xl p-4 space-y-2">
                <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#D5A54A]">
                  Unit Cell Parameters
                </div>
                <div className="grid grid-cols-3 gap-2 font-mono text-xs">
                  <div className="p-2 rounded-lg bg-[#050509] border border-[#D5A54A]/15">
                    <div className="text-[10px] text-[#A6A1A0]">a (Å)</div>
                    <div>{material.lattice.a}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[#050509] border border-[#D5A54A]/15">
                    <div className="text-[10px] text-[#A6A1A0]">b (Å)</div>
                    <div>{material.lattice.b}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[#050509] border border-[#D5A54A]/15">
                    <div className="text-[10px] text-[#A6A1A0]">c (Å)</div>
                    <div>{material.lattice.c}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[#050509] border border-[#D5A54A]/15">
                    <div className="text-[10px] text-[#A6A1A0]">α (°)</div>
                    <div>{material.lattice.alpha}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[#050509] border border-[#D5A54A]/15">
                    <div className="text-[10px] text-[#A6A1A0]">β (°)</div>
                    <div>{material.lattice.beta}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[#050509] border border-[#D5A54A]/15">
                    <div className="text-[10px] text-[#A6A1A0]">γ (°)</div>
                    <div>{material.lattice.gamma}</div>
                  </div>
                </div>
                {material.structure_3d?.bonding_character && (
                  <div className="text-[11px] text-[#A6A1A0] pt-1">
                    Bonding: <span className="text-[#F5D08A]">{material.structure_3d.bonding_character}</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Center HUD Stage: 3D Crystal Viewer or 2D Electronic Chart */}
          <div className="lg:col-span-5 obsidian-glass rounded-2xl p-4 flex flex-col justify-between">
            {viewMode === '3d' ? (
              <CrystalViewer3D
                structure={material.structure_3d || null}
                materialId={material.material_id}
                formula={material.formula}
                darkMode={true}
                isLoading={loading}
                onSupercellChange={async (sc) => {
                  if (material.material_id.startsWith('ml-') || material.material_id.startsWith('uploaded')) return;
                  setLoading(true);
                  try {
                    const updated = await getMaterialDetail(material.material_id, sc);
                    setMaterial(updated);
                  } finally {
                    setLoading(false);
                  }
                }}
              />
            ) : (
              <div className="space-y-4 py-2">
                <div className="flex items-center justify-between">
                  <div className="text-xs font-bold text-[#F5D08A]">Electronic Energy Profile</div>
                  <span className="text-[11px] text-[#A6A1A0]">{material.electronic_assessment?.classification}</span>
                </div>
                <PlotlyChart
                  height={330}
                  darkMode={true}
                  data={[
                    {
                      x: ['Valence Band', 'Band Gap', 'Conduction Band'],
                      y: [-2.0, bgVal, 2.0],
                      type: 'bar',
                      marker: { color: ['#A87B32', bgVal === 0 ? '#F3A340' : '#D5A54A', '#F5D08A'] },
                    },
                  ]}
                  layout={{
                    title: { text: `${material.formula} Band Gap: ${props.band_gap?.formatted_value || 'N/A'}` },
                    yaxis: { title: 'Energy (eV)' },
                  }}
                />
                <div className="p-3 rounded-xl bg-[#050509] border border-[#D5A54A]/20 text-xs text-[#A6A1A0]">
                  {material.electronic_assessment?.provenance || 'Provenance: DFT / ML Ensemble'}
                </div>
              </div>
            )}
          </div>

          {/* Right HUD Column: Property Radar + Provenance Table */}
          <div className="lg:col-span-4 space-y-4">
            <div className="obsidian-glass rounded-2xl p-4">
              <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#D5A54A] mb-1">
                Multi-Property Signature
              </div>
              <PlotlyChart
                height={200}
                darkMode={true}
                data={[
                  {
                    type: 'scatterpolar',
                    r: [
                      Math.min(10, bgVal),
                      Math.min(10, densVal),
                      Math.min(10, feVal * 2),
                      Math.min(10, bulkVal / 30),
                      Math.max(0, 10 - ehullVal * 20),
                    ],
                    theta: ['Band Gap', 'Density', '|ΔHf|', 'Bulk Mod.', 'Stability'],
                    fill: 'toself',
                    fillcolor: 'rgba(213, 165, 74, 0.22)',
                    line: { color: '#F3A340', width: 2 },
                  },
                ]}
                layout={{
                  margin: { l: 32, r: 32, t: 18, b: 18 },
                  polar: {
                    bgcolor: 'rgba(0,0,0,0)',
                    radialaxis: { visible: true, range: [0, 10], showticklabels: false, gridcolor: 'rgba(213,165,74,0.18)' },
                    angularaxis: { gridcolor: 'rgba(213,165,74,0.18)', tickfont: { size: 10, color: '#F6F2EA' } },
                  },
                }}
              />
            </div>

            <div className="obsidian-glass rounded-2xl p-4 max-h-[270px] overflow-y-auto space-y-2">
              <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#D5A54A] flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5" />
                <span>Provenance-Tagged Properties</span>
              </div>
              {Object.entries(props).map(([k, p]) => (
                <div key={k} className="flex items-center justify-between py-1.5 border-b border-[#D5A54A]/10 text-xs">
                  <div>
                    <div className="text-[#F6F2EA] font-medium">{p.name}</div>
                    <div className="text-[10px] text-[#A6A1A0]">{p.method} • {p.source}</div>
                    {p.uncertainty && <div className="text-[10px] text-[#F3A340]">{p.uncertainty}</div>}
                  </div>
                  <div className="font-mono font-bold text-[#F5D08A] text-right">{p.formatted_value}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Bottom Polymorph / Phase Strip inspired by Reference Image 4 */}
      {material && material.other_polymorphs && material.other_polymorphs.length > 0 && (
        <div className="obsidian-glass rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="text-xs font-bold uppercase tracking-[0.18em] text-[#D5A54A]">
              Detected Crystal Polymorphs ({material.polymorphs_count} Phases)
            </div>
            <span className="text-[11px] text-[#A6A1A0]">Click any polymorph to inspect its crystal structure</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {material.other_polymorphs.slice(0, 5).map((poly) => (
              <button
                key={poly.material_id}
                onClick={async () => {
                  setLoading(true);
                  try {
                    const det = await getMaterialDetail(poly.material_id);
                    setMaterial(det);
                  } finally {
                    setLoading(false);
                  }
                }}
                className="p-3 rounded-xl bg-[#0B0A0C] border border-[#D5A54A]/20 hover:border-[#F3A340] text-left transition space-y-1"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-[#F5D08A]">{poly.material_id}</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#D5A54A]/15 text-[#D5A54A]">{poly.crystal_system}</span>
                </div>
                <div className="text-[11px] font-mono text-[#F6F2EA]">{poly.space_group} (#{poly.space_group_number})</div>
                <div className="text-[10px] text-[#A6A1A0] flex justify-between pt-1">
                  <span>Eg: {poly.band_gap_eV ?? '?'} eV</span>
                  <span>E_hull: {poly.energy_above_hull_eV_atom ?? '?'} eV</span>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
