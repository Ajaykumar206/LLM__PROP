import base64
import io
import json
from typing import Dict, Any, List, Optional
import cv2
import numpy as np
from PIL import Image
from backend.utils.logging_config import logger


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

        # 2D FFT periodicity metric (crystalline lattice fringes / diffraction spots have high spectral peak ratio)
        f = np.fft.fft2(gray.astype(np.float32) - np.mean(gray))
        fshift = np.fft.fftshift(f)
        mag = np.abs(fshift)
        cy, cx = h // 2, w // 2
        mag[max(0, cy - 4) : cy + 5, max(0, cx - 4) : cx + 5] = 0
        fft_peak_ratio = float(np.max(mag) / (np.mean(mag) + 1e-6))

        return {
            "filename": filename,
            "width": int(w),
            "height": int(h),
            "sharpness_laplacian": round(lap_var, 2),
            "contrast_std": round(contrast_std, 2),
            "edge_density": round(edge_density, 4),
            "contour_features_count": len(significant_contours),
            "detected_circular_features": detected_circles,
            "fft_periodicity_ratio": round(fft_peak_ratio, 2),
            "crystalline_periodicity_signal": fft_peak_ratio > 60.0,
        }

    def analyze_images(
        self,
        images: List[Dict[str, Any]],  # [{"bytes": bytes, "mime_type": str, "filename": str}]
        user_question: str = "",
    ) -> Dict[str, Any]:
        """
        Runs OpenCV preprocessing + Gemini Vision structured material extraction +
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
            vision_json = {
                "image_category": "Unclassified Scientific Image",
                "visual_features": [
                    f"Resolution {r['width']}x{r['height']}, {r['detected_circular_features']} circular features, "
                    f"FFT periodicity ratio {r['fft_periodicity_ratio']}" for r in cv_reports
                ],
                "extracted_text_and_symbols": [],
                "candidate_formulas": [],
                "material_family": "Undetermined",
                "structural_motifs": "Gemini Vision unavailable or returned non-JSON; OpenCV metrics computed.",
                "crystal_symmetry_clues": "Undetermined without Gemini Vision or diffraction indexing.",
                "defects_or_microstructure": f"{sum(r['contour_features_count'] for r in cv_reports)} morphological contours detected.",
                "is_xrd_plot": False,
                "uncertainty_statement": "Image alone without spectroscopic/diffraction metadata cannot uniquely determine composition.",
                "recommended_characterization": ["XRD", "SEM-EDS", "XPS"],
            }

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
