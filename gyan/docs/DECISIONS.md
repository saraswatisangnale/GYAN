# Engineering decision log

Short ADR-style entries. Newest last. Each: context → decision → consequence.

| # | Date | Decision | Why | Consequence / revisit when |
|---|---|---|---|---|
| 1 | 2026-12-03 | Modular monolith (FastAPI + React SPA + one DB) | One developer; no measured scaling need | Split a module only with a measured reason |
| 2 | 2026-12-03 | Sync SQLAlchemy 2.0; stream writes via threadpool | One data-access style; FastAPI runs sync deps in a pool | Revisit if DB latency shows up in stream timings |
| 3 | 2026-12-03 | SQLite for dev and tests; PostgreSQL in Docker or for deploy | Zero-setup local dev; tests run the real Alembic migrations | pgvector arrives in Phase 2, so dev moves to Postgres then |
| 4 | 2026-12-03 | UUID string primary keys | Portable across SQLite and Postgres, can't be guessed from URLs | Slightly larger indexes; acceptable |
| 5 | 2026-12-03 | Opaque server-side sessions (HttpOnly cookie, SHA-256 at rest), not JWT | Instant revocation on logout or account delete; nothing to sign or rotate | Each request does one indexed lookup |
| 6 | 2026-12-03 | CSRF: SameSite=Lax plus a required `X-Aether-Client` header on unsafe methods | Simple; cross-site requests can't set custom headers without a CORS preflight | Keep the CORS allow-list tight |
| 7 | 2026-12-03 | scrypt from the standard library for passwords | Memory-hard KDF with no native dependency (native DLLs are blocked on the dev machine) | Parameters are stored in the hash string, so they can be raised later |
| 8 | 2026-12-03 | SSE over a POST with fetch (not EventSource or WebSocket) | The request creates a message; one-way stream; works through proxies | The client parses SSE itself (`src/api/sse.ts`) |
| 9 | 2026-12-03 | Edit and regenerate *supersede* messages instead of deleting them | Audit trail; the seed of replayable history (Feature G) | Superseded rows are deleted when the conversation or account is deleted |
| 10 | 2026-12-03 | Cancel two ways: explicit `/cancel` endpoint and client disconnect | The endpoint ends the stream cleanly with a `done` event; disconnect covers a crashed tab | Cancel registry is per process (same limitation as #12) |
| 11 | 2026-12-03 | `offline-echo` provider, selected only by explicit config and visibly badged "not an AI" | Develop and demo without spending on the API; never a silent fallback | Tests use a separate `ScriptedProvider` test double |
| 12 | 2026-12-03 | In-memory rate limiter | Enough for a single process | **Known gap**: move to Redis or Postgres before running more than one worker |
| 13 | 2026-12-03 | Claude via the official `anthropic` SDK, beta stream, `fallbacks="default"`, effort `medium` | The skill guidance for Opus 5.5 recommends server-side refusal fallback; effort is the main cost/quality control | Turn off with `AETHER_ANTHROPIC_FALLBACKS=off`. Verified against the SDK with a mock transport, **not yet against the live API** |
| 14 | 2026-12-03 | Pin `jiter==0.11.1` | Windows Application Control blocked the newest jiter DLL on the dev machine | Unpin once a newer build loads |
| 15 | 2026-12-03 | Phase 1 answers carry a fixed "not independently checked" label | That is the truthful status before Proof Packets exist | Phase 2 replaces it with computed claim statuses |
| 16 | 2026-12-03 | Run uvicorn with `--no-access-log` | The end-to-end check found uvicorn's access log recording query strings (search terms are user content) | Our middleware's JSON log (method, path, status, duration) replaces it |
| 17 | 2026-12-03 | Narrow the differentiator after Phase 0 | LEDGER (arXiv:2608.18398) already builds claim-to-evidence trace graphs | The contribution is now status semantics, answer-time checks and full-chain ablation (PRIOR_ART.md §5) |
| 18 | 2026-12-03 | Phase 2 uses the Claude Citations API for span validity | It already guarantees valid cited-text pointers; rebuilding that adds risk and no novelty | Citations can't be combined with structured outputs, so claim extraction becomes a separate call |
| 19 | 2026-12-03 | Two-tier claim status: deterministic vs model-judged, never merged | A 2026 benchmark found LLM judges statistically indistinguishable on factual support | The UI labels model judgements with the judge's model id |
