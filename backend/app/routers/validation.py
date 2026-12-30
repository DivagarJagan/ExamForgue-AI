import json
from typing import List

from fastapi import APIRouter, HTTPException, status

from app.database import get_db_connection
from app.schemas import ValidationReportResponse, ValidationRequest
from app.services.validator import validate_paper_in_db

router = APIRouter(prefix="/validation", tags=["validation"])


def _row_to_report(row) -> ValidationReportResponse:
    checks = json.loads(row["checks_json"])
    mean_grounding = 0.0
    for chk in checks:
        if chk.get("id") == "val-grounding":
            detail = str(chk.get("detail", ""))
            # Extract percentage safely if present
            if "%" in detail:
                prefix = detail.split("%", 1)[0].split()[-1]
                try:
                    mean_grounding = round(float(prefix) / 100.0, 2)
                except ValueError:
                    mean_grounding = 0.0
    return ValidationReportResponse(
        id=row["id"],
        paper_id=row["paper_id"],
        blueprint_id=row["blueprint_id"],
        passed=bool(row["passed"]),
        overall_score=float(row["overall_score"]),
        mean_grounding=mean_grounding,
        flagged_count=int(row["flagged_count"]),
        duplicate_pairs=json.loads(row["duplicate_pairs_json"]),
        checks=checks,
        bloom_actual_marks=json.loads(row["bloom_actual_json"]),
        topic_actual_marks=json.loads(row["topic_actual_json"]),
        created_at=row["created_at"],
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ValidationReportResponse,
    summary="Run server-side quality validation on a persisted exam paper",
)
def run_validation(request: ValidationRequest) -> ValidationReportResponse:
    try:
        report = validate_paper_in_db(
            paper_id=request.paper_id,
            blueprint_id=request.blueprint_id,
            check_duplicates=request.check_duplicates,
            check_bloom_alignment=request.check_bloom_alignment,
            check_mark_sum=request.check_mark_sum,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ValidationReportResponse(**report)


@router.get(
    "/history/{paper_id}",
    response_model=List[ValidationReportResponse],
    summary="List validation report history for a paper",
)
def list_validation_history(paper_id: str) -> List[ValidationReportResponse]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM validation_reports
            WHERE paper_id = ?
            ORDER BY created_at DESC
            LIMIT 25
            """,
            (paper_id,),
        ).fetchall()
    return [_row_to_report(r) for r in rows]


@router.get(
    "/{report_id}",
    response_model=ValidationReportResponse,
    summary="Retrieve a persisted validation report",
)
def get_validation_report(report_id: str) -> ValidationReportResponse:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM validation_reports WHERE id = ?",
            (report_id,),
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Validation report '{report_id}' not found.",
            )
    return _row_to_report(row)
