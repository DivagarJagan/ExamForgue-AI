from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "ExamForge AI API"
    app_version: str = "2.0.0"
    app_stage: str = "google-ai-rag-ready"
    environment: str = "development"
    api_prefix: str = "/api/v1"

    sqlite_db_path: str = "./data/examforge.db"
    uploads_dir: str = "./data/uploads"
    exports_dir: str = "./data/exports"
    max_upload_size_bytes: int = 100 * 1024 * 1024  # 100 MB
    cors_origins: str = (
        "https://examforgue-ai-1ra1.onrender.com,http://localhost:5173,http://127.0.0.1:5173"
    )
    enable_synthetic_seed: bool = True
    log_level: str = "INFO"

    # --- Google AI (Gemini API via official google-genai SDK) ---
    # Set GEMINI_API_KEY in `.env` (or Render Environment Variables) to activate:
    #   • Gemini 2.5 Flash multimodal PDF OCR (for scanned PDFs)
    #   • Gemini 2.5 Flash semantic topic-aware chunking
    #   • Google gemini-embedding-001 (768-dim) vector embeddings & RAG retrieval
    #   • Gemini 2.5 Flash structured question generation with mandatory source quotes
    #   • 3-layer hallucination control (verbatim quote + embedding similarity + LLM judge)
    #   • Semantic paraphrase duplicate detection + targeted auto-repair
    # Automatically falls back to the local engine if GEMINI_API_KEY is unset or unavailable.
    gemini_integration_enabled: bool = True
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = 768
    gemini_request_timeout_s: float = 45.0
    gemini_max_retries: int = 2
    gemini_use_semantic_chunking: bool = True
    gemini_use_hallucination_judge: bool = True
    gemini_use_multimodal_ocr: bool = True

    # Optional future Google Cloud Platform integrations (not required for free-tier runs)
    gcp_project_id: str = ""
    gcp_location: str = "us-central1"
    gcs_bucket_name: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def gemini_ready(self) -> bool:
        return bool(self.gemini_integration_enabled and self.gemini_api_key.strip())

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        required = "https://examforgue-ai-1ra1.onrender.com"
        if required not in origins and "*" not in origins:
            origins.append(required)
        return origins

    @property
    def _backend_root(self) -> Path:
        return Path(__file__).resolve().parent.parent

    @property
    def resolved_db_path(self) -> Path:
        path = Path(self.sqlite_db_path)
        return path.resolve() if path.is_absolute() else (self._backend_root / path).resolve()

    @property
    def resolved_uploads_dir(self) -> Path:
        path = Path(self.uploads_dir)
        return path.resolve() if path.is_absolute() else (self._backend_root / path).resolve()

    @property
    def resolved_exports_dir(self) -> Path:
        path = Path(self.exports_dir)
        return path.resolve() if path.is_absolute() else (self._backend_root / path).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
