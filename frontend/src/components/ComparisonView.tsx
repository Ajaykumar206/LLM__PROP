import React, { useState } from 'react';
import { GitCompare, Search } from 'lucide-react';
import { ComparisonResult } from '../types/crystalgpt';
import { compareMaterials } from '../services/crystalgptApi';
import { PlotlyChart } from './PlotlyChart';

interface ComparisonViewProps {
  darkMode: boolean;
}

export const ComparisonView: React.FC<ComparisonViewProps> = ({ darkMode }) => {
  const [input, setInput] = useState('Si, GaAs, GaN, SiC');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ComparisonResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleCompare = async (e: React.FormEvent) => {
    e.preventDefault();
    const list = input.split(',').map((s) => s.trim()).filter(Boolean);
    setLoading(true);
    setError(null);
    try {
      const res = await compareMaterials(list);
      setResult(res);
    } catch (err: any) {
      setError(err.message || 'Comparison failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 max-w-5xl mx-auto w-full space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <GitCompare className="w-5 h-5 text-sky-500" />
          <span>Multi-Material Comparison Engine</span>
        </h2>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Compare 2 to 5 crystalline materials across electronic, thermodynamic, mechanical, and structural dimensions with strict DFT vs ML provenance.
        </p>
      </div>

      <form onSubmit={handleCompare} className="flex flex-wrap gap-3">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Enter comma-separated formulas or IDs (e.g. TiO2, ZnO, GaN)"
          className="flex-1 min-w-[260px] px-4 py-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-sm"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-5 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold flex items-center gap-2 disabled:opacity-50"
        >
          <Search className="w-4 h-4" />
          <span>{loading ? 'Comparing...' : 'Compare Materials'}</span>
        </button>
      </form>

      {error && <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
              <PlotlyChart
                height={270}
                darkMode={darkMode}
                data={[
                  {
                    x: result.chart_series.map((c) => c.formula),
                    y: result.chart_series.map((c) => c.band_gap_eV ?? 0),
                    type: 'bar',
                    name: 'Band Gap (eV)',
                    marker: { color: '#0ea5e9' },
                  },
                  {
                    x: result.chart_series.map((c) => c.formula),
                    y: result.chart_series.map((c) => c.density_g_cm3 ?? 0),
                    type: 'bar',
                    name: 'Density (g/cm³)',
                    marker: { color: '#8b5cf6' },
                  },
                ]}
                layout={{ title: { text: 'Band Gap & Density' }, barmode: 'group' }}
              />
            </div>
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
              <PlotlyChart
                height={270}
                darkMode={darkMode}
                data={[
                  {
                    x: result.chart_series.map((c) => c.formula),
                    y: result.chart_series.map((c) => c.formation_energy_eV_atom ?? 0),
                    type: 'bar',
                    name: 'Formation Energy (eV/atom)',
                    marker: { color: '#10b981' },
                  },
                ]}
                layout={{ title: { text: 'Formation Energy per Atom' } }}
              />
            </div>
          </div>

          <div className="overflow-x-auto rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900">
                  <th className="p-3 text-left">Property</th>
                  {result.materials.map((m) => (
                    <th key={m.material_id} className="p-3 text-left">
                      <div className="font-bold text-slate-900 dark:text-white">{m.formula}</div>
                      <div className="font-mono text-[10px] text-slate-400">{m.material_id} • {m.space_group}</div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.comparison_table.map((row) => (
                  <tr key={row.key} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="p-3 font-medium text-slate-700 dark:text-slate-300">{row.property}</td>
                    {result.materials.map((m) => {
                      const cell = row.values[m.material_id];
                      return (
                        <td key={m.material_id} className="p-3 font-mono">
                          <div>{cell?.formatted || 'Not Available'}</div>
                          <div className="text-[10px] text-slate-400">{cell?.method}</div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
