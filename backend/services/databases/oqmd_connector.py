from typing import Dict, Any, List
import httpx
from backend.utils.logging_config import logger


class OQMDConnector:
    """Queries the Open Quantum Materials Database (OQMD) REST API."""

    BASE_URL = "http://oqmd.org/oqmdapi/formationenergy"

    def search_by_formula(self, formula: str, limit: int = 5) -> List[Dict[str, Any]]:
        try:
            from pymatgen.core import Composition
            reduced = Composition(formula).reduced_formula
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(
                    self.BASE_URL,
                    params={"composition": reduced, "limit": limit, "format": "json"},
                )
                if resp.status_code != 200:
                    return []
                data = resp.json().get("data", [])
                results = []
                for item in data[:limit]:
                    results.append({
                        "material_id": f"oqmd-{item.get('entry_id', '')}",
                        "formula": item.get("name", reduced),
                        "space_group": item.get("spacegroup"),
                        "volume_A3": item.get("volume"),
                        "band_gap_eV": item.get("band_gap"),
                        "formation_energy_eV_atom": item.get("delta_e"),
                        "energy_above_hull_eV_atom": item.get("stability"),
                        "is_stable": (item.get("stability") is not None and float(item.get("stability")) <= 0.025),
                        "source_database": "OQMD (API)",
                        "method": "DFT",
                    })
                return results
        except Exception as e:
            logger.debug(f"OQMD query skipped/failed for {formula}: {e}")
            return []


oqmd_connector = OQMDConnector()

