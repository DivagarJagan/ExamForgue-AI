from typing import List

from fastapi import APIRouter, HTTPException, status

from app.database import get_db_connection
from app.schemas import (
    RepairHistoryRecord,
    RepairRequest,
    RepairResponse,
    RepairSuggestResponse,
)
from app.services.repairer import run_repair_and_revalidate, suggest_repairs

router = APIRouter(prefix="/repair", tags=["repair"])


@router.post(
    "",
    response_model=RepairResponse,
    summary="Repair flagged questions from grounded chunks and automatically re-validate",
)
def run_repair(request: RepairRequest) -> RepairResponse:
    try:
        result = run_repair_and_revalidate(
            paper_id=request.paper_id,
            question_ids=request.question_ids,
            issue_codes=request.issue_codes,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return RepairResponse(**result)


@router.post(
    "/suggest",
    response_model=RepairSuggestResponse,
    summary="Suggest candidate grounded replacements for one or more questions",
)
def suggest_repair_candidates(request: RepairRequest) -> RepairSuggestResponse:
    try:
        result = suggest_repairs(
            paper_id=request.paper_id,
            question_ids=request.question_ids,
            limit_per_question=2,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return RepairSuggestResponse(**result)


@router.get(
    "/history/{paper_id}",
    response_model=List[RepairHistoryRecord],
    summary="Retrieve repair audit trail for a paper",
)
def get_repair_history(paper_id: str) -> List[RepairHistoryRecord]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM repair_history
            WHERE paper_id = ?
            ORDER BY created_at DESC
            """,
            (paper_id,),
        ).fetchall()
    return [RepairHistoryRecord(**dict(r)) for r in rows]
