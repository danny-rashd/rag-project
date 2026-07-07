# SPECS.md — DataIntell: Multimodal Data Intelligence Agent

Source proposal: `Multimodal Data Intelligent Management System Technical
ProposalV3.pdf`. This document translates that proposal into a buildable,
phased plan for a **demo/pitch-stage** system. See `CLAUDE.md` for rules,
ethics guardrails, and layer boundaries — this file is scope only.

---

## 1. Goal

Build a working demo of DataIntell that a sales team can show to
prospective clients: upload multimodal files, run unified search across
them, identify language, mine intelligence (profiles, accompany analysis,
summaries, reports, entities), and trigger early-warning alerts — all
through a polished dashboard matching the proposal's mockups.

## 2. Non-Goals (this build)

- **PCAP ingestion/reconstruction** — explicitly deferred per proposal
  §4.3 (decode engine is outsourced). Upload accepts `.pcap` but processing
  is stubbed with a "coming soon" status.
- **Production deployment / real end-user data** — this is a demo. No
  integration with live camera feeds, telecom intercepts, or real identity
  databases.
- **Multi-tenant SaaS concerns** (billing, org management, RBAC beyond a
  single demo admin user).
- **Horizontal scaling / the 8-GPU hardware tier described in §3 of the
  proposal** — local/demo deployment runs on whatever the dev or a single
  cloud GPU box provides; substitute lighter open models where noted below.

## 3. Tech Stack

| Concern              | Choice                                                | Notes |
| --------------------- | ------------------------------------------------------ | ----- |
| Backend               | Python 3.11+, FastAPI                                 | Confirmed with user |
| Frontend              | Next.js (App Router) + Tailwind CSS                   | Confirmed with user |
| Vector DB             | Qdrant (Docker)                                       | Confirmed with user — metadata filtering for watchlist matches |
| Relational DB         | Postgres (Docker) via SQLAlchemy + Alembic            | Users, file metadata, profiles, watchlists, alerts, reports |
| Agent / reasoning LLM | Anthropic Claude                                      | Orchestration, summarization, reporting, entity-extraction reasoning |
| Text embeddings       | `text-embedding-3-large`                              | Per proposal Table 1 |
| Audio ASR             | `parakeet-ctc-0.6b`                                   | Per proposal Table 1 — produces transcript, not a speaker identity vector |
| Speaker (voice-print) embedding | Dedicated speaker-embedding model (e.g. Resemblyzer / pyannote embedding) | Proposal doesn't name one; parakeet is ASR-only, so voice-print matching needs a separate model |
| Video embedding       | VideoCLIP-XL (or open equivalent if unavailable)      | Per proposal Table 1 |
| Face embedding        | Face recognition model (e.g. InsightFace/ArcFace)     | Proposal doesn't name one; needed for facial search + accompany analysis |
| OCR (video frames)    | Tesseract or Claude vision call                       | Needed for "OCR result" column shown in mockup (3) |
| Local-dev fallback    | Smaller open models (e.g. Whisper-small for ASR, CLIP ViT-B/32 for frame embeddings) where GPU/proprietary models aren't available locally | Demo/cloud environment uses the models above |

## 4. Architecture

Mirrors the proposal's 3-layer diagram, mapped onto this repo:

```
Application Layer   → frontend/ (10 pages) + backend/app/routers/
Software Layer       → backend/app/services/ (ingestion, embeddings, agent,
                        intelligence, early_warning) + vectorstore.py
Hardware Layer        → docker-compose.yml (Qdrant, Postgres) + deploy notes
                        for the demo cloud box (Phase 16)
```

## 5. Repo Layout

```
rag-project/
├── CLAUDE.md
├── SPECS.md
├── README.md                  # Phase 17
├── docker-compose.yml          # Phase 1
├── .env.example                # Phase 1
├── .gitignore                  # Phase 1
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── vectorstore.py
│   │   ├── models/             # User, UploadedFile, Person, Watchlist, Alert, Report, Entity
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── auth.py
│   │   │   ├── ingestion.py
│   │   │   ├── embeddings/      # text.py, audio.py, video.py
│   │   │   ├── language_id.py
│   │   │   ├── search.py
│   │   │   ├── agent.py
│   │   │   ├── intelligence/    # profiling.py, summarization.py, entity_extraction.py, accompany.py, reporting.py
│   │   │   └── early_warning.py
│   │   ├── routers/
│   │   └── workers/             # async embedding/processing jobs
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── app/                    # Next.js pages matching the 10 mockups
│   ├── components/
│   ├── lib/                     # API client
│   └── package.json
├── data/
│   └── samples/                 # public/synthetic demo media only — see CLAUDE.md ethics rules
└── docs/
    └── CHANGES.md               # manual, not written by Claude
```

## 6. Core Data Model (sketch — finalized in Phase 3)

- **User** — demo login (single admin user for now)
- **UploadedFile** — id, filename, modality, size, status, uploaded_at
- **Person** — profile entity: name, DOB, address, document numbers, etc. (demo data only)
- **FaceRef / VoicePrintRef** — pointers from a Person to vectors stored in Qdrant
- **Watchlist** — registered face/voiceprint/keyword to monitor
- **Alert** — early-warning hit: watchlist item, source file, timestamp
- **Report** — generated report: template, inputs, output file/content
- **EntityExtraction** — extracted entities per file (people, objects, locations, etc.)
- **AccompanyRelation** — co-appearance edges between Persons with counts

## 7. Phases

| # | Phase | Key files | Verify with |
|---|-------|-----------|--------------|
| 1 | Repo & infra scaffolding | `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/`, `frontend/` skeletons | `docker compose up -d` starts Postgres + Qdrant |
| 2 | Backend core | `app/config.py`, `app/database.py`, `app/vectorstore.py` | `python -c "from app.database import engine; from app.vectorstore import client; print('ok')"` |
| 3 | Data models & migrations | `app/models/*`, initial Alembic migration | `alembic upgrade head` |
| 4 | Auth | `app/services/auth.py`, `app/routers/auth.py`, `tests/test_auth.py` | `pytest tests/test_auth.py` |
| 5 | Ingestion service | `app/services/ingestion.py`, `app/routers/upload.py`, `tests/test_ingestion.py` | `pytest tests/test_ingestion.py` |
| 6 | Embedding pipeline | `app/services/embeddings/{text,audio,video}.py`, `tests/test_embeddings.py` | `pytest tests/test_embeddings.py` |
| 7 | Language identification | `app/services/language_id.py`, `app/routers/language.py`, `tests/test_language_id.py` | `pytest tests/test_language_id.py` |
| 8 | Unified search & query | `app/services/search.py`, `app/routers/search.py`, `tests/test_search.py` | `pytest tests/test_search.py` |
| 9 | Agent orchestration | `app/services/agent.py`, `tests/test_agent.py` | `pytest tests/test_agent.py` |
| 10 | Intelligence mining I (profiling, summarization, entity extraction) | `app/services/intelligence/{profiling,summarization,entity_extraction}.py`, tests | `pytest tests/test_intelligence_1.py` |
| 11 | Intelligence mining II (accompany analysis, reporting) | `app/services/intelligence/{accompany,reporting}.py`, tests | `pytest tests/test_intelligence_2.py` |
| 12 | Early warning | `app/services/early_warning.py`, `app/routers/early_warning.py`, tests | `pytest tests/test_early_warning.py` |
| 13 | Routers complete + app factory | `app/main.py`, remaining `app/routers/*` | `uvicorn app.main:app --reload` → `/docs` loads, all endpoints listed |
| 14 | Frontend | `frontend/app/*` (10 pages) | Manual click-through: dashboard → upload → search → intelligence mining → early warning |
| 15 | Demo sample data | `scripts/seed_demo_data.py`, `data/samples/` | `python scripts/seed_demo_data.py` (idempotent) |
| 16 | Containerization & deploy artifacts | `backend/Dockerfile`, `frontend/Dockerfile`, finalized `docker-compose.yml`, deploy notes | `docker compose up` runs full stack locally |
| 17 | README.md | `README.md` | Read-through only |
| — | **PCAP reconstruction — Deferred** | n/a | Not built without explicit separate go-ahead (see CLAUDE.md) |

---

## 8. Per-Phase Detail

### Phase 1 — Repo & infra scaffolding
- Create `backend/` (FastAPI skeleton) and `frontend/` (Next.js + Tailwind skeleton) directory trees per §5.
- `docker-compose.yml` with `postgres` and `qdrant` services.
- `.env.example` listing every variable from `CLAUDE.md` → Environment Setup.
- `.gitignore` covering `.env`, `node_modules/`, `__pycache__/`, `data/samples/*` (except a `.gitkeep`).
- Acceptance: `docker compose up -d` brings up Postgres and Qdrant; `curl localhost:6333` responds.

### Phase 2 — Backend core
- `app/config.py`: Pydantic `Settings` reading every env var from `CLAUDE.md`.
- `app/database.py`: SQLAlchemy engine/session factory for Postgres.
- `app/vectorstore.py`: Qdrant client wrapper + collection bootstrap (one collection per modality: `text`, `audio`, `video_frames`, `faces`, `voiceprints`).
- Acceptance: import smoke test passes; Qdrant collections exist after startup.

### Phase 3 — Data models & migrations
- SQLAlchemy models for every entity in §6.
- First Alembic migration generated and applied.
- Acceptance: `alembic upgrade head` succeeds against a clean DB.

### Phase 4 — Auth
- Single demo admin user (seeded from `DEMO_ADMIN_USERNAME`/`PASSWORD`), bcrypt-hashed password, JWT login.
- Acceptance: login returns a valid JWT; protected route rejects missing/invalid token.

### Phase 5 — Ingestion service
- Upload endpoint accepting MP3/WAV/MP4/AVI/PDF/DOCX/TXT (and `.pcap` as a stub status only).
- File validation (type, size), storage to `data/samples/uploads/`, `UploadedFile` row with status tracking (`uploaded → processing → completed/failed`).
- Acceptance: uploading each supported type creates a row and a stored file; unsupported types are rejected with a clear error.

### Phase 6 — Embedding pipeline
- `embeddings/text.py`: chunk + embed documents via `text-embedding-3-large`, store in Qdrant `text` collection.
- `embeddings/audio.py`: transcribe via `parakeet-ctc-0.6b` (or Whisper-small fallback), generate speaker-embedding vector, store transcript + embedding.
- `embeddings/video.py`: extract frames, run OCR, embed frames (VideoCLIP-XL or CLIP fallback), detect+embed faces, store all in the relevant collections.
- Acceptance: ingesting a sample file of each modality results in retrievable vectors in Qdrant with correct metadata (`uploaded_file_id`, modality, timestamp/offset).

### Phase 7 — Language identification
- Detect language(s) from audio transcript and/or document text; support the 99-language list from the proposal (delegate to the ASR/embedding model's language output where available).
- Acceptance: sample files in at least 3 different languages return correct primary language + confidence.

### Phase 8 — Unified search & query
- Keyword search (Postgres full-text or simple vector-text hybrid), semantic search (text embeddings), image search (frame/face embeddings), facial search (face embeddings + linked `Person`), voice-print search (speaker embeddings).
- Acceptance: each search mode returns ranked results with similarity scores against seeded demo data.

### Phase 9 — Agent orchestration
- Claude-powered agent service that takes a natural-language request and routes it to the correct service (search, profiling, summarization, etc.), assembling a final answer with citations to source files.
- Acceptance: a handful of canned natural-language prompts each correctly invoke the expected underlying service.

### Phase 10 — Intelligence mining I
- **Target profiling**: assemble a `Person` profile from extracted fields across ingested files.
- **Document summarization**: summarize large uploaded documents/datasets via Claude.
- **Multimodal entity extraction**: extract people/objects/locations/organizations/time/actions/events/emotions/relationships/concepts per the proposal's list.
- Acceptance: each feature runs end-to-end against seeded demo data and returns structured output.

### Phase 11 — Intelligence mining II
- **Accompany analysis**: detect co-occurrence of faces across images/video frames, build `AccompanyRelation` edges, surface "top co-appearances" and a configurable co-appearance threshold (matches mockups 8/9).
- **Reporting**: generate a report from a user-selected template populated with mined intelligence; downloadable output.
- Acceptance: accompany analysis on a seeded multi-person demo set produces the expected co-appearance counts; report generation produces a downloadable file.

### Phase 12 — Early warning
- Watchlist registration (face, voice-print, or keyword).
- A hook on the ingestion pipeline that checks new embeddings/transcripts against active watchlist entries and creates `Alert` rows.
- Alert feed endpoint with view/dismiss actions (matches mockup 10).
- Acceptance: registering a demo face/voice/keyword and then ingesting a file containing it produces an alert within the same request/test run.

### Phase 13 — Routers complete + app factory
- `app/main.py` wires all routers, CORS for the frontend origin, exception handlers.
- Acceptance: `/docs` lists every endpoint from Phases 4–12 and each responds.

### Phase 14 — Frontend
- Implement all 10 pages from the proposal's Figure 1: Dashboard, Upload, Video Analysis Results, Unified Search & Query, Image Search example, Language Identification, Intelligence Mining, Accompany Analysis, Significant Co-appearances, Early Warning.
- Acceptance: manual click-through of the full demo flow against the running backend, matching the mockups' layout and dark theme.

### Phase 15 — Demo sample data
- `scripts/seed_demo_data.py`: idempotent script that downloads/copies a small set of public-domain or synthetic sample files (per proposal §4.2 — e.g. public video clips, sample docs) and runs them through ingestion + embedding + a couple of watchlist registrations, so the demo has data to show immediately.
- Acceptance: running the script twice produces no duplicate rows/vectors.

### Phase 16 — Containerization & deploy artifacts
- `Dockerfile` for backend and frontend; finalize `docker-compose.yml` to run the whole stack.
- Written deploy notes for the demo cloud box (Volcano Engine, Johor) — credentials and actual deployment stay outside this repo.
- Acceptance: `docker compose up` runs the full stack from a clean checkout.

### Phase 17 — README.md
- Features overview, project structure, env var reference, setup/run instructions.
- Acceptance: a new developer can follow it start-to-finish to get the demo running locally.

---

## 9. Open Questions (resolve before the phase that needs them)

- Exact list of demo sample files/clients to use for the pitch (proposal §4.2 suggests asking the end user for samples, falling back to public TikTok/YouTube clips).
- Which report templates to support first in Phase 11.
- Whether the demo needs more than one user account before a real client trial.
