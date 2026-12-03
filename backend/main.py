from contextlib import asynccontextmanager
import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from backend.utils.config import settings
from backend.utils.logging_config import logger
from backend.utils.security import RateLimitMiddleware
from backend.db.database import init_db
from backend.api.health_routes import router as health_router
from backend.api.chat_routes import router as chat_router
from backend.api.material_routes import router as material_router
from backend.api.prediction_routes import router as prediction_router
from backend.api.vision_routes import router as vision_router
from backend.api.crystal_routes import router as crystal_router
from backend.api.report_routes import router as report_router


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    logger.info("=" * 60)
    logger.info("Starting CrystalGPT Backend Service")
    logger.info(f"Version: {settings.VERSION}")
    init_db()
    try:
        from backend.services.ml_prediction_service import ml_prediction_service
        loaded = ml_prediction_service.load()
        logger.info(f"CrystalGPT ML Ensemble loaded: {loaded}")
    except Exception as e:
        logger.warning(f"ML preload warning: {e}")
    logger.info(f"Open CrystalGPT at: http://localhost:{settings.PORT}")
    logger.info("=" * 60)
    yield


app = FastAPI(
    title="CrystalGPT API",
    description="AI-Powered Multimodal Crystalline Material Intelligence & Property Prediction Platform",
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware, requests_per_minute=settings.RATE_LIMIT_PER_MIN)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS],
    allow_origin_regex=r"https://.*\.onrender\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(health_router)
app.include_router(chat_router, prefix="/api")
app.include_router(material_router, prefix="/api")
app.include_router(prediction_router, prefix="/api")
app.include_router(vision_router, prefix="/api")
app.include_router(crystal_router, prefix="/api")
app.include_router(report_router, prefix="/api")


@app.get("/api")
def api_root():
    return {
        "title": "CrystalGPT API",
        "version": settings.VERSION,
        "docs_url": "/docs",
        "endpoints": {
            "health": "/api/health",
            "chat_stream": "/api/chat/stream",
            "conversations": "/api/chat/conversations",
            "material_search": "/api/materials/search?q=TiO2",
            "material_compare": "/api/materials/compare",
            "ml_predictions": "/api/predictions",
            "ml_metrics": "/api/predictions/metrics",
            "vision_analyze": "/api/vision/analyze",
            "xrd_analyze": "/api/xrd/analyze",
            "crystal_cif": "/api/crystal/analyze-cif",
            "report_export": "/api/reports/export",
        },
    }


frontend_dist = settings.BASE_DIR / "frontend" / "dist"
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/")
    def serve_root():
        return FileResponse(str(frontend_dist / "index.html"))

    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        if full_path.startswith("api") or full_path.startswith("docs") or full_path.startswith("redoc") or full_path == "openapi.json":
            raise HTTPException(status_code=404, detail="Not Found")
        target_file = frontend_dist / full_path
        if target_file.is_file():
            return FileResponse(str(target_file))
        return FileResponse(str(frontend_dist / "index.html"))
else:
    @app.get("/")
    def read_root():
        return api_root()


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred.", "path": str(request.url.path)},
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", settings.PORT))
    uvicorn.run("backend.main:app", host=settings.HOST, port=port, reload=False)
