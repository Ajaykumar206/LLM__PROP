import os
import json
from pathlib import Path
from typing import List, Optional, Union
from pydantic import field_validator
import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    PROJECT_NAME: str = "CrystalGPT"
    VERSION: str = "3.0.0"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return ["*"]
            if v.startswith("[") and v.endswith("]"):
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    # API Keys (backend-only)
    GEMINI_API_KEY: str = ""
    MP_API_KEY: str = ""
    OPENAI_API_KEY: Optional[str] = None

    # Optional Supabase Integration (backend-only service role key never exposed to frontend)
    SUPABASE_URL: Optional[str] = None
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None
    SUPABASE_STORAGE_BUCKET: str = "crystalgpt-private-images"

    # Database & Caching
    DATABASE_URL: Optional[str] = None
    REDIS_URL: Optional[str] = None

    # Security & Limits
    MAX_UPLOAD_MB: int = 15
    RATE_LIMIT_PER_MIN: int = 300

    # Directory Paths
    BASE_DIR: Path = BASE_DIR
    CONFIG_DIR: Path = BASE_DIR / "config"
    DATA_DIR: Path = BASE_DIR / "data"
    MODELS_DIR: Path = BASE_DIR / "models"
    OUTPUTS_DIR: Path = BASE_DIR / "outputs"
    LOGS_DIR: Path = BASE_DIR / "logs"
    UPLOADS_DIR: Path = BASE_DIR / "data" / "uploads"
    REPORTS_DIR: Path = BASE_DIR / "outputs" / "reports"

    # Data Subpaths
    RAW_DATA_PATH: Path = DATA_DIR / "raw" / "materials_project_10000.csv"
    RAW_STRUCTURES_PATH: Path = DATA_DIR / "raw" / "crystal_structures_10000.csv"
    PROCESSED_DATA_PATH: Path = DATA_DIR / "processed" / "materials_with_bandgap_10000.csv"
    STRUCTURES_CIF_DIR: Path = DATA_DIR / "structures_cif"
    ROBOCRYS_DIR: Path = DATA_DIR / "robocrys_batches"
    SPLITS_DIR: Path = DATA_DIR / "splits"
    KNOWLEDGE_BASE_DIR: Path = DATA_DIR / "knowledge_base"
    EXTERNAL_CACHE_DIR: Path = DATA_DIR / "external_cache"

    # ML Model Subpaths
    CRYSTALGPT_MODELS_DIR: Path = MODELS_DIR / "crystalgpt"
    T5_MODEL_DIR: Path = MODELS_DIR / "t5_finetuned"
    CHECKPOINTS_DIR: Path = MODELS_DIR / "checkpoints"
    TOKENIZER_DIR: Path = MODELS_DIR / "tokenizer"
    METADATA_DIR: Path = MODELS_DIR / "model_metadata"
    ML_EVAL_DIR: Path = OUTPUTS_DIR / "ml_evaluation"

    # LLM Config
    LLM_CONFIG_FILE: Path = CONFIG_DIR / "llm_config.yaml"

    def get_database_url(self) -> str:
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            url = self.DATABASE_URL.strip()
            if url.startswith("postgres://"):
                url = "postgresql+psycopg2://" + url[len("postgres://") :]
            elif url.startswith("postgresql://") and "+psycopg2" not in url:
                url = "postgresql+psycopg2://" + url[len("postgresql://") :]
            return url
        db_path = self.DATA_DIR / "crystalgpt.db"
        return f"sqlite:///{db_path.as_posix()}"

    def get_llm_config(self) -> dict:
        if self.LLM_CONFIG_FILE.exists():
            try:
                with open(self.LLM_CONFIG_FILE, "r", encoding="utf-8") as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                pass
        return {
            "provider": "gemini",
            "model": "gemini-3-flash-preview",
            "reasoning_model": "gemini-3.8-flash",
            "vision_model": "gemini-3-flash-preview",
            "fallback_model": "gemini-flash-latest",
            "temperature": 0.25,
            "max_output_tokens": 4096,
        }

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
for _dir in [
    settings.UPLOADS_DIR,
    settings.REPORTS_DIR,
    settings.EXTERNAL_CACHE_DIR,
    settings.CRYSTALGPT_MODELS_DIR,
    settings.ML_EVAL_DIR,
    settings.LOGS_DIR,
]:
    _dir.mkdir(parents=True, exist_ok=True)
