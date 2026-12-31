import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.config import get_settings
from app.database import get_db_connection
from app.schemas import (
    DocumentChunkOut,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentSummary,
)
from app.services.document_parser import (
    ALLOWED_EXTENSIONS,
    parse_uploaded_document,
    sanitize_filename,
)

router = APIRouter(prefix="/documents", tags=["documents"])


def _row_to_summary(row) -> DocumentSummary:
    return DocumentSummary(
        id=row["id"],
        title=row["title"],
        course_code=row["course_code"],
        filename=row["filename"],
        file_type=row["file_type"],
        size_bytes=row["size_bytes"],
        page_count=row["page_count"],
        topic_count=row["topic_count"],
        status=row["status"],
        is_synthetic=bool(row["is_synthetic"]),
        uploaded_at=row["uploaded_at"],
    )


@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List uploaded and seeded course documents from SQLite",
)
def list_documents() -> DocumentListResponse:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, title, course_code, filename, file_type, size_bytes,
                   page_count, topic_count, status, is_synthetic, uploaded_at
            FROM documents
            ORDER BY is_synthetic ASC, uploaded_at DESC
            """
        ).fetchall()

    items = [_row_to_summary(row) for row in rows]
    return DocumentListResponse(
        items=items,
        total=len(items),
        data_source="sqlite_live",
        disclaimer=(
            "Uploaded files are parsed and indexed locally into SQLite document_chunks. "
            "Seeded demo records remain explicitly tagged with is_synthetic=true."
        ),
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DocumentDetailResponse,
    summary="Upload, parse, and chunk a course document into SQLite",
)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(default=""),
    course_code: str = Form(default="CS-301"),
) -> DocumentDetailResponse:
    settings = get_settings()
    raw_name = file.filename or "uploaded.txt"
    safe_name = sanitize_filename(raw_name)
    ext = Path(safe_name).suffix.lower().lstrip(".")

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format '.{ext or 'unknown'}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS)).upper()}.",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.max_upload_size_bytes // (1024 * 1024)} MB limit.",
        )

    doc_id = f"doc-{uuid.uuid4().hex[:10]}"
    stored_filename = f"{doc_id}_{safe_name}"
    storage_path = settings.resolved_uploads_dir / stored_filename
    settings.resolved_uploads_dir.mkdir(parents=True, exist_ok=True)
    storage_path.write_bytes(content)

    try:
        parsed = parse_uploaded_document(content, ext)
    except Exception as exc:
        if storage_path.exists():
            storage_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to extract text from {safe_name}: {exc}",
        ) from exc

    doc_title = title.strip() or Path(raw_name).stem.replace("_", " ").replace("-", " ").strip() or safe_name
    now = datetime.now(timezone.utc).isoformat()
    doc_status = "indexed" if parsed.chunks else "pending_parse"

    chunk_models = []
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, title, course_code, filename, file_type, size_bytes,
                page_count, topic_count, status, storage_path, is_synthetic, uploaded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                doc_id,
                doc_title[:160],
                course_code.strip().upper()[:24] or "GEN-101",
                safe_name,
                ext,
                len(content),
                parsed.page_count,
                parsed.topic_count,
                doc_status,
                str(storage_path),
                now,
            ),
        )
        for ch in parsed.chunks:
            chunk_id = f"chk-{uuid.uuid4().hex[:10]}"
            conn.execute(
                """
                INSERT INTO document_chunks (
                    id, document_id, chunk_index, page_or_slide, topic,
                    content, token_estimate, embedding_json, chunking_method, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk_id,
                    doc_id,
                    ch.chunk_index,
                    ch.page_or_slide,
                    ch.topic,
                    ch.content,
                    ch.token_estimate,
                    json.dumps(ch.embedding) if ch.embedding else None,
                    ch.chunking_method,
                    now,
                ),
            )
            chunk_models.append(
                DocumentChunkOut(
                    id=chunk_id,
                    document_id=doc_id,
                    chunk_index=ch.chunk_index,
                    page_or_slide=ch.page_or_slide,
                    topic=ch.topic,
                    content=ch.content,
                    token_estimate=ch.token_estimate,
                    chunking_method=ch.chunking_method,
                    created_at=now,
                )
            )
        conn.commit()

    summary = DocumentSummary(
        id=doc_id,
        title=doc_title[:160],
        course_code=course_code.strip().upper()[:24] or "GEN-101",
        filename=safe_name,
        file_type=ext,  # type: ignore[arg-type]
        size_bytes=len(content),
        page_count=parsed.page_count,
        topic_count=parsed.topic_count,
        status=doc_status,  # type: ignore[arg-type]
        is_synthetic=False,
        uploaded_at=now,
    )
    return DocumentDetailResponse(
        document=summary,
        chunks=chunk_models,
        chunk_count=len(chunk_models),
    )


@router.get(
    "/{document_id}",
    response_model=DocumentDetailResponse,
    summary="Fetch metadata and extracted chunks for a document",
)
def get_document_detail(document_id: str) -> DocumentDetailResponse:
    with get_db_connection() as conn:
        doc_row = conn.execute(
            """
            SELECT id, title, course_code, filename, file_type, size_bytes,
                   page_count, topic_count, status, is_synthetic, uploaded_at
            FROM documents WHERE id = ?
            """,
            (document_id,),
        ).fetchone()
        if not doc_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found.",
            )
        chunk_rows = conn.execute(
            """
            SELECT id, document_id, chunk_index, page_or_slide, topic,
                   content, token_estimate, chunking_method, created_at
            FROM document_chunks
            WHERE document_id = ?
            ORDER BY chunk_index ASC
            """,
            (document_id,),
        ).fetchall()

    chunks = [DocumentChunkOut(**dict(r)) for r in chunk_rows]
    return DocumentDetailResponse(
        document=_row_to_summary(doc_row),
        chunks=chunks,
        chunk_count=len(chunks),
    )


@router.delete(
    "/{document_id}",
    summary="Delete a document, its extracted chunks, and stored file",
)
def delete_document(document_id: str) -> dict:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT id, storage_path FROM documents WHERE id = ?",
            (document_id,),
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found.",
            )
        storage_path = row["storage_path"]
        conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        conn.commit()

    if storage_path:
        Path(storage_path).unlink(missing_ok=True)

    return {"deleted": True, "document_id": document_id}
