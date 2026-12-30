import io
import re
from dataclasses import dataclass
from typing import List, Tuple

from docx import Document as DocxDocument
from pptx import Presentation
from pypdf import PdfReader

from app.services.text_utils import estimate_tokens, infer_topic_label

ALLOWED_EXTENSIONS = {"pdf", "docx", "pptx", "txt"}


@dataclass
class ExtractedChunk:
    chunk_index: int
    page_or_slide: int
    topic: str
    content: str
    token_estimate: int


@dataclass
class ParsedDocument:
    page_count: int
    topic_count: int
    chunks: List[ExtractedChunk]


def sanitize_filename(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip())
    return base[:120] or "document.txt"


def extract_pages_from_bytes(file_bytes: bytes, file_type: str) -> List[Tuple[int, str]]:
    """Extract (page_or_slide_number, text) tuples from supported file formats."""
    ext = file_type.lower()
    if ext == "pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        pages: List[Tuple[int, str]] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((idx, text))
        return pages or [(1, "")]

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
            return [(1, "")]
        # Group blocks into virtual pages of ~10 entries for readable citations
        pages = []
        group_size = 10
        for i in range(0, len(blocks), group_size):
            pages.append((i // group_size + 1, "\n".join(blocks[i : i + group_size])))
        return pages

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
        return slides or [(1, "")]

    if ext == "txt":
        decoded = file_bytes.decode("utf-8", errors="replace").strip()
        if not decoded:
            return [(1, "")]
        # Split on double newlines or form feeds
        blocks = [b.strip() for b in re.split(r"\f|\n{3,}", decoded) if b.strip()]
        if not blocks:
            return [(1, decoded)]
        return [(idx, block) for idx, block in enumerate(blocks, start=1)]

    raise ValueError(f"Unsupported file type: {ext}")


def chunk_pages(
    pages: List[Tuple[int, str]],
    target_chars: int = 750,
    max_chunks: int = 120,
) -> ParsedDocument:
    chunks: List[ExtractedChunk] = []
    seen_topics = set()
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
            seen_topics.add(topic.lower())
            chunks.append(
                ExtractedChunk(
                    chunk_index=chunk_index,
                    page_or_slide=page_num,
                    topic=topic,
                    content=content,
                    token_estimate=estimate_tokens(content),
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

    return ParsedDocument(
        page_count=max(1, len(pages)),
        topic_count=max(1, len(seen_topics)) if chunks else 0,
        chunks=chunks,
    )


def parse_uploaded_document(file_bytes: bytes, file_type: str) -> ParsedDocument:
    pages = extract_pages_from_bytes(file_bytes, file_type)
    return chunk_pages(pages)
