# GYAN

A conversational AI workspace being built toward **proof-carrying answers**: every important
answer will come with an inspectable record of claims, evidence, and the checks that actually ran.

**Current state: Phase 1.** A secure, persisted, streaming chat app. There are no documents,
tools or Proof Packets yet, so every answer is labelled *not independently checked*.
See [docs/STATUS.md](docs/STATUS.md) for what is implemented, partial and planned.

* [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): problem, prior-art plan, architecture, schema, API, security, evaluation plan, roadmap
* [docs/DECISIONS.md](docs/DECISIONS.md): engineering decision log

## Run in VS Code (Windows)

1. In VS Code: **File → Open Folder…** → `C:\Users\saraswati\AETHER`.
2. Press **Ctrl+Shift+B**. This runs the "Run chatbot" task: backend on :8000 and frontend on :5173.
3. Open http://localhost:5173.

Stop it with the trash-can icon on each terminal. Run the tests with **Terminal → Run Task… → Backend tests**.
To debug the backend with breakpoints, use **Run and Debug → Debug backend (FastAPI)** (needs the Python extension).
The Groq key and model are set in `aether/backend/.env` (never commit that file).

## Quick start (Windows, PowerShell)

Prerequisites: Python 3.10+, Node 20+.

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8000 --no-access-log
```

Notes:
* If `python -m venv .venv` fails, or imports fail with *"The filename or extension is too long"*,
  the project path is too deep for Windows. Create the venv in a short path such as `C:\venvs\aether`.
* If an import fails with *"An Application Control policy has blocked this file"*, Windows Smart
  App Control is blocking a native extension. `requirements.txt` pins `jiter==0.11.1` for this reason.
  SQLAlchemy automatically falls back to pure Python if its C extension is blocked.

### 2. Frontend (second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to the backend, so cookies stay same-origin.

### 3. Use Claude instead of the offline echo provider (paid)

By default `AETHER_LLM_PROVIDER=offline-echo`. That provider is a deterministic stub, **not an AI**,
and the UI says so. To use Claude, edit `backend/.env`:

```
AETHER_LLM_PROVIDER=anthropic
AETHER_ANTHROPIC_MODEL=claude-opus-5-5      # $4 / $20 per million input/output tokens
AETHER_ANTHROPIC_EFFORT=medium
```

Then provide credentials, either with `ANTHROPIC_API_KEY` in your environment or by running
`ant auth login`. AETHER never reads, stores or logs the key itself. For cheaper development, set
`AETHER_ANTHROPIC_MODEL=claude-haiku-5-5`. Server-side refusal fallback is on by default
(`AETHER_ANTHROPIC_FALLBACKS=default`); set it to `off` to disable.

## Tests

```powershell
cd backend; python -m pytest -q
```

```powershell
cd frontend; npm test; npm run build
```

* **Backend unit tests:** `tests/test_providers.py` covers the provider adapters, error mapping, the
  rate limiter, and an SDK contract test against a mock HTTP transport. It makes no network calls.
* **Backend integration tests** (`-m integration`): the HTTP API runs against a real SQLite database
  built by the Alembic migrations. They cover auth, cross-user isolation, streaming, cancel, edit,
  regenerate, search and deletion.
* **Frontend:** SSE parsing, safe Markdown rendering, the composer, and message status labels.
* **AI quality evaluations:** none yet (Phase 7). Nothing here measures answer quality.

## Docker (PostgreSQL stack)

```powershell
docker compose up --build
```

Then open http://localhost:8080. This was written but **not yet run**. The `psycopg` pin in
`backend/requirements-postgres.txt` also needs checking on the first build.

## Debugging

* Every response carries an `X-Request-ID` header. Backend logs are JSON lines on stdout keyed by `request_id`.
* `GET /api/health` (liveness), `GET /api/health/ready` (database), `GET /api/meta` (active provider).
* Provider failures surface with stable codes: `provider_auth`, `provider_rate_limited`,
  `provider_unavailable`, `provider_timeout`, `provider_unreachable`, `provider_bad_request`.
* API docs while the backend runs: http://localhost:8000/docs
