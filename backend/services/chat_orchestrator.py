import json
import re
from typing import Dict, Any, Generator, List, Optional
from backend.utils.logging_config import logger
from backend.services.formula_parser_service import formula_parser_service, COMMON_NAME_TO_FORMULA
from backend.services.material_search_service import material_search_service
from backend.services.comparison_service import comparison_service
from backend.services.image_analysis_service import image_analysis_service
from backend.services.xrd_analysis_service import xrd_analysis_service
from backend.services.gemini_service import gemini_service
from backend.services.ml_prediction_service import ml_prediction_service

CRYSTALGPT_SYSTEM_PROMPT = """You are **CrystalGPT**, an AI-powered multimodal crystalline material intelligence and property prediction assistant.

STRICT SCIENTIFIC INTEGRITY RULES:
1. NEVER fabricate numerical properties, band gaps, formation energies, elastic moduli, or atomic coordinates.
2. You are provided with a `[VERIFIED SCIENTIFIC CONTEXT]` JSON block computed by real tools (Materials Project / Local 10k DFT Dataset / AFLOW / OQMD / NOMAD / CrystalGPT ML Ensemble / Pymatgen & ASE Crystallography / OpenCV & Vision / XRD Analyzer).
3. ALWAYS clearly distinguish:
   - **[DFT]** (computed density functional theory values from Materials Project / AFLOW / OQMD / NOMAD; note that PBE DFT underestimates experimental band gaps)
   - **[ML-Predicted]** (include the 90% conformal uncertainty interval, model tier, and OOD warning if applicable)
   - **[Experimental]** (when known from reference)
   - **[Unavailable]** (explicitly state when a property such as melting point, carrier mobility, hardness, thermal conductivity, or elastic tensor is unavailable in the retrieved data — NEVER guess numbers for missing fields!)
4. Use clean GitHub-flavored Markdown, scientific tables, and LaTeX math (`$...$` and `$$...$$`) where helpful.
5. When analyzing a primary material, structure your explanation clearly (Overview, Composition & Oxidation States, Physical/Mechanical/Thermal Properties, Electronic & Band Behavior, Crystal Structure & Bonding, Thermodynamic vs Kinetic Stability, Applications [distinguishing established vs emerging research], Limitations & Uncertainties, References & Suggested Follow-ups).
6. For conversational follow-ups (e.g., "why is it stable?", "compare it with GaN", "explain for a beginner"), answer the user's specific question directly and concisely while staying grounded in the context.
"""


class ChatOrchestrator:
    """
    Handles multimodal ChatGPT-style scientific conversations:
    - Extracts chemical formulas, material names, Material IDs, or comparison targets.
    - Executes DB retrieval, ML prediction, Pymatgen/ASE crystallography, Image Vision, or XRD analysis.
    - Streams grounded Gemini responses + attaches structured UI payloads (3D structure, charts, properties, follow-ups).
    """

    def extract_targets(self, user_text: str, active_formula: Optional[str] = None) -> Dict[str, Any]:
        text = (user_text or "").strip()
        low = text.lower()

        is_compare = any(w in low for w in ("compare ", "comparison", " vs ", " versus ", "difference between"))
        targets: List[str] = []

        # 1. Look for explicit Material IDs like mp-149
        mp_ids = re.findall(r"\b(?:mp|mvc)-\d+\b", text, flags=re.IGNORECASE)
        targets.extend(mp_ids)

        # 2. Look for known material names
        for name, formula in sorted(COMMON_NAME_TO_FORMULA.items(), key=lambda x: -len(x[0])):
            if re.search(rf"\b{re.escape(name)}\b", low):
                if formula not in targets:
                    targets.append(formula)

        # 3. Look for chemical formula tokens (must have digit OR >=2 uppercase letters OR known element pair)
        tokens = re.findall(r"\b([A-Z][A-Za-z0-9().]{0,28})\b", text)
        stop_words = {
            "I", "A", "In", "At", "As", "Be", "He", "No", "On", "Or", "So", "To", "We", "Of", "Is", "It",
            "By", "Do", "Go", "If", "Me", "My", "Up", "Us", "Am", "An", "The", "And", "For", "Why", "How",
            "What", "Who", "Can", "Are", "You", "With", "Compare", "Explain", "Tell", "Show", "Analyze",
            "Predict", "Crystal", "Band", "Gap", "Density", "Energy", "Structure", "Material", "Properties",
            "SEM", "TEM", "XRD", "DFT", "CIF", "PDF", "API", "AI", "ML", "UV", "IR", "DOS", "VBM", "CBM",
        }
        for tok in tokens:
            if tok in stop_words:
                continue
            # Require at least a digit, parenthesis, or 2+ element transitions so normal English words aren't misparsed
            has_digit = any(c.isdigit() for c in tok)
            upper_count = sum(1 for c in tok if c.isupper())
            if (has_digit or upper_count >= 2 or tok in ("Si", "Ge", "Fe", "Cu", "Ti", "Al", "Au", "Ag", "Pt", "Li", "Na", "Zn", "Ga", "BN", "SiC")) and formula_parser_service.is_valid_formula(tok):
                if tok not in targets:
                    targets.append(tok)

        # Deduplicate while preserving order
        dedup: List[str] = []
        for t in targets:
            if t not in dedup:
                dedup.append(t)

        # If follow-up references active material ("compare with GaN" -> [active_formula, GaN])
        if is_compare and len(dedup) == 1 and active_formula and active_formula not in dedup:
            dedup = [active_formula, dedup[0]]
        elif not dedup and active_formula and any(
            p in low for p in ("it", "this material", "its ", "that crystal", "band gap", "stability", "structure", "applications", "compare")
        ):
            dedup = [active_formula]

        return {
            "is_comparison": is_compare and len(dedup) >= 2,
            "targets": dedup[:5],
        }

    def prepare_scientific_context(
        self,
        user_text: str,
        active_formula: Optional[str] = None,
        active_material_id: Optional[str] = None,
        images: Optional[List[Dict[str, Any]]] = None,
        xrd_file: Optional[Dict[str, Any]] = None,
        cif_file: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Executes relevant scientific engines and returns structured payload + compact LLM grounding context."""
        payload: Dict[str, Any] = {
            "material": None,
            "comparison": None,
            "vision": None,
            "xrd": None,
            "ml_prediction": None,
        }
        intent = self.extract_targets(user_text, active_formula=active_formula)

        # 1. Handle uploaded CIF directly
        if cif_file:
            from backend.services.crystal_structure_service import crystal_structure_service
            cif_str = cif_file["bytes"].decode("utf-8", errors="ignore")
            try:
                struct3d = crystal_structure_service.process_cif(cif_str, cif_file.get("filename", "uploaded.cif"), "Uploaded CIF")
                payload["material"] = {
                    "material_id": struct3d.material_id,
                    "formula": struct3d.formula,
                    "crystal_system": struct3d.symmetry.crystal_system if struct3d.symmetry else "Unknown",
                    "space_group": struct3d.symmetry.space_group_symbol if struct3d.symmetry else "Unknown",
                    "space_group_number": struct3d.symmetry.space_group_number if struct3d.symmetry else 0,
                    "structure_3d": struct3d.model_dump(),
                    "lattice": struct3d.lattice.model_dump(),
                    "properties": {},
                    "source": "User Uploaded CIF",
                }
            except Exception as e:
                payload["cif_error"] = str(e)

        # 2. Handle numerical XRD file
        if xrd_file:
            payload["xrd"] = xrd_analysis_service.analyze_numerical_xrd(
                xrd_file["bytes"],
                filename=xrd_file.get("filename", "xrd.csv"),
                candidate_formulas=intent["targets"] or None,
            )

        # 3. Handle uploaded image(s)
        if images:
            vis = image_analysis_service.analyze_images(images, user_question=user_text)
            payload["vision"] = vis
            if vis.get("vision_analysis", {}).get("is_xrd_plot") and not payload["xrd"]:
                payload["xrd"] = xrd_analysis_service.analyze_xrd_image(images[0]["bytes"], images[0].get("filename", "xrd.png"))
            if not payload["material"] and vis.get("reconstructed_material"):
                payload["material"] = vis["reconstructed_material"]

        # 4. Handle comparison or primary material search
        if intent["is_comparison"]:
            comp_res = comparison_service.compare(intent["targets"])
            if comp_res.get("status") == "success":
                payload["comparison"] = comp_res
        elif intent["targets"] and not payload["material"]:
            q = intent["targets"][0]
            # Reuse active_material_id if user is asking a follow-up about the exact same material
            if active_material_id and q == active_formula:
                det = material_search_service.get_material_detail(active_material_id)
                if det:
                    payload["material"] = det.model_dump()
            if not payload["material"]:
                sres = material_search_service.search(q, include_external=True)
                if sres.selected_material:
                    payload["material"] = sres.selected_material.model_dump()
                    payload["polymorph_matches"] = [m.model_dump() for m in sres.matches]
                    payload["external_databases_checked"] = sres.external_databases_checked

        # Attach standalone ML prediction summary for the resolved material formula
        mat_obj = payload.get("material")
        if mat_obj and mat_obj.get("formula"):
            lat = mat_obj.get("lattice") or {}
            payload["ml_prediction"] = ml_prediction_service.predict(
                formula=mat_obj["formula"],
                crystal_system=mat_obj.get("crystal_system") if mat_obj.get("crystal_system") != "Unknown" else None,
                space_group_number=mat_obj.get("space_group_number") or None,
                lattice_a_A=lat.get("a"),
                lattice_b_A=lat.get("b"),
                lattice_c_A=lat.get("c"),
                alpha_degree=lat.get("alpha"),
                beta_degree=lat.get("beta"),
                gamma_degree=lat.get("gamma"),
            )

        # Build compact grounding summary for Gemini (excluding huge coordinate arrays to keep prompt fast & clean)
        llm_ctx: Dict[str, Any] = {}
        if mat_obj:
            s3d = mat_obj.get("structure_3d") or {}
            llm_ctx["material"] = {
                "material_id": mat_obj.get("material_id"),
                "formula": mat_obj.get("formula"),
                "reduced_formula": mat_obj.get("reduced_formula"),
                "chemical_system": mat_obj.get("chemical_system"),
                "crystal_system": mat_obj.get("crystal_system"),
                "space_group": mat_obj.get("space_group"),
                "space_group_number": mat_obj.get("space_group_number"),
                "source": mat_obj.get("source"),
                "lattice": mat_obj.get("lattice"),
                "properties": mat_obj.get("properties"),
                "formula_analysis": mat_obj.get("formula_analysis"),
                "stability_assessment": mat_obj.get("stability_assessment"),
                "electronic_assessment": mat_obj.get("electronic_assessment"),
                "polymorphs_count": mat_obj.get("polymorphs_count"),
                "other_polymorphs": (mat_obj.get("other_polymorphs") or [])[:5],
                "external_references": (mat_obj.get("external_references") or [])[:6],
                "crystallography_summary": {
                    "symmetry": s3d.get("symmetry"),
                    "mean_coordination_number": s3d.get("mean_coordination_number"),
                    "bonding_character": s3d.get("bonding_character"),
                    "num_sites": len(s3d.get("sites") or []),
                    "num_bonds": len(s3d.get("bonds") or []),
                    "sample_bond_angles": (s3d.get("bond_angles") or [])[:6],
                } if s3d else None,
            }
        if payload.get("ml_prediction"):
            llm_ctx["ml_ensemble_prediction"] = payload["ml_prediction"]
        if payload.get("comparison"):
            llm_ctx["comparison"] = payload["comparison"]
        if payload.get("vision"):
            llm_ctx["vision_analysis"] = {
                k: v for k, v in payload["vision"].items() if k != "reconstructed_material"
            }
        if payload.get("xrd"):
            xrd_c = dict(payload["xrd"])
            xrd_c.pop("pattern", None)
            llm_ctx["xrd_analysis"] = xrd_c

        follow_ups = self._suggest_follow_ups(payload)
        return {
            "scientific_payload": payload,
            "llm_context": llm_ctx,
            "follow_ups": follow_ups,
        }

    def _suggest_follow_ups(self, payload: Dict[str, Any]) -> List[str]:
        mat = payload.get("material")
        if payload.get("xrd"):
            return [
                "Could this XRD pattern indicate a multi-phase mixture or preferred orientation?",
                "How do peak broadening (FWHM) and crystallite size affect these reflections?",
                "Compare the top matched phase with its polymorphs.",
            ]
        if payload.get("comparison"):
            return [
                "Which of these materials is better suited for high-power electronics or optoelectronics?",
                "Compare their thermodynamic stability and synthesis feasibility.",
                "Explain the structural origin of the band gap difference.",
            ]
        if mat:
            f = mat.get("formula", "this material")
            return [
                f"Compare {f} with a functional alternative for semiconductor or energy applications.",
                f"Explain the bonding and coordination environment of {f} in detail.",
                f"What are the synthesis challenges and thermodynamic vs kinetic stability of {f}?",
            ]
        return [
            "Analyze TiO2 and compare Rutile vs Anatase polymorphs.",
            "Predict properties for Li7La3Zr2O12 solid-state electrolyte.",
            "What determines whether an oxide is a wide-band-gap semiconductor vs insulator?",
        ]

    def stream_response(
        self,
        user_text: str,
        history: List[Dict[str, str]],
        active_formula: Optional[str] = None,
        active_material_id: Optional[str] = None,
        images: Optional[List[Dict[str, Any]]] = None,
        xrd_file: Optional[Dict[str, Any]] = None,
        cif_file: Optional[Dict[str, Any]] = None,
        prefer_pro: bool = False,
    ) -> Generator[Dict[str, Any], None, None]:
        prep = self.prepare_scientific_context(
            user_text=user_text,
            active_formula=active_formula,
            active_material_id=active_material_id,
            images=images,
            xrd_file=xrd_file,
            cif_file=cif_file,
        )

        # Emit structured scientific payload immediately so UI renders 3D viewer & property cards while text streams!
        yield {
            "type": "scientific_payload",
            "payload": prep["scientific_payload"],
            "follow_ups": prep["follow_ups"],
        }

        ctx_str = json.dumps(prep["llm_context"], default=str)[:14000]
        augmented_prompt = (
            f"USER REQUEST:\n{user_text}\n\n"
            f"[VERIFIED SCIENTIFIC CONTEXT]:\n{ctx_str}\n\n"
            "Respond scientifically, accurately, and concisely while obeying all provenance and anti-fabrication rules."
        )

        full_text_parts: List[str] = []
        model_used = "CrystalGPT Grounded Fallback"
        tokens_used = None

        if gemini_service.is_configured():
            for evt in gemini_service.stream_chat(
                system_instruction=CRYSTALGPT_SYSTEM_PROMPT,
                history=history,
                user_prompt=augmented_prompt,
                images=images,
                prefer_pro=prefer_pro,
            ):
                if evt["type"] == "chunk":
                    full_text_parts.append(evt["text"])
                    yield {"type": "chunk", "text": evt["text"]}
                elif evt["type"] == "meta":
                    model_used = evt.get("model", model_used)
                    tokens_used = evt.get("tokens_used")

        if not full_text_parts:
            fallback_md = self._build_grounded_fallback_markdown(user_text, prep["llm_context"])
            full_text_parts.append(fallback_md)
            yield {"type": "chunk", "text": fallback_md}

        yield {
            "type": "done",
            "full_text": "".join(full_text_parts),
            "model_used": model_used,
            "tokens_used": tokens_used,
            "scientific_payload": prep["scientific_payload"],
            "follow_ups": prep["follow_ups"],
        }

    def _build_grounded_fallback_markdown(self, user_text: str, ctx: Dict[str, Any]) -> str:
        sections: List[str] = []

        mat = ctx.get("material")
        if mat:
            props = mat.get("properties") or {}
            rows = []
            for k, p in props.items():
                rows.append(
                    f"| {p.get('name', k)} | {p.get('formatted_value', 'N/A')} | {p.get('method', '')} | {p.get('source', '')} |"
                )
            table = "\n".join(["| Property | Value | Method | Source |", "|---|---|---|---|"] + rows)
            elec = mat.get("electronic_assessment") or {}
            stab = mat.get("stability_assessment") or {}
            sections.append(
                f"### Material Overview: {mat.get('formula')} (`{mat.get('material_id')}`)\n"
                f"- **Crystal System:** {mat.get('crystal_system')} | **Space Group:** `{mat.get('space_group')}`\n"
                f"- **Electronic Classification:** {elec.get('classification', 'Unknown')}\n"
                f"- **Thermodynamic Status:** {stab.get('thermodynamic_status', 'Unknown')}\n"
                f"- **Primary Source:** {mat.get('source')}\n\n"
                f"### Verified Properties\n{table}"
            )

        comp = ctx.get("comparison")
        if comp and comp.get("materials"):
            mats = comp["materials"]
            header = "| Property | " + " | ".join(f"{m['formula']} (`{m['material_id']}`)" for m in mats) + " |"
            sep = "|---|" + "|".join("---" for _ in mats) + "|"
            c_rows = []
            for r in comp.get("comparison_table", []):
                vals = " | ".join(r["values"].get(m["material_id"], {}).get("formatted", "N/A") for m in mats)
                c_rows.append(f"| {r['property']} | {vals} |")
            sections.append("### Material Comparison\n" + "\n".join([header, sep] + c_rows))

        vis = ctx.get("vision_analysis")
        if vis:
            cv_list = vis.get("opencv_metrics") or []
            va = vis.get("vision_analysis") or {}
            db_checks = vis.get("database_cross_check") or []
            extracted_txt = va.get("extracted_text_and_symbols") or []
            cv_lines = [
                f"- **{m.get('filename', 'Image')}**: `{m.get('width')}×{m.get('height')}` px | "
                f"Sharpness `{m.get('sharpness_laplacian')}` | Circular features `{m.get('detected_circular_features')}` | "
                f"FFT periodicity `{m.get('fft_periodicity_ratio')}` "
                f"({'crystalline lattice signal' if m.get('crystalline_periodicity_signal') else 'non-lattice / diffuse'})"
                for m in cv_list
            ]
            cands = va.get("candidate_formulas") or []
            cand_line = (
                ", ".join(f"`{c.get('formula')}` ({c.get('confidence')})" for c in cands)
                if cands
                else "No legible chemical formula detected from raw pixels alone (type the formula name or enable an active Gemini/OpenAI key for deep visual/handwriting recognition)"
            )
            extra_lines = [
                f"- **Category:** {va.get('image_category', 'Scientific Image')}",
                f"- **Candidate Formulas:** {cand_line}",
            ]
            if extracted_txt:
                extra_lines.append("- **Extracted Text / Symbols:** " + ", ".join(f"`{t}`" for t in extracted_txt[:10]))
            if db_checks:
                matched = [f"`{d['candidate_formula']}` → `{d['top_match_id']}` ({d['source']})" for d in db_checks if d.get("top_match_id")]
                if matched:
                    extra_lines.append("- **Database Match:** " + ", ".join(matched))
            if va.get("structural_motifs"):
                extra_lines.append(f"- **Visual Summary:** {va['structural_motifs']}")
            sections.append(
                "### Scientific Image Analysis (OpenCV & Vision Pipeline)\n"
                + "\n".join(extra_lines + cv_lines)
            )

        xrd = ctx.get("xrd_analysis")
        if xrd:
            peaks = xrd.get("top_peaks") or []
            p_rows = [
                f"| {p.get('two_theta_deg')}° | {p.get('relative_intensity')}% | {p.get('d_spacing_angstrom') or '—'} Å | {p.get('fwhm_deg') or '—'}° |"
                for p in peaks[:8]
            ]
            p_tbl = "\n".join(["| 2θ | Intensity | d-spacing | FWHM |", "|---|---|---|---|"] + p_rows) if p_rows else "No significant peaks detected."
            sections.append(f"### XRD Diffraction Analysis (`{xrd.get('filename')}`)\n{p_tbl}")

        if sections:
            return "\n\n".join(sections)

        return (
            "Enter a chemical formula (e.g. `TiO2`, `GaAs`, `LiFePO4`), material name, comparison request "
            "(e.g. `Compare SiC and GaN`), `.cif` structure, or `.csv` XRD dataset to inspect verified properties and 3D crystal structures."
        )


chat_orchestrator = ChatOrchestrator()
