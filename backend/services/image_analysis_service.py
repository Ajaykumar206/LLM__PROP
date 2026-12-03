import io
import json
import re
import threading
from typing import Dict, Any, List, Optional
import cv2
import numpy as np
from PIL import Image
from backend.utils.logging_config import logger

_OCR_LOCK = threading.Lock()
_OCR_ENGINE = None
_OCR_INIT_ATTEMPTED = False

_SUBSCRIPT_MAP = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_STOP_FORMULA_WORDS = {
    "I", "A", "IN", "AT", "AS", "BE", "HE", "NO", "ON", "OR", "SO", "TO", "WE",
    "OF", "IS", "IT", "BY", "DO", "GO", "IF", "ME", "MY", "UP", "US", "AM", "AN",
    "OK", "OH", "HI", "CO", "CU", "FE", "AL", "SI", "NI", "ZN", "LI", "NA", "MG",
    "CA", "PB", "AU", "AG", "PT", "HG", "CR", "MN", "TI", "GA", "SN", "BA", "SR",
    "XRD", "SEM", "TEM", "DFT", "CIF", "PDF", "RGB", "PNG", "JPG", "IMG", "EV", "NM",
    "CPS", "AU", "DEG", "FIG", "MIN", "MAX", "AVG", "STD",
}


def _get_ocr_engine():
    """Lazily initializes RapidOCR (ONNX Runtime) so startup RAM stays low until needed."""
    global _OCR_ENGINE, _OCR_INIT_ATTEMPTED
    if _OCR_INIT_ATTEMPTED:
        return _OCR_ENGINE
    with _OCR_LOCK:
        if not _OCR_INIT_ATTEMPTED:
            _OCR_INIT_ATTEMPTED = True
            try:
                from rapidocr import RapidOCR
                _OCR_ENGINE = RapidOCR()
                logger.info("RapidOCR local vision OCR engine initialized.")
            except Exception as e:
                logger.warning(f"RapidOCR unavailable: {e}")
                _OCR_ENGINE = None
    return _OCR_ENGINE


class ImageAnalysisService:
    """
    Multimodal Computer Vision + Gemini Vision pipeline for scientific material images:
    crystal structure diagrams, atomic arrangements, SEM/TEM micrographs, XRD patterns,
    chemical diagrams, and scientific plots.
    """

    def preprocess_with_opencv(self, image_bytes: bytes, filename: str = "image.png") -> Dict[str, Any]:
        """Extracts objective computer-vision metrics and generates a CLAHE-enhanced image for inspection."""
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            # Fallback via PIL
            pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Contrast Limited Adaptive Histogram Equalization (CLAHE)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced_gray = clahe.apply(gray)

        # Sharpness (Laplacian variance) and contrast
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        contrast_std = float(np.std(gray))

        # Edge & contour statistics (particles/grains/bonds)
        edges = cv2.Canny(enhanced_gray, 50, 150)
        edge_density = float(np.mean(edges > 0))
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        significant_contours = [c for c in contours if cv2.contourArea(c) > 25]

        # Circle / atomic blob detection (useful for ball-and-stick or HRTEM atomic columns)
        blurred = cv2.GaussianBlur(enhanced_gray, (5, 5), 1.2)
        circles = cv2.HoughCircles(
            blurred, cv2.HOUGH_GRADIENT, dp=1.2, minDist=max(10, min(h, w) // 40),
            param1=80, param2=28, minRadius=4, maxRadius=max(15, min(h, w) // 8)
        )
        detected_circles = int(len(circles[0])) if circles is not None else 0

        # 2D Hann-windowed FFT periodicity metric
        win = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
        centered = (gray.astype(np.float32) - np.mean(gray)) * win
        fshift = np.fft.fftshift(np.fft.fft2(centered))
        mag = np.abs(fshift)
        cy, cx = h // 2, w // 2
        mag[max(0, cy - 4) : cy + 5, max(0, cx - 4) : cx + 5] = 0
        mean_mag = float(np.mean(mag) + 1e-6)
        fft_peak_ratio = float(np.max(mag) / mean_mag)

        # Require 2D multi-directional periodicity (excludes 1D horizontal ruled notebook lines)
        horiz_band_ratio = float(np.max(mag[max(0, cy - 6) : cy + 7, :]) / mean_mag)
        vert_band_ratio = float(np.max(mag[:, max(0, cx - 6) : cx + 7]) / mean_mag)
        off_axis = mag.copy()
        off_axis[max(0, cy - 6) : cy + 7, :] = 0
        off_axis[:, max(0, cx - 6) : cx + 7] = 0
        off_axis_ratio = float(np.max(off_axis) / mean_mag)
        is_2d_periodic = (horiz_band_ratio > 60.0 and vert_band_ratio > 60.0) or off_axis_ratio > 60.0

        bright_background_ratio = float(np.mean(gray > 180))

        return {
            "filename": filename,
            "width": int(w),
            "height": int(h),
            "sharpness_laplacian": round(lap_var, 2),
            "contrast_std": round(contrast_std, 2),
            "edge_density": round(edge_density, 4),
            "bright_background_ratio": round(bright_background_ratio, 3),
            "contour_features_count": len(significant_contours),
            "detected_circular_features": detected_circles,
            "fft_periodicity_ratio": round(fft_peak_ratio, 2),
            "crystalline_periodicity_signal": is_2d_periodic and bright_background_ratio < 0.72,
        }

    @staticmethod
    def _decode_bgr(image_bytes: bytes) -> np.ndarray:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        return img

    @staticmethod
    def _extract_formulas_from_texts(texts: List[str]) -> List[Dict[str, str]]:
        from backend.services.formula_parser_service import COMMON_NAME_TO_FORMULA, formula_parser_service

        candidates: List[Dict[str, str]] = []
        seen = set()

        def _add(formula: str, confidence: str, reason: str):
            norm = formula_parser_service._canonical_formula(formula)
            if norm not in seen:
                seen.add(norm)
                candidates.append({"formula": norm, "confidence": confidence, "reason": reason})

        joined = " \n ".join(texts).translate(_SUBSCRIPT_MAP)
        # Collapse spaces inside broken OCR formulas like "C 6 H 6" or "Ti O 2" or "LiFePO 4"
        compact = re.sub(r"\b([A-Z][a-z]?)\s+(\d+)\b", r"\1\2", joined)
        compact = re.sub(r"\b([A-Z][A-Za-z0-9]*\d+)\s+([A-Z][a-z]?\d*)\b", r"\1\2", compact)

        for snippet in (joined, compact):
            low = snippet.lower()
            for name, formula in COMMON_NAME_TO_FORMULA.items():
                if len(name) >= 4 and re.search(rf"\b{re.escape(name)}\b", low):
                    _add(formula, "medium", f"Matched material name '{name}' via OCR")

            for tok in re.findall(r"\b([A-Z][A-Za-z0-9().]{1,24})\b", snippet):
                up = tok.upper()
                if up in _STOP_FORMULA_WORDS:
                    continue
                has_digit = any(c.isdigit() for c in tok)
                upper_count = sum(1 for c in tok if c.isupper())
                if (has_digit or upper_count >= 2) and formula_parser_service.is_valid_formula(tok):
                    _add(tok, "medium" if has_digit else "low", f"Extracted chemical formula token '{tok}' via OCR")

        return candidates[:5]

    def _run_local_ocr(self, images: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Runs multi-pass RapidOCR (raw + CLAHE/upscaled) to extract text and chemical formulas locally."""
        engine = _get_ocr_engine()
        if engine is None:
            return {"texts": [], "candidate_formulas": [], "ocr_available": False}

        all_texts: List[str] = []
        seen_txt = set()
        for im in images[:3]:
            try:
                bgr = self._decode_bgr(im["bytes"])
                h, w = bgr.shape[:2]
                if max(h, w) < 420:
                    scale = 2
                    bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
                elif max(h, w) > 1800:
                    scale = 1800.0 / max(h, w)
                    bgr = cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

                gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
                clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
                clahe_bgr = cv2.cvtColor(clahe, cv2.COLOR_GRAY2BGR)

                for variant in (bgr, clahe_bgr):
                    out = engine(variant)
                    txts = getattr(out, "txts", None) or []
                    for t in txts:
                        s = str(t).strip()
                        if s and s not in seen_txt:
                            seen_txt.add(s)
                            all_texts.append(s)
            except Exception as e:
                logger.warning(f"Local RapidOCR failed on {im.get('filename')}: {e}")

        return {
            "texts": all_texts[:20],
            "candidate_formulas": self._extract_formulas_from_texts(all_texts),
            "ocr_available": True,
        }

    @staticmethod
    def _classify_offline_image(
        cv_reports: List[Dict[str, Any]],
        ocr_res: Dict[str, Any],
    ) -> Dict[str, Any]:
        texts = ocr_res.get("texts") or []
        cands = ocr_res.get("candidate_formulas") or []
        joined_low = " ".join(texts).lower()

        is_xrd = any(
            kw in joined_low
            for kw in ("2theta", "2 theta", "theta", "intensity", "counts", "xrd", "diffraction", "bragg", "cu k")
        )
        avg_bright = float(np.mean([r.get("bright_background_ratio", 0.0) for r in cv_reports])) if cv_reports else 0.0
        has_periodicity = any(r.get("crystalline_periodicity_signal") for r in cv_reports)
        max_circles = max((r.get("detected_circular_features", 0) for r in cv_reports), default=0)

        if is_xrd:
            category = "XRD Pattern / Diffraction Plot"
        elif cands or (len(texts) >= 2 and avg_bright >= 0.35):
            category = "Chemical Note / Scientific Document"
        elif has_periodicity:
            category = "Atomic Lattice / Diffraction Pattern"
        elif max_circles >= 12 and avg_bright < 0.45:
            category = "Particle / Microstructure Micrograph"
        else:
            category = "Material Specimen / Scientific Image"

        return {
            "image_category": category,
            "visual_features": [
                f"Resolution {r['width']}x{r['height']}, {r['detected_circular_features']} circular features, "
                f"FFT periodicity ratio {r['fft_periodicity_ratio']}"
                for r in cv_reports
            ],
            "extracted_text_and_symbols": texts,
            "candidate_formulas": cands,
            "material_family": "Cross-checked via OCR" if cands else "Requires formula or spectroscopic metadata",
            "structural_motifs": (
                f"Detected {len(texts)} OCR text block(s) and {len(cands)} candidate formula(s)."
                if texts
                else f"Detected {sum(r['contour_features_count'] for r in cv_reports)} morphological contours."
            ),
            "crystal_symmetry_clues": (
                "2D periodic lattice signal detected in FFT."
                if has_periodicity
                else "Cannot uniquely infer crystal symmetry from raw image pixels alone."
            ),
            "defects_or_microstructure": f"{sum(r['contour_features_count'] for r in cv_reports)} morphological contours detected.",
            "is_xrd_plot": is_xrd,
            "uncertainty_statement": (
                "Extracted candidate text/formulas using local OpenCV + RapidOCR. "
                "Confirm exact stoichiometry and phase with XRD/EDS/XPS if handwritten or unlabeled."
            ),
            "recommended_characterization": ["XRD", "SEM-EDS", "XPS"],
        }

    def analyze_images(
        self,
        images: List[Dict[str, Any]],  # [{"bytes": bytes, "mime_type": str, "filename": str}]
        user_question: str = "",
    ) -> Dict[str, Any]:
        """
        Runs OpenCV preprocessing + Gemini Vision (with RapidOCR local fallback) +
        Database cross-checking & ML property completion.
        """
        from backend.services.gemini_service import gemini_service
        from backend.services.material_search_service import material_search_service

        cv_reports = [self.preprocess_with_opencv(im["bytes"], im.get("filename", "image.png")) for im in images]

        vision_prompt = (
            "You are CrystalGPT's multimodal crystallography and materials characterization vision engine.\n"
            "Analyze the uploaded scientific image(s) carefully alongside these OpenCV quantitative metrics:\n"
            f"{json.dumps(cv_reports, indent=2)}\n\n"
            f"User question/context: {user_question or 'Identify the material, structure, and properties.'}\n\n"
            "Respond ONLY with a valid JSON object using this exact schema (no markdown code fences):\n"
            "{\n"
            '  "image_category": "Crystal Structure Diagram | Atomic Arrangement / HRTEM | SEM Micrograph | TEM Micrograph | XRD Pattern | Chemical Structure Diagram | Scientific Plot | Material Photograph | Other",\n'
            '  "visual_features": ["feature 1", "feature 2"],\n'
            '  "extracted_text_and_symbols": ["symbol or label"],\n'
            '  "candidate_formulas": [{"formula": "e.g. TiO2", "confidence": "high|medium|low", "reason": "why"}],\n'
            '  "material_family": "e.g. Transition Metal Oxide / Perovskite / Semiconductor / Unknown",\n'
            '  "structural_motifs": "e.g. octahedral coordination, hexagonal lattice, grain boundaries, or N/A",\n'
            '  "crystal_symmetry_clues": "e.g. cubic, hexagonal, 6-fold symmetry, or cannot be determined from image alone",\n'
            '  "defects_or_microstructure": "visible grain boundaries, pores, dislocations, or N/A",\n'
            '  "is_xrd_plot": true_or_false,\n'
            '  "uncertainty_statement": "explicit explanation of what CANNOT be determined uniquely from an image alone (e.g. exact composition or 3D atomic coordinates from SEM/photo)",\n'
            '  "recommended_characterization": ["e.g. XRD", "EDS/XPS", "SAED"]\n'
            "}\n"
            "STRICT SCIENTIFIC INTEGRITY RULE: Never invent exact atomic coordinates or definitive chemical formulas from ordinary photographs or unlabeled SEM micrographs; list possibilities with uncertainty."
        )

        vision_json: Dict[str, Any] = {}
        model_used = "OpenCV-Only Fallback"
        if gemini_service.is_configured():
            res = gemini_service.analyze_images_json(vision_prompt, images)
            if res and res.get("parsed"):
                vision_json = res["parsed"]
                model_used = res.get("model", "Google Gemini Vision")

        if not vision_json:
            ocr_res = self._run_local_ocr(images)
            vision_json = self._classify_offline_image(cv_reports, ocr_res)
            model_used = "OpenCV + RapidOCR" if ocr_res.get("ocr_available") else "OpenCV Local Pipeline"

        # Cross-check candidate formulas against Materials Project / local database
        cross_checked: List[Dict[str, Any]] = []
        primary_material = None
        for cand in vision_json.get("candidate_formulas", [])[:3]:
            f = (cand.get("formula") or "").strip()
            if not f:
                continue
            search_res = material_search_service.search(f, include_external=True)
            entry = {
                "candidate_formula": f,
                "confidence": cand.get("confidence", "low"),
                "reason": cand.get("reason", ""),
                "database_matches_count": search_res.count,
                "top_match_id": search_res.selected_material.material_id if search_res.selected_material else None,
                "source": search_res.source,
            }
            cross_checked.append(entry)
            if primary_material is None and search_res.selected_material is not None:
                primary_material = search_res.selected_material.model_dump()

        return {
            "status": "success",
            "model_used": model_used,
            "opencv_metrics": cv_reports,
            "vision_analysis": vision_json,
            "database_cross_check": cross_checked,
            "reconstructed_material": primary_material,
        }


image_analysis_service = ImageAnalysisService()
