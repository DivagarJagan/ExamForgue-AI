import io
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from docx import Document as DocxDocument
from pptx import Presentation
from pypdf import PdfReader

from app.services.google_ai import (
    embed_texts,
    ocr_pdf_with_gemini,
    semantic_chunk_pages_with_gemini,
)
from app.services.text_utils import estimate_tokens, infer_topic_label

ALLOWED_EXTENSIONS = {"pdf", "docx", "pptx", "txt"}


@dataclass
class ExtractedChunk:
    chunk_index: int
    page_or_slide: int
    topic: str
    content: str
    token_estimate: int
    embedding: Optional[List[float]] = None
    chunking_method: str = "rule_based"


@dataclass
class ParsedDocument:
    page_count: int
    topic_count: int
    chunks: List[ExtractedChunk]
    chunking_method: str = "rule_based"
    ocr_used: bool = False
    embeddings_generated: int = 0
    warnings: List[str] = field(default_factory=list)


def sanitize_filename(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip())
    return base[:120] or "document.txt"


def extract_pages_from_bytes(file_bytes: bytes, file_type: str) -> Tuple[List[Tuple[int, str]], bool]:
    """Extract (page_or_slide_number, text) tuples; uses Gemini OCR for scanned PDFs."""
    ext = file_type.lower()
    ocr_used = False

    if ext == "pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        pages: List[Tuple[int, str]] = []
        total_chars = 0
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                total_chars += len(text)
                pages.append((idx, text))

        # Scanned/image-only PDF detection: trigger Google Gemini 2.5 Flash Multimodal OCR
        avg_chars = total_chars / max(1, len(reader.pages))
        if avg_chars < 60:
            ocr_pages = ocr_pdf_with_gemini(file_bytes)
            if ocr_pages:
                return ocr_pages, True

        return pages or [(1, "")], ocr_used

    if ext == "docx":
        doc = DocxDocument(io.BytesIO(file_bytes))
        blocks: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.replace("\n", " ").strip() for c in row.cells]
                line = " | ".join(c for c in cells if c)
                if line:
                    blocks.append(line)
        if not blocks:
            return [(1, "")], False
        pages = []
        group_size = 10
        for i in range(0, len(blocks), group_size):
            pages.append((i // group_size + 1, "\n".join(blocks[i : i + group_size])))
        return pages, False

    if ext == "pptx":
        prs = Presentation(io.BytesIO(file_bytes))
        slides: List[Tuple[int, str]] = []
        for idx, slide in enumerate(prs.slides, start=1):
            texts: List[str] = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    txt = shape.text_frame.text.strip()
                    if txt:
                        texts.append(txt)
            combined = "\n".join(texts).strip()
            if combined:
                slides.append((idx, combined))
        return slides or [(1, "")], False

    if ext == "txt":
        decoded = file_bytes.decode("utf-8", errors="replace").strip()
        if not decoded:
            return [(1, "")], False
        blocks = [b.strip() for b in re.split(r"\f|\n{3,}", decoded) if b.strip()]
        if not blocks:
            return [(1, decoded)], False
        return [(idx, block) for idx, block in enumerate(blocks, start=1)], False

    raise ValueError(f"Unsupported file type: {ext}")


def _rule_based_chunk_pages(
    pages: List[Tuple[int, str]],
    target_chars: int = 750,
    max_chunks: int = 120,
) -> List[ExtractedChunk]:
    chunks: List[ExtractedChunk] = []
    chunk_index = 0

    for page_num, raw_text in pages:
        normalized = re.sub(r"[ \t]+", " ", raw_text).strip()
        if not normalized:
            continue

        paragraphs = [p.strip() for p in re.split(r"\n+", normalized) if p.strip()]
        buffer: List[str] = []
        buffer_len = 0

        def flush() -> None:
            nonlocal chunk_index, buffer, buffer_len
            if not buffer or len(chunks) >= max_chunks:
                buffer = []
                buffer_len = 0
                return
            content = " ".join(buffer).strip()
            if len(content) < 20 and len(pages) > 1:
                buffer = []
                buffer_len = 0
                return
            topic = infer_topic_label("\n".join(buffer))
            chunks.append(
                ExtractedChunk(
                    chunk_index=chunk_index,
                    page_or_slide=page_num,
                    topic=topic,
                    content=content,
                    token_estimate=estimate_tokens(content),
                    chunking_method="rule_based",
                )
            )
            chunk_index += 1
            buffer = []
            buffer_len = 0

        for para in paragraphs:
            if buffer_len + len(para) > target_chars and buffer:
                flush()
            buffer.append(para)
            buffer_len += len(para)

        flush()
        if len(chunks) >= max_chunks:
            break

    return chunks


def chunk_pages(
    pages: List[Tuple[int, str]],
    target_chars: int = 750,
    max_chunks: int = 120,
    ocr_used: bool = False,
) -> ParsedDocument:
    warnings: List[str] = []

    # Step 1: Try Google Gemini 2.5 Flash semantic topic-aware chunking first
    semantic_raw = semantic_chunk_pages_with_gemini(pages, max_chunks=max_chunks)
    if semantic_raw:
        chunks = [
            ExtractedChunk(
                chunk_index=idx,
                page_or_slide=item["page_or_slide"],
                topic=item["topic"],
                content=item["content"],
                token_estimate=estimate_tokens(item["content"]),
                chunking_method="gemini_semantic",
            )
            for idx, item in enumerate(semantic_raw)
        ]
        method = "gemini_semantic"
    else:
        chunks = _rule_based_chunk_pages(pages, target_chars=target_chars, max_chunks=max_chunks)
        method = "rule_based"

    # Step 2: Generate Google gemini-embedding-001 dense vectors for semantic RAG & deduplication
    embeddings_generated = 0
    if chunks:
        embed_targets = chunks[:64]
        embed_inputs = [f"{ch.topic}\n{ch.content}" for ch in embed_targets]
        vectors = embed_texts(embed_inputs)
        if vectors and len(vectors) == len(embed_targets):
            for ch, vec in zip(embed_targets, vectors):
                ch.embedding = vec
            embeddings_generated = len(vectors)

    unique_topics = {ch.topic.lower() for ch in chunks}
    if ocr_used:
        warnings.append("Scanned PDF detected — text extracted via Gemini 2.5 Flash Multimodal OCR.")

    return ParsedDocument(
        page_count=max(1, len(pages)),
        topic_count=max(1, len(unique_topics)) if chunks else 0,
        chunks=chunks,
        chunking_method=method,
        ocr_used=ocr_used,
        embeddings_generated=embeddings_generated,
        warnings=warnings,
    )


def parse_uploaded_document(file_bytes: bytes, file_type: str) -> ParsedDocument:
    pages, ocr_used = extract_pages_from_bytes(file_bytes, file_type)
    return chunk_pages(pages, ocr_used=ocr_used)
