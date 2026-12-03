import React, { useEffect, useState } from 'react';
import { ShieldCheck, Cpu } from 'lucide-react';
import { getMLMetrics } from '../services/crystalgptApi';
import { PlotlyChart } from './PlotlyChart';

interface MLDiagnosticsViewProps {
  darkMode: boolean;
}

export const MLDiagnosticsView: React.FC<MLDiagnosticsViewProps> = ({ darkMode }) => {
  const [report, setReport] = useState<any>(null);
  const [selectedTarget, setSelectedTarget] = useState('band_gap_eV');
  const [tier, setTier] = useState<'structure_regressors' | 'composition_regressors'>('structure_regressors');

  useEffect(() => {
    getMLMetrics().then(setReport).catch(() => {});
  }, []);

  if (!report || report.status === 'not_trained_yet') {
    return (
      <div className="flex-1 p-8 flex items-center justify-center text-sm text-slate-400">
        ML generalization report not available yet. Run <code className="mx-1 px-2 py-0.5 rounded bg-slate-800">python ml/train_pipeline.py</code> to generate diagnostics.
      </div>
    );
  }

  const targetRep = report[tier]?.[selectedTarget];
  const ds = report.dataset_summary || {};
  const abl = report.ablation_study || {};

  return (
    <div className="flex-1 overflow-y-auto p-6 max-w-6xl mx-auto w-full space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-emerald-500" />
            <span>ML Anti-Overfitting & Generalization Diagnostics</span>
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            {ds.split_strategy} • Total={ds.total_cleaned_records} ({ds.unique_reduced_formulas} unique formulas) • Train={ds.train_records}, Val={ds.val_records}, Test={ds.test_records}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={tier}
            onChange={(e) => setTier(e.target.value as any)}
            className="px-3 py-1.5 rounded-lg text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700"
          >
            <option value="structure_regressors">Structure-Aware Ensemble</option>
            <option value="composition_regressors">Composition-Only Ensemble</option>
          </select>
          <select
            value={selectedTarget}
            onChange={(e) => setSelectedTarget(e.target.value)}
            className="px-3 py-1.5 rounded-lg text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700"
          >
            <option value="band_gap_eV">Band Gap (eV)</option>
            <option value="formation_energy_eV_atom">Formation Energy (eV/atom)</option>
            <option value="density_g_cm3">Density (g/cm³)</option>
            <option value="energy_above_hull_eV_atom">Energy Above Hull (eV/atom)</option>
            <option value="volume_per_atom">Volume per Atom (Å³/atom)</option>
          </select>
        </div>
      </div>

      {/* Ablation Study Summary */}
      <div className="overflow-x-auto rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
        <div className="px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 text-xs font-bold flex items-center gap-2">
          <Cpu className="w-4 h-4 text-sky-500" />
          <span>Ablation Study on Isolated Composition-Disjoint Test Set</span>
        </div>
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
              <th className="p-2.5 text-left">Target Property</th>
              <th className="p-2.5 text-left">Comp-Only Test MAE</th>
              <th className="p-2.5 text-left">Comp-Only Test R²</th>
              <th className="p-2.5 text-left">Struct-Aware Test MAE</th>
              <th className="p-2.5 text-left">Struct-Aware Test R²</th>
              <th className="p-2.5 text-left">Structure Gain</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(abl).map(([k, v]: [string, any]) => (
              <tr key={k} className="border-b border-slate-100 dark:border-slate-800/50 font-mono">
                <td className="p-2.5 font-sans font-medium">{k}</td>
                <td className="p-2.5">{v.composition_only_mae}</td>
                <td className="p-2.5">{v.composition_only_r2}</td>
                <td className="p-2.5">{v.structure_aware_mae}</td>
                <td className="p-2.5 text-emerald-500 font-bold">{v.structure_aware_r2}</td>
                <td className="p-2.5 text-sky-500">+{v.mae_improvement_pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {targetRep && (
        <>
          {/* KPI Strip */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {[
              { label: 'Test MAE', val: targetRep.ensemble.test.mae },
              { label: 'Test RMSE', val: targetRep.ensemble.test.rmse },
              { label: 'Test R²', val: targetRep.ensemble.test.r2 },
              { label: 'Train-CV MAE', val: `${targetRep.train_cv_mae_mean} ± ${targetRep.train_cv_mae_std}` },
              { label: '90% CI Empirical Coverage', val: `${(targetRep.ensemble.test_90_coverage * 100).toFixed(1)}%` },
            ].map((k) => (
              <div key={k.label} className="p-3.5 rounded-xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
                <div className="text-[11px] text-slate-500">{k.label}</div>
                <div className="text-lg font-bold font-mono text-slate-900 dark:text-white mt-0.5">{k.val}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Learning Curve */}
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
              <PlotlyChart
                height={260}
                darkMode={darkMode}
                data={[
                  {
                    x: targetRep.learning_curve.iterations,
                    y: targetRep.learning_curve.train_mae,
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Train MAE',
                    line: { color: '#38bdf8' },
                  },
                  {
                    x: targetRep.learning_curve.iterations,
                    y: targetRep.learning_curve.val_mae,
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Validation MAE',
                    line: { color: '#f59e0b' },
                  },
                ]}
                layout={{ title: { text: 'XGBoost Early-Stopping Learning Curve' }, xaxis: { title: 'Boosting Iteration' }, yaxis: { title: 'MAE' } }}
              />
            </div>

            {/* Predicted vs Actual */}
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
              <PlotlyChart
                height={260}
                darkMode={darkMode}
                data={[
                  {
                    x: targetRep.pred_vs_actual_test.actual,
                    y: targetRep.pred_vs_actual_test.predicted,
                    type: 'scatter',
                    mode: 'markers',
                    name: 'Test Samples',
                    marker: { color: '#10b981', size: 5, opacity: 0.7 },
                  },
                ]}
                layout={{ title: { text: 'Predicted vs Actual (Isolated Test Set)' }, xaxis: { title: 'Actual DFT' }, yaxis: { title: 'ML Predicted' } }}
              />
            </div>
          </div>

          {/* Family-wise Generalization */}
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
            <h3 className="text-xs font-bold mb-2">Material Family Test Generalization</h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-2.5">
              {Object.entries(targetRep.family_breakdown_test || {}).map(([fam, fm]: [string, any]) => (
                <div key={fam} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/50 text-xs flex items-center justify-between">
                  <div>
                    <div className="font-semibold">{fam}</div>
                    <div className="text-[10px] text-slate-400">n = {fm.count}</div>
                  </div>
                  <div className="text-right font-mono text-[11px]">
                    <div>MAE {fm.mae}</div>
                    <div className="text-emerald-500">R² {fm.r2}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
