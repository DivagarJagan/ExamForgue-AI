import json
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, status

from app.database import get_db_connection
from app.schemas import (
    PaperDetailResponse,
    PaperQuestionOut,
    PaperSummary,
    QuestionPatchRequest,
)

router = APIRouter(prefix="/papers", tags=["papers"])


def _load_paper_detail(conn, paper_id: str) -> PaperDetailResponse:
    row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper '{paper_id}' not found.",
        )
    q_rows = conn.execute(
        "SELECT * FROM paper_questions WHERE paper_id = ? ORDER BY order_index ASC",
        (paper_id,),
    ).fetchall()
    questions = [
        PaperQuestionOut(
            id=q["id"],
            sectionLabel=q["section_label"],
            number=q["number"],
            prompt=q["prompt"],
            marks=int(q["marks"]),
            format=q["format"],
            bloomLevel=q["bloom_level"],
            difficulty=q["difficulty"],
            topic=q["topic"],
            sourceCitation=q["source_citation"],
            groundingScore=float(q["grounding_score"]),
            options=json.loads(q["options_json"]) if q["options_json"] else None,
            answerSummary=q["answer_summary"],
            status=q["status"],
            issues=json.loads(q["issues_json"]) if q["issues_json"] else [],
            isSynthetic=bool(q["is_synthetic"]),
        )
        for q in q_rows
    ]
    return PaperDetailResponse(
        id=row["id"],
        blueprintId=row["blueprint_id"],
        title=row["title"],
        courseCode=row["course_code"],
        examDate=row["exam_date"],
        durationMinutes=int(row["duration_minutes"]),
        totalMarks=int(row["total_marks"]),
        provider=row["provider"],
        generalInstructions=json.loads(row["general_instructions_json"]),
        questions=questions,
        isSynthetic=bool(row["is_synthetic"]),
        createdAt=row["created_at"],
    )


@router.get("", response_model=List[PaperSummary], summary="List generated and seeded papers")
def list_papers() -> List[PaperSummary]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.*, COUNT(q.id) AS question_count
            FROM papers p
            LEFT JOIN paper_questions q ON q.paper_id = p.id
            GROUP BY p.id
            ORDER BY p.is_synthetic ASC, p.created_at DESC
            """
        ).fetchall()
    return [
        PaperSummary(
            id=r["id"],
            blueprintId=r["blueprint_id"],
            title=r["title"],
            courseCode=r["course_code"],
            examDate=r["exam_date"],
            durationMinutes=int(r["duration_minutes"]),
            totalMarks=int(r["total_marks"]),
            questionCount=int(r["question_count"]),
            provider=r["provider"],
            isSynthetic=bool(r["is_synthetic"]),
            createdAt=r["created_at"],
        )
        for r in rows
    ]


@router.get("/{paper_id}", response_model=PaperDetailResponse, summary="Fetch full exam paper")
def get_paper(paper_id: str) -> PaperDetailResponse:
    with get_db_connection() as conn:
        return _load_paper_detail(conn, paper_id)


@router.patch(
    "/{paper_id}/questions/{question_id}",
    response_model=PaperDetailResponse,
    summary="Update a single question inside a persisted exam paper",
)
def patch_question(
    paper_id: str, question_id: str, payload: QuestionPatchRequest
) -> PaperDetailResponse:
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        q_row = conn.execute(
            "SELECT * FROM paper_questions WHERE id = ? AND paper_id = ?",
            (question_id, paper_id),
        ).fetchone()
        if not q_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Question '{question_id}' not found in paper '{paper_id}'.",
            )
        new_prompt = payload.prompt if payload.prompt is not None else q_row["prompt"]
        new_marks = payload.marks if payload.marks is not None else int(q_row["marks"])
        new_status = payload.status if payload.status is not None else "edited"
        new_issues = "[]" if payload.clear_issues else q_row["issues_json"]

        conn.execute(
            """
            UPDATE paper_questions
            SET prompt = ?, marks = ?, status = ?, issues_json = ?
            WHERE id = ? AND paper_id = ?
            """,
            (new_prompt, new_marks, new_status, new_issues, question_id, paper_id),
        )
        conn.execute(
            "UPDATE papers SET updated_at = ? WHERE id = ?",
            (now, paper_id),
        )
        conn.commit()
        return _load_paper_detail(conn, paper_id)
