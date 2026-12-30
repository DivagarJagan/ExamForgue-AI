import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status

from app.database import get_db_connection
from app.schemas import BlueprintListResponse, BlueprintRecord, BlueprintSaveRequest

router = APIRouter(prefix="/blueprints", tags=["blueprints"])


def _row_to_record(row) -> BlueprintRecord:
    spec = json.loads(row["spec_json"]) if row["spec_json"] else {}
    return BlueprintRecord(
        id=row["id"],
        title=spec.get("title", row["title"]),
        courseCode=spec.get("courseCode", row["course_code"]),
        department=spec.get("department", "Computer Science & Engineering"),
        semester=spec.get("semester", "Semester V"),
        durationMinutes=int(spec.get("durationMinutes", row["duration_minutes"])),
        totalMarks=int(spec.get("totalMarks", row["total_marks"])),
        passingMarks=int(spec.get("passingMarks", 40)),
        sections=spec.get("sections", []),
        topicWeights=spec.get("topicWeights", []),
        bloomTargetPercent=spec.get("bloomTargetPercent", {}),
        isSynthetic=bool(row["is_synthetic"]),
        updatedAt=row["updated_at"] or row["created_at"],
    )


@router.get("", response_model=BlueprintListResponse, summary="List saved exam blueprints")
def list_blueprints() -> BlueprintListResponse:
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM blueprints ORDER BY is_synthetic ASC, COALESCE(updated_at, created_at) DESC"
        ).fetchall()
    items = [_row_to_record(row) for row in rows]
    return BlueprintListResponse(items=items, total=len(items))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=BlueprintRecord,
    summary="Create or save a new exam blueprint in SQLite",
)
def create_blueprint(payload: BlueprintSaveRequest) -> BlueprintRecord:
    bp_id = payload.id or f"bp-{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    spec = payload.model_dump()
    spec["id"] = bp_id
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO blueprints (
                id, title, course_code, total_marks, duration_minutes,
                status, spec_json, is_synthetic, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'saved', ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                course_code=excluded.course_code,
                total_marks=excluded.total_marks,
                duration_minutes=excluded.duration_minutes,
                spec_json=excluded.spec_json,
                is_synthetic=excluded.is_synthetic,
                updated_at=excluded.updated_at
            """,
            (
                bp_id,
                payload.title,
                payload.courseCode.upper(),
                payload.totalMarks,
                payload.durationMinutes,
                json.dumps(spec),
                1 if payload.isSynthetic else 0,
                now,
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM blueprints WHERE id = ?", (bp_id,)).fetchone()
    return _row_to_record(row)


@router.put("/{blueprint_id}", response_model=BlueprintRecord, summary="Update an existing blueprint")
def update_blueprint(blueprint_id: str, payload: BlueprintSaveRequest) -> BlueprintRecord:
    now = datetime.now(timezone.utc).isoformat()
    spec = payload.model_dump()
    spec["id"] = blueprint_id
    with get_db_connection() as conn:
        existing = conn.execute("SELECT id FROM blueprints WHERE id = ?", (blueprint_id,)).fetchone()
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Blueprint '{blueprint_id}' not found.",
            )
        conn.execute(
            """
            UPDATE blueprints
            SET title = ?, course_code = ?, total_marks = ?, duration_minutes = ?,
                status = 'saved', spec_json = ?, is_synthetic = 0, updated_at = ?
            WHERE id = ?
            """,
            (
                payload.title,
                payload.courseCode.upper(),
                payload.totalMarks,
                payload.durationMinutes,
                json.dumps(spec),
                now,
                blueprint_id,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM blueprints WHERE id = ?", (blueprint_id,)).fetchone()
    return _row_to_record(row)
