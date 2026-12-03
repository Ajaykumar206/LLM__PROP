from fastapi import APIRouter
from backend.utils.config import settings
from backend.services.databases.materials_project_connector import materials_project_connector
from backend.services.gemini_service import gemini_service
from backend.services.openai_service import openai_service
from backend.services.material_search_service import material_search_service
from backend.services.ml_prediction_service import ml_prediction_service
from backend.schemas.material_schema import HealthStatus

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthStatus)
def get_health() -> HealthStatus:
    total_mats = len(material_search_service.df) if material_search_service.df is not None else 0
    ml_loaded = ml_prediction_service.is_loaded()
    eval_rep = ml_prediction_service.get_evaluation_report()

    mp_ok = materials_project_connector.is_configured()
    gem_ok = gemini_service.is_configured()
    openai_ok = openai_service.is_configured()

    return HealthStatus(
        status="healthy",
        version=settings.VERSION,
        database={
            "loaded": total_mats > 0,
            "total_materials": total_mats,
            "persistence_backend": settings.get_database_url().split("://")[0],
        },
        services={
            "materials_project_api": {
                "configured": mp_ok,
                "status": "connected" if mp_ok else "unconfigured (using local dataset)",
            },
            "gemini_api": {
                "configured": gem_ok,
                "model": settings.get_llm_config().get("model", "gemini-2.5-flash"),
                "status": "connected" if gem_ok else "unconfigured",
            },
            "openai_api": {
                "configured": openai_ok,
                "status": "connected" if openai_ok else "unconfigured",
            },
            "external_databases": ["Materials Project", "AFLOW", "OQMD", "NOMAD", "PubChem"],
        },
        models={
            "crystalgpt_ml_ensemble": {
                "loaded": ml_loaded,
                "version": eval_rep.get("version", "untrained"),
                "split_strategy": (eval_rep.get("dataset_summary") or {}).get("split_strategy"),
                "ablation_summary": eval_rep.get("ablation_study", {}),
            }
        },
    )
