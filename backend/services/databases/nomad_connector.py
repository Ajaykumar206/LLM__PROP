from typing import Dict, Any, List
import httpx
from backend.utils.logging_config import logger


class NOMADConnector:
    """Queries the NOMAD Materials Discovery Repository REST API v1."""

    QUERY_URL = "https://nomad-lab.eu/prod/v1/api/v1/entries/query"

    def search_by_formula(self, formula: str, limit: int = 5) -> List[Dict[str, Any]]:
        try:
            from pymatgen.core import Composition
            reduced = Composition(formula).reduced_formula
            payload = {
                "query": {"results.material.chemical_formula_reduced": reduced},
                "pagination": {"page_size": limit},
                "required": {
                    "include": [
                        "entry_id",
                        "results.material.chemical_formula_reduced",
                        "results.material.symmetry.crystal_system",
                        "results.material.symmetry.space_group_number",
                        "results.properties.electronic.band_gap",
                        "results.method.simulation.program_name",
                    ]
                },
            }
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(self.QUERY_URL, json=payload)
                if resp.status_code != 200:
                    return []
                data = resp.json().get("data", [])
                results = []
                for item in data[:limit]:
                    res = item.get("results", {})
                    mat = res.get("material", {})
                    sym = mat.get("symmetry", {})
                    bg_list = res.get("properties", {}).get("electronic", {}).get("band_gap", [])
                    bg_val = None
                    if isinstance(bg_list, list) and bg_list:
                        val_j = bg_list[0].get("value")
                        # NOMAD stores band gap in Joules -> convert to eV (1 eV = 1.602176634e-19 J)
                        if isinstance(val_j, (int, float)):
                            bg_val = round(float(val_j) / 1.602176634e-19, 4)
                    prog = res.get("method", {}).get("simulation", {}).get("program_name")
                    results.append({
                        "material_id": f"nomad-{item.get('entry_id', '')[:12]}",
                        "formula": mat.get("chemical_formula_reduced", reduced),
                        "crystal_system": sym.get("crystal_system"),
                        "space_group_number": sym.get("space_group_number"),
                        "band_gap_eV": bg_val,
                        "dft_code": prog,
                        "source_database": "NOMAD Repository (API v1)",
                        "method": "DFT",
                    })
                return results
        except Exception as e:
            logger.debug(f"NOMAD query skipped/failed for {formula}: {e}")
            return []


nomad_connector = NOMADConnector()

