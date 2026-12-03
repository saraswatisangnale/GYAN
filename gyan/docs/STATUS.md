# Feature status

Last updated 2026-12-03, end of Phase 1.

## Implemented (tested)
- Accounts: register, login, logout, delete account (removes all data); scrypt hashes; server-side sessions; login rate limit; audit events
- Projects (list, create) and conversations (create, list, rename, delete, owner-scoped search)
- Streaming chat over SSE: user_message / assistant_started / delta / done / error events
- Stop generating (cancel endpoint and client disconnect), with the partial text kept as `cancelled`
- Edit a user message (supersedes later turns, then regenerates); regenerate the last reply
- Idempotent sends (`client_message_id`); one reply at a time per conversation (409)
- Provider adapter: Groq (free tier, OpenAI-compatible API, default model openai/gpt-oss-120b), Claude (Anthropic SDK) and the offline echo provider; stable error codes
- Usage records with estimated cost; JSON logs with request ids that never include message text
- Startup recovery: replies left "streaming" by a crash are marked `interrupted`
- Frontend: auth screen, sidebar (projects, search, rename, delete), chat with Markdown, syntax highlighting, copy, edit, regenerate, stop, error states, settings and privacy dialog with account deletion

## Phase 0 (research)
- Done (first pass): [PRIOR_ART.md](PRIOR_ART.md) covers 22 sources, each marked with how deeply it was read; the differentiator was revised after finding LEDGER
- Still open: full-text reading of the six ★ papers; official Perplexity and Elicit docs; patent claims (§7 checklist)

## Partial
- Claude provider: checked against the real SDK with a mocked HTTP transport; **not yet run against the live API** (needs your key and costs money)
- Groq provider: unit-tested with a mocked HTTP transport **and verified live on 2026-12-03** (streamed reply in the web app)
- Docker Compose / Postgres: files written, **not run in this session**
- CI workflow: written, **not run** (no git remote yet)

## Planned
- Phase 2: document upload, chunking, retrieval, claim extraction, span validation, Proof Packet inspector
- Phase 3+: experiments, hypothesis arena, missions, memory graph, sandbox, evaluation lab (see ARCHITECTURE.md §9)
- File uploads in chat (deliberately not shown in the UI until Phase 2 implements them)
