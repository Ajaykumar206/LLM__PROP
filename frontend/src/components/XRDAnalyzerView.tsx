import React, { useState } from 'react';
import { Upload, Activity, AlertCircle } from 'lucide-react';
import { XRDResult } from '../types/crystalgpt';
import { analyzeXrdFile } from '../services/crystalgptApi';
import { PlotlyChart } from './PlotlyChart';

interface XRDAnalyzerViewProps {
  darkMode: boolean;
}

export const XRDAnalyzerView: React.FC<XRDAnalyzerViewProps> = ({ darkMode }) => {
  const [file, setFile] = useState<File | null>(null);
  const [wavelength, setWavelength] = useState('1.5406');
  const [candidates, setCandidates] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<XRDResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const res = await analyzeXrdFile(file, parseFloat(wavelength) || 1.5406, candidates);
      setResult(res);
    } catch (err: any) {
      setError(err.message || 'XRD analysis failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 max-w-5xl mx-auto w-full space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <Activity className="w-5 h-5 text-sky-500" />
          <span>X-Ray Diffraction (XRD) Peak & Phase Analyzer</span>
        </h2>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Upload numerical diffraction data (.csv, .xy, .txt) or an XRD plot image (.png, .jpg) to detect Bragg peaks, compute d-spacings, and match against Pymatgen simulated CIF reference patterns.
        </p>
      </div>

      <form onSubmit={handleAnalyze} className="p-5 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <label className="flex flex-col gap-1.5 text-xs font-medium">
            <span>Diffraction File (CSV / XY / Image)</span>
            <input
              type="file"
              accept=".csv,.xy,.txt,.dat,.png,.jpg,.jpeg,.webp"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="text-xs file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-sky-500/15 file:text-sky-600 dark:file:text-sky-300"
            />
          </label>
          <label className="flex flex-col gap-1.5 text-xs font-medium">
            <span>X-Ray Wavelength λ (Å)</span>
            <input
              type="number"
              step="0.0001"
              value={wavelength}
              onChange={(e) => setWavelength(e.target.value)}
              className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs font-mono"
            />
          </label>
          <label className="flex flex-col gap-1.5 text-xs font-medium">
            <span>Candidate Formulas (optional, comma-sep)</span>
            <input
              type="text"
              placeholder="e.g. TiO2, SiO2, Al2O3"
              value={candidates}
              onChange={(e) => setCandidates(e.target.value)}
              className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
            />
          </label>
        </div>

        <button
          type="submit"
          disabled={!file || loading}
          className="px-4 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold flex items-center gap-2 disabled:opacity-50"
        >
          <Upload className="w-4 h-4" />
          <span>{loading ? 'Analyzing Diffraction Profile...' : 'Run XRD Analysis'}</span>
        </button>
      </form>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400 flex items-center gap-2">
          <AlertCircle className="w-4 h-4" />
          <span>{error}</span>
        </div>
      )}

      {result && (
        <div className="space-y-5">
          {result.pattern && (
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
              <PlotlyChart
                height={320}
                darkMode={darkMode}
                data={[
                  {
                    x: result.pattern.two_theta,
                    y: result.pattern.intensity,
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Experimental Pattern',
                    line: { color: '#0ea5e9', width: 2 },
                  },
                  {
                    x: result.top_peaks.map((p) => p.two_theta_deg),
                    y: result.top_peaks.map((p) => p.relative_intensity),
                    type: 'scatter',
                    mode: 'markers',
                    name: 'Detected Peaks',
                    marker: { color: '#f43f5e', size: 8 },
                  },
                ]}
                layout={{
                  title: { text: `XRD Profile — ${result.filename} (λ = ${result.wavelength_angstrom} Å)` },
                  xaxis: { title: '2θ (degrees)' },
                  yaxis: { title: 'Normalized Intensity (%)' },
                }}
              />
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Peaks Table */}
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold mb-3">Detected Reflections ({result.top_peaks.length})</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                      <th className="py-1.5 text-left">2θ (°)</th>
                      <th className="py-1.5 text-left">Int (%)</th>
                      <th className="py-1.5 text-left">d-spacing (Å)</th>
                      <th className="py-1.5 text-left">FWHM (°)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.top_peaks.map((pk, idx) => (
                      <tr key={idx} className="border-b border-slate-100 dark:border-slate-800/50 font-mono">
                        <td className="py-1.5">{pk.two_theta_deg}</td>
                        <td className="py-1.5">{pk.relative_intensity}</td>
                        <td className="py-1.5">{pk.d_spacing_angstrom ?? '—'}</td>
                        <td className="py-1.5">{pk.fwhm_deg ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Phase Matches */}
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 space-y-3">
              <h3 className="text-sm font-bold">Reference CIF Phase Matches</h3>
              {result.potential_phase_mixture && (
                <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-[11px] text-amber-400">
                  Possible Multi-Phase Mixture: Top reference leaves unmatched strong reflections.
                </div>
              )}
              {(result.phase_matches || []).length === 0 ? (
                <p className="text-xs text-slate-400">No strong phase matches found among checked CIFs. Specify candidate formulas above to broaden search.</p>
              ) : (
                result.phase_matches!.map((m) => (
                  <div key={m.material_id} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-bold">{m.formula}</span> <span className="font-mono text-slate-400">({m.material_id})</span>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 font-mono text-[11px]">
                      {(m.matched_peak_fraction * 100).toFixed(0)}% ({m.matched_peaks_count}/{m.observed_peaks_checked})
                    </span>
                  </div>
                ))
              )}
              {result.uncertainties && (
                <div className="pt-2 border-t border-slate-200 dark:border-slate-800 text-[11px] text-slate-400 space-y-1">
                  {result.uncertainties.map((u, i) => <div key={i}>• {u}</div>)}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
