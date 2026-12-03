from typing import Dict, Any, List, Optional, Tuple
from backend.utils.logging_config import logger
from backend.services.formula_parser_service import formula_parser_service
from backend.services.databases.base import make_provenance_property
from backend.services.databases.database_aggregator import database_aggregator
from backend.services.databases.materials_project_connector import materials_project_connector
from backend.services.crystal_structure_service import crystal_structure_service
from backend.services.ml_prediction_service import ml_prediction_service
from backend.schemas.material_schema import (
    SearchResponse,
    MaterialDetail,
    MaterialSummary,
    PolymorphOption,
    PropertyValue,
    LatticeInfo,
)


class MaterialSearchService:
    """
    Orchestrates material identification, multi-database retrieval (Local + MP + AFLOW + OQMD + NOMAD),
    polymorph disambiguation, ML gap-filling with strict provenance, and 3D crystallography.
    """

    @property
    def df(self):
        return database_aggregator.df

    def search(self, raw_query: str, include_external: bool = True) -> SearchResponse:
        query = (raw_query or "").strip()
        if not query:
            return SearchResponse(
                query=query,
                count=0,
                matches=[],
                requires_polymorph_selection=False,
                source="None",
                message="Please enter a chemical formula, material name, or Material ID.",
            )

        agg = database_aggregator.search(query, include_external=include_external)
        norm_formula = agg["normalized_formula"]
        all_matches = agg["matches"]
        external_refs = agg["external_refs"]
        dbs_checked = agg["databases_checked"]

        if not all_matches:
            # If formula is valid even though not in MP/local, return an ML-predicted + formula-analyzed virtual summary
            if agg["is_valid_formula"]:
                detail = self._build_ml_only_detail(norm_formula, external_refs)
                return SearchResponse(
                    query=query,
                    normalized_formula=norm_formula,
                    count=1 if detail else 0,
                    matches=[],
                    selected_material=detail,
                    requires_polymorph_selection=False,
                    source="Formula Analysis + CrystalGPT ML Ensemble (No DB Structure Match)",
                    message=(
                        f"No exact crystal entry found in local/MP databases for '{norm_formula}'. "
                        "Showing verified stoichiometric analysis and ML-predicted properties with uncertainty intervals."
                    ),
                    external_databases_checked=dbs_checked,
                )
            return SearchResponse(
                query=query,
                normalized_formula=norm_formula,
                count=0,
                matches=[],
                requires_polymorph_selection=False,
                source="None",
                message=f"Could not resolve '{query}' to a known material or valid chemical formula.",
                external_databases_checked=dbs_checked,
            )

        summary_list: List[MaterialSummary] = [
            MaterialSummary(
                material_id=str(m["material_id"]),
                formula=str(m.get("formula", norm_formula)),
                crystal_system=str(m.get("crystal_system") or "Unknown"),
                space_group=str(m.get("space_group") or "Unknown"),
                space_group_number=int(m.get("space_group_number") or 0),
                energy_above_hull_eV_atom=round(float(m["energy_above_hull_eV_atom"]), 4) if m.get("energy_above_hull_eV_atom") is not None else None,
                is_stable=bool(m["is_stable"]) if m.get("is_stable") is not None else None,
                band_gap_eV=round(float(m["band_gap_eV"]), 3) if m.get("band_gap_eV") is not None else None,
                density_g_cm3=round(float(m["density_g_cm3"]), 3) if m.get("density_g_cm3") is not None else None,
                source=str(m.get("source_database") or "Local Dataset"),
            )
            for m in all_matches
        ]

        primary = all_matches[0]
        detail = self.get_material_detail(
            str(primary["material_id"]),
            record=primary,
            all_polymorph_records=all_matches,
            external_refs=external_refs,
        )
        sources_used = sorted({str(m.get("source_database") or "Local Dataset") for m in all_matches})

        return SearchResponse(
            query=query,
            normalized_formula=norm_formula,
            count=len(all_matches),
            matches=summary_list,
            selected_material=detail,
            requires_polymorph_selection=len(all_matches) > 1,
            source=" + ".join(sources_used),
            message=f"Found {len(all_matches)} crystal phase(s) for '{norm_formula}'.",
            external_databases_checked=dbs_checked,
        )

    def get_material_detail(
        self,
        material_id: str,
        record: Optional[Dict[str, Any]] = None,
        all_polymorph_records: Optional[List[Dict[str, Any]]] = None,
        external_refs: Optional[List[Dict[str, Any]]] = None,
        supercell: Tuple[int, int, int] = (1, 1, 1),
    ) -> Optional[MaterialDetail]:
        if record is None:
            record = database_aggregator.get_by_id(material_id)
        if record is None:
            return None

        mid = str(record["material_id"])
        formula = str(record.get("formula", ""))
        src_db = str(record.get("source_database") or "Local MP-10K DFT Dataset")
        method = str(record.get("method") or "DFT")

        formula_info = formula_parser_service.analyze_formula(formula)
        reduced = formula_info["reduced_formula"] if formula_info else formula
        elements = formula_info["elements"] if formula_info else []
        chemsys = formula_info["chemical_system"] if formula_info else str(record.get("chemical_system") or "")

        # Fetch polymorph siblings if not passed
        if all_polymorph_records is None and formula:
            agg = database_aggregator.search(formula, include_external=False)
            all_polymorph_records = agg["matches"]

        # Retrieve and process CIF into validated 3D structure
        cif_str = materials_project_connector.get_cif(mid)
        structure_3d = None
        if cif_str:
            try:
                structure_3d = crystal_structure_service.process_cif(cif_str, mid, formula, supercell=supercell)
            except Exception as e:
                logger.warning(f"CIF processing error for {mid}: {e}")

        # Build lattice info from structure_3d or record fields
        if structure_3d:
            lattice_info = structure_3d.lattice
            cs = structure_3d.symmetry.crystal_system if structure_3d.symmetry and structure_3d.symmetry.crystal_system != "Unknown" else str(record.get("crystal_system") or "Unknown")
            spg = structure_3d.symmetry.space_group_symbol if structure_3d.symmetry and structure_3d.symmetry.space_group_symbol != "P1" else str(record.get("space_group") or "Unknown")
            spg_num = structure_3d.symmetry.space_group_number if structure_3d.symmetry and structure_3d.symmetry.space_group_number > 1 else int(record.get("space_group_number") or 0)
        else:
            cs = str(record.get("crystal_system") or "Unknown")
            spg = str(record.get("space_group") or "Unknown")
            spg_num = int(record.get("space_group_number") or 0)
            a = record.get("lattice_a_A")
            b = record.get("lattice_b_A")
            c = record.get("lattice_c_A")
            if all(isinstance(v, (int, float)) for v in (a, b, c)):
                lattice_info = LatticeInfo(
                    a=round(float(a), 4),
                    b=round(float(b), 4),
                    c=round(float(c), 4),
                    alpha=round(float(record.get("alpha_degree") or 90.0), 2),
                    beta=round(float(record.get("beta_degree") or 90.0), 2),
                    gamma=round(float(record.get("gamma_degree") or 90.0), 2),
                    volume=round(float(record.get("volume_A3") or 0.0), 3),
                )
            else:
                lattice_info = None

        # Run ML ensemble prediction for comparison & missing-property completion (always clearly labeled ML-Predicted!)
        ml_res = ml_prediction_service.predict(
            formula=formula,
            crystal_system=cs if cs != "Unknown" else None,
            space_group_number=spg_num if spg_num > 0 else None,
            volume_A3=record.get("volume_A3"),
            number_of_sites=record.get("number_of_sites"),
            lattice_a_A=lattice_info.a if lattice_info else None,
            lattice_b_A=lattice_info.b if lattice_info else None,
            lattice_c_A=lattice_info.c if lattice_info else None,
            alpha_degree=lattice_info.alpha if lattice_info else None,
            beta_degree=lattice_info.beta if lattice_info else None,
            gamma_degree=lattice_info.gamma if lattice_info else None,
        )
        ml_preds = ml_res.get("predictions", {}) if ml_res.get("status") == "success" else {}

        properties: Dict[str, PropertyValue] = {}

        def _add_prop(key: str, label: str, val: Any, unit: str, desc: str = "", ml_key: Optional[str] = None):
            if val is not None and str(val).lower() != "nan":
                properties[key] = PropertyValue(**make_provenance_property(
                    name=label, value=float(val), unit=unit, source_database=src_db,
                    method=method, material_id=mid, description=desc,
                ))
            elif ml_key and ml_key in ml_preds:
                mp = ml_preds[ml_key]
                properties[key] = PropertyValue(**make_provenance_property(
                    name=label, value=float(mp["predicted_value"]), unit=unit,
                    source_database=f"CrystalGPT ML ({mp['model_name']})",
                    method="ML-Predicted", material_id=mid,
                    uncertainty=mp.get("uncertainty_90ci"),
                    conditions=f"Predicted ({ml_res['ood_assessment']['status']})",
                    description=f"{desc} [ML fallback; Test MAE={mp.get('test_mae')}]".strip(),
                ))

        _add_prop("band_gap", "Electronic Band Gap", record.get("band_gap_eV"), "eV", "DFT Kohn-Sham band gap (note: PBE DFT typically underestimates experimental band gaps).", "band_gap_eV")
        _add_prop("formation_energy", "Formation Energy per Atom", record.get("formation_energy_eV_atom"), "eV/atom", "Enthalpy of formation relative to elemental ground states.", "formation_energy_eV_atom")
        _add_prop("energy_above_hull", "Energy Above Convex Hull", record.get("energy_above_hull_eV_atom"), "eV/atom", "Thermodynamic driving force toward decomposition (0 = on convex hull).", "energy_above_hull_eV_atom")
        _add_prop("density", "Mass Density", record.get("density_g_cm3"), "g/cm³", "Crystallographic mass density.", "density_g_cm3")
        _add_prop("volume", "Unit Cell Volume", record.get("volume_A3"), "Å³", "Primitive/conventional unit cell volume.")
        _add_prop("total_magnetization", "Total Magnetization", record.get("total_magnetization"), "μB", "Total magnetic moment per unit cell.")
        _add_prop("efermi", "Fermi Energy", record.get("efermi_eV"), "eV", "Fermi level energy.")
        _add_prop("vbm", "Valence Band Maximum (VBM)", record.get("vbm_eV"), "eV", "Valence band edge energy.")
        _add_prop("cbm", "Conduction Band Minimum (CBM)", record.get("cbm_eV"), "eV", "Conduction band edge energy.")
        _add_prop("bulk_modulus", "Bulk Modulus (VRH)", record.get("bulk_modulus_GPa"), "GPa", "Voigt-Reuss-Hill resistance to uniform compression.")
        _add_prop("shear_modulus", "Shear Modulus (VRH)", record.get("shear_modulus_GPa"), "GPa", "Voigt-Reuss-Hill resistance to shear deformation.")
        _add_prop("youngs_modulus", "Young's Modulus (Derived VRH)", record.get("youngs_modulus_GPa"), "GPa", "Derived from VRH bulk and shear moduli: 9KG/(3K+G).")
        _add_prop("poissons_ratio", "Poisson's Ratio (Derived VRH)", record.get("poissons_ratio"), "", "Derived from VRH bulk and shear moduli.")
        _add_prop("elastic_anisotropy", "Universal Elastic Anisotropy", record.get("elastic_anisotropy"), "", "Ranganathan-Ostoja-Starzewski elastic anisotropy index.")
        _add_prop("dielectric_total", "Static Dielectric Constant (Total)", record.get("dielectric_total"), "", "Total relative permittivity (electronic + ionic).")
        _add_prop("dielectric_electronic", "High-Frequency Dielectric Constant", record.get("dielectric_electronic"), "", "Electronic contribution to permittivity (ε∞).")
        if formula_info:
            properties["molar_mass"] = PropertyValue(**make_provenance_property(
                name="Formula Molar Mass", value=formula_info["molar_mass_g_mol"], unit="g/mol",
                source_database="IUPAC Atomic Weights (Pymatgen)", method="Derived", material_id=mid,
            ))

        # Electronic & Stability assessments grounded in real values
        bg_val = properties["band_gap"].value if "band_gap" in properties else None
        ehull_val = properties["energy_above_hull"].value if "energy_above_hull" in properties else None
        fe_val = properties["formation_energy"].value if "formation_energy" in properties else None

        electronic_assessment = self._assess_electronic(bg_val, record.get("is_gap_direct"), properties.get("band_gap"))
        stability_assessment = self._assess_stability(ehull_val, fe_val, record.get("is_stable"))

        polymorphs: List[PolymorphOption] = []
        if all_polymorph_records:
            for p in all_polymorph_records:
                if str(p["material_id"]) != mid:
                    polymorphs.append(PolymorphOption(
                        material_id=str(p["material_id"]),
                        formula=str(p.get("formula", formula)),
                        crystal_system=str(p.get("crystal_system") or "Unknown"),
                        space_group=str(p.get("space_group") or "Unknown"),
                        space_group_number=int(p.get("space_group_number") or 0),
                        energy_above_hull_eV_atom=round(float(p["energy_above_hull_eV_atom"]), 4) if p.get("energy_above_hull_eV_atom") is not None else None,
                        is_stable=bool(p["is_stable"]) if p.get("is_stable") is not None else None,
                        band_gap_eV=round(float(p["band_gap_eV"]), 3) if p.get("band_gap_eV") is not None else None,
                        density_g_cm3=round(float(p["density_g_cm3"]), 3) if p.get("density_g_cm3") is not None else None,
                        volume_A3=round(float(p["volume_A3"]), 3) if p.get("volume_A3") is not None else None,
                        source=str(p.get("source_database") or "Local Dataset"),
                    ))

        return MaterialDetail(
            material_id=mid,
            formula=formula,
            reduced_formula=reduced,
            composition=str(record.get("composition") or reduced),
            elements=elements,
            chemical_system=chemsys,
            crystal_system=cs,
            space_group=spg,
            space_group_number=spg_num,
            properties=properties,
            lattice=lattice_info,
            structure_3d=structure_3d,
            polymorphs_count=len(all_polymorph_records) if all_polymorph_records else 1,
            other_polymorphs=polymorphs,
            source=src_db,
            external_references=external_refs or [],
            formula_analysis=formula_info,
            stability_assessment=stability_assessment,
            electronic_assessment=electronic_assessment,
        )

    def _build_ml_only_detail(self, formula: str, external_refs: List[Dict[str, Any]]) -> Optional[MaterialDetail]:
        formula_info = formula_parser_service.analyze_formula(formula)
        if not formula_info:
            return None
        ml_res = ml_prediction_service.predict(formula=formula)
        if ml_res.get("status") != "success":
            return None

        preds = ml_res["predictions"]
        ood = ml_res["ood_assessment"]
        properties: Dict[str, PropertyValue] = {}
        for k, mp in preds.items():
            short_k = k.replace("_eV_atom", "").replace("_eV", "").replace("_g_cm3", "")
            properties[short_k] = PropertyValue(**make_provenance_property(
                name=mp["property_name"],
                value=mp["predicted_value"],
                unit=mp["unit"],
                source_database=f"CrystalGPT ML ({mp['model_name']})",
                method="ML-Predicted",
                conditions=f"Composition-Only Inference ({ood['status']})",
                uncertainty=mp["uncertainty_90ci"],
                description=f"Test MAE={mp.get('test_mae')}, Test R²={mp.get('test_r2')}",
            ))
        properties["molar_mass"] = PropertyValue(**make_provenance_property(
            name="Formula Molar Mass", value=formula_info["molar_mass_g_mol"], unit="g/mol",
            source_database="IUPAC Atomic Weights (Pymatgen)", method="Derived",
        ))

        bg_val = preds.get("band_gap_eV", {}).get("predicted_value")
        ehull_val = preds.get("energy_above_hull_eV_atom", {}).get("predicted_value")
        fe_val = preds.get("formation_energy_eV_atom", {}).get("predicted_value")

        return MaterialDetail(
            material_id=f"ml-{formula_info['reduced_formula']}",
            formula=formula_info["formula"],
            reduced_formula=formula_info["reduced_formula"],
            composition=formula_info["reduced_formula"],
            elements=formula_info["elements"],
            chemical_system=formula_info["chemical_system"],
            crystal_system="Unresolved (No experimental/DFT CIF)",
            space_group="Unresolved",
            space_group_number=0,
            properties=properties,
            lattice=None,
            structure_3d=None,
            polymorphs_count=0,
            other_polymorphs=[],
            source="CrystalGPT Composition-Only ML Ensemble",
            external_references=external_refs,
            formula_analysis=formula_info,
            stability_assessment=self._assess_stability(ehull_val, fe_val, None, is_ml=True),
            electronic_assessment=self._assess_electronic(bg_val, None, properties.get("band_gap"), is_ml=True),
        )

    def _assess_electronic(self, bg: Optional[float], is_direct: Optional[bool], prop_obj: Optional[PropertyValue], is_ml: bool = False) -> Dict[str, Any]:
        if bg is None:
            return {"classification": "Unavailable", "note": "Band gap data unavailable."}
        if bg <= 0.02:
            cls = "Conductor / Metallic"
        elif bg <= 2.0:
            cls = "Semiconductor (Narrow/Standard Gap)"
        elif bg <= 3.6:
            cls = "Wide-Band-Gap Semiconductor"
        else:
            cls = "Insulator / Ultra-Wide-Band-Gap"
        gap_type = "Direct" if is_direct is True else ("Indirect" if is_direct is False else "Unspecified")
        return {
            "classification": cls,
            "band_gap_eV": bg,
            "gap_type": gap_type,
            "provenance": "ML-Predicted" if is_ml or (prop_obj and prop_obj.is_predicted) else "DFT (GGA/PBE — typically underestimates experimental gap by ~30–50%)",
        }

    def _assess_stability(self, ehull: Optional[float], fe: Optional[float], is_stable: Optional[bool], is_ml: bool = False) -> Dict[str, Any]:
        if ehull is None:
            return {"thermodynamic_status": "Unknown", "note": "Energy above convex hull unavailable; stability cannot be inferred from formula alone."}
        if ehull <= 0.015 or is_stable is True:
            status = "Thermodynamically Stable (On/Near Convex Hull)"
        elif ehull <= 0.10:
            status = "Metastable (Synthesizable Candidate)"
        else:
            status = "Thermodynamically Unstable (High Decomposition Driving Force)"
        return {
            "thermodynamic_status": status,
            "energy_above_hull_eV_atom": ehull,
            "formation_energy_eV_atom": fe,
            "kinetic_note": "Thermodynamic stability (ΔH_hull) reflects equilibrium phase preference at 0 K; kinetic barriers can allow metastable phases (e.g., diamond, anatase) to persist.",
            "provenance": "ML-Predicted" if is_ml else "DFT Convex Hull",
        }


material_search_service = MaterialSearchService()
