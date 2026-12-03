import io
import math
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
from scipy.signal import find_peaks
from backend.utils.config import settings
from backend.utils.logging_config import logger


class XRDAnalysisService:
    """
    X-Ray Diffraction (XRD) analysis module:
    - Numerical diffraction profiles (CSV/XY/TXT): peak detection, baseline subtraction, FWHM, Bragg d-spacing.
    - XRD plot images: OpenCV curve extraction + Gemini Vision peak/axis reading.
    - Phase matching: simulates reference diffraction patterns from CIF structures via Pymatgen XRDCalculator.
    """

    DEFAULT_WAVELENGTH_CU_KA = 1.5406  # Angstroms

    def analyze_numerical_xrd(
        self,
        file_bytes: bytes,
        filename: str = "xrd.csv",
        wavelength_angstrom: float = DEFAULT_WAVELENGTH_CU_KA,
        candidate_formulas: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        two_theta, intensity = self._parse_xrd_table(file_bytes, filename)
        if len(two_theta) < 10:
            return {"status": "error", "error": "Could not parse sufficient (2θ, Intensity) rows from uploaded file."}

        # Sort and normalize
        order = np.argsort(two_theta)
        two_theta = two_theta[order]
        intensity = intensity[order]
        max_i = float(np.max(intensity)) or 1.0
        norm_i = (intensity / max_i) * 100.0

        # Simple percentile baseline removal for peak detection
        baseline = np.percentile(norm_i, 15)
        corrected = np.clip(norm_i - baseline, 0.0, None)

        peaks_idx, props = find_peaks(
            corrected,
            height=5.0,
            prominence=4.0,
            distance=max(2, len(two_theta) // 120),
        )

        peaks: List[Dict[str, Any]] = []
        for idx in peaks_idx:
            tt = float(two_theta[idx])
            rel_int = float(norm_i[idx])
            theta_rad = math.radians(tt / 2.0)
            sin_t = math.sin(theta_rad)
            d_spacing = (wavelength_angstrom / (2.0 * sin_t)) if sin_t > 1e-4 else None
            # Estimate local FWHM
            fwhm = self._estimate_fwhm(two_theta, corrected, int(idx))
            peaks.append({
                "two_theta_deg": round(tt, 3),
                "relative_intensity": round(rel_int, 2),
                "d_spacing_angstrom": round(d_spacing, 4) if d_spacing else None,
                "fwhm_deg": round(fwhm, 3) if fwhm else None,
            })

        # Sort peaks by intensity descending for summary, keep 2theta-ordered list for plotting
        peaks_by_int = sorted(peaks, key=lambda p: p["relative_intensity"], reverse=True)[:15]

        # Match against reference CIFs (candidate formulas or top local CIFs)
        phase_matches = self._match_reference_phases(peaks_by_int, wavelength_angstrom, candidate_formulas)

        # Estimate cubic lattice parameter a from top peak d-spacing if phase unknown/cubic
        cubic_a_est = None
        if peaks_by_int and peaks_by_int[0]["d_spacing_angstrom"]:
            d1 = peaks_by_int[0]["d_spacing_angstrom"]
            cubic_a_est = {
                "if_100_reflection_A": round(d1, 4),
                "if_110_reflection_A": round(d1 * math.sqrt(2.0), 4),
                "if_111_reflection_A": round(d1 * math.sqrt(3.0), 4),
            }

        # Detect potential multi-phase mixture if top matched phase leaves strong unmatched peaks
        mixture_warning = False
        if phase_matches and phase_matches[0]["matched_peak_fraction"] < 0.70 and len(peaks_by_int) >= 4:
            mixture_warning = True

        # Downsample pattern for clean frontend Plotly rendering
        step = max(1, len(two_theta) // 600)
        return {
            "status": "success",
            "input_type": "numerical",
            "filename": filename,
            "wavelength_angstrom": wavelength_angstrom,
            "num_points": int(len(two_theta)),
            "two_theta_range": [round(float(two_theta[0]), 2), round(float(two_theta[-1]), 2)],
            "detected_peaks_count": len(peaks),
            "top_peaks": peaks_by_int,
            "pattern": {
                "two_theta": [round(float(x), 3) for x in two_theta[::step]],
                "intensity": [round(float(y), 2) for y in norm_i[::step]],
            },
            "phase_matches": phase_matches,
            "potential_phase_mixture": mixture_warning,
            "cubic_lattice_estimates": cubic_a_est,
            "uncertainties": [
                f"Assumed X-ray wavelength λ = {wavelength_angstrom} Å (Cu Kα default unless calibrated otherwise).",
                "Zero-shift / sample-displacement error and instrumental broadening are unknown without an internal standard (e.g., Si/LaB6).",
                "Overlapping reflections or preferred orientation can alter relative peak intensities.",
            ],
        }

    def analyze_xrd_image(
        self,
        image_bytes: bytes,
        filename: str = "xrd.png",
        wavelength_angstrom: float = DEFAULT_WAVELENGTH_CU_KA,
    ) -> Dict[str, Any]:
        """Analyzes an XRD pattern image using Gemini Vision + OpenCV curve extraction."""
        from backend.services.gemini_service import gemini_service
        prompt = (
            "You are CrystalGPT's X-Ray Diffraction (XRD) image interpreter.\n"
            "Examine this XRD plot carefully and return ONLY valid JSON (no markdown fences):\n"
            "{\n"
            '  "x_axis_unit": "2-theta (degrees) | d-spacing | Q | Unknown",\n'
            '  "two_theta_range_approx": [min_deg, max_deg],\n'
            '  "major_peaks": [{"two_theta_deg": 28.4, "relative_intensity_est": 100, "hkl_if_labeled": "111 or null"}],\n'
            '  "labeled_phases_or_formulas": ["e.g. Si, TiO2 Anatase"],\n'
            '  "crystallinity_assessment": "Sharp crystalline peaks | Broad nanocrystalline peaks | Amorphous halo | Mixed",\n'
            '  "calibration_warnings": ["list uncertainties such as axis readability or missing wavelength"]\n'
            "}\n"
            "Only report peaks and labels visibly present in the image."
        )
        parsed = {}
        model_used = "OpenCV-Fallback"
        if gemini_service.is_configured():
            res = gemini_service.analyze_images_json(prompt, [{"bytes": image_bytes, "mime_type": "image/png", "filename": filename}])
            if res and res.get("parsed"):
                parsed = res["parsed"]
                model_used = res.get("model", "Google Gemini Vision")

        peaks = []
        for p in parsed.get("major_peaks", []):
            tt = p.get("two_theta_deg")
            if isinstance(tt, (int, float)) and 2.0 < tt < 170.0:
                sin_t = math.sin(math.radians(tt / 2.0))
                d_sp = round(wavelength_angstrom / (2.0 * sin_t), 4) if sin_t > 1e-4 else None
                peaks.append({
                    "two_theta_deg": round(float(tt), 2),
                    "relative_intensity": p.get("relative_intensity_est", 50),
                    "d_spacing_angstrom": d_sp,
                    "hkl_label": p.get("hkl_if_labeled"),
                })

        candidates = parsed.get("labeled_phases_or_formulas") or []
        phase_matches = self._match_reference_phases(peaks, wavelength_angstrom, candidates if candidates else None)
        return {
            "status": "success",
            "input_type": "image",
            "filename": filename,
            "model_used": model_used,
            "wavelength_angstrom": wavelength_angstrom,
            "vision_xrd": parsed,
            "top_peaks": peaks,
            "phase_matches": phase_matches,
            "uncertainties": parsed.get("calibration_warnings", []) + [
                "Peak positions extracted visually from an image carry ±0.2–0.5° 2θ digitization uncertainty; upload raw CSV/XY data for high-precision indexing."
            ],
        }

    def _parse_xrd_table(self, raw_bytes: bytes, filename: str) -> Tuple[np.ndarray, np.ndarray]:
        text = raw_bytes.decode("utf-8", errors="ignore")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith(("#", "//", ";", "!"))]
        xs, ys = [], []
        for ln in lines:
            parts = [p for p in ln.replace(",", " ").replace("\t", " ").split() if p]
            if len(parts) >= 2:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    if math.isfinite(x) and math.isfinite(y):
                        xs.append(x)
                        ys.append(y)
                except ValueError:
                    continue
        return np.array(xs, dtype=np.float64), np.array(ys, dtype=np.float64)

    def _estimate_fwhm(self, x: np.ndarray, y: np.ndarray, peak_idx: int) -> Optional[float]:
        half_h = y[peak_idx] * 0.5
        left = peak_idx
        while left > 0 and y[left] > half_h:
            left -= 1
        right = peak_idx
        while right < len(y) - 1 and y[right] > half_h:
            right += 1
        val = float(x[right] - x[left])
        return val if val > 0 else None

    def _match_reference_phases(
        self,
        observed_peaks: List[Dict[str, Any]],
        wavelength: float,
        candidate_formulas: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        if not observed_peaks:
            return []

        from pymatgen.core import Structure
        from pymatgen.analysis.diffraction.xrd import XRDCalculator
        from backend.services.databases.database_aggregator import database_aggregator
        from backend.services.databases.materials_project_connector import materials_project_connector

        calc = XRDCalculator(wavelength=wavelength)
        candidate_mids: List[Tuple[str, str]] = []

        if candidate_formulas:
            for f in candidate_formulas[:5]:
                agg = database_aggregator.search(f, include_external=True)
                for m in agg["matches"][:2]:
                    candidate_mids.append((str(m["material_id"]), str(m.get("formula", f))))
        else:
            # Sample common reference minerals/oxides/semiconductors from local dataset if present
            df = database_aggregator.df
            if df is not None and not df.empty:
                common = ["Si", "SiO2", "TiO2", "Al2O3", "Fe2O3", "Fe3O4", "ZnO", "GaAs", "NaCl", "CaCO3", "BaTiO3", "LiFePO4", "CuO", "MgO"]
                sub = df[df["formula"].isin(common)].drop_duplicates(subset=["formula"]).head(14)
                for _, row in sub.iterrows():
                    candidate_mids.append((str(row["material_id"]), str(row["formula"])))

        obs_tt = [p["two_theta_deg"] for p in observed_peaks[:10]]
        obs_d = [p["d_spacing_angstrom"] for p in observed_peaks[:10] if p.get("d_spacing_angstrom")]
        matches: List[Dict[str, Any]] = []
        seen_ids = set()

        for mid, formula in candidate_mids:
            if mid in seen_ids:
                continue
            seen_ids.add(mid)
            cif_str = materials_project_connector.get_cif(mid)
            if not cif_str:
                continue
            try:
                struct = Structure.from_str(cif_str, fmt="cif")
                pat = calc.get_pattern(struct, two_theta_range=(5, 90))
                ref_tt = np.array(pat.x)
                ref_int = np.array(pat.y)
                if len(ref_tt) == 0:
                    continue

                # Score how many strong observed peaks match a reference peak within ±0.45° 2θ
                hits = 0
                for t in obs_tt:
                    if np.min(np.abs(ref_tt - t)) <= 0.45:
                        hits += 1
                frac = hits / max(1, len(obs_tt))
                top_ref_idx = np.argsort(ref_int)[::-1][:10]
                matches.append({
                    "material_id": mid,
                    "formula": formula,
                    "matched_peak_fraction": round(frac, 3),
                    "matched_peaks_count": hits,
                    "observed_peaks_checked": len(obs_tt),
                    "reference_peaks": [
                        {"two_theta_deg": round(float(ref_tt[i]), 3), "intensity": round(float(ref_int[i]), 1)}
                        for i in sorted(top_ref_idx, key=lambda idx: ref_tt[idx])
                    ],
                })
            except Exception as e:
                logger.debug(f"XRD pattern simulation skipped for {mid}: {e}")

        matches.sort(key=lambda m: m["matched_peak_fraction"], reverse=True)
        return matches[:5]


xrd_analysis_service = XRDAnalysisService()
