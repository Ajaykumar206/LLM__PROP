from typing import Optional
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from backend.services.material_search_service import material_search_service
from backend.services.report_service import report_service

router = APIRouter(prefix="/reports", tags=["Scientific Reports"])


class ExportReportRequest(BaseModel):
    material_id_or_formula: str
    format: str = "md"  # md | pdf | json
    ai_narrative: Optional[str] = None


@router.post("/export")
def export_report(req: ExportReportRequest):
    detail = material_search_service.get_material_detail(req.material_id_or_formula)
    if not detail:
        sres = material_search_service.search(req.material_id_or_formula, include_external=True)
        detail = sres.selected_material
    if not detail:
        raise HTTPException(status_code=404, detail=f"Could not find material '{req.material_id_or_formula}'.")

    content_bytes, media_type, filename = report_service.export_report(
        detail.model_dump(), fmt=req.format, ai_narrative=req.ai_narrative
    )
    return Response(
        content=content_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
