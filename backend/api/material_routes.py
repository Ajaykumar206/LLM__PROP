from typing import List
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel
from backend.services.material_search_service import material_search_service
from backend.services.databases.materials_project_connector import materials_project_connector
from backend.services.formula_parser_service import formula_parser_service
from backend.services.comparison_service import comparison_service
from backend.schemas.material_schema import (
    SearchResponse,
    MaterialDetail,
    CrystalStructure3D,
)

router = APIRouter(prefix="/materials", tags=["Materials"])


class CompareRequest(BaseModel):
    queries: List[str]


@router.get("/showcase")
def get_materials_showcase(
    q: str = Query("", description="Filter by formula, element, or space group"),
    category: str = Query("all", description="all | semiconductor | insulator | metal | oxide | stable"),
    limit: int = Query(24, ge=1, le=60),
):
    """Returns real materials from the 10,000-material DFT dataset for the Material Explorer."""
    df = material_search_service.df
    if df is None or df.empty:
        return {"count": 0, "items": []}

    sub = df.copy()
    ql = q.strip().lower()
    if ql:
        mask = (
            sub["formula"].astype(str).str.lower().str.contains(ql, regex=False)
            | sub["material_id"].astype(str).str.lower().str.contains(ql, regex=False)
            | sub["crystal_system"].astype(str).str.lower().str.contains(ql, regex=False)
            | sub["elements"].astype(str).str.lower().str.contains(ql, regex=False)
        )
        sub = sub[mask]

    cat = category.strip().lower()
    if cat == "semiconductor":
        sub = sub[(sub["band_gap_eV"] > 0.05) & (sub["band_gap_eV"] <= 3.5)]
    elif cat == "insulator":
        sub = sub[sub["band_gap_eV"] > 3.5]
    elif cat == "metal":
        sub = sub[sub["band_gap_eV"] == 0.0]
    elif cat == "oxide":
        sub = sub[sub["elements"].astype(str).str.contains("'O'|\"O\"", regex=True)]
    elif cat == "stable":
        sub = sub[sub["is_stable"] == True]  # noqa: E712

    # Prefer thermodynamically stable & diverse formulas
    sub = sub.sort_values(by=["is_stable", "energy_above_hull_eV_atom"], ascending=[False, True])
    sub = sub.drop_duplicates(subset=["formula"]).head(limit)

    items = []
    for _, row in sub.iterrows():
        bg = float(row["band_gap_eV"])
        elec_type = "Metallic" if bg == 0.0 else ("Semiconductor" if bg <= 3.5 else "Insulator")
        items.append({
            "material_id": str(row["material_id"]),
            "formula": str(row["formula"]),
            "crystal_system": str(row["crystal_system"]),
            "space_group": str(row["space_group"]),
            "space_group_number": int(row["space_group_number"]),
            "band_gap_eV": round(bg, 3),
            "formation_energy_eV_atom": round(float(row["formation_energy_eV_atom"]), 3),
            "energy_above_hull_eV_atom": round(float(row["energy_above_hull_eV_atom"]), 4),
            "density_g_cm3": round(float(row["density_g_cm3"]), 3),
            "is_stable": bool(row["is_stable"]),
            "electronic_type": elec_type,
            "source": "Materials Project 10K DFT Dataset",
        })
    return {"count": len(items), "items": items}


@router.get("/parse-formula")
def parse_formula(q: str = Query(..., description="Chemical formula or material name")):
    res = formula_parser_service.analyze_formula(q)
    if not res:
        raise HTTPException(status_code=400, detail=f"Could not parse '{q}' as a valid chemical formula.")
    return res


@router.post("/compare")
def compare_materials(req: CompareRequest):
    res = comparison_service.compare(req.queries)
    if res.get("status") != "success":
        raise HTTPException(status_code=400, detail=res.get("error", "Comparison failed."))
    return res


@router.get("/search", response_model=SearchResponse)
def search_materials(
    q: str = Query(..., description="Chemical formula, material name, or Material ID"),
    external: bool = Query(True, description="Query live external databases (MP, AFLOW, OQMD, NOMAD)"),
):
    return material_search_service.search(q, include_external=external)


@router.get("/{material_id}", response_model=MaterialDetail)
def get_material_by_id(
    material_id: str,
    sx: int = Query(1, ge=1, le=3),
    sy: int = Query(1, ge=1, le=3),
    sz: int = Query(1, ge=1, le=3),
):
    detail = material_search_service.get_material_detail(material_id, supercell=(sx, sy, sz))
    if not detail:
        raise HTTPException(status_code=404, detail=f"Material with ID '{material_id}' was not found.")
    return detail


@router.get("/{material_id}/structure", response_model=CrystalStructure3D)
def get_material_structure(
    material_id: str,
    sx: int = Query(1, ge=1, le=3),
    sy: int = Query(1, ge=1, le=3),
    sz: int = Query(1, ge=1, le=3),
):
    detail = material_search_service.get_material_detail(material_id, supercell=(sx, sy, sz))
    if not detail or not detail.structure_3d:
        raise HTTPException(status_code=404, detail=f"3D Crystal structure for '{material_id}' could not be resolved.")
    return detail.structure_3d


@router.get("/{material_id}/properties")
def get_material_properties(material_id: str):
    detail = material_search_service.get_material_detail(material_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Properties for material '{material_id}' could not be resolved.")
    return {
        "material_id": detail.material_id,
        "formula": detail.formula,
        "properties": detail.properties,
        "stability_assessment": detail.stability_assessment,
        "electronic_assessment": detail.electronic_assessment,
    }


@router.get("/{material_id}/cif")
def download_cif(material_id: str):
    cif_str = materials_project_connector.get_cif(material_id)
    if not cif_str:
        raise HTTPException(status_code=404, detail=f"Verified CIF file for '{material_id}' was not found.")
    return Response(
        content=cif_str,
        media_type="chemical/x-cif",
        headers={"Content-Disposition": f"attachment; filename={material_id}.cif"},
    )
