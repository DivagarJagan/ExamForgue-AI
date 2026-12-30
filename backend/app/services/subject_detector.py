"""Detect subject name and course code directly from uploaded document content."""

import re
from typing import Iterable, List, Optional, Tuple

_COURSE_HEADER_RE = re.compile(
    r"\b([A-Z]{2,4}\s?\d{3,4}[A-Z]?|\d{2}[A-Z]{2,4}\d{3})\s*[-–—:]\s*([A-Za-z][A-Za-z0-9 &,\-/]{3,60})"
)

_KNOWN_SUBJECTS: List[Tuple[str, Tuple[str, ...]]] = [
    (
        "Deep Learning",
        (
            "deep learning",
            "convolutional neural network",
            "convolutional neural networks",
            "deep networks",
            "deep feedforward",
            "stochastic gradient descent",
            "backpropagation",
            "recurrent neural network",
            "lstm",
        ),
    ),
    (
        "Natural Language Processing",
        (
            "natural language processing",
            "part-of-speech",
            "morphological analysis",
            "finite-state transducer",
            "n-gram language model",
            "minimum edit distance",
        ),
    ),
    (
        "Machine Learning",
        (
            "machine learning",
            "decision tree",
            "support vector machine",
            "random forest",
            "k-means",
            "supervised learning",
        ),
    ),
    (
        "Operating Systems",
        (
            "operating system",
            "cpu scheduling",
            "deadlock",
            "virtual memory",
            "page replacement",
            "semaphore",
        ),
    ),
    (
        "Database Management Systems",
        (
            "database management",
            "normalization",
            "relational algebra",
            "sql query",
            "acid properties",
            "b+ tree",
        ),
    ),
    (
        "Computer Networks",
        (
            "computer network",
            "tcp/ip",
            "osi model",
            "routing algorithm",
            "subnetting",
            "congestion control",
        ),
    ),
    (
        "Data Structures and Algorithms",
        (
            "data structure",
            "binary search tree",
            "dynamic programming",
            "dijkstra",
            "linked list",
            "heap sort",
        ),
    ),
    (
        "Artificial Intelligence",
        (
            "artificial intelligence",
            "heuristic search",
            "a* algorithm",
            "minimax",
            "alpha-beta pruning",
        ),
    ),
]


def _clean_filename_subject(filenames: Iterable[str]) -> Optional[str]:
    for name in filenames:
        stem = re.sub(r"\.(pdf|docx|pptx|txt)$", "", name, flags=re.IGNORECASE)
        stem = re.sub(r"[_\-]+", " ", stem)
        stem = re.sub(r"\b(unit|part|qb|notes|syllabus|chapter|module|vol|v)\s*[\divx]*\b", "", stem, flags=re.IGNORECASE)
        stem = re.sub(r"\s+", " ", stem).strip()
        if len(stem) >= 4 and stem.lower() not in {"document", "file", "exam", "paper", "questions"}:
            return stem.title()
    return None


def detect_subject_from_chunks(
    chunks: List[dict],
    fallback_title: str = "Question Paper",
    fallback_code: str = "",
) -> Tuple[str, str]:
    """Infer (subject_name, course_code) from the actual uploaded documents."""
    if not chunks:
        return fallback_title, fallback_code

    filenames = list(dict.fromkeys(str(c.get("filename", "")) for c in chunks if c.get("filename")))
    # Combine filenames + sample of first chunks for accurate keyword scoring
    head_text = " ".join(str(c.get("content", "")) for c in chunks[:12])
    full_sample = " ".join(str(c.get("content", "")) for c in chunks[:40]).lower()
    fn_text = " ".join(filenames).lower()

    # 1. Explicit course code + title inside uploaded document header
    detected_code = fallback_code
    explicit_title: Optional[str] = None
    match = _COURSE_HEADER_RE.search(head_text)
    if match:
        candidate_code = re.sub(r"\s+", "", match.group(1)).upper()
        candidate_title = match.group(2).strip(" -–—:,.")
        # Avoid matching bogus tokens like page ranges or institutional codes
        if len(candidate_title.split()) <= 7 and not re.search(r"\d{5,}", candidate_title):
            detected_code = candidate_code
            explicit_title = candidate_title.title()

    if explicit_title:
        return explicit_title, detected_code

    # 2. Score known CS/AI subject dictionaries (filenames get extra weight)
    best_subject: Optional[str] = None
    best_score = 0
    for subject, keywords in _KNOWN_SUBJECTS:
        score = 0
        for kw in keywords:
            if kw in fn_text:
                score += 10
            count = full_sample.count(kw)
            if count:
                score += min(count, 6)
        if score > best_score:
            best_score = score
            best_subject = subject

    if best_subject and best_score >= 3:
        # Clear out unrelated course code if subject changed away from fallback
        if fallback_title and best_subject.lower() not in fallback_title.lower():
            detected_code = ""
        return best_subject, detected_code

    # 3. Clean filename-derived subject fallback
    fn_subject = _clean_filename_subject(filenames)
    if fn_subject:
        if fallback_title and fn_subject.lower() not in fallback_title.lower():
            detected_code = ""
        return fn_subject, detected_code

    return fallback_title, detected_code
