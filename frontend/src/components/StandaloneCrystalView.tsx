import React, { useState } from 'react';
import { Box, Search, Upload } from 'lucide-react';
import { MaterialDetail } from '../types/crystalgpt';
import { getMaterialDetail, searchMaterials, uploadCifStructure } from '../services/crystalgptApi';
import { CrystalViewer3D } from './CrystalViewer3D';

interface StandaloneCrystalViewProps {
  darkMode: boolean;
}

export const StandaloneCrystalView: React.FC<StandaloneCrystalViewProps> = ({ darkMode }) => {
  const [query, setQuery] = useState('TiO2');
  const [material, setMaterial] = useState<MaterialDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await searchMaterials(query.trim());
      if (res.selected_material) {
        setMaterial(res.selected_material);
      } else {
        setError(res.message || 'No crystal structure found.');
      }
    } catch (err: any) {
      setError(err.message || 'Search failed');
    } finally {
      setLoading(false);
    }
  };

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
        source: `Uploaded CIF (${file.name})`,
      });
    } catch (err: any) {
      setError(err.message || 'CIF upload failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 max-w-5xl mx-auto w-full space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Box className="w-5 h-5 text-sky-500" />
            <span>Interactive 3D Crystal & CIF Explorer</span>
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Inspect validated Pymatgen & ASE crystal structures from local DFT/Materials Project databases or upload your own .cif file.
          </p>
        </div>

        <label className="px-3.5 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs font-medium cursor-pointer hover:border-sky-500 flex items-center gap-2">
          <Upload className="w-3.5 h-3.5 text-sky-500" />
          <span>Upload .CIF</span>
          <input type="file" accept=".cif" onChange={handleCifUpload} className="hidden" />
        </label>
      </div>

      <form onSubmit={handleSearch} className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search formula, material name, or ID (e.g. TiO2, LiFePO4, BaTiO3, mp-149)"
          className="flex-1 px-4 py-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-sm"
        />
        <button type="submit" disabled={loading} className="px-5 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold flex items-center gap-2">
          <Search className="w-4 h-4" />
          <span>{loading ? 'Loading...' : 'Load Crystal'}</span>
        </button>
      </form>

      {error && <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">{error}</div>}

      <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
        <CrystalViewer3D
          structure={material?.structure_3d || null}
          materialId={material?.material_id}
          formula={material?.formula}
          darkMode={darkMode}
          isLoading={loading}
          onSupercellChange={async (sc) => {
            if (!material || material.material_id.startsWith('uploaded')) return;
            setLoading(true);
            try {
              const det = await getMaterialDetail(material.material_id, sc);
              setMaterial(det);
            } finally {
              setLoading(false);
            }
          }}
        />
      </div>
    </div>
  );
};

