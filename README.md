# ExamForge AI

An intelligent, offline-first academic SaaS platform for course document ingestion, blueprint-driven question paper generation, rubric validation, targeted auto-repair, and multi-format export. Built with **100% free, open-source technologies**: **React + Vite + TypeScript + Tailwind CSS + Lucide React** and **Python FastAPI + SQLite**.

## Live Deployment

- **Frontend (Web App):** https://examforgue-ai-1ra1.onrender.com/
- **Backend API:** https://examforgue-ai.onrender.com
- **API Health Check:** https://examforgue-ai.onrender.com/api/v1/health
- **Interactive API Docs:** https://examforgue-ai.onrender.com/docs

> **Hackathon Demo Note:** Hosted on Render's free tier. If the backend is asleep after inactivity, open the health check link once and wait ~30–60 seconds for it to wake up.

---

## Google AI Stack (v2.0)

Powered by the official **`google-genai`** Python SDK (with automatic local fallback when `GEMINI_API_KEY` is unset or rate-limited):

- **Gemini 2.5 Flash Multimodal OCR** — Extracts text & tables from scanned/image-only PDFs automatically.
- **Gemini 2.5 Flash Semantic Chunking** — Splits syllabi along coherent topic boundaries while stripping boilerplate headers.
- **Google `gemini-embedding-001` (768-dim)** — Dense vector embeddings for RAG chunk retrieval, grounding similarity, and semantic paraphrase duplicate detection.
- **Gemini 2.5 Flash Structured Outputs** — Enforces Pydantic JSON schemas with mandatory verbatim `source_quote` and `source_chunk_id` on every question.
- **3-Layer Hallucination Control** — (1) Verbatim quote substring match, (2) Google embedding cosine grounding, (3) Gemini 2.5 Flash Entailment Judge (`temperature=0.0`).
- **Gemini 2.5 Flash Auto-Repair** — Rewrites only flagged items with failure diagnostics and re-validates automatically.

Full architecture details: [docs/GOOGLE_STACK_ARCHITECTURE.md](docs/GOOGLE_STACK_ARCHITECTURE.md).

---

## Key Features

- **Unified Upload & Download Page:** Upload course syllabi, lecture notes, or question banks (`PDF`, `DOCX` including embedded tables, `PPTX`, `TXT` up to `100 MB`), generate papers, and download instantly from one screen.
- **Automatic Subject & Course Detection:** Reads uploaded file names and content to detect the subject name and prevent mixing unrelated subjects.
- **Either/Or (`a`/`b`) Internal Choice:** Supports compulsory sections and paired `a) / (OR) / b)` optional questions with accurate non-double-counted mark reconciliation.
- **Built-in Quality Assurance:** Validates mark totals, near-duplicate similarity (Jaccard + Cosine), source grounding, and Bloom's Taxonomy balance—plus one-click **Suggest Fix** and **Auto-Repair**.
- **Clean Official Exports:** Downloads print-ready **PDF**, editable **Word (DOCX)**, **JSON**, and **CSV** with centered institution headers, two-column exam details (`Date / Time` left, `Max. Marks / Course Code` right), centered `PART A / B / C` and `(OR)` labels, flush right-aligned marks, and clean subject-based filenames.
- **Zero-Cost & Private:** Runs completely locally with SQLite and zero mandatory paid APIs (optional Gemini adapter isolated in `backend/app/services/llm_provider.py`).

---

## Project Structure

```text
D:\ExamForge
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── config.py             # Pydantic settings (db, uploads, exports, 100 MB limit)
│   │   ├── database.py           # SQLite schema v3.0.0 + safe migrations + health probe
│   │   ├── main.py               # FastAPI app factory, CORS, lifespan seeding
│   │   ├── schemas.py            # Strict request/response contracts
│   │   ├── seed.py               # Clearly labeled synthetic CS-301 seed data
│   │   ├── services/
│   │   │   ├── text_utils.py     # Tokenization, similarity, grounding, either/or helpers
│   │   │   ├── subject_detector.py # Automatic subject & course code detection
│   │   │   ├── document_parser.py# PDF/DOCX (text + tables)/PPTX/TXT extraction
│   │   │   ├── generator.py      # Source-grounded generator with Either/Or support
│   │   │   ├── validator.py      # Marks, duplicates, grounding, Bloom checks
│   │   │   ├── repairer.py       # Candidate suggestion + auto-repair loop
│   │   │   ├── exporter.py       # Official PDF, DOCX, JSON, CSV renderers
│   │   │   └── llm_provider.py   # Optional Gemini status adapter (disabled by default)
│   │   └── routers/              # health, documents, blueprints, papers, generation, validation, repair, export
│   └── tests/
│       └── test_api.py           # End-to-end pytest lifecycle suite (4/4 passing)
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tailwind.config.js
    └── src/
        ├── config/               # Env & 3-view navigation config
        ├── data/syntheticData.ts # Fallback demo records
        ├── services/api.ts       # Typed API client & download helpers
        ├── types/domain.ts       # Strict TypeScript interfaces
        ├── utils/                # Validation, formatting, feedback helpers
        ├── components/           # Layout shell & restrained UI primitives
        └── pages/                # Dashboard (Overview), Workspace (Upload & Download), Paper Preview
```

---

## Local Setup (Windows PowerShell)

### 1. Environment Configuration (optional)

```powershell
Set-Location D:\ExamForge
Copy-Item .env.example .env
```

### 2. Backend (FastAPI + SQLite)

```powershell
Set-Location D:\ExamForge\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify health:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/health | ConvertTo-Json -Depth 5
```

### 3. Frontend (React + Vite + TypeScript)

```powershell
Set-Location D:\ExamForge\frontend
npm install
npm run lint
npm run typecheck
npm run build
npm run dev
```

Open `http://127.0.0.1:5173` in your browser.

---

## Render Deployment Configuration

- **Backend (Web Service):** Root `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Env `CORS_ORIGINS=https://examforgue-ai-1ra1.onrender.com,http://localhost:5173`.
- **Frontend (Static Site):** Root `frontend`, Build `npm install && npm run build`, Publish `dist`, Env `VITE_API_BASE_URL=https://examforgue-ai.onrender.com`.
