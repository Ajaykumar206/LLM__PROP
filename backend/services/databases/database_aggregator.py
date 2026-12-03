from typing import Dict, Any, List, Optional
import pandas as pd
from backend.utils.config import settings
from backend.utils.logging_config import logger
from backend.services.formula_parser_service import formula_parser_service
from backend.services.databases.materials_project_connector import materials_project_connector
from backend.services.databases.aflow_connector import aflow_connector
from backend.services.databases.oqmd_connector import oqmd_connector
from backend.services.databases.nomad_connector import nomad_connector
from backend.services.databases.pubchem_connector import pubchem_connector


class DatabaseAggregator:
    """
    Unified multi-database scientific material retriever.
    Prioritizes: Local 10,000-Material DFT Dataset -> Materials Project API -> AFLOW -> OQMD -> NOMAD -> PubChem.
    Preserves exact source attribution and never mixes DFT, Experimental, and ML-predicted properties.
    """

    def __init__(self):
        self.df: Optional[pd.DataFrame] = None
        self._load_local()

    def _load_local(self):
        path = settings.PROCESSED_DATA_PATH if settings.PROCESSED_DATA_PATH.exists() else settings.RAW_DATA_PATH
        if path.exists():
            try:
                self.df = pd.read_csv(path)
                # Precompute reduced formula column for exact composition matching
                from ml.featurizer import get_reduced_formula
                self.df["_reduced"] = self.df["formula"].astype(str).apply(get_reduced_formula)
                logger.info(f"DatabaseAggregator loaded {len(self.df)} local DFT materials.")
            except Exception as e:
                logger.warning(f"Could not load local CSV in DatabaseAggregator: {e}")

    def search(self, query: str, include_external: bool = True) -> Dict[str, Any]:
        q = (query or "").strip()
        if not q:
            return {"query": q, "normalized_formula": "", "matches": [], "external_refs": [], "databases_checked": []}

        norm_formula, matched_name = formula_parser_service.resolve_query_to_formula(q)
        databases_checked: List[str] = ["Local DFT Dataset (10,000 materials)"]

        # If not valid formula yet, try PubChem name resolution
        if not formula_parser_service.is_valid_formula(norm_formula) and include_external:
            databases_checked.append("PubChem (Name Resolution)")
            pc = pubchem_connector.resolve_name(q)
            if pc and pc.get("formula") and formula_parser_service.is_valid_formula(pc["formula"]):
                norm_formula = pc["formula"]
                matched_name = pc.get("title") or q

        is_valid = formula_parser_service.is_valid_formula(norm_formula)
        reduced = ""
        if is_valid:
            from pymatgen.core import Composition
            reduced = Composition(norm_formula).reduced_formula

        # 1. Local dataset match (by material_id or reduced formula)
        local_matches = self._search_local(q, norm_formula, reduced)

        # 2. Live Materials Project API (always query MP if configured when local lacks full mechanical/dielectric or has 0 matches)
        mp_matches: List[Dict[str, Any]] = []
        if include_external and materials_project_connector.is_configured():
            databases_checked.append("Materials Project API v2")
            if q.lower().startswith("mp-") or q.lower().startswith("mvc-"):
                rec = materials_project_connector.get_by_material_id(q)
                if rec:
                    mp_matches = [rec]
            elif is_valid:
                mp_matches = materials_project_connector.search_by_formula(reduced or norm_formula, limit=8)

        # Merge local + MP deduplicating by material_id (prefer MP live record when richer, keep local CIF/properties)
        merged_by_id: Dict[str, Dict[str, Any]] = {}
        for m in local_matches:
            mid = str(m["material_id"])
            m_copy = dict(m)
            m_copy.setdefault("source_database", "Local MP-10K DFT Dataset")
            m_copy.setdefault("method", "DFT")
            merged_by_id[mid] = m_copy

        for m in mp_matches:
            mid = str(m["material_id"])
            if mid in merged_by_id:
                # Enrich local record with live MP elastic/dielectric/efermi fields
                for k, v in m.items():
                    if v is not None and (k not in merged_by_id[mid] or merged_by_id[mid][k] is None):
                        merged_by_id[mid][k] = v
                merged_by_id[mid]["source_database"] = "Materials Project API v2 + Local Cache"
            else:
                merged_by_id[mid] = m

        primary_matches = list(merged_by_id.values())
        primary_matches.sort(
            key=lambda r: (
                not bool(r.get("is_stable", False)),
                float(r.get("energy_above_hull_eV_atom") if r.get("energy_above_hull_eV_atom") is not None else 999.0),
            )
        )

        # 3. Cross-reference AFLOW, OQMD, NOMAD in parallel when requested and formula is valid
        external_refs: List[Dict[str, Any]] = []
        if include_external and is_valid:
            databases_checked.extend(["AFLOW", "OQMD", "NOMAD"])
            target_f = reduced or norm_formula
            from concurrent.futures import ThreadPoolExecutor, as_completed
            with ThreadPoolExecutor(max_workers=3) as pool:
                futs = [
                    pool.submit(aflow_connector.search_by_formula, target_f, 3),
                    pool.submit(oqmd_connector.search_by_formula, target_f, 3),
                    pool.submit(nomad_connector.search_by_formula, target_f, 3),
                ]
                try:
                    for fut in as_completed(futs, timeout=6.0):
                        try:
                            external_refs.extend(fut.result() or [])
                        except Exception:
                            pass
                except Exception:
                    pass

        return {
            "query": q,
            "matched_name": matched_name,
            "normalized_formula": norm_formula,
            "reduced_formula": reduced,
            "is_valid_formula": is_valid,
            "matches": primary_matches,
            "external_refs": external_refs,
            "databases_checked": databases_checked,
        }

    def _search_local(self, query: str, norm_formula: str, reduced: str) -> List[Dict[str, Any]]:
        if self.df is None or self.df.empty:
            return []
        ql = query.lower().strip()
        # Exact material_id
        m = self.df[self.df["material_id"].astype(str).str.lower() == ql]
        if not m.empty:
            return m.to_dict(orient="records")
        # Exact reduced formula or exact formula
        if reduced:
            m = self.df[self.df["_reduced"] == reduced]
            if not m.empty:
                return m.to_dict(orient="records")
        nl = norm_formula.lower().strip()
        if nl:
            m = self.df[self.df["formula"].astype(str).str.lower() == nl]
            if not m.empty:
                return m.to_dict(orient="records")
        return []

    def get_by_id(self, material_id: str) -> Optional[Dict[str, Any]]:
        mid = material_id.strip()
        local_rec = None
        if self.df is not None and not self.df.empty:
            m = self.df[self.df["material_id"].astype(str).str.lower() == mid.lower()]
            if not m.empty:
                local_rec = m.iloc[0].to_dict()
                local_rec["source_database"] = "Local MP-10K DFT Dataset"
                local_rec["method"] = "DFT"

        if materials_project_connector.is_configured() and (mid.lower().startswith("mp-") or mid.lower().startswith("mvc-")):
            mp_rec = materials_project_connector.get_by_material_id(mid)
            if mp_rec:
                if local_rec:
                    for k, v in mp_rec.items():
                        if v is not None and (k not in local_rec or local_rec[k] is None):
                            local_rec[k] = v
                    local_rec["source_database"] = "Materials Project API v2 + Local Cache"
                    return local_rec
                return mp_rec
        return local_rec


database_aggregator = DatabaseAggregator()

