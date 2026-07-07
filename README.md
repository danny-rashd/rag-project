# DataIntell

A multimodal data intelligence demo system: RAG + LLM-agent pipeline that ingests audio, video, and documents, embeds them across modalities, and exposes unified search, language identification, and intelligence mining (target profiling, accompany analysis, summarization, entity extraction, early warning).

Built as a sales/feasibility demo for prospective clients. All demo data is synthetic — not linked to real individuals, live feeds, or production databases.

---

## Features

| Feature | Description |
|---|---|
| **Upload** | Ingest PDF, DOCX, TXT, MP3, WAV, MP4, AVI, PCAP files |
| **Language ID** | Detect primary language of any uploaded file (faster-whisper for audio/video; langdetect for documents) |
| **Unified Search** | Semantic search over documents (OpenAI embeddings), audio transcripts, or keyword ILIKE |
| **Image / Voice Search** | Find matching faces in indexed video frames (CLIP); find matching voice-prints (Resemblyzer) |
| **Intelligence Mining** | Person profiling, entity extraction (Claude), file summarization (Claude) |
| **Accompany Analysis** | Co-appearance tracking across video frames; top-N co-occurrence ranking |
| **Early Warning** | Keyword and vector-based watchlist alerts triggered on new uploads |
| **AI Agent Query** | Claude-powered agentic loop with document, audio, and keyword search tools |
| **Demo Seed** | `scripts/seed_demo_data.py` seeds synthetic sample data (idempotent) |

---

## Project Structure

```
.
├── backend/                    # FastAPI backend (Python 3.12)
│   ├── app/
│   │   ├── config.py           # All env vars and constants
│   │   ├── database.py         # SQLAlchemy engine + session
│   │   ├── main.py             # App factory, CORS, router mounts
│   │   ├── models/             # ORM definitions
│   │   ├── schemas/            # Pydantic I/O shapes
│   │   ├── routers/            # HTTP wiring (calls services)
│   │   ├── services/           # All business logic
│   │   │   ├── auth.py
│   │   │   ├── ingestion.py
│   │   │   ├── language_id.py
│   │   │   ├── search.py
│   │   │   ├── agent.py
│   │   │   ├── early_warning.py
│   │   │   └── intelligence/   # profiling, summarization, entity extraction, accompany, reporting
│   │   ├── vectorstore.py      # Qdrant client + collection bootstrap
│   │   └── workers/            # Background embedding pipelines
│   ├── alembic/                # DB migrations
│   ├── tests/                  # pytest test suite
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env                    # Local secrets (never committed)
├── frontend/                   # Next.js 16 (App Router, TypeScript, Tailwind)
│   ├── app/                    # Page routes
│   ├── components/             # Shell, Sidebar
│   ├── lib/api.ts              # Typed API client
│   ├── Dockerfile
│   └── .env.local              # NEXT_PUBLIC_API_URL (never committed)
├── scripts/
│   └── seed_demo_data.py       # Idempotent demo data seeder
├── data/
│   └── samples/                # Demo uploads + generated reports
├── docker-compose.yml          # Postgres + Qdrant + backend + frontend
├── SPECS.md                    # Original build plan and phase table
└── CLAUDE.md                   # AI agent rules and constraints
```

---

## Environment Variables

### `backend/.env`

| Variable | Example | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://dataintell:dataintell@localhost:5433/dataintell` | Postgres connection string |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant endpoint |
| `ANTHROPIC_API_KEY` | `sk-ant-…` | Claude API key (summarization, entity extraction, agent) |
| `EMBEDDINGS_API_KEY` | `sk-…` | OpenAI API key (text-embedding-3-large) |
| `SECRET_KEY` | any random string | JWT signing key |
| `JWT_EXPIRE_MINUTES` | `10080` | Token lifetime (7 days) |
| `DATA_DIR` | `../data/samples` | Root dir for uploads and reports |
| `DEMO_ADMIN_USERNAME` | `admin` | Seeded admin login |
| `DEMO_ADMIN_PASSWORD` | `localpass` | Seeded admin password (bcrypt-hashed in DB) |

### `frontend/.env.local`

| Variable | Example | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend base URL |

---

## Local Setup

### Prerequisites

- Docker + Docker Compose
- Python 3.12 with virtualenv
- Node.js 22

### 1. Start infrastructure

```bash
docker compose up -d postgres qdrant
```

### 2. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in ANTHROPIC_API_KEY and EMBEDDINGS_API_KEY
alembic upgrade head
uvicorn app.main:app --reload
```

### 3. Seed demo data

```bash
# from backend/ with venv active
python ../scripts/seed_demo_data.py
```

### 4. Frontend

```bash
cd frontend
npm install
# create .env.local with NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:3000` — login with the credentials from `DEMO_ADMIN_USERNAME` / `DEMO_ADMIN_PASSWORD`.

API docs: `http://localhost:8000/docs`

---

## Full Stack with Docker

```bash
# copy and populate backend/.env first (needs real API keys)
docker compose up --build
```

Services:
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- Qdrant dashboard: `http://localhost:6333/dashboard`

---

## Running Tests

```bash
cd backend
pytest
```

Keyword/DB tests always run. Qdrant-dependent vector tests skip automatically when Qdrant is unavailable.

---

## Ethics & Scope Guardrails

- All demo data is synthetic or public-domain. Never run facial recognition, voice-print matching, or early-warning watchlist features against real, non-consenting individuals.
- PCAP ingestion/reconstruction is out of scope. The upload UI accepts `.pcap` files and shows a "coming soon" state; no packet capture or stream reconstruction is implemented.
- "Target profiling" and "accompany analysis" outputs are labeled demo-only in the UI. Never wire to real identity databases or live camera/telecom feeds without explicit separate authorization.
