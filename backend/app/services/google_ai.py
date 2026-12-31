"""Official Google GenAI service layer for ExamForge AI.

Integrates Google products across the full question paper pipeline using the
modern `google-genai` SDK:
  1. Gemini 2.5 Flash Multimodal OCR (scanned / image-only PDFs)
  2. Gemini 2.5 Flash Semantic Chunking (topic-aware structured chunks)
  3. Google `gemini-embedding-001` Vector Embeddings (768-dim MRL vectors)
  4. Gemini 2.5 Flash Structured Question Generation (Pydantic response_schema)
  5. Gemini 2.5 Flash Hallucination & Entailment Judge (temperature=0.0)
  6. Gemini 2.5 Flash Failure-Aware Question Repair

All calls fail gracefully and return None when GEMINI_API_KEY is unset or a
transient quota/network error occurs, allowing transparent fallback to the
local deterministic engine. API keys are never logged or returned.
"""

import logging
import math
import re
import time
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

from app.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Strict Pydantic schemas enforced via Gemini Structured Outputs
# ---------------------------------------------------------------------------


class SemanticChunkItem(BaseModel):
    page_or_slide: int = Field(description="1-indexed source page or slide number.")
    topic: str = Field(description="Clean academic topic title (2-6 words), no boilerplate.")
    content: str = Field(description="Coherent, self-contained passage copied faithfully from source.")


class SemanticChunkList(BaseModel):
    chunks: List[SemanticChunkItem]


class GeneratedQuestionItem(BaseModel):
    prompt: str = Field(
        description=(
            "Exact university exam question text WITHOUT leading numbering or prefixes "
            "like 'Case Study:', 'MCQ:', or 'Short Answer:'."
        )
    )
    bloom_level: Literal["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"]
    topic: str = Field(description="Concise academic concept name (2-5 words).")
    source_chunk_id: str = Field(description="Exact chunk id copied from the provided sources.")
    source_quote: str = Field(
        description="Verbatim 8-25 word quote copied directly from source_chunk_id proving grounding."
    )
    options: Optional[List[str]] = Field(
        default=None,
        description="Four options labeled 'A. ...' through 'D. ...' ONLY when format is MCQ (1 mark).",
    )
    answer_summary: str = Field(description="Concise marking key anchored to the source quote.")


class GeneratedQuestionBatch(BaseModel):
    questions: List[GeneratedQuestionItem]


class GroundingVerdictItem(BaseModel):
    question_id: str
    is_grounded: bool = Field(
        description="True ONLY if every concept in the question is directly supported by the source passage."
    )
    has_hallucination: bool = Field(
        description="True if the question introduces unsupported/out-of-syllabus claims."
    )
    grounding_score: float = Field(ge=0.0, le=1.0)
    bloom_matches: bool = Field(
        description="True if question wording matches the claimed Bloom level and mark weight."
    )
    issue_summary: str = Field(
        default="",
        description="Short actionable reason if not grounded, hallucinated, or bloom_matches is False.",
    )


class GroundingJudgeBatch(BaseModel):
    verdicts: List[GroundingVerdictItem]


# ---------------------------------------------------------------------------
# Client lifecycle & helpers
# ---------------------------------------------------------------------------

_cached_client = None
_cached_key_sig = None


def is_google_ai_available() -> bool:
    settings = get_settings()
    if not settings.gemini_ready:
        return False
    try:
        from google import genai  # noqa: F401
        return True
    except ImportError:
        return False


def _get_client():
    global _cached_client, _cached_key_sig
    settings = get_settings()
    if not settings.gemini_ready:
        return None
    key = settings.gemini_api_key.strip()
    key_sig = (len(key), key[-4:] if len(key) >= 4 else "")
    if _cached_client is not None and _cached_key_sig == key_sig:
        return _cached_client
    from google import genai

    _cached_client = genai.Client(api_key=key)
    _cached_key_sig = key_sig
    return _cached_client


def _with_retries(fn, label: str):
    settings = get_settings()
    attempts = max(1, settings.gemini_max_retries + 1)
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:
            err_msg = str(exc)
            # Fail fast on hard quota exhaustion (429) so the app never stalls waiting on rate limits
            if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                logger.warning("Google AI quota reached on '%s' — falling back locally.", label)
                return None
            retryable = any(tok in err_msg for tok in ("503", "500", "UNAVAILABLE"))
            if retryable and attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            logger.warning("Google AI call '%s' failed (falling back locally): %s", label, err_msg[:220])
            return None
    return None


def vector_cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> Optional[float]:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return None
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    mag_a = math.sqrt(sum(a * a for a in vec_a))
    mag_b = math.sqrt(sum(b * b for b in vec_b))
    if mag_a == 0.0 or mag_b == 0.0:
        return None
    return round(max(0.0, min(1.0, dot / (mag_a * mag_b))), 4)


def verify_verbatim_quote(quote: Optional[str], chunk_content: str) -> float:
    """Return 0.0-1.0 indicating how faithfully source_quote appears in chunk_content."""
    if not quote or not chunk_content:
        return 0.0
    norm_q = re.sub(r"[^a-z0-9]+", " ", quote.lower()).strip()
    norm_c = re.sub(r"[^a-z0-9]+", " ", chunk_content.lower()).strip()
    if not norm_q or not norm_c:
        return 0.0
    if norm_q in norm_c:
        return 1.0
    q_words = [w for w in norm_q.split() if len(w) > 2]
    if not q_words:
        return 0.0
    c_set = set(norm_c.split())
    matched = sum(1 for w in q_words if w in c_set)
    return round(matched / len(q_words), 2)


# ---------------------------------------------------------------------------
# 1. Multimodal OCR for scanned PDFs
# ---------------------------------------------------------------------------


def ocr_pdf_with_gemini(pdf_bytes: bytes) -> Optional[List[Tuple[int, str]]]:
    """Use Gemini 2.5 Flash multimodal PDF reading when pypdf yields sparse text."""
    settings = get_settings()
    if not settings.gemini_use_multimodal_ocr or not is_google_ai_available():
        return None
    # Guard inline size to stay well within API request limits (~18 MB)
    if len(pdf_bytes) > 18 * 1024 * 1024:
        return None

    client = _get_client()
    if not client:
        return None
    from google.genai import types

    def _call():
        return client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
                (
                    "Extract all readable academic text and tables from this PDF, preserving "
                    "page markers as '--- PAGE N ---'. Skip repeated headers/footers and college "
                    "cover logos. Output plain text only."
                ),
            ],
            config=types.GenerateContentConfig(temperature=0.0),
        )

    response = _with_retries(_call, "multimodal_pdf_ocr")
    if not response or not getattr(response, "text", None):
        return None

    raw = response.text.strip()
    parts = re.split(r"---\s*PAGE\s+(\d+)\s*---", raw, flags=re.IGNORECASE)
    if len(parts) < 3:
        return [(1, raw)] if raw else None

    pages: List[Tuple[int, str]] = []
    for i in range(1, len(parts) - 1, 2):
        try:
            page_num = int(parts[i])
        except ValueError:
            page_num = len(pages) + 1
        body = parts[i + 1].strip()
        if body:
            pages.append((page_num, body))
    return pages or None


# ---------------------------------------------------------------------------
# 2. Semantic topic-aware chunking
# ---------------------------------------------------------------------------


def semantic_chunk_pages_with_gemini(
    pages: List[Tuple[int, str]],
    max_chunks: int = 80,
) -> Optional[List[Dict[str, Any]]]:
    """Use Gemini 2.5 Flash to segment syllabus pages into clean topic chunks."""
    settings = get_settings()
    if not settings.gemini_use_semantic_chunking or not is_google_ai_available():
        return None

    client = _get_client()
    if not client:
        return None
    from google.genai import types

    collected: List[Dict[str, Any]] = []
    batch_size = 6
    for start in range(0, len(pages), batch_size):
        if len(collected) >= max_chunks:
            break
        batch = pages[start : start + batch_size]
        joined = "\n\n".join(f"[PAGE {num}]\n{txt[:3500]}" for num, txt in batch if txt.strip())
        if len(joined) < 80:
            continue

        prompt = (
            "Split the following academic course notes into coherent, self-contained semantic "
            "chunks grouped by topic/concept. Rules:\n"
            "- Exclude college names, AICTE/university boilerplate, cover metadata, and page footers.\n"
            "- Preserve technical definitions, formulas, examples, and tables faithfully — do NOT invent facts.\n"
            "- Give each chunk a concise academic topic title (2-6 words).\n"
            "- Keep each chunk between 200 and 1200 characters.\n\n"
            f"{joined}"
        )

        def _call(p=prompt):
            return client.models.generate_content(
                model=settings.gemini_model,
                contents=p,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SemanticChunkList,
                    temperature=0.0,
                ),
            )

        response = _with_retries(_call, f"semantic_chunk_batch_{start}")
        if not response or not getattr(response, "parsed", None):
            return None  # Fallback consistently so chunks aren't half-mixed

        for item in response.parsed.chunks:
            content = item.content.strip()
            if len(content) < 40:
                continue
            collected.append(
                {
                    "page_or_slide": max(1, int(item.page_or_slide)),
                    "topic": item.topic.strip()[:80] or "Course Concept",
                    "content": content,
                }
            )
            if len(collected) >= max_chunks:
                break

    return collected if collected else None


# ---------------------------------------------------------------------------
# 3. Vector embeddings via Google gemini-embedding-001
# ---------------------------------------------------------------------------


def embed_texts(texts: List[str]) -> Optional[List[List[float]]]:
    """Generate 768-dim Matryoshka embeddings using Google gemini-embedding-001."""
    if not texts or not is_google_ai_available():
        return None
    settings = get_settings()
    client = _get_client()
    if not client:
        return None
    from google.genai import types

    # Cap embedding batching to stay comfortably within free-tier RPM quotas
    texts = texts[:64]
    vectors: List[List[float]] = []
    batch_size = 32
    for start in range(0, len(texts), batch_size):
        batch = [t[:2000] if t else " " for t in texts[start : start + batch_size]]

        def _call(b=batch):
            return client.models.embed_content(
                model=settings.gemini_embedding_model,
                contents=b,
                config=types.EmbedContentConfig(
                    output_dimensionality=settings.gemini_embedding_dimensions
                ),
            )

        response = _with_retries(_call, f"embed_batch_{start}")
        if not response or not getattr(response, "embeddings", None):
            return None
        for emb in response.embeddings:
            vectors.append([round(float(v), 6) for v in emb.values])

    return vectors if len(vectors) == len(texts) else None


# ---------------------------------------------------------------------------
# 4. Structured grounded question generation
# ---------------------------------------------------------------------------


def generate_questions_with_gemini(
    subject_name: str,
    section_label: str,
    question_format: str,
    marks_per_question: int,
    slot_specs: List[Dict[str, Any]],
    chunks: List[Dict[str, Any]],
) -> Optional[List[GeneratedQuestionItem]]:
    """Generate strictly source-grounded exam questions using Gemini 2.5 Flash."""
    if not slot_specs or not chunks or not is_google_ai_available():
        return None
    settings = get_settings()
    client = _get_client()
    if not client:
        return None
    from google.genai import types

    # Keep prompt tight and grounded on provided chunks only
    chunk_block = "\n\n".join(
        f"[CHUNK_ID: {c['id']}] (Topic: {c['topic']}, Page/Slide: {c['page_or_slide']})\n{c['content'][:1200]}"
        for c in chunks[:24]
    )

    is_two_mark = marks_per_question <= 4 and not (question_format == "MCQ" and marks_per_question == 1)
    is_mcq_1m = question_format == "MCQ" and marks_per_question == 1

    style_rules = (
        "Generate authentic university 1-mark objective MCQs with exactly 4 options labeled 'A. ...', 'B. ...', 'C. ...', 'D. ...'."
        if is_mcq_1m
        else (
            "Generate authentic university 2-mark descriptive SHORT-ANSWER questions (e.g., 'Define ...', 'Differentiate between ...', 'List two ...', 'State the role of ...'). "
            "DO NOT include MCQ options or fill-in-the-blanks. Set options to null."
            if is_two_mark
            else (
                "Generate scenario-based university long-answer analytical questions WITHOUT writing 'Case Study:' at the start. "
                "Set options to null."
                if question_format == "Case Study"
                else "Generate clear, rigorous university descriptive/analytical long-answer questions appropriate for the marks allocated. Set options to null."
            )
        )
    )

    specs_text = "\n".join(
        f"- Item {i + 1}: number={s['number']}, target_bloom={s['bloom_level']}, marks={marks_per_question}, "
        f"preferred_chunk_id={s['preferred_chunk_id']}, must_differ_from='{s.get('avoid_note', '')}'"
        for i, s in enumerate(slot_specs)
    )

    prompt = (
        f"You are an expert university examiner preparing '{subject_name}' — {section_label}.\n"
        f"STRICT ANTI-HALLUCINATION RULES:\n"
        f"1. Use ONLY facts explicitly present in the SOURCE CHUNKS below. Never invent external syllabus topics.\n"
        f"2. Every question MUST cite the exact `source_chunk_id` and copy a verbatim `source_quote` (8-25 words) from that chunk.\n"
        f"3. Do NOT include question numbers, 'Case Study:', 'Short Answer:', or college header text in `prompt`.\n"
        f"4. Make every question distinct — especially '(a)' and '(b)' pairs MUST test different concepts.\n"
        f"5. Style requirement: {style_rules}\n\n"
        f"REQUESTED ITEMS ({len(slot_specs)} total, return in exact same order):\n{specs_text}\n\n"
        f"SOURCE CHUNKS:\n{chunk_block}"
    )

    def _call():
        return client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeneratedQuestionBatch,
                temperature=0.25,
                system_instruction=(
                    "You are a strict, accurate academic exam setter. "
                    "Never hallucinate concepts outside the supplied passages."
                ),
            ),
        )

    response = _with_retries(_call, f"generate_{section_label}")
    if not response or not getattr(response, "parsed", None):
        return None
    items = response.parsed.questions
    if len(items) != len(slot_specs):
        logger.warning(
            "Gemini returned %d items for %s (expected %d); falling back locally.",
            len(items),
            section_label,
            len(slot_specs),
        )
        return None
    return items


# ---------------------------------------------------------------------------
# 5. Layer-3 Hallucination & Entailment Judge
# ---------------------------------------------------------------------------


def judge_grounding_with_gemini(
    items: List[Dict[str, Any]],
) -> Optional[Dict[str, GroundingVerdictItem]]:
    """Verify every question against its cited source passage using Gemini 2.5 Flash."""
    settings = get_settings()
    if not settings.gemini_use_hallucination_judge or not items or not is_google_ai_available():
        return None

    client = _get_client()
    if not client:
        return None
    from google.genai import types

    results: Dict[str, GroundingVerdictItem] = {}
    batch_size = 12
    for start in range(0, len(items), batch_size):
        batch = items[start : start + batch_size]
        block = "\n\n".join(
            f"[QUESTION_ID: {it['id']}] (Marks: {it['marks']}, Claimed Bloom: {it['bloom_level']})\n"
            f"Question: {it['prompt']}\n"
            f"Answer Key: {it['answer_summary']}\n"
            f"Cited Source Passage: {it['source_content'][:1100]}"
            for it in batch
        )
        prompt = (
            "Audit each exam question strictly against its Cited Source Passage for hallucinations, "
            "unsupported facts, out-of-syllabus claims, and Bloom/mark alignment.\n"
            "Set `is_grounded=true` and `has_hallucination=false` ONLY when the passage clearly supports "
            "what the question asks. Return one verdict per QUESTION_ID.\n\n"
            f"{block}"
        )

        def _call(p=prompt):
            return client.models.generate_content(
                model=settings.gemini_model,
                contents=p,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=GroundingJudgeBatch,
                    temperature=0.0,
                ),
            )

        response = _with_retries(_call, f"hallucination_judge_{start}")
        if not response or not getattr(response, "parsed", None):
            return None
        for v in response.parsed.verdicts:
            results[v.question_id] = v

    return results if results else None


# ---------------------------------------------------------------------------
# 6. Failure-aware targeted repair
# ---------------------------------------------------------------------------


def repair_question_with_gemini(
    question: Dict[str, Any],
    chunk: Dict[str, Any],
    issue_reason: str,
    other_prompts: List[str],
) -> Optional[GeneratedQuestionItem]:
    """Rewrite a flagged question cleanly using Gemini 2.5 Flash grounded in a target chunk."""
    if not is_google_ai_available():
        return None
    settings = get_settings()
    client = _get_client()
    if not client:
        return None
    from google.genai import types

    marks = int(question.get("marks", 5))
    fmt = question.get("format", "Short Answer")
    is_mcq_1m = fmt == "MCQ" and marks == 1
    avoid_block = "\n".join(f"- {p[:140]}" for p in other_prompts[:10])

    prompt = (
        f"Repair this flagged exam question so it passes strict grounding, Bloom alignment, and uniqueness checks.\n"
        f"Failure reason: {issue_reason}\n"
        f"Marks: {marks} | Target Format: {'1-mark MCQ with 4 options' if is_mcq_1m else ('2-mark descriptive short answer (no options)' if marks <= 4 else 'Descriptive/analytical long answer (no options)')}\n"
        f"Do NOT include leading prefixes like 'Case Study:' or numbering.\n"
        f"Make sure it is distinct from these other questions on the paper:\n{avoid_block}\n\n"
        f"SOURCE CHUNK [CHUNK_ID: {chunk['id']}] (Topic: {chunk['topic']}):\n{chunk['content'][:1600]}"
    )

    def _call():
        return client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeneratedQuestionItem,
                temperature=0.2,
            ),
        )

    response = _with_retries(_call, "repair_question")
    if not response or not getattr(response, "parsed", None):
        return None
    return response.parsed
