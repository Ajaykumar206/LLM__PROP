from typing import Dict, Any, List
from backend.services.material_search_service import material_search_service


class ComparisonService:
    """
    Compares 2 to 5 crystalline materials across physical, electronic, structural,
    mechanical, and thermodynamic dimensions using real database + ML properties.
    """

    COMPARE_KEYS = [
        ("band_gap", "Band Gap", "eV"),
        ("formation_energy", "Formation Energy", "eV/atom"),
        ("energy_above_hull", "Energy Above Hull", "eV/atom"),
        ("density", "Density", "g/cm³"),
        ("volume", "Unit Cell Volume", "Å³"),
        ("bulk_modulus", "Bulk Modulus", "GPa"),
        ("shear_modulus", "Shear Modulus", "GPa"),
        ("youngs_modulus", "Young's Modulus", "GPa"),
        ("dielectric_total", "Dielectric Constant", ""),
        ("molar_mass", "Molar Mass", "g/mol"),
    ]

    def compare(self, queries: List[str]) -> Dict[str, Any]:
        clean = [q.strip() for q in queries if q and q.strip()][:5]
        if len(clean) < 2:
            return {"status": "error", "error": "Please provide at least two material formulas or IDs to compare."}

        materials: List[Dict[str, Any]] = []
        for q in clean:
            res = material_search_service.search(q, include_external=True)
            if res.selected_material:
                materials.append(res.selected_material.model_dump())

        if len(materials) < 2:
            return {"status": "error", "error": "Could not resolve at least two valid materials for comparison."}

        table_rows: List[Dict[str, Any]] = []
        for prop_key, label, unit in self.COMPARE_KEYS:
            row = {"property": label, "key": prop_key, "unit": unit, "values": {}}
            for mat in materials:
                mid = mat["material_id"]
                p = mat["properties"].get(prop_key)
                row["values"][mid] = {
                    "formula": mat["formula"],
                    "value": p.get("value") if p else None,
                    "formatted": p.get("formatted_value") if p else "Not Available",
                    "method": p.get("method") if p else "Unavailable",
                }
            table_rows.append(row)

        # Chart-ready numeric vectors
        chart_series = []
        for mat in materials:
            chart_series.append({
                "material_id": mat["material_id"],
                "formula": mat["formula"],
                "crystal_system": mat["crystal_system"],
                "space_group": mat["space_group"],
                "band_gap_eV": (mat["properties"].get("band_gap") or {}).get("value"),
                "formation_energy_eV_atom": (mat["properties"].get("formation_energy") or {}).get("value"),
                "energy_above_hull_eV_atom": (mat["properties"].get("energy_above_hull") or {}).get("value"),
                "density_g_cm3": (mat["properties"].get("density") or {}).get("value"),
                "bulk_modulus_GPa": (mat["properties"].get("bulk_modulus") or {}).get("value"),
            })

        return {
            "status": "success",
            "count": len(materials),
            "materials": [
                {
                    "material_id": m["material_id"],
                    "formula": m["formula"],
                    "crystal_system": m["crystal_system"],
                    "space_group": m["space_group"],
                    "source": m["source"],
                    "electronic_assessment": m.get("electronic_assessment"),
                    "stability_assessment": m.get("stability_assessment"),
                }
                for m in materials
            ],
            "comparison_table": table_rows,
            "chart_series": chart_series,
        }


comparison_service = ComparisonService()

