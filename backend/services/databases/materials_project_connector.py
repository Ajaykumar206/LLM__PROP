import os
from typing import Dict, Any, List, Optional
import httpx
from backend.utils.config import settings
from backend.utils.logging_config import logger


class MaterialsProjectConnector:
    """
    Live Materials Project API connector (REST v2 + mp-api fallback) with local CIF & summary disk caching.
    """

    BASE_URL = "https://api.materialsproject.org"

    def __init__(self):
        self.cif_dir = settings.STRUCTURES_CIF_DIR
        self.cif_dir.mkdir(parents=True, exist_ok=True)

    @property
    def api_key(self) -> str:
        return (os.environ.get("MP_API_KEY") or settings.MP_API_KEY or "").strip()

    def is_configured(self) -> bool:
        return len(self.api_key) > 5

    def _headers(self) -> Dict[str, str]:
        return {"X-API-KEY": self.api_key, "Accept": "application/json"}

    def search_by_formula(self, formula: str, limit: int = 10) -> List[Dict[str, Any]]:
        if not self.is_configured():
            return []

        fields = ",".join([
            "material_id", "formula_pretty", "composition", "elements", "chemsys",
            "symmetry", "volume", "density", "nsites", "band_gap", "is_gap_direct",
            "efermi", "cbm", "vbm", "formation_energy_per_atom", "energy_above_hull",
            "is_stable", "total_magnetization", "k_vrh", "g_vrh", "universal_anisotropy",
            "e_total", "e_electronic", "e_ionic", "structure",
        ])
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(
                    f"{self.BASE_URL}/materials/summary/",
                    params={"formula": formula, "_limit": limit, "_fields": fields},
                    headers=self._headers(),
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", [])
                    return [self._normalize_summary_doc(d) for d in data]
                logger.warning(f"MP REST search_by_formula({formula}) status={resp.status_code}")
        except Exception as e:
            logger.warning(f"MP REST search_by_formula failed for {formula}: {e}")
        return []

    def get_by_material_id(self, material_id: str) -> Optional[Dict[str, Any]]:
        if not self.is_configured():
            return None

        mid = material_id.strip()
        fields = ",".join([
            "material_id", "formula_pretty", "composition", "elements", "chemsys",
            "symmetry", "volume", "density", "nsites", "band_gap", "is_gap_direct",
            "efermi", "cbm", "vbm", "formation_energy_per_atom", "energy_above_hull",
            "is_stable", "total_magnetization", "k_vrh", "g_vrh", "universal_anisotropy",
            "e_total", "e_electronic", "e_ionic", "structure",
        ])
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(
                    f"{self.BASE_URL}/materials/summary/",
                    params={"material_ids": mid, "_limit": 1, "_fields": fields},
                    headers=self._headers(),
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", [])
                    if data:
                        return self._normalize_summary_doc(data[0])
        except Exception as e:
            logger.warning(f"MP REST get_by_material_id({mid}) failed: {e}")
        return None

    def get_cif(self, material_id: str) -> Optional[str]:
        clean_id = material_id.strip()
        local_path = self.cif_dir / f"{clean_id}.cif"
        if local_path.exists():
            try:
                return local_path.read_text(encoding="utf-8")
            except Exception:
                pass

        if not self.is_configured():
            return None

        # Fetch structure JSON from REST endpoint and convert via Pymatgen Structure
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(
                    f"{self.BASE_URL}/materials/summary/",
                    params={"material_ids": clean_id, "_limit": 1, "_fields": "material_id,structure"},
                    headers=self._headers(),
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", [])
                    if data and data[0].get("structure"):
                        from pymatgen.core import Structure
                        struct = Structure.from_dict(data[0]["structure"])
                        cif_str = struct.to(fmt="cif")
                        local_path.write_text(cif_str, encoding="utf-8")
                        return cif_str
        except Exception as e:
            logger.warning(f"MP REST CIF fetch failed for {clean_id}: {e}")

        # Fallback to mp-api client if REST structure omitted
        try:
            from mp_api.client import MPRester
            with MPRester(api_key=self.api_key) as mpr:
                struct = mpr.get_structure_by_material_id(clean_id)
                if struct:
                    cif_str = struct.to(fmt="cif")
                    local_path.write_text(cif_str, encoding="utf-8")
                    return cif_str
        except Exception as e:
            logger.warning(f"mp-api fallback CIF fetch failed for {clean_id}: {e}")
        return None

    def _normalize_summary_doc(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        mid = str(doc.get("material_id", ""))
        sym = doc.get("symmetry") or {}
        struct_dict = doc.get("structure")
        lat = (struct_dict or {}).get("lattice", {}) if isinstance(struct_dict, dict) else {}

        # Cache CIF immediately if structure payload is present
        if struct_dict and mid:
            cif_path = self.cif_dir / f"{mid}.cif"
            if not cif_path.exists():
                try:
                    from pymatgen.core import Structure
                    s = Structure.from_dict(struct_dict)
                    cif_path.write_text(s.to(fmt="cif"), encoding="utf-8")
                except Exception:
                    pass

        # Compute Young's modulus E and Poisson's ratio nu from VRH bulk (K) and shear (G) moduli if both exist
        k_vrh = doc.get("k_vrh")
        g_vrh = doc.get("g_vrh")
        young_gpa = None
        poisson = None
        if isinstance(k_vrh, (int, float)) and isinstance(g_vrh, (int, float)) and (3 * k_vrh + g_vrh) > 0:
            young_gpa = round((9.0 * k_vrh * g_vrh) / (3.0 * k_vrh + g_vrh), 2)
            poisson = round((3.0 * k_vrh - 2.0 * g_vrh) / (2.0 * (3.0 * k_vrh + g_vrh)), 3)

        return {
            "material_id": mid,
            "formula": str(doc.get("formula_pretty", "")),
            "chemical_system": str(doc.get("chemsys", "")),
            "elements": [str(e) for e in (doc.get("elements") or [])],
            "crystal_system": str(sym.get("crystal_system", "Unknown")).capitalize(),
            "space_group": str(sym.get("symbol", "Unknown")),
            "space_group_number": int(sym.get("number") or 0),
            "volume_A3": doc.get("volume"),
            "density_g_cm3": doc.get("density"),
            "number_of_sites": doc.get("nsites"),
            "band_gap_eV": doc.get("band_gap"),
            "is_gap_direct": doc.get("is_gap_direct"),
            "efermi_eV": doc.get("efermi"),
            "cbm_eV": doc.get("cbm"),
            "vbm_eV": doc.get("vbm"),
            "formation_energy_eV_atom": doc.get("formation_energy_per_atom"),
            "energy_above_hull_eV_atom": doc.get("energy_above_hull"),
            "is_stable": doc.get("is_stable"),
            "total_magnetization": doc.get("total_magnetization"),
            "bulk_modulus_GPa": k_vrh,
            "shear_modulus_GPa": g_vrh,
            "youngs_modulus_GPa": young_gpa,
            "poissons_ratio": poisson,
            "elastic_anisotropy": doc.get("universal_anisotropy"),
            "dielectric_total": doc.get("e_total"),
            "dielectric_electronic": doc.get("e_electronic"),
            "dielectric_ionic": doc.get("e_ionic"),
            "lattice_a_A": lat.get("a"),
            "lattice_b_A": lat.get("b"),
            "lattice_c_A": lat.get("c"),
            "alpha_degree": lat.get("alpha"),
            "beta_degree": lat.get("beta"),
            "gamma_degree": lat.get("gamma"),
            "source_database": "Materials Project (API v2)",
            "method": "DFT",
        }


materials_project_connector = MaterialsProjectConnector()

