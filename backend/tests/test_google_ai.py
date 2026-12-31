"""Unit tests for Google GenAI integration (mocked — no live API key required)."""

from unittest.mock import patch

from app.services.document_parser import chunk_pages
from app.services.google_ai import (
    GeneratedQuestionItem,
    GroundingVerdictItem,
    vector_cosine_similarity,
    verify_verbatim_quote,
)
from app.services.generator import generate_grounded_paper
from app.services.validator import validate_paper_in_db
from app.database import get_db_connection


def test_verbatim_quote_verification():
    source = (
        "Convolutional Neural Networks use shared filter weights to preserve spatial "
        "relationships across high-dimensional image inputs while reducing parameters."
    )
    assert verify_verbatim_quote("shared filter weights to preserve spatial relationships", source) == 1.0
    assert verify_verbatim_quote("completely invented quantum annealing formula", source) == 0.0
    assert verify_verbatim_quote("", source) == 0.0


def test_vector_cosine_similarity():
    assert vector_cosine_similarity([1.0, 0.0, 0.0], [1.0, 0.0, 0.0]) == 1.0
    assert vector_cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0
    assert vector_cosine_similarity(None, [1.0, 0.0]) is None
    assert vector_cosine_similarity([1.0], [1.0, 2.0]) is None


def test_semantic_chunking_and_embeddings_with_google_mock():
    fake_semantic = [
        {
            "page_or_slide": 1,
            "topic": "Convolutional Layers",
            "content": "Convolutional layers slide learnable kernels across images to extract spatial features such as edges and textures.",
        }
    ]
    fake_vectors = [[0.2, 0.8, 0.4]]
    with (
        patch("app.services.document_parser.semantic_chunk_pages_with_gemini", return_value=fake_semantic),
        patch("app.services.document_parser.embed_texts", return_value=fake_vectors),
    ):
        parsed = chunk_pages([(1, "Raw noisy PDF text...")])
        assert parsed.chunking_method == "gemini_semantic"
        assert parsed.embeddings_generated == 1
        assert parsed.chunks[0].topic == "Convolutional Layers"
        assert parsed.chunks[0].chunking_method == "gemini_semantic"
        assert parsed.chunks[0].embedding == [0.2, 0.8, 0.4]


def test_hallucination_judge_flags_unsupported_question():
    with get_db_connection() as conn:
        bp = conn.execute("SELECT id FROM blueprints WHERE id = 'bp-syn-001'").fetchone()
        assert bp is not None

    fake_judge = {
        "q-syn-04": GroundingVerdictItem(
            question_id="q-syn-04",
            is_grounded=False,
            has_hallucination=True,
            grounding_score=0.22,
            bloom_matches=False,
            issue_summary="Mentions GPU cloud hypervisors not covered in CS-301 notes.",
        )
    }
    with (
        patch("app.services.validator.is_google_ai_available", return_value=False),
        patch("app.services.validator.judge_grounding_with_gemini", return_value=fake_judge),
    ):
        report = validate_paper_in_db(paper_id="paper-syn-001", blueprint_id="bp-syn-001")
        grd_check = next(c for c in report["checks"] if c["id"] == "val-grounding")
        assert grd_check["passed"] is False
        assert "3 layer google gemini" in grd_check["detail"]
        assert "1 hallucination flag" in grd_check["detail"]

    # Clean up the temporary validation report & restore q-syn-04's original seeded issues
    with get_db_connection() as conn:
        conn.execute("DELETE FROM validation_reports WHERE id = ?", (report["id"],))
        conn.execute("UPDATE paper_questions SET status = 'verified', issues_json = '[]' WHERE paper_id = 'paper-syn-001' AND id != 'q-syn-04'")
        conn.commit()


def test_generation_uses_gemini_structured_output_and_verifies_quote():
    with get_db_connection() as conn:
        chunk_row = conn.execute("SELECT id, content FROM document_chunks LIMIT 1").fetchone()
        assert chunk_row is not None
        quote = " ".join(chunk_row["content"].split()[:10])
        chunk_id = chunk_row["id"]

        bp_id = "bp-pytest-gemini"
        conn.execute(
            """INSERT OR REPLACE INTO blueprints (id, title, course_code, total_marks, duration_minutes, status, spec_json, is_synthetic, created_at, updated_at)
               VALUES (?, 'Pytest Gemini Blueprint', 'AI-101', 2, 30, 'saved', ?, 0, '2026-12-31T00:00:00Z', '2026-12-31T00:00:00Z')""",
            (
                bp_id,
                '{"id":"bp-pytest-gemini","title":"Pytest Gemini Blueprint","courseCode":"AI-101","durationMinutes":30,"totalMarks":2,"sections":[{"id":"s1","label":"Part A","format":"Short Answer","questionCount":1,"marksPerQuestion":2,"choicePolicy":"Compulsory"}],"topicWeights":[{"id":"t1","topic":"Core","weightPercent":100,"targetDifficulty":"Easy"}],"bloomTargetPercent":{"Remember":100,"Understand":0,"Apply":0,"Analyze":0,"Evaluate":0,"Create":0}}',
            ),
        )
        conn.commit()

    fake_item = GeneratedQuestionItem(
        prompt="Define the core mechanism described in the cited syllabus passage.",
        bloom_level="Remember",
        topic="Core Mechanism",
        source_chunk_id=chunk_id,
        source_quote=quote,
        options=None,
        answer_summary="Concise definition grounded directly in the source quote.",
    )
    with (
        patch("app.services.generator.is_google_ai_available", return_value=True),
        patch("app.services.generator.embed_texts", return_value=None),
        patch("app.services.generator.generate_questions_with_gemini", return_value=[fake_item]),
    ):
        job = generate_grounded_paper(blueprint_id=bp_id, source_document_ids=[])
        assert job["provider"] == "google_gemini"
        with get_db_connection() as conn:
            q = conn.execute(
                "SELECT source_quote, grounding_method, status FROM paper_questions WHERE paper_id = ?",
                (job["paper_id"],),
            ).fetchone()
            assert q["grounding_method"] == "gemini_quote_verified"
            assert q["source_quote"] == quote
            assert q["status"] == "verified"
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("DELETE FROM papers WHERE id = ?", (job["paper_id"],))
            conn.execute("DELETE FROM blueprints WHERE id = ?", (bp_id,))
            conn.commit()
