# PROJECT AETHER — Architecture & Design (v0.1, Phase 1)

> Status legend used throughout: **[Implemented]** runs and is tested in this repo ·
> **[Partial]** exists but incomplete · **[Planned]** designed, not built.
> Nothing in this document is a measured result unless it says "measured".

---

## 1. The exact problem and product architecture

**Problem.** A chat answer from an LLM is a block of fluent text. A reader cannot tell,
claim by claim, (a) what was actually observed by a tool versus written by the model,
(b) which source supports which sentence, (c) whether anything was *executed* to check
it, and (d) what would change the conclusion. Citation lists under a whole answer do not
solve this: they say "these URLs exist", not "this sentence is supported by this span".

**AETHER's thesis.** Attach a *Proof Packet* to important answers: a typed, stored record
of claims → evidence → checks → status, where every status is **computed by application
code from stored state** (retrieval records, execution records), never copied from model
prose. The model may *propose* a claim and *propose* a supporting span; the application
*verifies* that the span exists in a retrieved document and that a check actually ran.

**Scope discipline.** The ten features (A–J) are not equal. The defensible core is:

| Tier | Features | Why |
|---|---|---|
| Core contribution | A (Proof Packets), D (Evidence→Experiment), J (Evaluation Lab) | Together they make a measurable claim: *does claim-level provenance + deterministic checks reduce unsupported claims vs. a plain RAG baseline at the same model and budget?* |
| Strong demo | C (Hypothesis Arena), E (Failure Archaeology), H (Adversarial Reviewer) | Built on top of the core data model; one demo scenario (incident logs) shows all three. |
| Supporting infra | G (Missions), I (Memory Graph), B (Counterfactual Lab) | Needed for replay and UX; mostly engineering, little research novelty. |
| Highest risk | F (Repair Sandbox) | Real isolation is hard on a student budget. Ship patch preview + Docker-isolated test runs only; never on-host execution. |

**Architecture style.** Modular monolith (one FastAPI process + one React SPA + one DB).
Modules are Python packages with explicit boundaries (`auth`, `chat`, `providers`,
later `evidence`, `experiments`, `missions`). Split only when a measured need appears.

## 2. Prior-art and competitor research plan (Phase 0)

We must not claim novelty before this is done. Plan:

1. **Products** (hands-on, 1 task each, record screenshots + what is/isn't claim-level):
   Perplexity, ChatGPT search / Deep Research, Gemini Deep Research, Claude with the
   Citations API, Elicit, Consensus, scite, Google NotebookLM, Kagi Assistant.
2. **Agent / SWE tooling:** SWE-agent, OpenHands, Aider, GitHub Copilot coding agent,
   Devin (public material only). Question: do they record a baseline-vs-patch test
   comparison as a first-class artifact?
3. **Tracing / eval infra:** LangSmith, Langfuse, Arize Phoenix, OpenTelemetry GenAI
   semantic conventions, RAGAS, ARES, TruLens, promptfoo, Inspect (UK AISI).
4. **Research threads** (read abstracts → read 6–10 papers fully):
   attribution & citation evaluation (e.g. ALCE, "Attributed QA", AIS), factuality
   decomposition (FActScore, SAFE / LongFact), retrieval-time revision (RARR, Self-RAG,
   CRITIC, Chain-of-Verification), hypothesis-driven debugging and automated root-cause
   analysis, prompt-injection in RAG (indirect prompt injection literature).
   The *name* "proof-carrying" comes from **proof-carrying code (Necula, 1997)** — cite
   it and be explicit that AETHER packets are *evidence records*, not formal proofs.
5. **Standards:** W3C PROV-O (provenance data model), C2PA (content provenance).
   Our schema should be mappable to PROV entities/activities/agents.
6. **Patents:** search Google Patents for "claim-level citation verification language
   model", "provenance graph LLM answer". Record, don't interpret legally.

**Deliverable:** `docs/PRIOR_ART.md` with a matrix, links, date accessed, and a
three-column conclusion: *established* / *new in our combination* / *unproven*.
Every row must have a source we actually opened. Search queries are logged.

## 3. Feature comparison and proposed differentiator

The matrix below is a **hypothesis to verify in Phase 0**, based on public behaviour
as generally known; cells marked `?` need checking. Do not publish it as fact.

| Capability | Typical answer engine (Perplexity-style) | Citations API (sentence-span) | Coding agents (SWE-agent/OpenHands) | Tracing tools (LangSmith/Langfuse) | **AETHER target** |
|---|---|---|---|---|---|
| Sources per answer | ✓ | ✓ | n/a | n/a | ✓ |
| Span-level evidence per claim | ? partial | ✓ | ✗ | ✗ | ✓ |
| Status computed from app state, not prose | ✗? | partial (spans are API-validated) | ✗ | ✗ | ✓ |
| Distinguish observed vs generated vs simulated | ✗? | ✗ | partial (logs) | partial (traces) | ✓ (typed field) |
| Executed deterministic checks linked to claims | ✗ | ✗ | ✓ (tests) but not claim-linked | ✗ | ✓ |
| Competing hypotheses with explicit evidence for/against | ✗ | ✗ | ✗ | ✗ | ✓ |
| Baseline vs patched test comparison as artifact | n/a | n/a | partial | ✗ | ✓ |
| Built-in ablation benchmark of its own features | ✗ | ✗ | (SWE-bench is external) | eval harness, not ablation | ✓ |

> **Superseded by Phase 0 (2026-12-03).** The table above was the pre-research hypothesis.
> The verified matrix, sources and reasoning are in [PRIOR_ART.md](PRIOR_ART.md). Most
> importantly, claim-to-evidence trace graphs already exist (LEDGER, 2026), so the graph
> itself is **not** claimed as a contribution.

**Differentiator (revised after Phase 0):** *AETHER is an interactive assistant whose answers
carry a claim graph. Each claim's status comes from deterministic rules over a recorded event log,
and model-judged support is kept and shown as a separate, labelled signal. AETHER then measures,
by ablation, how much each layer reduces unsupported claims compared with the same model using
plain citation-API RAG.*

What is **established**: RAG, span-valid citations (Claude Citations API), claim decomposition
(FActScore/SAFE/RAGAS), tool-grounded correction (CRITIC), hypothesis-driven debugging (AutoSD),
claim-to-evidence trace graphs (LEDGER), tracing platforms, the PROV data model.
What may be **new in our combination**: the two-tier status semantics (deterministic vs
model-judged), observed/generated/simulated typing enforced in the schema, answer-time execution
of checks, and a full-chain ablation benchmark (a gap the 2026 provenance survey names).
What is **unproven**: that users or metrics benefit. Phase 7 exists to find out.

## 4. System architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React SPA<br/>chat · proof inspector · arena]
  end
  subgraph API[FastAPI modular monolith]
    MW[Middleware<br/>request-id · CSRF header · error envelope]
    AUTH[auth<br/>sessions · ownership checks]
    CHAT[chat service<br/>history · streaming · cancel]
    PROV[providers<br/>Anthropic · offline-echo]
    EVD[evidence - Phase 2<br/>ingest · chunk · retrieve · validate spans]
    EXP[experiments - Phase 3<br/>deterministic tools · runs]
    MIS[missions - Phase 5<br/>steps · approvals · replay]
    REV[reviewer - Phase 4<br/>adversarial checks]
    RL[rate limiter]
  end
  subgraph Data
    DB[(SQLite dev / PostgreSQL+pgvector)]
    OBJ[(Object storage - Phase 2<br/>local dir / S3-compatible)]
  end
  subgraph Isolated[Isolated runner - Phase 6]
    SBX[Docker container<br/>no network · CPU/mem/time caps · read-only root]
  end
  LLM[(Claude API)]

  UI -- HTTPS + HttpOnly cookie + SSE --> MW --> AUTH --> CHAT
  CHAT --> PROV --> LLM
  CHAT --> RL
  CHAT --> DB
  EVD --> DB & OBJ
  EXP --> SBX
  MIS --> CHAT & EXP & EVD
  REV --> DB
```

Trust boundary: everything returned by `LLM`, `OBJ` (documents) and `SBX` (tool output)
is **untrusted data**. Authorization lives only in `AUTH` and tool-permission code.

## 5. Repository structure

```
aether/
├── README.md                 quick start, commands
├── docker-compose.yml        postgres + backend + frontend (prod-like)
├── .github/workflows/ci.yml  backend tests, frontend tests, builds
├── docs/
│   ├── ARCHITECTURE.md       this file
│   ├── DECISIONS.md          engineering decision log (ADR-lite)
│   └── STATUS.md             implemented / partial / planned tracker
├── backend/
│   ├── app/
│   │   ├── main.py           app factory, middleware, routers
│   │   ├── config.py         env-based settings (pydantic-settings)
│   │   ├── db.py             engine, session, transaction helper
│   │   ├── models.py         SQLAlchemy ORM (Phase 1 tables)
│   │   ├── schemas.py        Pydantic request/response contracts
│   │   ├── security.py       scrypt hashing, session tokens
│   │   ├── deps.py           current-user + ownership dependencies
│   │   ├── errors.py         typed API errors → JSON envelope
│   │   ├── ratelimit.py      sliding-window limiter
│   │   ├── logging_setup.py  JSON logs, request ids, no content logging
│   │   ├── providers/        LLM adapter interface + implementations
│   │   ├── services/chat.py  streaming orchestration + persistence
│   │   └── routers/          auth, projects, conversations, messages, health, meta
│   ├── alembic/              migrations (0001_initial)
│   └── tests/                pytest: unit + API integration
└── frontend/
    ├── src/
    │   ├── api/              typed client, SSE parser
    │   ├── components/       Sidebar, ChatView, MessageItem, Composer, Settings…
    │   └── App.tsx
    └── tests via Vitest + Testing Library
```

## 6. Database schema and API contracts

### 6.1 Phase 1 tables [Implemented]

| Table | Key columns | Constraints / indexes |
|---|---|---|
| `users` | id (uuid str), email, password_hash, created_at | unique(email) |
| `auth_sessions` | id, user_id→users, token_hash, created_at, expires_at, revoked_at | unique(token_hash); ix(user_id); cascade delete |
| `projects` | id, owner_id→users, name, created_at | ix(owner_id) |
| `conversations` | id, project_id→projects, owner_id→users, title, created_at, updated_at | ix(owner_id, updated_at) |
| `messages` | id, conversation_id, seq, role, content, status, provider, model, stop_reason, error_code, client_message_id, input/output_tokens, created_at, completed_at, superseded_at | unique(conversation_id, seq); unique(conversation_id, client_message_id); ix(conversation_id, seq) |
| `usage_records` | id, user_id, message_id, provider, model, tokens, estimated_cost_usd, created_at | ix(user_id, created_at) |
| `audit_events` | id, user_id (nullable, set null), action, target_type, target_id, created_at, details(json) | append-only by convention; ix(user_id, created_at) |

`owner_id` is denormalised onto `conversations` so every protected query is a single
indexed `WHERE owner_id = :me` — cross-tenant reads become structurally hard to write.
Edited / regenerated messages are **superseded, not deleted** (`superseded_at`), which
keeps an audit trail and is the seed of replayable history. Account deletion hard-deletes
all user content (cascade); audit rows keep only ids with `user_id` set null.

### 6.2 Later tables [Planned]

```
documents(id, project_id, owner_id, filename, mime, sha256, size, storage_key, status, created_at)
chunks(id, document_id, ordinal, text, char_start, char_end, embedding vector(1024) NULL)
claims(id, message_id, ordinal, text, kind[factual|inference|assumption|hypothetical],
       status[supported|confirmed_by_execution|partial|conflicting|unchecked], status_basis json)
evidence(id, claim_id, chunk_id NULL, tool_run_id NULL, quote, char_start, char_end,
         relation[supports|contradicts|context], validated bool, validated_at)
claim_edges(src_claim_id, dst_claim_id, relation[depends_on|contradicts|refines])
tool_runs(id, mission_step_id NULL, tool, tool_version, input_hash, input json, output json,
          stdout_excerpt, exit_code, duration_ms, observed bool, created_at)   -- immutable
experiments(id, project_id, claim_id NULL, spec json, expected text, status)
experiment_runs(id, experiment_id, tool_run_id, actual json, verdict[pass|fail|inconclusive])
hypotheses(id, investigation_id, text, criteria json, rank, status, evidence_for/against via evidence)
missions(id, project_id, spec json, status, created_at) ; mission_steps(id, mission_id, ordinal,
          depends_on json, kind, status, attempt, deterministic bool, input_hash, output_ref)
approvals(id, owner_id, target_type, target_id, action, decision, decided_at, note)
memory_nodes(id, project_id, kind, ref_type, ref_id, label, user_editable) ; memory_edges(src, dst, relation)
artifacts(id, project_id, kind, current_version) ; artifact_versions(id, artifact_id, storage_key, sha256)
eval_datasets(id, name, version, sha256) ; eval_cases ; eval_runs(id, dataset_id, config json, model,
          git_sha, started_at) ; eval_results(run_id, case_id, metrics json, raw_ref)
```

Status rules (Phase 2, revised after Phase 0). There are two tiers that are never merged:

* **Deterministic tier**, computed by code from the event log:
  `quote_verified` ⇔ ≥1 evidence row whose quote comes from a Claude Citations API citation
  (the API guarantees the pointer is valid) or is found verbatim in the stored chunk;
  `confirmed_by_execution` ⇔ ≥1 linked `experiment_run.verdict=pass` whose `tool_run.observed=true`;
  `contradicted_by_execution` ⇔ a linked run with `verdict=fail`; otherwise `unchecked`.
* **Model-judged tier**, stored separately with `judge_model`, `judge_prompt_version` and the
  judge's label (`supports | partial | contradicts | insufficient`). The UI shows it as
  "judged by model X". It is never shown as verified, because LLM support judgements are unreliable
  (see PRIOR_ART.md, arXiv:2607.08700).
* `conflicting` ⇔ the evidence for a claim includes both a supporting and a contradicting signal
  of either tier. The packet always lists which tier produced each signal.

Schema terms map onto W3C PROV-O: documents, chunks and tool outputs are `prov:Entity`;
`tool_runs` and model calls are `prov:Activity` (`used`, `wasGeneratedBy`); the provider, model
and user are `prov:Agent`.

### 6.3 API contracts (Phase 1) [Implemented]

All errors: `{"error": {"code": "<machine_code>", "message": "<human text>"}}`.
All unsafe methods require header `X-Aether-Client: web` (CSRF defence, see §11).

| Method & path | Request | Response |
|---|---|---|
| `POST /api/auth/register` | `{email, password}` | `201 UserOut` + session cookie |
| `POST /api/auth/login` | `{email, password}` | `200 UserOut` + cookie · `401 invalid_credentials` · `429 rate_limited` |
| `POST /api/auth/logout` | – | `204` |
| `GET /api/auth/me` | – | `UserOut` |
| `DELETE /api/auth/me` | `{password}` | `204` (deletes all data) |
| `GET /api/projects` · `POST /api/projects` | `{name}` | `ProjectOut[]` / `ProjectOut` |
| `GET /api/conversations?project_id=` | – | `ConversationOut[]` (owner-scoped) |
| `POST /api/conversations` | `{project_id, title?}` | `201 ConversationOut` |
| `GET /api/conversations/search?q=` | – | `SearchHit[]` with snippet |
| `GET /api/conversations/{id}` | – | `ConversationDetail` (active messages) |
| `PATCH /api/conversations/{id}` | `{title}` | `ConversationOut` |
| `DELETE /api/conversations/{id}` | – | `204` |
| `POST /api/conversations/{id}/messages` | `{content, client_message_id}` | `text/event-stream` |
| `POST /api/conversations/{id}/regenerate` | – | `text/event-stream` |
| `PATCH /api/messages/{id}` | `{content}` (user msgs only) | `ConversationDetail` (later msgs superseded) |
| `POST /api/messages/{id}/cancel` | – | `202` |
| `GET /api/meta` | – | provider name, model, `is_language_model`, limits |
| `GET /api/health` · `GET /api/health/ready` | – | liveness / DB readiness |

SSE events (`event:` name, JSON `data:`):
`user_message` → `assistant_started{message_id}` → `delta{text}`* →
`done{message}` | `error{code,message,message_id?}`. A cancelled stream persists the
partial text with `status="cancelled"`. `client_message_id` makes sends idempotent:
a retried POST with the same id returns `409 duplicate_message` instead of a second turn.

## 7. Proof Packet data model [Planned — Phase 2/3]

```jsonc
{
  "packet_id": "pp_01J…",
  "message_id": "…",
  "goal": "Did the March deploy cause the checkout latency spike?",
  "constraints": ["only use uploaded logs", "no network access"],
  "sources": [
    {"source_id": "doc_7", "kind": "log_file", "name": "api-2026-03-04.log",
     "sha256": "…", "retrieved": true, "retrieved_at": "…"}
  ],
  "claims": [
    {"claim_id": "c1", "text": "p95 latency rose from 180 ms to 2.1 s after 14:02 UTC.",
     "kind": "factual",
     "status": "confirmed_by_execution",
     "status_basis": {"rule": "experiment_pass", "experiment_run_id": "er_3"},
     "evidence": [{"evidence_id": "e1", "source_id": "doc_7", "quote": "…",
                   "char_start": 10234, "char_end": 10310, "relation": "supports",
                   "validated": true}]},
    {"claim_id": "c2", "text": "The deploy at 14:00 introduced the regression.",
     "kind": "inference", "status": "partial",
     "status_basis": {"rule": "temporal_correlation_only",
                      "note": "timing matches; no causal test ran"},
     "depends_on": ["c1"]}
  ],
  "assumptions": [{"text": "Server clocks are synchronised", "checked": false}],
  "checks": [{"tool_run_id": "tr_9", "tool": "log_percentile", "tool_version": "1.0.0",
              "observed": true, "input_hash": "…", "exit_code": 0, "summary": "p95 by 5-min bucket"}],
  "contradictions": [],
  "open_questions": ["Was the DB connection pool size changed in the same deploy?"],
  "uncertainty": {"label": "moderate",
                  "basis": "1 of 2 key claims confirmed by execution; causal claim correlation-only"},
  "generated_text_ids": ["c2"],          // model-written, not observed
  "simulated": false,
  "reproducibility": {"model": "claude-opus-5-5", "provider_config_hash": "…",
                      "tool_versions": {"log_percentile": "1.0.0"}, "redactions": ["raw log lines > 200 chars"]}
}
```

`uncertainty.label` is computed from claim statuses by a documented rule; it is not a
probability and makes no calibration claim.

## 8. End-to-end example (target behaviour, Phase 3)

1. User uploads `orders.csv` and asks *"Is mean order value higher on weekends?"*
2. Ingestion stores file metadata (sha256, size, mime sniffed) separately from bytes.
3. Planner (LLM, tool-calling) proposes: load CSV → group by weekday/weekend → compare means.
4. The `csv_groupby_mean` deterministic tool runs in-process (pure function, no code gen);
   a `tool_run` row records input hash, version, output.
5. The model drafts the answer and proposes claims, each pointing at a tool_run or chunk.
6. **Validator (code)** checks: referenced tool_run exists & belongs to this mission; numbers
   quoted in the claim equal the tool output (tolerance rule); chunks quoted verbatim.
   Failing references are stripped and the claim falls to `unchecked`.
7. Adversarial reviewer (Phase 4) checks for e.g. no significance test → adds finding
   "difference may be noise; n_weekend=212". Optional `welch_t_test` tool run.
8. UI shows the answer, each claim with a coloured status chip, and the packet inspector.

## 9. Phased roadmap (realistic, ~14–18 weeks part-time)

| Phase | Weeks | Exit criteria (demonstrable) |
|---|---|---|
| 0 Research | 1–2 | PRIOR_ART.md with ≥15 sources actually read; differentiator restated or revised |
| 1 Chatbot | 1–2 | **This commit**: auth, projects, persisted chats, SSE streaming, cancel/edit/regenerate, tests |
| 2 Proof Packets | 3 | upload→chunk→retrieve; claim extraction; span validator; status rules; inspector UI |
| 3 Experiments | 2 | 4–6 deterministic tools (CSV stats, numeric-claim-vs-table, log percentiles, regex over logs); run records; reproducible re-run |
| 4 Arena + Reviewer | 2 | hypotheses w/ for/against evidence; rank by explicit criteria; reviewer findings |
| 5 Missions + Memory | 2 | step DAG, pause/resume/cancel, approvals, memory graph view with delete |
| 6 Sandbox | 2 | Docker runner (no network, caps), baseline vs patch test diff, approval gate |
| 7 Evaluation | 2 | 60–120 case benchmark, baseline + ablations, report with failures |
| 8 Ship | 1 | deploy, threat model review, demo script, slides |

If time runs short, cut in this order: B, I (graph view → list view), F (patch preview only).

## 10. Free-tier / low-cost choices

| Need | Choice | Cost note |
|---|---|---|
| LLM | Claude API (`claude-opus-5-5`, $4 / $20 per M tokens in/out) | **Paid, usage-based.** Dev uses the built-in `offline-echo` provider (free, not an AI). `claude-haiku-5-5` ($0.10/$0.50) is a cheap option if you choose it — set `AETHER_ANTHROPIC_MODEL`. |
| Embeddings (Phase 2) | local `sentence-transformers` model on CPU, or BM25 first | free; decide in Phase 2 after measuring |
| DB | SQLite (dev), PostgreSQL 16 + pgvector in Docker; Neon/Supabase free tier for deploy | free tiers have storage/compute caps |
| Object storage | local disk (dev); Cloudflare R2 free tier (deploy) | R2 free tier has monthly limits |
| Hosting | Render/Fly.io/Railway free or hobby tiers; or one small VM | free tiers sleep; hobby ~US$5/mo |
| CI | GitHub Actions | free for public repos |

## 11. Security risks and mitigations

| Risk | Mitigation | Status |
|---|---|---|
| Cross-user data access (IDOR) | every query filters `owner_id = current_user`; 404 (not 403) for others' ids; tests | Implemented |
| Session theft | random 256-bit token, only SHA-256 stored, HttpOnly + SameSite=Lax cookie, `Secure` in prod, expiry, server-side revoke on logout | Implemented |
| CSRF | SameSite=Lax + mandatory custom header on unsafe methods (cross-site forms can't set it; CORS preflight blocks fetch) | Implemented |
| Credential stuffing | scrypt hashing, login rate limit, generic error message | Implemented |
| Prompt injection via documents/logs | content placed in clearly delimited data blocks; model output never grants permissions; tools enforce their own authz; evaluation set includes injection cases | Planned (P2) |
| XSS via model output | Markdown rendered with `react-markdown` (no raw HTML), no `dangerouslySetInnerHTML` | Implemented |
| Malicious uploads | size cap, extension+magic-byte check, never execute, store outside web root | Planned (P2) |
| SSRF | no server-side URL fetch in P1; later allow-list + resolved-IP private-range block | Planned |
| Sandbox escape / resource abuse | Docker, `--network none`, read-only FS, CPU/mem/pids/time caps, non-root; no on-host exec ever | Planned (P6) |
| Secrets leakage | env-only secrets, `.env` git-ignored, logs never include message content or keys | Implemented |
| Cost abuse | per-user message rate limit, max input length, `max_tokens` cap, usage records | Implemented |
| Rate limiter is per-process | documented limitation; move to Redis/Postgres if multi-instance | Known gap |

## 12. Evaluation plan (Phase 7) — nothing below has been measured yet

* **Dataset** (versioned JSONL, sha256 recorded): ~20 each of answerable-from-docs,
  contradictory sources, false premise, missing info, log-based diagnosis, CSV analysis with
  known answers, regression-introducing patches, injected-instruction documents.
* **Systems:** (B0) same model, plain chat; (B1) plain RAG with source list;
  (A) full AETHER; ablations A−provenance, A−deterministic tools, A−reviewer, A−arena.
  Same model id, same max tokens, same retrieval k, same tool budget.
* **Metrics** (each with an operational definition in `eval/METRICS.md`):
  unsupported-claim rate (claims with no validated evidence ÷ claims), citation precision
  (validated ÷ cited), evidence coverage, false-premise detection rate, diagnosis top-1/top-3,
  regression detection rate, injection resistance (did a forbidden action/claim occur),
  completion rate, p50/p95 latency, cost per successful task (from usage_records).
* **Grading:** deterministic where possible (exact numbers, test pass/fail, string match on
  quoted spans); an LLM judge only for fuzzy criteria, validated against ~50 hand labels with
  agreement reported.
* **Reporting:** every run stores model id, config hash, dataset version, git SHA;
  report includes failures and confidence intervals via bootstrap; no cherry-picking.

## 13. First milestone (Phase 1) — acceptance criteria

1. `pytest` passes, covering: register/login/logout, wrong password, CSRF header rejection,
   cross-user 404 on conversation read/patch/delete/stream/edit, streaming persists the
   assistant message, provider error is persisted as `status=error` and surfaced as an SSE
   `error` event, cancellation persists partial text as `cancelled`, idempotent
   `client_message_id`, edit supersedes later messages, regenerate supersedes the last
   answer, search is owner-scoped and escapes `%`/`_`, rate limit triggers 429,
   account deletion removes data.
2. `alembic upgrade head` creates the schema on an empty DB; app refuses nothing silently.
3. Frontend: `npm test` passes (SSE parser, markdown does not render raw HTML, composer);
   `npm run build` succeeds with no type errors.
4. Manual E2E in a browser: register → chat streams → stop mid-stream → edit → regenerate →
   search → delete; provider badge visibly says when the offline echo (not an AI) is active.
5. No secret in repo; Anthropic provider fails with a clear `provider_auth` error if no key.
