from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "ExamForge AI API"
    app_version: str = "1.0.0"
    app_stage: str = "stage-3-complete"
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

    # Optional external LLM provider (disabled by default; no secrets bundled).
    gemini_integration_enabled: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        # Ensure the live Render frontend origin is always permitted even if an older env var overrides defaults.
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
