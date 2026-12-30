# ExamForge AI (v1.0 — All Stages Complete)

An intelligent, offline-first academic SaaS platform for course document ingestion, blueprint-driven question paper generation, rubric validation, targeted auto-repair, and multi-format export. Built with **100% free, open-source technologies**: **React + Vite + TypeScript + Tailwind CSS + Recharts + Lucide React** and **Python FastAPI + SQLite**.

> **Zero-Cost Local Execution**
> - Document parsing (`pypdf`, `python-docx`, `python-pptx`), chunking, local source-grounded question generation, quality validation, auto-repair, and PDF/DOCX/JSON/CSV rendering (`reportlab`, `python-docx`) all run locally.
> - **Optional Gemini adapter** (`GEMINI_INTEGRATION_ENABLED=false` by default) is cleanly isolated in `backend/app/services/llm_provider.py`; no API keys are required or bundled.
> - Preloaded CS-301 demo records remain clearly tagged with `is_synthetic: true`.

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
│   │   ├── config.py             # Pydantic settings (db, uploads, exports, optional LLM)
│   │   ├── database.py           # SQLite schema v3.0.0 + safe migrations + health probe
│   │   ├── main.py               # FastAPI app factory, CORS, lifespan seeding
│   │   ├── schemas.py            # Strict request/response contracts
│   │   ├── seed.py               # Clearly labeled synthetic CS-301 seed data
│   │   ├── services/
│   │   │   ├── text_utils.py     # Tokenization, Jaccard/cosine similarity, grounding
│   │   │   ├── document_parser.py# PDF/DOCX/PPTX/TXT extraction & page/slide chunking
│   │   │   ├── generator.py      # Local source-grounded question generator
│   │   │   ├── validator.py      # Marks, duplicates, grounding, Bloom alignment engine
│   │   │   ├── repairer.py       # Candidate suggestion + auto-repair & re-validation loop
│   │   │   ├── exporter.py       # ReportLab PDF, python-docx DOCX, JSON, CSV renderers
│   │   │   └── llm_provider.py   # Optional Gemini configuration status adapter
│   │   └── routers/
│   │       ├── health.py         # GET /health & /api/v1/health
│   │       ├── documents.py      # GET/POST/GET detail/DELETE
│   │       ├── blueprints.py     # GET/POST/PUT
│   │       ├── papers.py         # GET/GET detail/PATCH question
│   │       ├── generation.py     # POST/GET job
│   │       ├── validation.py     # POST/GET report/GET history
│   │       ├── repair.py         # POST repair/POST suggest/GET history
│   │       └── export.py         # GET/POST/GET download/DELETE
│   └── tests/
│       └── test_api.py           # Full end-to-end pytest lifecycle suite
└── frontend/
    ├── package.json
    ├── vite.config.ts            # Code-split vendor, charts, and icons bundles
    ├── tailwind.config.js
    └── src/
        ├── config/               # Typed env & navigation metadata
        ├── data/syntheticData.ts # Fallback demo data
        ├── services/api.ts       # Typed API client & download helpers
        ├── types/domain.ts       # Strict TypeScript interfaces
        ├── utils/                # Validation, formatting, feedback helpers
        ├── components/           # Layout shell & restrained UI primitives
        └── pages/                # Dashboard, Documents, Blueprint, Studio, Analytics, Export
```

---

## API Contract Matrix (All Implemented)

| Endpoint | Methods | Status | Description |
| --- | --- | --- | --- |
| `/health` & `/api/v1/health` | `GET` | **Live (200)** | Service metadata, active engine, SQLite table counts, endpoint matrix |
| `/api/v1/documents` | `GET`, `POST` | **Live (200/201)** | Lists docs; multipart PDF/DOCX/PPTX/TXT parsing & chunk persistence |
| `/api/v1/documents/{id}` | `GET`, `DELETE` | **Live (200)** | Inspects extracted chunks or deletes document, chunks, and file |
| `/api/v1/blueprints` | `GET`, `POST`, `PUT` | **Live (200/201)** | SQLite persistence for sections, topic weights, and Bloom targets |
| `/api/v1/papers` | `GET`, `PATCH` | **Live (200)** | Lists papers, loads details, and persists individual question edits |
| `/api/v1/generation` | `POST`, `GET` | **Live (201/200)** | Generates cited exam papers from SQLite chunks locally |
| `/api/v1/validation` | `POST`, `GET` | **Live (201/200)** | Runs mark sum, duplicate, grounding, and Bloom checks + history |
| `/api/v1/repair` | `POST`, `GET` | **Live (200)** | Suggests replacements, repairs flagged items, logs audit trail, re-validates |
| `/api/v1/export` | `GET`, `POST`, `DELETE` | **Live (200/201)** | Renders & serves downloadable PDF, DOCX, JSON, and CSV bundles |

---

## Windows PowerShell Setup Instructions

### 1. Environment Configuration (optional)

```powershell
Set-Location D:\ExamForge
Copy-Item .env.example .env
```

### 2. Backend Setup (FastAPI + SQLite)

```powershell
Set-Location D:\ExamForge\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify health in a second PowerShell terminal:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/health | ConvertTo-Json -Depth 5
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup (React + Vite + TypeScript)

```powershell
Set-Location D:\ExamForge\frontend
npm install
npm run lint
npm run typecheck
npm run build
npm run dev
```

Open `http://127.0.0.1:5173` in your browser.
