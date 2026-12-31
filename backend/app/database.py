import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

from app.config import get_settings

SCHEMA_VERSION = "4.0.0"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    course_code TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    page_count INTEGER NOT NULL,
    topic_count INTEGER NOT NULL,
    status TEXT NOT NULL,
    storage_path TEXT,
    is_synthetic INTEGER NOT NULL DEFAULT 1,
    uploaded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    page_or_slide INTEGER NOT NULL,
    topic TEXT NOT NULL,
    content TEXT NOT NULL,
    token_estimate INTEGER NOT NULL,
    embedding_json TEXT,
    chunking_method TEXT NOT NULL DEFAULT 'rule_based',
    created_at TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON document_chunks (document_id);

CREATE TABLE IF NOT EXISTS blueprints (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    course_code TEXT NOT NULL,
    total_marks INTEGER NOT NULL,
    duration_minutes INTEGER NOT NULL,
    status TEXT NOT NULL,
    spec_json TEXT,
    is_synthetic INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS papers (
    id TEXT PRIMARY KEY,
    blueprint_id TEXT NOT NULL,
    title TEXT NOT NULL,
    course_code TEXT NOT NULL,
    exam_date TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL,
    total_marks INTEGER NOT NULL,
    general_instructions_json TEXT NOT NULL,
    provider TEXT NOT NULL,
    source_document_ids_json TEXT NOT NULL,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS paper_questions (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL,
    order_index INTEGER NOT NULL,
    section_label TEXT NOT NULL,
    number TEXT NOT NULL,
    prompt TEXT NOT NULL,
    marks INTEGER NOT NULL,
    format TEXT NOT NULL,
    bloom_level TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    topic TEXT NOT NULL,
    source_chunk_id TEXT,
    source_citation TEXT NOT NULL,
    source_quote TEXT,
    grounding_score REAL NOT NULL,
    grounding_method TEXT NOT NULL DEFAULT 'lexical',
    options_json TEXT,
    answer_summary TEXT NOT NULL,
    status TEXT NOT NULL,
    issues_json TEXT NOT NULL,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (paper_id) REFERENCES papers (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_questions_paper_id ON paper_questions (paper_id);

CREATE TABLE IF NOT EXISTS generation_jobs (
    id TEXT PRIMARY KEY,
    blueprint_id TEXT NOT NULL,
    paper_id TEXT,
    provider TEXT NOT NULL,
    status TEXT NOT NULL,
    source_document_ids_json TEXT NOT NULL,
    question_count INTEGER NOT NULL DEFAULT 0,
    notes TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS validation_reports (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL,
    blueprint_id TEXT,
    passed INTEGER NOT NULL,
    overall_score REAL NOT NULL,
    flagged_count INTEGER NOT NULL,
    duplicate_pairs_json TEXT NOT NULL,
    checks_json TEXT NOT NULL,
    bloom_actual_json TEXT NOT NULL,
    topic_actual_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_validation_paper_id ON validation_reports (paper_id);

CREATE TABLE IF NOT EXISTS repair_history (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    previous_prompt TEXT NOT NULL,
    new_prompt TEXT NOT NULL,
    previous_citation TEXT NOT NULL,
    new_citation TEXT NOT NULL,
    previous_grounding REAL NOT NULL,
    new_grounding REAL NOT NULL,
    reason TEXT NOT NULL,
    provider TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exports (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL,
    paper_title TEXT NOT NULL,
    format TEXT NOT NULL,
    filename TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    include_answer_key INTEGER NOT NULL DEFAULT 1,
    include_blueprint_matrix INTEGER NOT NULL DEFAULT 0,
    institution_header TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_exports_paper_id ON exports (paper_id);
"""


def _ensure_parent_dir(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row[1] == column for row in rows)


def _apply_lightweight_migrations(conn: sqlite3.Connection) -> None:
    if not _column_exists(conn, "documents", "storage_path"):
        conn.execute("ALTER TABLE documents ADD COLUMN storage_path TEXT;")
    if not _column_exists(conn, "blueprints", "spec_json"):
        conn.execute("ALTER TABLE blueprints ADD COLUMN spec_json TEXT;")
    if not _column_exists(conn, "blueprints", "updated_at"):
        conn.execute("ALTER TABLE blueprints ADD COLUMN updated_at TEXT;")
    # Schema v4 — Google Gemini semantic chunking, vector embeddings & grounding audit fields
    if not _column_exists(conn, "document_chunks", "embedding_json"):
        conn.execute("ALTER TABLE document_chunks ADD COLUMN embedding_json TEXT;")
    if not _column_exists(conn, "document_chunks", "chunking_method"):
        conn.execute(
            "ALTER TABLE document_chunks ADD COLUMN chunking_method TEXT NOT NULL DEFAULT 'rule_based';"
        )
    if not _column_exists(conn, "paper_questions", "source_quote"):
        conn.execute("ALTER TABLE paper_questions ADD COLUMN source_quote TEXT;")
    if not _column_exists(conn, "paper_questions", "grounding_method"):
        conn.execute(
            "ALTER TABLE paper_questions ADD COLUMN grounding_method TEXT NOT NULL DEFAULT 'lexical';"
        )


def init_db() -> None:
    settings = get_settings()
    db_path = settings.resolved_db_path
    _ensure_parent_dir(db_path)
    settings.resolved_uploads_dir.mkdir(parents=True, exist_ok=True)
    settings.resolved_exports_dir.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.executescript(SCHEMA_SQL)
        _apply_lightweight_migrations(conn)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO schema_meta (key, value, updated_at)
            VALUES ('schema_version', ?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
            """,
            (SCHEMA_VERSION, now),
        )
        conn.commit()


@contextmanager
def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
    settings = get_settings()
    db_path = settings.resolved_db_path
    _ensure_parent_dir(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
    finally:
        conn.close()


def check_db_health() -> dict:
    """Run a lightweight connectivity check against SQLite."""
    try:
        with get_db_connection() as conn:
            conn.execute("SELECT 1").fetchone()
            meta = conn.execute(
                "SELECT value FROM schema_meta WHERE key = 'schema_version'"
            ).fetchone()
            doc_count = conn.execute("SELECT COUNT(*) AS cnt FROM documents").fetchone()
            chunk_count = conn.execute("SELECT COUNT(*) AS cnt FROM document_chunks").fetchone()
            embedded_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM document_chunks WHERE embedding_json IS NOT NULL"
            ).fetchone()
            bp_count = conn.execute("SELECT COUNT(*) AS cnt FROM blueprints").fetchone()
            paper_count = conn.execute("SELECT COUNT(*) AS cnt FROM papers").fetchone()
            val_count = conn.execute("SELECT COUNT(*) AS cnt FROM validation_reports").fetchone()
            exp_count = conn.execute("SELECT COUNT(*) AS cnt FROM exports").fetchone()
            return {
                "connected": True,
                "engine": "sqlite",
                "schema_version": meta["value"] if meta else "unknown",
                "document_records": int(doc_count["cnt"]) if doc_count else 0,
                "chunk_records": int(chunk_count["cnt"]) if chunk_count else 0,
                "embedded_chunks": int(embedded_count["cnt"]) if embedded_count else 0,
                "blueprint_records": int(bp_count["cnt"]) if bp_count else 0,
                "paper_records": int(paper_count["cnt"]) if paper_count else 0,
                "validation_records": int(val_count["cnt"]) if val_count else 0,
                "export_records": int(exp_count["cnt"]) if exp_count else 0,
            }
    except sqlite3.Error as exc:
        return {
            "connected": False,
            "engine": "sqlite",
            "schema_version": "unknown",
            "document_records": 0,
            "chunk_records": 0,
            "blueprint_records": 0,
            "paper_records": 0,
            "validation_records": 0,
            "export_records": 0,
            "error": str(exc),
        }
