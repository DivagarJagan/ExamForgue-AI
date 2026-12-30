import json

from fastapi import APIRouter, HTTPException, status

from app.database import get_db_connection
from app.schemas import GenerationJobResponse, GenerationRequest
from app.services.generator import generate_grounded_paper

router = APIRouter(prefix="/generation", tags=["generation"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=GenerationJobResponse,
    summary="Generate an exam paper draft grounded in SQLite document chunks",
)
def create_generation_job(request: GenerationRequest) -> GenerationJobResponse:
    try:
        result = generate_grounded_paper(
            blueprint_id=request.blueprint_id,
            source_document_ids=request.source_document_ids,
            strict_grounding=request.strict_grounding,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return GenerationJobResponse(**result)


@router.get(
    "/{job_id}",
    response_model=GenerationJobResponse,
    summary="Retrieve a generation job status and resulting paper ID",
)
def get_generation_job(job_id: str) -> GenerationJobResponse:
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM generation_jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Generation job '{job_id}' not found.",
            )
    return GenerationJobResponse(
        job_id=row["id"],
        status=row["status"],
        provider=row["provider"],
        paper_id=row["paper_id"],
        blueprint_id=row["blueprint_id"],
        question_count=int(row["question_count"]),
        total_marks=0,
        source_document_ids=json.loads(row["source_document_ids_json"]),
        notes=row["notes"],
        created_at=row["created_at"],
    )
