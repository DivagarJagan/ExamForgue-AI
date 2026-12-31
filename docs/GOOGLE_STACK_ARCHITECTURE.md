# ExamForge AI — Google AI Architecture

ExamForge AI v2.0 integrates **Google AI products** across every critical stage of intelligent question paper generation using the official **`google-genai` Python SDK** — with automatic graceful fallback if a quota limit or offline environment is encountered.

## Google Products Used in the Pipeline

| Pipeline Stage | Google Product / Technology | Problem Solved |
| --- | --- | --- |
| **1. Scanned PDF OCR** | **Gemini 2.5 Flash Multimodal** (`types.Part.from_bytes`) | Extracts readable text & tables from scanned/image-only PDFs when standard extraction finds sparse text. |
| **2. Semantic Chunking** | **Gemini 2.5 Flash Structured Outputs** (`response_schema`) | Splits raw syllabus/notes along coherent academic topic boundaries with clean titles, excluding college header boilerplate. |
| **3. Dense Vector Embeddings & RAG** | **Google `gemini-embedding-001`** (`768`-dim Matryoshka vectors) | Computes semantic vectors stored locally in SQLite (`document_chunks.embedding_json`) for accurate topic retrieval. |
| **4. Grounded Question Generation** | **Gemini 2.5 Flash Structured Outputs** (Pydantic schema) | Generates authentic 2-mark descriptive short answers, long analytical prompts, `Either/Or (a/b)` pairs, and 1-mark MCQs with **mandatory verbatim `source_quote`** and `source_chunk_id`. |
| **5. 3-Layer Hallucination Control** | **Layer 1:** Verbatim Quote Verification · **Layer 2:** **`gemini-embedding-001`** cosine grounding · **Layer 3:** **Gemini 2.5 Flash Entailment Judge** (`temperature=0.0`) | Detects fabricated citations, unsupported claims, out-of-syllabus drift, and Bloom taxonomy mismatches before printing. |
| **6. Semantic Duplicate Detection** | **Google `gemini-embedding-001`** pairwise cosine similarity | Catches **paraphrased duplicate questions** that lexical word-overlap misses. |
| **7. Failure-Aware Auto-Repair** | **Gemini 2.5 Flash** targeted rewrite | Rewrites only flagged questions using failure diagnostics + fresh retrieved passages, then automatically re-validates. |

## Environment Configuration

Set your free-tier Google AI Studio API key in `.env` (local) or Render → **Environment Variables** (production):

```text
GEMINI_INTEGRATION_ENABLED=true
GEMINI_API_KEY=<your_google_ai_studio_key>
GEMINI_MODEL=gemini-2.5-flash
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_EMBEDDING_DIMENSIONS=768
```

Get a free key at: https://aistudio.google.com/apikey

> **Security:** Never commit `.env` or hardcode keys in source code. `.gitignore` already excludes all `.env` files.

## Optional Future Google Cloud Extensions
- **Google Cloud Document AI** — enterprise-scale OCR & layout parsing for multi-column scanned exam archives.
- **Google Cloud Storage (GCS)** — persistent object storage for uploaded syllabi and exported PDFs/DOCXs (replacing ephemeral Render free-tier disk).
- **Google Cloud Run + Cloud SQL / Firestore** — auto-scaling containerized hosting with persistent database storage.
