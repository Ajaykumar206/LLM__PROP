import React, { useEffect, useState } from 'react';
import { Upload, Trash2, Search, Image as ImageIcon, Sparkles, ShieldCheck, AlertCircle, X } from 'lucide-react';
import { analyzeImagesUpload, deleteGalleryImage, getGalleryImages } from '../services/crystalgptApi';

interface GalleryPageProps {
  onAskAboutImage?: (prompt: string) => void;
}

export const GalleryPage: React.FC<GalleryPageProps> = ({ onAskAboutImage }) => {
  const [items, setItems] = useState<any[]>([]);
  const [searchQ, setSearchQ] = useState('');
  const [category, setCategory] = useState('all');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [question, setQuestion] = useState('Identify the image category, visible structural motifs, and candidate materials.');
  const [selectedItem, setSelectedItem] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadGallery = async () => {
    try {
      const res = await getGalleryImages(searchQ, category);
      setItems(res.items || []);
    } catch {
      // ignore initial error
    }
  };

  useEffect(() => {
    loadGallery();
  }, [searchQ, category]);

  const handleUpload = async (files: File[]) => {
    if (!files.length) return;
    setUploading(true);
    setUploadProgress(30);
    setError(null);
    try {
      const timer = setInterval(() => setUploadProgress((p) => Math.min(88, p + 12)), 350);
      const res = await analyzeImagesUpload(files, question);
      clearInterval(timer);
      setUploadProgress(100);
      await loadGallery();
      if (res.stored_assets?.[0]) {
        setSelectedItem({
          ...res.stored_assets[0],
          image_category: res.vision_analysis?.image_category,
          candidate_formulas: res.vision_analysis?.candidate_formulas || [],
          analysis: {
            question,
            model_used: res.model_used,
            vision_analysis: res.vision_analysis,
            database_cross_check: res.database_cross_check,
          },
        });
      }
    } catch (err: any) {
      setError(err.message || 'Image upload failed');
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 600);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteGalleryImage(id);
      if (selectedItem?.id === id) setSelectedItem(null);
      await loadGallery();
    } catch (err: any) {
      setError(err.message || 'Delete failed');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#D5A54A]">
            FROM IMAGE TO INSIGHT
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-[#F6F2EA] mt-1">
            Scientific Image Analysis & Permanent Gallery
          </h1>
          <p className="text-xs sm:text-sm text-[#A6A1A0] mt-1 max-w-2xl">
            Upload SEM, TEM, XRD plots, crystal diagrams, or atomic arrangements. Images are preprocessed with OpenCV, analyzed by Gemini Vision, and preserved until you explicitly delete them.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-300 text-xs">
          <ShieldCheck className="w-3.5 h-3.5" />
          <span>Protected Storage • User-Controlled Deletion</span>
        </div>
      </div>

      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const fs = Array.from(e.dataTransfer.files || []).filter((f) => f.type.startsWith('image/'));
          handleUpload(fs);
        }}
        className="obsidian-glass rounded-2xl p-6 border-dashed border-[#D5A54A]/40 space-y-4"
      >
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Optional scientific question for the uploaded image..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-[#050509] border border-[#D5A54A]/25 text-xs sm:text-sm text-[#F6F2EA] outline-none focus:border-[#F3A340]"
          />
          <label className="px-5 py-2.5 rounded-xl gold-glow-btn text-xs font-bold cursor-pointer flex items-center justify-center gap-2">
            <Upload className="w-4 h-4" />
            <span>{uploading ? 'Analyzing...' : 'Upload Image(s)'}</span>
            <input
              type="file"
              accept="image/*"
              multiple
              className="hidden"
              onChange={(e) => {
                handleUpload(Array.from(e.target.files || []));
                e.target.value = '';
              }}
            />
          </label>
        </div>

        {uploadProgress > 0 && (
          <div className="w-full h-1.5 rounded-full bg-[#050509] overflow-hidden">
            <div className="h-full bg-gradient-to-r from-[#D5A54A] to-[#F3A340] transition-all" style={{ width: `${uploadProgress}%` }} />
          </div>
        )}

        <p className="text-[11px] text-[#A6A1A0]">
          Drag & drop or tap to upload PNG, JPEG, WEBP, or TIFF (max 15 MB). Ordinary micrographs never claim exact chemical coordinates without spectroscopic/diffraction support.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 flex items-center gap-2">
          <AlertCircle className="w-4 h-4" />
          <span>{error}</span>
        </div>
      )}

      {/* Search & Filter */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex-1 min-w-[220px] flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#111015] border border-[#D5A54A]/25">
          <Search className="w-4 h-4 text-[#D5A54A]" />
          <input
            type="text"
            value={searchQ}
            onChange={(e) => setSearchQ(e.target.value)}
            placeholder="Filter gallery by filename, category, or candidate formula..."
            className="w-full bg-transparent text-xs text-[#F6F2EA] outline-none"
          />
        </div>

        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-3.5 py-2 rounded-xl bg-[#111015] border border-[#D5A54A]/25 text-xs text-[#F6F2EA]"
        >
          <option value="all">All Categories</option>
          <option value="Crystal">Crystal Diagrams</option>
          <option value="SEM">SEM Micrographs</option>
          <option value="TEM">TEM / HRTEM</option>
          <option value="XRD">XRD Patterns</option>
          <option value="Plot">Scientific Plots</option>
        </select>
      </div>

      {/* Gallery Grid */}
      {items.length === 0 ? (
        <div className="obsidian-glass rounded-2xl p-10 text-center text-[#A6A1A0] space-y-2">
          <ImageIcon className="w-10 h-10 mx-auto opacity-40 text-[#D5A54A]" />
          <div className="text-sm font-medium text-[#F6F2EA]">No stored images yet</div>
          <p className="text-xs max-w-md mx-auto">
            Upload a crystal diagram, SEM/TEM micrograph, or XRD image above to store it permanently with full AI & OpenCV analysis until you delete it.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((item) => (
            <div key={item.id} className="obsidian-glass rounded-2xl overflow-hidden flex flex-col">
              <div
                onClick={() => setSelectedItem(item)}
                className="h-48 bg-[#050509] cursor-pointer relative overflow-hidden group"
              >
                <img src={item.image_url} alt={item.filename} className="w-full h-full object-cover group-hover:scale-105 transition duration-500" />
                <span className="absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#050509]/85 border border-[#D5A54A]/40 text-[#F5D08A]">
                  {item.image_category}
                </span>
              </div>
              <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                <div>
                  <div className="text-xs font-bold text-[#F6F2EA] truncate">{item.filename}</div>
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {(item.candidate_formulas || []).slice(0, 3).map((c: any, idx: number) => (
                      <span key={idx} className="px-2 py-0.5 rounded-md bg-[#D5A54A]/15 text-[#F5D08A] font-mono text-[10px] border border-[#D5A54A]/30">
                        {c.formula} ({c.confidence})
                      </span>
                    ))}
                  </div>
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-[#D5A54A]/15">
                  <button
                    onClick={() => setSelectedItem(item)}
                    className="text-xs text-[#F5D08A] hover:underline font-medium"
                  >
                    Inspect Analysis
                  </button>
                  <button
                    onClick={() => handleDelete(item.id)}
                    className="p-1.5 rounded-lg hover:bg-rose-500/15 text-[#A6A1A0] hover:text-rose-400 transition"
                    title="Permanently Delete Image"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Detail Modal */}
      {selectedItem && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="obsidian-glass rounded-2xl max-w-3xl w-full max-h-[88vh] overflow-y-auto p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-sm font-bold text-[#F6F2EA]">{selectedItem.filename}</div>
                <div className="text-xs text-[#D5A54A]">{selectedItem.image_category}</div>
              </div>
              <button onClick={() => setSelectedItem(null)} className="p-1.5 rounded-lg hover:bg-white/10">
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <img src={selectedItem.image_url} alt={selectedItem.filename} className="w-full rounded-xl border border-[#D5A54A]/25 object-contain max-h-72 bg-[#050509]" />
              <div className="space-y-2.5 text-xs">
                <div className="font-bold text-[#F5D08A]">Vision & Crystallographic Findings</div>
                <div className="text-[#A6A1A0]">
                  <strong className="text-[#F6F2EA]">Family:</strong> {selectedItem.analysis?.vision_analysis?.material_family || 'Undetermined'}
                </div>
                <div className="text-[#A6A1A0]">
                  <strong className="text-[#F6F2EA]">Motifs:</strong> {selectedItem.analysis?.vision_analysis?.structural_motifs || '—'}
                </div>
                <div className="text-[#A6A1A0]">
                  <strong className="text-[#F6F2EA]">Symmetry Clues:</strong> {selectedItem.analysis?.vision_analysis?.crystal_symmetry_clues || '—'}
                </div>
                <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-[11px]">
                  {selectedItem.analysis?.vision_analysis?.uncertainty_statement}
                </div>
                {onAskAboutImage && (
                  <button
                    onClick={() => {
                      const cands = (selectedItem.candidate_formulas || []).map((c: any) => c.formula).join(', ');
                      onAskAboutImage(`Discuss my uploaded ${selectedItem.image_category} image (${selectedItem.filename}). Candidate materials: ${cands || 'unknown'}.`);
                      setSelectedItem(null);
                    }}
                    className="w-full py-2 rounded-xl gold-glow-btn text-xs font-bold flex items-center justify-center gap-1.5"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Discuss in CrystalGPT Assistant</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
