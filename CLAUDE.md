# CLAUDE.md — DataIntell

This file is read automatically by Claude Code at the start of every session
in this repo. Follow every instruction here without exception.

---

## First Thing Every Session

1. Read `SPECS.md` to find the current phase and its scope.
2. Read only the files relevant to the task at hand.
3. If anything in the code contradicts `SPECS.md`, flag it before writing
   any code — do not silently work around it.

Until `README.md` exists (created in the final phase), `SPECS.md` is the
authoritative picture of what this system is meant to become. Once
`README.md` ships, it becomes authoritative for *current, working* state;
`SPECS.md` continues to describe phases and intent (see Source of Truth).

---

## What This Project Is

DataIntell is a demo/pitch-stage multimodal data intelligence agent: a
RAG + LLM-agent system that ingests audio, video, and documents, embeds them
across modalities, and exposes unified search, language identification, and
"intelligence mining" (target profiling, accompany analysis, summarization,
reporting, entity extraction, early warning).

It originates from `Multimodal Data Intelligent Management System Technical
ProposalV3.pdf` and is being built as a **sales/feasibility demo** for
prospective clients — there is no contracted production deployment or real
end-user data yet. Treat that distinction as load-bearing: build for
realism and polish, not for handling real third-party data.

---

## Demo Data & Ethics Guardrails (Non-Negotiable)

- Never run facial recognition, voice-print matching, or "early warning"
  watchlist features against real, identifiable, non-consenting
  individuals. Demo data must be public-domain, synthetic, stock, or from
  people who explicitly consented (e.g. team members who opt in).
- PCAP ingestion/reconstruction is **out of scope** for this build (proposal
  §4.3 — the decode engine is outsourced and excluded from the demo). The
  upload UI may accept `.pcap` files and show a "coming soon" state; do not
  implement packet capture, live traffic interception, or stream
  reconstruction.
- Treat every "target profiling" / "accompany analysis" output as demo-only
  data, clearly labeled as such in the UI. Never wire these features to
  real-world identity databases, live camera feeds, or production telecom
  data without a separate, explicit authorization conversation with the
  user first.
- If any task ever implies pointing these features at real third-party
  data without clear consent or legal authority, stop and ask before
  proceeding — do not infer authorization from silence.

---

## Protected Files

These files are read-only. Never modify them under any circumstances:

- `CLAUDE.md` (this file)
- `SPECS.md`

If a requirement change is needed mid-session:

1. Stop building immediately
2. Tell the user exactly what in the spec needs updating
3. Wait for the user to update `SPECS.md` manually
4. Only then continue building with the updated spec

All corrections, clarifications, and decisions made during a session are
logged manually in `docs/CHANGES.md`. You do not write to `CHANGES.md`.

---

## Source of Truth

| Document          | Status                          | Purpose                                  |
| ------------------ | -------------------------------- | ----------------------------------------- |
| `SPECS.md`         | Current                          | Phases, scope, acceptance criteria        |
| `CLAUDE.md`        | Always current                   | Rules and constraints                     |
| `README.md`        | Not yet created (ships Phase 17) | Once it exists: live features, setup, env |
| `docs/CHANGES.md`  | Manual, not current-state truth  | Session-by-session decision log           |

When a new feature is added or removed:

1. Update `README.md` once it exists (features section + project structure)
2. Update `CLAUDE.md` only if a new architectural rule or constraint was
   established
3. Do not write to `CHANGES.md` or `SPECS.md`

---

## Architectural Rules (Non-Negotiable)

- `backend/app/main.py` is the entry point only — it creates the FastAPI
  app, wires middleware/CORS, and includes routers. No business logic
  lives here.
- `frontend/` never talks directly to Qdrant, Postgres, or any model API —
  only to the backend's HTTP API.
- No business logic inside `backend/app/routers/`. Routers call service
  functions; they do not implement logic themselves.
- All constants and settings live in `backend/app/config.py` only. No
  magic values anywhere else in the codebase.
- Every function in `backend/app/services/` must have a complete docstring
  before the phase is considered done.
- Biometric embeddings (face, voice-print) are stored only as vectors in
  Qdrant. Never log raw face crops or voice clips outside the designated
  `data/samples/` demo store.
- Passwords (for the demo login) are never stored or logged in plaintext —
  bcrypt only.
- `SECRET_KEY` and every API key (Anthropic, embeddings provider, etc.) are
  always read from the environment. Never hard-coded.

---

## Docstring Standard (backend/app/services/ files only)

Every function in `backend/app/services/` must follow this exact format:

```python
def function_name(param: type) -> return_type:
    """
    One-line summary of what this function does.

    Args:
        param (type): Description of the parameter.

    Returns:
        type: Description of the return value.

    Notes:
        Any edge cases, constraints, or important behavior to be aware of.
    """
```

---

## Layer Boundaries

| Layer            | Location                    | Rule                                    |
| ----------------- | ---------------------------- | ----------------------------------------- |
| Entry point       | `backend/app/main.py`        | App factory only — no logic              |
| Config            | `backend/app/config.py`      | All env vars and constants               |
| Relational models | `backend/app/models/`        | ORM definitions only — no logic          |
| Schemas           | `backend/app/schemas/`       | Pydantic I/O shapes only                 |
| Vector store      | `backend/app/vectorstore.py` | Qdrant client/collections only           |
| Services          | `backend/app/services/`      | All business logic lives here            |
| Routers           | `backend/app/routers/`       | HTTP wiring only — call services         |
| Frontend          | `frontend/`                  | Next.js/React/Tailwind — calls backend API only |

Crossing these boundaries in either direction is a violation, even if it
seems convenient.

---

## Phase Discipline

- Build only the phase you are explicitly asked to build
- Touch only the files listed under that phase in `SPECS.md`
- Do not modify any file outside the stated scope, even if you think it
  would help
- Do not refactor code from previous phases unless explicitly asked
- After writing code, run it to verify it works before declaring done
- Verify every acceptance criterion listed in the phase before finishing

---

## Phases

See `SPECS.md` for the full phase table, per-phase deliverables, and
verification steps. The PCAP-related phase is explicitly marked Deferred —
do not build it without a separate go-ahead.

---

## After Writing Each Phase

Run the backend (from `backend/`):

```bash
uvicorn app.main:app --reload
```

Run the frontend (from `frontend/`):

```bash
npm run dev
```

Run tests (from `backend/`, after Phase 4 and beyond):

```bash
pytest
```

Check the interactive API docs at `http://localhost:8000/docs` to verify
endpoints are correctly wired before moving to the next phase.

---

## Environment Setup

Local `backend/.env` file (never committed to git):

```env
DATABASE_URL=postgresql://dataintell:dataintell@localhost:5433/dataintell
QDRANT_URL=http://localhost:6333
ANTHROPIC_API_KEY=
EMBEDDINGS_API_KEY=
SECRET_KEY=any-local-dev-string
JWT_EXPIRE_MINUTES=10080
DATA_DIR=../data/samples
DEMO_ADMIN_USERNAME=admin
DEMO_ADMIN_PASSWORD=localpass
```

`backend/.env` and `frontend/.env.local` must be listed in `.gitignore`.
Never commit credentials.

---

## Code Quality Rules

- No hardcoded values outside of `backend/app/config.py`
- No commented-out code left in files
- No debug `print()` statements left in files
- No partial implementations — every file must be complete and runnable
- No `# TODO` or `# rest of code here` placeholders
- All type hints required on every function signature in
  `backend/app/services/`
- `backend/requirements.txt` and `frontend/package.json` must stay in sync —
  add any new dependency immediately

---

## Database Rules

- All schema changes go through Alembic migrations — never edit the DB
  directly
- Every new migration must be generated with:
  ```bash
  alembic revision --autogenerate -m "short description"
  ```
- `scripts/seed_demo_data.py` must be idempotent — skip existing records,
  never error on re-run
- Never drop or truncate tables in migrations without explicit instruction

---

## Security Rules

- Passwords: bcrypt hash via `passlib` — never store or log plaintext
- `SECRET_KEY` and API keys: always from `backend/app/config.py` → env var
  — never hard-coded
- JWT tokens: validated on every protected endpoint via a FastAPI
  dependency
- Demo credentials in `backend/.env` are for local/demo use only

---

## If Something Is Ambiguous

Stop. Ask one clarifying question before writing any code. Do not make
assumptions and proceed — ambiguity resolved wrong wastes a full phase.

---

## Project Reference

| Item           | Value                                                                  |
| --------------- | ------------------------------------------------------------------------ |
| Full spec      | `SPECS.md`                                                             |
| Source proposal| `Multimodal Data Intelligent Management System Technical ProposalV3.pdf` |
| Change log     | `docs/CHANGES.md`                                                      |
| Backend entry  | `backend/app/main.py`                                                  |
| Frontend entry | `frontend/` (Next.js)                                                  |
| Run backend    | `uvicorn app.main:app --reload` (from `backend/`)                      |
| Run frontend   | `npm run dev` (from `frontend/`)                                       |
| Run tests      | `pytest` (from `backend/`)                                             |
| API docs       | `http://localhost:8000/docs`                                          |
| Vector DB      | Qdrant via `docker-compose`                                            |
| Relational DB  | Postgres via `docker-compose`                                          |
