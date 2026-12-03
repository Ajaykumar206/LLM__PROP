from typing import Dict, Any, List
import httpx
from backend.utils.logging_config import logger


class AFLOWConnector:
    """Queries the official AFLOW AFLUX REST API for DFT crystal & electronic properties."""

    AFLUX_URL = "https://aflowlib.org/API/aflux/"

    def search_by_formula(self, formula: str, limit: int = 5) -> List[Dict[str, Any]]:
        # AFLOW uses species(...) or compound(...)
        try:
            from pymatgen.core import Composition
            comp = Composition(formula)
            species = ",".join(sorted(el.symbol for el in comp.elements))
            reduced = comp.reduced_formula
            query = (
                f"?species({species}),nspecies({len(comp.elements)}),"
                f"Egap,enthalpy_formation_atom,density,spacegroup_relax,volume_cell,"
                f"Bravais_lattice_relax,B_VRH,G_VRH,paging(1,{limit})"
            )
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(self.AFLUX_URL + query)
                if resp.status_code != 200:
                    return []
                raw = resp.json()
                entries = raw if isinstance(raw, list) else list(raw.values())
                results = []
                for e in entries:
                    if not isinstance(e, dict):
                        continue
                    comp_name = str(e.get("compound", ""))
                    try:
                        if comp_name and Composition(comp_name).reduced_formula != reduced:
                            continue
                    except Exception:
                        pass
                    results.append({
                        "material_id": e.get("auid", f"aflow-{comp_name}"),
                        "formula": comp_name or reduced,
                        "space_group_number": e.get("spacegroup_relax"),
                        "bravais_lattice": e.get("Bravais_lattice_relax"),
                        "band_gap_eV": e.get("Egap"),
                        "formation_energy_eV_atom": e.get("enthalpy_formation_atom"),
                        "density_g_cm3": e.get("density"),
                        "volume_A3": e.get("volume_cell"),
                        "bulk_modulus_GPa": e.get("B_VRH"),
                        "shear_modulus_GPa": e.get("G_VRH"),
                        "source_database": "AFLOW (AFLUX API)",
                        "method": "DFT",
                        "url": f"https://aflowlib.org/material/?id={e.get('auid', '')}" if e.get("auid") else None,
                    })
                return results[:limit]
        except Exception as e:
            logger.debug(f"AFLOW query skipped/failed for {formula}: {e}")
            return []


aflow_connector = AFLOWConnector()

