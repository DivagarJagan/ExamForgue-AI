from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routers import (
    blueprints,
    documents,
    export,
    generation,
    health,
    papers,
    repair,
    validation,
)
from app.seed import seed_synthetic_data


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    init_db()
    if settings.enable_synthetic_seed:
        seed_synthetic_data()
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Complete ExamForge AI API (Stage 3) — document ingestion & chunking, "
            "SQLite blueprint persistence, offline local source-grounded paper generation, "
            "automated quality validation, targeted repair & re-validation loops, "
            "and downloadable PDF/DOCX/JSON/CSV exports."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.include_router(health.router)
    app.include_router(health.router, prefix=settings.api_prefix)
    app.include_router(documents.router, prefix=settings.api_prefix)
    app.include_router(blueprints.router, prefix=settings.api_prefix)
    app.include_router(papers.router, prefix=settings.api_prefix)
    app.include_router(generation.router, prefix=settings.api_prefix)
    app.include_router(validation.router, prefix=settings.api_prefix)
    app.include_router(repair.router, prefix=settings.api_prefix)
    app.include_router(export.router, prefix=settings.api_prefix)

    @app.get("/", tags=["meta"], summary="API root metadata")
    def root() -> dict:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "stage": settings.app_stage,
            "health": f"{settings.api_prefix}/health",
            "docs": "/docs",
        }

    return app


app = create_app()
