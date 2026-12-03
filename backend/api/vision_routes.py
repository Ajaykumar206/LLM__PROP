from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from backend.db.database import get_db
from backend.db.models import UploadedAsset
from backend.services.image_analysis_service import image_analysis_service
from backend.services.xrd_analysis_service import xrd_analysis_service
from backend.utils.security import validate_and_save_upload

router = APIRouter(tags=["Multimodal Vision, Gallery & XRD"])


@router.post("/vision/analyze")
async def analyze_material_images(
    question: str = Form("Identify the material, crystal structure motifs, and properties."),
    images: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    if not images:
        raise HTTPException(status_code=400, detail="Please upload at least one image.")

    prepared = []
    saved_assets = []
    for im in images[:5]:
        path, raw, ctype = await validate_and_save_upload(im, kind="image")
        prepared.append({"bytes": raw, "mime_type": ctype, "filename": im.filename or "image.png"})
        asset = UploadedAsset(
            filename=im.filename or path.name,
            asset_type="image",
            content_type=ctype,
            storage_path=str(path),
        )
        db.add(asset)
        db.flush()
        saved_assets.append(asset)

    result = image_analysis_service.analyze_images(prepared, user_question=question)

    for asset in saved_assets:
        asset.analysis_json = {
            "question": question,
            "model_used": result.get("model_used"),
            "vision_analysis": result.get("vision_analysis"),
            "database_cross_check": result.get("database_cross_check"),
        }
    db.commit()

    result["stored_assets"] = [
        {
            "id": a.id,
            "filename": a.filename,
            "content_type": a.content_type,
            "image_url": f"/api/vision/assets/{a.id}/file",
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in saved_assets
    ]
    return result


@router.get("/vision/gallery")
def list_gallery_images(
    q: Optional[str] = Query(None, description="Filter by filename, category, or candidate formula"),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    assets = (
        db.query(UploadedAsset)
        .filter(UploadedAsset.asset_type == "image")
        .order_by(UploadedAsset.created_at.desc())
        .limit(100)
        .all()
    )
    items = []
    ql = (q or "").strip().lower()
    catl = (category or "").strip().lower()

    for a in assets:
        analysis = a.analysis_json or {}
        vis = analysis.get("vision_analysis") or {}
        img_cat = str(vis.get("image_category") or "Unclassified")
        cands = [str(c.get("formula", "")) for c in (vis.get("candidate_formulas") or [])]

        if catl and catl != "all" and catl not in img_cat.lower():
            continue
        if ql and not (
            ql in (a.filename or "").lower()
            or ql in img_cat.lower()
            or any(ql in c.lower() for c in cands)
        ):
            continue

        items.append({
            "id": a.id,
            "filename": a.filename,
            "content_type": a.content_type,
            "image_url": f"/api/vision/assets/{a.id}/file",
            "image_category": img_cat,
            "candidate_formulas": vis.get("candidate_formulas") or [],
            "analysis": analysis,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })
    return {"count": len(items), "items": items}


@router.get("/vision/assets/{asset_id}/file")
def get_stored_image_file(asset_id: str, db: Session = Depends(get_db)):
    asset = db.query(UploadedAsset).filter(UploadedAsset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Stored image not found.")
    p = Path(asset.storage_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Image file missing from storage.")
    return FileResponse(str(p), media_type=asset.content_type or "image/png", filename=asset.filename)


@router.delete("/vision/assets/{asset_id}")
def delete_stored_image(asset_id: str, db: Session = Depends(get_db)):
    asset = db.query(UploadedAsset).filter(UploadedAsset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Stored image not found.")
    p = Path(asset.storage_path)
    if p.exists():
        try:
            p.unlink()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete image file safely: {e}")
    db.delete(asset)
    db.commit()
    return {"status": "deleted", "id": asset_id}


@router.post("/xrd/analyze")
async def analyze_xrd(
    file: UploadFile = File(...),
    wavelength_angstrom: float = Form(1.5406),
    candidate_formulas: Optional[str] = Form(None),
):
    fname = (file.filename or "").lower()
    cands = [c.strip() for c in candidate_formulas.split(",") if c.strip()] if candidate_formulas else None
    if fname.endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")):
        _, raw, _ = await validate_and_save_upload(file, kind="image")
        return xrd_analysis_service.analyze_xrd_image(
            raw, filename=file.filename or "xrd.png", wavelength_angstrom=wavelength_angstrom
        )
    else:
        _, raw, _ = await validate_and_save_upload(file, kind="data")
        return xrd_analysis_service.analyze_numerical_xrd(
            raw,
            filename=file.filename or "xrd.csv",
            wavelength_angstrom=wavelength_angstrom,
            candidate_formulas=cands,
        )
