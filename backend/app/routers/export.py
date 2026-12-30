from pathlib import Path
from typing import List

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.config import get_settings
from app.database import get_db_connection
from app.schemas import ExportRecord, ExportRequest
from app.services.exporter import MIME_TYPES, create_export_bundle

router = APIRouter(prefix="/export", tags=["export"])


@router.get("", response_model=List[ExportRecord], summary="List generated export bundles")
def list_exports() -> List[ExportRecord]:
    settings = get_settings()
    with get_db_connection() as conn:
        rows = conn.execute("SELECT * FROM exports ORDER BY created_at DESC").fetchall()
    return [
        ExportRecord(
            id=r["id"],
            paper_id=r["paper_id"],
            paper_title=r["paper_title"],
            format=r["format"],
            filename=r["filename"],
            size_bytes=int(r["size_bytes"]),
            include_answer_key=bool(r["include_answer_key"]),
            include_blueprint_matrix=bool(r["include_blueprint_matrix"]),
            download_url=f"{settings.api_prefix}/export/{r['id']}",
            created_at=r["created_at"],
        )
        for r in rows
    ]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ExportRecord,
    summary="Generate and persist a downloadable PDF, DOCX, JSON, or CSV exam package",
)
def create_export(request: ExportRequest) -> ExportRecord:
    try:
        record = create_export_bundle(
            paper_id=request.paper_id,
            fmt=request.format,
            include_answer_key=request.include_answer_key,
            include_blueprint_matrix=request.include_blueprint_matrix,
            institution_header=request.institution_header,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ExportRecord(**record)


@router.get(
    "/{export_id}",
    summary="Download a generated export bundle",
)
def download_export(export_id: str) -> FileResponse:
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM exports WHERE id = ?", (export_id,)).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Export '{export_id}' not found.",
        )
    file_path = Path(row["storage_path"])
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Export file is no longer present on disk.",
        )
    media_type = MIME_TYPES.get(row["format"], "application/octet-stream")
    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=row["filename"],
    )


@router.delete(
    "/{export_id}",
    summary="Delete an export bundle from disk and SQLite",
)
def delete_export(export_id: str) -> dict:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT id, storage_path FROM exports WHERE id = ?",
            (export_id,),
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Export '{export_id}' not found.",
            )
        storage_path = row["storage_path"]
        conn.execute("DELETE FROM exports WHERE id = ?", (export_id,))
        conn.commit()
    if storage_path:
        Path(storage_path).unlink(missing_ok=True)
    return {"deleted": True, "export_id": export_id}
