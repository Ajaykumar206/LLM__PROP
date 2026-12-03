from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from backend.services.crystal_structure_service import crystal_structure_service
from backend.utils.security import validate_and_save_upload

router = APIRouter(prefix="/crystal", tags=["Crystallography"])


class CifTextRequest(BaseModel):
    cif_content: str
    material_id: str = "custom-cif"
    formula: str = "Custom Structure"
    sx: int = 1
    sy: int = 1
    sz: int = 1


@router.post("/analyze-cif")
def analyze_cif_text(req: CifTextRequest):
    try:
        return crystal_structure_service.process_cif(
            req.cif_content, req.material_id, req.formula, supercell=(req.sx, req.sy, req.sz)
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CIF structure: {e}")


@router.post("/upload-cif")
async def upload_cif_file(
    file: UploadFile = File(...),
    sx: int = Form(1),
    sy: int = Form(1),
    sz: int = Form(1),
):
    _, raw, _ = await validate_and_save_upload(file, kind="data")
    cif_str = raw.decode("utf-8", errors="ignore")
    try:
        return crystal_structure_service.process_cif(
            cif_str, file.filename or "uploaded.cif", file.filename or "Uploaded CIF", supercell=(sx, sy, sz)
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded CIF: {e}")

