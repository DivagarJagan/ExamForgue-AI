from datetime import datetime, timezone

from fastapi import APIRouter

from app.config import get_settings
from app.database import check_db_health
from app.schemas import DatabaseHealth, EndpointStatus, HealthResponse, ProviderStatus
from app.services.llm_provider import get_active_provider_status

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service and SQLite health check")
def health_check() -> HealthResponse:
    settings = get_settings()
    db_status = check_db_health()
    provider_info = get_active_provider_status()

    endpoints = [
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/health",
            methods=["GET"],
            status="implemented",
            note="Returns service metadata, provider status, and live SQLite table counts.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/documents",
            methods=["GET", "POST", "DELETE"],
            status="implemented",
            note="Multipart PDF/DOCX/PPTX/TXT ingestion, Gemini OCR (scanned PDFs), semantic chunking, and google-embedding vectors.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/blueprints",
            methods=["GET", "POST", "PUT"],
            status="implemented",
            note="Persistent SQLite blueprint storage with sections, topic weights, and Bloom targets.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/papers",
            methods=["GET", "PATCH"],
            status="implemented",
            note="Lists generated and seeded exam papers and persists question edits.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/generation",
            methods=["POST", "GET"],
            status="implemented",
            note="Gemini 2.5 Flash + gemini-embedding-001 RAG generation with automatic local fallback.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/validation",
            methods=["POST", "GET"],
            status="implemented",
            note="3-layer hallucination control (verbatim quote + embedding similarity + Gemini judge) & semantic dedup.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/repair",
            methods=["POST", "GET"],
            status="implemented",
            note="Failure-aware Gemini question repair, candidate suggestions, audit history, and auto re-validation.",
        ),
        EndpointStatus(
            endpoint=f"{settings.api_prefix}/export",
            methods=["POST", "GET", "DELETE"],
            status="implemented",
            note="Generates downloadable PDF, DOCX, JSON, and CSV exam packages.",
        ),
    ]

    overall_status = "ok" if db_status["connected"] else "degraded"
    gemini_flag = (
        "enabled_configured"
        if provider_info["gemini_configured"]
        else "disabled_local_engine"
    )

    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        stage=settings.app_stage,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc).isoformat(),
        gemini_integration=gemini_flag,
        provider=ProviderStatus(**provider_info),
        database=DatabaseHealth(**db_status),
        endpoints=endpoints,
    )
