import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Sparkles,
  Search,
  ArrowRight,
  Cpu,
  Box,
  Layers,
  Upload,
  Lock,
  Database,
  Trash2,
  ShieldCheck,
  Zap,
  BatteryCharging,
  Sun,
  Radio,
} from 'lucide-react';
import { AtomicCrystalSphere } from '../components/hero/AtomicCrystalSphere';
import { AppPage } from '../components/layout/TopNav';
import { getShowcaseMaterials, predictDirectProperties } from '../services/crystalgptApi';

interface HomePageProps {
  onNavigate: (page: AppPage) => void;
  onExploreMaterial: (formulaOrId: string) => void;
  onAskPrompt: (prompt: string) => void;
}

export const HomePage: React.FC<HomePageProps> = ({
  onNavigate,
  onExploreMaterial,
  onAskPrompt,
}) => {
  const [heroInput, setHeroInput] = useState('');
  const [showcase, setShowcase] = useState<any[]>([]);
  const [predFormula, setPredFormula] = useState('Li7La3Zr2O12');
  const [predResult, setPredResult] = useState<any>(null);
  const [predLoading, setPredLoading] = useState(false);
  const [predError, setPredError] = useState<string | null>(null);

  useEffect(() => {
    getShowcaseMaterials('', 'semiconductor', 6)
      .then((res) => setShowcase(res.items || []))
      .catch(() => {});
    runQuickPrediction('Li7La3Zr2O12');
  }, []);

  const runQuickPrediction = async (f: string) => {
    if (!f.trim()) return;
    setPredLoading(true);
    setPredError(null);
    try {
      const res = await predictDirectProperties(f.trim());
      setPredResult(res);
    } catch (e: any) {
      setPredError(e.message || 'Prediction failed');
    } finally {
      setPredLoading(false);
    }
  };

  const handleHeroSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = heroInput.trim();
    if (!q) {
      onNavigate('assistant');
      return;
    }
    onAskPrompt(q);
  };

  return (
    <div className="bg-[#050509] text-[#F6F2EA]">
      {/* 1. CINEMATIC HERO SECTION (Reference Images 1 & 2) */}
      <section className="relative min-h-[88vh] flex flex-col items-center justify-center px-4 sm:px-6 py-12 overflow-hidden">
        {/* Radial warm obsidian ambient glow */}
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'radial-gradient(circle at 50% 42%, rgba(213, 165, 74, 0.14) 0%, rgba(243, 163, 64, 0.04) 34%, rgba(5, 5, 9, 0) 68%)',
          }}
        />

        {/* Animated 3D Golden Atomic Sphere behind hero */}
        <div className="w-full max-w-3xl h-[340px] sm:h-[420px] relative z-10">
          <AtomicCrystalSphere />
          {/* Image-2 inspired floating glass pill prompt bar overlaid cleanly over the lower arc */}
          <form
            onSubmit={handleHeroSubmit}
            className="absolute left-1/2 -translate-x-1/2 bottom-4 w-[92%] max-w-xl gold-pill-input rounded-full px-4 py-2.5 flex items-center gap-3 z-20"
          >
            <Sparkles className="w-4 h-4 text-[#F3A340] flex-shrink-0" />
            <input
              type="text"
              value={heroInput}
              onChange={(e) => setHeroInput(e.target.value)}
              placeholder="Ask CrystalGPT anything... (e.g. TiO2, LiFePO4, Compare SiC vs GaN)"
              className="flex-1 bg-transparent text-xs sm:text-sm text-[#F6F2EA] placeholder:text-[#A6A1A0] outline-none"
            />
            <button
              type="submit"
              className="p-2 rounded-full bg-[#D5A54A]/20 hover:bg-[#D5A54A] text-[#F5D08A] hover:text-[#050509] transition"
              title="Ask CrystalGPT"
            >
              <Search className="w-4 h-4" />
            </button>
          </form>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7 }}
          className="relative z-20 text-center max-w-3xl mx-auto mt-3 space-y-4"
        >
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-[#D5A54A]/35 bg-[#111015]/80 text-[10px] sm:text-[11px] font-mono tracking-[0.26em] uppercase text-[#D5A54A]">
            CRYSTAL INTELLIGENCE / PHASE 01
          </div>

          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-[0.06em] gold-gradient-text">
            CRYSTALGPT
          </h1>

          <p className="font-serif italic text-xl sm:text-3xl text-[#F6F2EA]/90">
            &ldquo;Where AI meets the science of materials.&rdquo;
          </p>

          <p className="text-xs sm:text-sm text-[#A6A1A0] max-w-xl mx-auto leading-relaxed">
            Explore crystalline materials, predict their properties and discover the atomic world through artificial intelligence.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              onClick={() => onNavigate('assistant')}
              className="px-6 py-3 rounded-full gold-glow-btn text-xs sm:text-sm font-bold inline-flex items-center gap-2 transition"
            >
              <span>Explore CrystalGPT</span>
              <ArrowRight className="w-4 h-4" />
            </button>
            <button
              onClick={() => onNavigate('studio')}
              className="px-6 py-3 rounded-full border border-[#D5A54A]/45 bg-[#111015]/80 hover:border-[#F3A340] text-[#F6F2EA] text-xs sm:text-sm font-semibold transition"
            >
              Discover the science
            </button>
          </div>
        </motion.div>
      </section>

      {/* 2. MEET CRYSTALGPT */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-20 border-t border-[#D5A54A]/10">
        <div className="text-center max-w-2xl mx-auto space-y-3 mb-12">
          <div className="text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">MEET CRYSTALGPT</div>
          <h2 className="text-3xl sm:text-4xl font-bold">Give materials a new dimension.</h2>
          <p className="font-serif italic text-lg text-[#A6A1A0]">
            From a simple chemical formula to complex crystal structures, CrystalGPT connects artificial intelligence with advanced materials discovery.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {[
            { num: '01', title: 'Understand', desc: 'Identify materials, oxidation states, polymorphs and crystal symmetry using Pymatgen, ASE & scientific databases.', icon: Cpu },
            { num: '02', title: 'Predict', desc: 'Predict physical, electronic & stability properties with composition-disjoint ML ensembles and 90% conformal uncertainty.', icon: Layers },
            { num: '03', title: 'Visualize', desc: 'Explore validated atomic arrangements, chemical bonds, supercells & coordination geometry in interactive 3D.', icon: Box },
          ].map((card) => {
            const Icon = card.icon;
            return (
              <motion.div
                key={card.num}
                whileHover={{ y: -4 }}
                className="obsidian-glass rounded-2xl p-6 space-y-4 transition"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-[#D5A54A] tracking-widest">{card.num} — {card.title.toUpperCase()}</span>
                  <Icon className="w-5 h-5 text-[#F3A340]" />
                </div>
                <h3 className="text-xl font-bold text-[#F6F2EA]">{card.title}</h3>
                <p className="text-xs sm:text-sm text-[#A6A1A0] leading-relaxed">{card.desc}</p>
              </motion.div>
            );
          })}
        </div>
      </section>

      {/* 3. HOW CRYSTALGPT WORKS (4-STEP WORKFLOW) */}
      <section className="bg-[#0B0A0C] border-y border-[#D5A54A]/10 py-20 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto">
          <div className="mb-10">
            <div className="text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">HOW CRYSTALGPT WORKS</div>
            <h2 className="text-2xl sm:text-4xl font-bold mt-1">Four-stage scientific intelligence pipeline.</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { step: 'STEP 01', title: 'INPUT', items: ['Chemical formula', 'Material name', 'CIF crystal file', 'SEM / TEM / XRD image', 'Natural-language query'] },
              { step: 'STEP 02', title: 'ANALYSIS', items: ['Parse stoichiometry', 'Resolve polymorph phases', 'Query MP, AFLOW, OQMD & NOMAD', 'OpenCV + Gemini Vision', 'Select composition/structure ML'] },
              { step: 'STEP 03', title: 'PREDICTION', items: ['Band gap & electronic class', 'Formation energy & E_hull', 'Density & unit-cell volume', 'Mechanical & dielectric (MP)', 'Calibrated 90% uncertainty'] },
              { step: 'STEP 04', title: 'VISUALIZATION', items: ['Interactive 3D lattice', 'Bonds & coordination shells', 'Supercell expansion', 'XRD & band charts', 'Downloadable PDF / MD reports'] },
            ].map((st) => (
              <div key={st.step} className="obsidian-glass rounded-2xl p-5 space-y-3">
                <div className="text-[10px] font-mono tracking-[0.22em] text-[#F3A340]">{st.step}</div>
                <div className="text-lg font-bold text-[#F6F2EA]">{st.title}</div>
                <ul className="space-y-1.5 text-xs text-[#A6A1A0]">
                  {st.items.map((it) => (
                    <li key={it} className="flex items-center gap-2">
                      <span className="w-1.5 h-1.5 rounded-full bg-[#D5A54A]" />
                      <span>{it}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 4. MATERIAL EXPLORER PREVIEW */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-20 space-y-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">EXPLORE THE ATOMIC WORLD</div>
            <h2 className="text-2xl sm:text-4xl font-bold mt-1">Every material has a story.</h2>
          </div>
          <button
            onClick={() => onNavigate('studio')}
            className="px-4 py-2 rounded-full border border-[#D5A54A]/40 hover:border-[#F3A340] text-xs font-semibold text-[#F5D08A]"
          >
            Open Crystal Studio →
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {showcase.map((m) => (
            <div
              key={m.material_id}
              onClick={() => onExploreMaterial(m.material_id)}
              className="obsidian-glass rounded-2xl p-5 cursor-pointer hover:border-[#F3A340] transition space-y-3"
            >
              <div className="flex items-center justify-between">
                <span className="text-lg font-bold text-[#F6F2EA]">{m.formula}</span>
                <span className="font-mono text-[11px] text-[#D5A54A]">{m.material_id}</span>
              </div>
              <div className="text-xs text-[#A6A1A0]">
                {m.crystal_system} • Space Group <span className="font-mono text-[#F6F2EA]">{m.space_group}</span>
              </div>
              <div className="flex items-center justify-between text-xs font-mono pt-2 border-t border-[#D5A54A]/15">
                <span>Eg: {m.band_gap_eV} eV</span>
                <span>ρ: {m.density_g_cm3} g/cm³</span>
                <span className="text-[#F5D08A]">Explore →</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 5. INTELLIGENT PREDICTION DASHBOARD & APPLICATION EXPLORER */}
      <section className="bg-[#0B0A0C] border-y border-[#D5A54A]/10 py-20 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto space-y-10">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <div className="text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">INTELLIGENT PREDICTION</div>
              <h2 className="text-2xl sm:text-4xl font-bold mt-1">Discover what materials can do.</h2>
            </div>
            <button
              onClick={() => onNavigate('research')}
              className="text-xs font-semibold text-[#F5D08A] hover:underline"
            >
              Inspect Validation Metrics &amp; OOD Benchmarks →
            </button>
          </div>

          {/* Live ML Prediction Widget */}
          <div className="obsidian-glass rounded-2xl p-6 space-y-5">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                runQuickPrediction(predFormula);
              }}
              className="flex flex-wrap gap-3"
            >
              <input
                type="text"
                value={predFormula}
                onChange={(e) => setPredFormula(e.target.value)}
                placeholder="Enter any inorganic formula (e.g. Li7La3Zr2O12, CsPbI3, GaN)"
                className="flex-1 min-w-[240px] px-4 py-2.5 rounded-xl bg-[#050509] border border-[#D5A54A]/30 text-sm text-[#F6F2EA] outline-none focus:border-[#F3A340]"
              />
              <button type="submit" disabled={predLoading} className="px-5 py-2.5 rounded-xl gold-glow-btn text-xs font-bold">
                {predLoading ? 'Predicting...' : 'Predict with ML Ensemble'}
              </button>
            </form>

            {predError && <div className="text-xs text-rose-400">{predError}</div>}

            {predResult?.predictions && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="text-[#A6A1A0]">
                    Engine: <strong className="text-[#F5D08A]">{predResult.model_tier}</strong> • Class:{' '}
                    <strong className="text-[#F6F2EA]">{predResult.electronic_classification}</strong>
                  </span>
                  <span className="px-2.5 py-0.5 rounded-full border border-[#D5A54A]/35 text-[11px] font-mono text-[#D5A54A]">
                    OOD Check: {predResult.ood_assessment?.status}
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                  {Object.entries(predResult.predictions).map(([k, p]: [string, any]) => (
                    <div key={k} className="p-3.5 rounded-xl bg-[#050509] border border-[#D5A54A]/20 space-y-1">
                      <div className="text-[11px] text-[#A6A1A0]">{p.property_name}</div>
                      <div className="text-lg font-bold font-mono text-[#F5D08A]">{p.formatted_value}</div>
                      <div className="text-[10px] text-[#D5A54A]">90% CI: {p.uncertainty_90ci}</div>
                      <div className="text-[10px] text-[#A6A1A0]">Test R²: {p.test_r2} • MAE: {p.test_mae}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Application Explorer */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { icon: BatteryCharging, title: 'Batteries & Electrolytes', note: 'Established: LiFePO4, LiCoO2 | Research: LLZO garnets (requires ionic conductivity & hull stability).' },
              { icon: Zap, title: 'Power Semiconductors', note: 'Established: SiC, GaN (wide band gap > 3 eV, high thermal conductivity & breakdown field).' },
              { icon: Sun, title: 'Photovoltaics & Optics', note: 'Established: Si, CdTe | Research: halide perovskites (direct band gap 1.1–1.8 eV).' },
              { icon: Radio, title: 'Dielectrics & Sensors', note: 'Established: BaTiO3, ZnO, SnO2 (high permittivity, piezoelectricity, surface redox sensitivity).' },
            ].map((app) => {
              const Icon = app.icon;
              return (
                <div key={app.title} className="obsidian-glass rounded-2xl p-5 space-y-2.5">
                  <Icon className="w-5 h-5 text-[#F3A340]" />
                  <div className="text-sm font-bold text-[#F6F2EA]">{app.title}</div>
                  <p className="text-xs text-[#A6A1A0] leading-relaxed">{app.note}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 6. BEYOND THE FORMULA & FROM IMAGE TO INSIGHT */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-20 grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="obsidian-glass rounded-2xl p-7 flex flex-col justify-between space-y-5">
          <div className="space-y-2">
            <div className="text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">BEYOND THE FORMULA</div>
            <h3 className="text-2xl font-bold">See the atoms. Understand the structure.</h3>
            <p className="text-xs sm:text-sm text-[#A6A1A0] leading-relaxed">
              Launch the interactive 3D Crystal Studio powered by Three.js, Pymatgen, and ASE—inspect unit cells, coordination polyhedra, Wyckoff sites, bond angles, and supercells.
            </p>
          </div>
          <button
            onClick={() => onNavigate('studio')}
            className="self-start px-5 py-2.5 rounded-full gold-glow-btn text-xs font-bold inline-flex items-center gap-2"
          >
            <Box className="w-4 h-4" />
            <span>Open 3D Crystal Studio</span>
          </button>
        </div>

        <div className="obsidian-glass rounded-2xl p-7 flex flex-col justify-between space-y-5">
          <div className="space-y-2">
            <div className="text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">FROM IMAGE TO INSIGHT</div>
            <h3 className="text-2xl font-bold">Upload an image. Discover its science.</h3>
            <p className="text-xs sm:text-sm text-[#A6A1A0] leading-relaxed">
              Analyze SEM, TEM, XRD patterns, or crystal structure diagrams with OpenCV &amp; Gemini Vision. Uploaded images remain stored permanently in your gallery until you delete them.
            </p>
          </div>
          <button
            onClick={() => onNavigate('gallery')}
            className="self-start px-5 py-2.5 rounded-full border border-[#D5A54A]/45 bg-[#111015] hover:border-[#F3A340] text-xs font-bold text-[#F5D08A] inline-flex items-center gap-2"
          >
            <Upload className="w-4 h-4" />
            <span>Upload &amp; Open Image Gallery</span>
          </button>
        </div>
      </section>

      {/* 7. PRIVATE BY DESIGN */}
      <section className="bg-[#0B0A0C] border-y border-[#D5A54A]/10 py-16 px-4 sm:px-6">
        <div className="max-w-5xl mx-auto text-center space-y-4">
          <div className="inline-flex items-center gap-2 text-[11px] font-mono tracking-[0.25em] uppercase text-[#D5A54A]">
            <Lock className="w-3.5 h-3.5" /> PRIVATE BY DESIGN
          </div>
          <h2 className="text-2xl sm:text-4xl font-bold">Your discoveries. Your control.</h2>
          <p className="text-xs sm:text-sm text-[#A6A1A0] max-w-2xl mx-auto">
            Your scientific images and material analysis history remain protected on the backend. Stored images stay available across sessions until you explicitly choose to delete them.
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-4 text-xs">
            {[
              { icon: ShieldCheck, label: 'Backend-Only API Keys' },
              { icon: Database, label: 'Persisted Conversation History' },
              { icon: Trash2, label: 'User-Controlled Deletion' },
            ].map((x) => {
              const Icon = x.icon;
              return (
                <div key={x.label} className="obsidian-glass rounded-xl p-3.5 flex items-center justify-center gap-2 text-[#F5D08A]">
                  <Icon className="w-4 h-4" />
                  <span>{x.label}</span>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 8. FINAL CALL TO ACTION */}
      <section className="relative py-24 px-4 sm:px-6 text-center overflow-hidden">
        <div className="max-w-2xl mx-auto relative z-10 space-y-4">
          <h2 className="text-3xl sm:text-5xl font-extrabold gold-gradient-text">
            Ready to explore the atomic world?
          </h2>
          <p className="font-serif italic text-lg sm:text-xl text-[#A6A1A0]">
            Start with a formula. Discover an entire universe of material possibilities.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-3">
            <button onClick={() => onNavigate('studio')} className="px-6 py-3 rounded-full gold-glow-btn text-xs sm:text-sm font-bold">
              Start Exploring
            </button>
            <button
              onClick={() => onNavigate('assistant')}
              className="px-6 py-3 rounded-full border border-[#D5A54A]/45 bg-[#111015] hover:border-[#F3A340] text-xs sm:text-sm font-semibold"
            >
              Ask CrystalGPT
            </button>
          </div>
        </div>
      </section>

      {/* 9. MINIMAL FOOTER */}
      <footer className="border-t border-[#D5A54A]/15 bg-[#050509] py-8 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4 text-xs text-[#A6A1A0]">
          <div className="flex items-center gap-2 font-bold tracking-widest uppercase text-[#F6F2EA]">
            <span className="w-2 h-2 rounded-full bg-[#F3A340]" />
            CrystalGPT — Understand the structure. Discover the properties.
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <button onClick={() => onNavigate('assistant')} className="hover:text-[#F5D08A]">AI Assistant</button>
            <button onClick={() => onNavigate('studio')} className="hover:text-[#F5D08A]">Crystal Studio</button>
            <button onClick={() => onNavigate('gallery')} className="hover:text-[#F5D08A]">Image Gallery</button>
            <button onClick={() => onNavigate('research')} className="hover:text-[#F5D08A]">ML Research</button>
          </div>
        </div>
      </footer>
    </div>
  );
};
