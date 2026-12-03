# Phase 0: Prior art and differentiation

All sources were accessed on **2026-12-03**. Each entry says how deeply it was read:

* **[abstract]**: the arXiv abstract page only. The full paper has not been read yet.
* **[docs]**: official documentation page.
* **[secondary]**: search-result summaries or third-party reviews only, not verified against official material.

This is a first pass. Statements about what a system *does not* do mean "not found in the material read",
not "proven absent". Before presenting the project, read in full at least **LEDGER**, the **provenance survey**,
**ALCE**, **FActScore**, **CRITIC** and **AutoSD** (marked ★ below).

---

## 1. Headline findings

1. **Claim-to-evidence trace graphs already exist.** LEDGER (Aug 2026) ★ builds layered graphs over
   recorded agent sessions that link claims to supporting actions, artifacts and checks through typed edges.
   AETHER **cannot** claim "claim-level provenance graphs" as new.
2. **The research area has a survey and a vocabulary.** "From Agent Traces to Trust" (2026) ★ separates
   *execution provenance* from *evidence tracing* and defines nine provenance relations. It also names gaps,
   including that **no catalogued benchmark evaluates the complete provenance chain**. That gap is AETHER's
   most defensible research target.
3. **Cited text is already guaranteed to exist, but not to support the claim.** Anthropic's Citations API
   guarantees "valid pointers to the provided documents", with sentence-level chunking and character, page or
   block locations. It does not guarantee that the cited text supports the claim. AETHER should **use** this API
   in Phase 2 rather than rebuild span matching.
4. **Judging "does this source support this claim?" is hard even for LLMs.** A July 2026 benchmark found
   LLM judges statistically indistinguishable on factual support, with similar F1 scores hiding different
   false-positive and false-negative rates. AETHER must not present a model's support judgement as if it were
   deterministic.
5. **Hypothesis-driven debugging has been done.** AutoSD (2023) ★ has an LLM form hypotheses, probe the code
   with a debugger, and conclude before patching. In its 20-person study, explanations made patch judgements
   more accurate but not faster. The Hypothesis Arena (Feature C) builds on this rather than inventing it.
6. **Tool-grounded verification beats unaided self-checking.** CRITIC (ICLR 2024) ★ improves outputs by
   checking them with external tools such as search or a code interpreter. This supports AETHER's
   "deterministic checks over LLM self-agreement" principle.

## 2. Sources

### 2.1 Products and APIs

| Source | Depth | What it shows (relevant to AETHER) |
|---|---|---|
| [Claude Citations](https://platform.claude.com/docs/en/build-with-claude/citations) | docs | Citations are parsed by the API. `cited_text` is extracted from the document, so pointers are guaranteed valid. Plain text and PDFs are chunked by sentence; custom content uses your own blocks. Locations are `char_location`, `page_location` or `content_block_location`. **Cannot be combined with structured outputs (returns 400).** Per-field citation presence is "not guaranteed". |
| Perplexity ([review](https://futureagi.com/blog/perplexity-ai-review-citations/), [explainer](https://llmpulse.ai/blog/how-perplexity-works/)) | secondary | Numbered inline citations, sometimes several per sentence. One review says citations are attached after the answer is written and point to an "informing" document rather than a checked quote. **Unverified**: no official docs found. |
| Elicit ([review](https://www.toolsforhumans.ai/ai-tools/elicit), [explainer](https://teachustechnology.com/elicit-ai-literature-review-with-sentence-level-citations/)) | secondary | Reviewers describe sentence-level citations, with supporting quotes viewable per claim and citable extraction tables. **Unverified** against official docs. |
| [Langfuse](https://langfuse.com/docs/observability/overview) | docs | Open-source, self-hostable tracing of prompts, responses, tokens, latency, retrieval and tool calls, with scores and LLM-as-judge. No concept of claims or claim-level evidence status was found. |
| [RAGAS Faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/) | docs | Claim-level metric: supported claims ÷ total claims, judged by an LLM (or the HHEM classifier). An offline evaluation metric, not a per-answer runtime record. |

### 2.2 Attribution and factuality research

| Paper | Depth | Contribution | Use in AETHER |
|---|---|---|---|
| Rashkin et al., *Measuring Attribution in NLG Models* (AIS), [arXiv:2112.12870](https://arxiv.org/abs/2112.12870) | abstract | Defines "Attributable to Identified Sources" as an evaluation standard | Adopt AIS terminology in the metric definitions |
| Gao et al., *Enabling LLMs to Generate Text with Citations* (ALCE), EMNLP 2023, [arXiv:2305.14627](https://arxiv.org/abs/2305.14627) ★ | abstract | Benchmark for answers with citations; even the best models lack full citation support about half the time on ELI5 | Candidate external benchmark subset for Phase 7; reuse its citation metrics |
| Gao et al., *RARR*, ACL 2023, [arXiv:2210.08726](https://arxiv.org/abs/2210.08726) | abstract | Finds evidence after generation and edits out unsupported content | Baseline idea: "revise after" versus AETHER's "record as you go" |
| Min et al., *FActScore*, EMNLP 2023, [arXiv:2305.14251](https://arxiv.org/abs/2305.14251) ★ | abstract | Splits text into atomic facts and scores the share supported; reports ChatGPT at 58% on biographies | Claim decomposition method; atomic-fact granularity |
| Wei et al., *Long-form factuality* (SAFE/LongFact), NeurIPS 2024, [arXiv:2403.18802](https://arxiv.org/abs/2403.18802) | abstract | LLM plus search checks each fact; 72% agreement with crowd annotators, won 76% of 100 disagreements, over 20× cheaper | Evidence that LLM judges need validation; a candidate evaluation baseline |
| Dhuliawala et al., *Chain-of-Verification*, [arXiv:2309.11495](https://arxiv.org/abs/2309.11495) | abstract | The model drafts, writes verification questions, answers them independently, then revises | A prompting-only baseline for ablations |
| Gou et al., *CRITIC*, ICLR 2024, [arXiv:2305.11738](https://arxiv.org/abs/2305.11738) ★ | abstract | Tool-interactive critiquing (search, code interpreter) improves QA, math and toxicity results | Justifies deterministic or tool checks over self-agreement |
| Leung et al., *Do You Need a Frontier Model as a Citation Verifier?*, [arXiv:2607.08700](https://arxiv.org/abs/2607.08700) | abstract | 8 judges against 1,248 human-reviewed decisions; relevance F1 up to 0.908; **factual support judges statistically indistinguishable**; F1 hides directional bias | Report false-positive and false-negative rates, not just F1; calibrate any judge |

### 2.3 Agent provenance (closest prior art)

| Paper | Depth | Contribution | Overlap with AETHER |
|---|---|---|---|
| Kim et al., *LEDGER: Claim-to-Evidence Trace Graphs for Auditing LLM Agents*, [arXiv:2608.18398](https://arxiv.org/abs/2608.18398) ★ | abstract | Sidecar tracer over recorded agent sessions; layered graphs; typed edges from claims to actions, artifacts and checks; shows validation coverage and claim-support paths; illustrated with data-analysis and coding examples | **High.** The abstract does not say how statuses are assigned, whether new checks are executed, or report quantitative evaluation. Must read in full. |
| Wang et al., *From Agent Traces to Trust: A Survey of Evidence Tracing and Execution Provenance in LLM Agents*, [arXiv:2606.04990](https://arxiv.org/abs/2606.04990) (v6, Oct 2026) ★ | abstract | Six-dimension taxonomy, nine provenance relations, and "provenance origin" and "trace assurance" attributes. Named gaps: fine-grained provenance rarely combined with multiple trust functions; **no benchmark evaluates the full provenance chain**; few systems report tamper-evident traces | Use its vocabulary in AETHER's schema and report; position AETHER against its gaps |
| [AgentProvenance](https://github.com/ByteYellow/AgentProvenance) (GitHub) | secondary | Content-addressed provenance graph of LLM decisions and tool and runtime events, with hash verification | Idea: hash-chain `tool_runs` for tamper evidence (the survey's "trace assurance" gap) |

### 2.4 Software agents, root-cause analysis and security

| Paper | Depth | Contribution | Use in AETHER |
|---|---|---|---|
| Kang et al., *Explainable Automated Debugging via LLM-driven Scientific Debugging* (AutoSD), [arXiv:2304.02195](https://arxiv.org/abs/2304.02195) ★ | abstract | Hypothesise, probe with a debugger, conclude, then patch; competitive repair; explanations improved accuracy in a 20-person study | Direct precedent for Hypothesis Arena and Failure Archaeology |
| Yang et al., *SWE-agent*, [arXiv:2405.15793](https://arxiv.org/abs/2405.15793) | abstract | Agent-computer interface for editing, navigating and testing repositories; 12.5% on SWE-bench at the time | Sandbox interface design (Feature F) |
| Chen et al., *RCACopilot*, [arXiv:2305.15778](https://arxiv.org/abs/2305.15778) | abstract | Incident handlers collect diagnostics; LLM predicts root-cause category with explanation; RCA accuracy up to 0.766 on a year of Microsoft incidents | Prior art for Failure Archaeology; its accuracy metric |
| Greshake et al., *Indirect Prompt Injection*, [arXiv:2302.12173](https://arxiv.org/abs/2302.12173) | abstract | Instructions planted in retrieved data can steer LLM apps, including data theft and API control | Threat model behind "documents are untrusted data" |
| Debenedetti et al., *AgentDojo*, [arXiv:2406.13352](https://arxiv.org/abs/2406.13352) | abstract | 97 tasks and 629 security cases measuring injection robustness and task completion | Reuse a subset for AETHER's injection evaluation instead of only writing our own cases |

### 2.5 Standards, lineage and patents

| Source | Depth | Note |
|---|---|---|
| Necula, *Proof-carrying code*, POPL '97, [DOI 10.1145/263699.263712](https://dl.acm.org/doi/10.1145/263699.263712) | secondary (ACM listing and summaries) | The origin of the name: code ships with a machine-checkable proof that the host verifies. **AETHER's packets are evidence records, not proofs.** Say this explicitly to avoid overclaiming. |
| [W3C PROV-O](https://www.w3.org/TR/prov-o/) (Recommendation, 30 Apr 2013) | docs | Entity, Activity and Agent, with `wasGeneratedBy`, `used`, `wasDerivedFrom` and `wasAttributedTo`. AETHER's schema should map onto these (§4). |
| US12353469B1, *Verification and citation for language model outputs*, Amazon Technologies Inc, filed 2024-06-28, granted 2025-07-08 ([Google Patents](https://patents.google.com/patent/US12353469B1/en)) | abstract only; **claims not read** | Retrieval plus LLM answer presented with a source document. Search snippets mention checking numbers against a ground-truth database. Relevant to "numeric claims versus tables" (Feature D). **Not a legal assessment.** If the project is commercialised, a patent professional should review it. |

Search queries used: Perplexity inline citations; Elicit sentence-level citations; "LLM agent provenance graph claims evidence verification status"; Necula proof-carrying code; patents on "language model response claim citation verification" (patents.google.com).

---

## 3. Comparison matrix (revised)

Legend: ✓ documented in the source read · ~ partial · — not found in the material read · ? only secondary sources

| Capability | Claude Citations | Perplexity | Elicit | RAGAS | Langfuse | LEDGER | AutoSD | **AETHER (target)** |
|---|---|---|---|---|---|---|---|---|
| Span-level pointer to source text | ✓ (guaranteed valid) | ? | ? | — | — | ✓ (artifacts as anchors) | — | ✓ (via Citations API) |
| Claim decomposition | ~ (cited text blocks) | — | ? | ✓ | — | ✓ | — | ✓ |
| Judgement of whether the source supports the claim | — | — | ? | ✓ (LLM, offline) | ~ (generic LLM judge) | — | — | ✓ **labelled as model-judged** |
| Claims linked to executed checks | — | — | — | — | ~ (traces only) | ✓ | ✓ (debugger probes) | ✓ |
| Executes *new* checks to settle a claim | — | — | — | — | — | — | ✓ | ✓ |
| Status from explicit rules over an event log | — | — | — | — | — | — (not stated) | — | ✓ |
| Observed / generated / simulated typed in the schema | — | — | — | — | — | — (not stated) | — | ✓ |
| Counterfactual scenarios as separate typed branches | — | — | — | — | — | — | — | ✓ |
| Competing hypotheses with evidence for and against | — | — | — | — | — | — | ~ (one hypothesis at a time) | ✓ |
| Interactive, at answer time (not post-hoc audit) | ✓ | ✓ | ✓ | — | — | — (audit) | ~ | ✓ |
| Benchmark of the *full* provenance chain with ablations | — | — | — | ~ (metric only) | — | — (not stated) | — | ✓ (Phase 7) |

## 4. What is established, what may be new, what is unproven

**Established (cite, don't claim):** retrieval with citations; span-valid citation APIs; claim
decomposition and factual precision (FActScore, SAFE, RAGAS); tool-grounded self-correction (CRITIC);
hypothesis-driven LLM debugging (AutoSD); LLM root-cause analysis for incidents (RCACopilot); agent tracing
platforms (Langfuse); **claim-to-evidence trace graphs for agent sessions (LEDGER)**; the provenance taxonomy
(survey); indirect prompt injection and its benchmarks (Greshake, AgentDojo); the PROV data model.

**Possibly new in AETHER's combination (to be argued with evidence, never asserted as "first"):**

1. **Two-tier claim status, decided at answer time.** The deterministic tier is computed by rules over an
   append-only event log: quoted text exists (Citations API), a numeric claim equals a tool output, a test
   passed. The model-judged tier is support or entailment, stored with the judge's model id and shown
   separately, never merged into the deterministic tier. Motivated directly by findings 3 and 4.
2. **Observed, generated and simulated enforced in the schema.** Counterfactual results live in separate
   scenario branches that cannot be shown as observations.
3. **Self-ablation of the full chain.** Measure unsupported-claim rate, citation precision and diagnostic
   accuracy against B0 (plain chat) and B1 (Citations-API RAG) with each component removed. This targets the
   survey's named gap: no benchmark of the complete provenance chain.

**Unproven:** that any of this reduces unsupported claims, helps users verify answers faster or more accurately
(AutoSD found accuracy gains but not speed), or is worth its latency and cost. Phase 7 exists to test it,
and a negative result is publishable.

## 5. Revised differentiator

> *AETHER is an interactive assistant whose answers carry a claim graph. Each claim's status comes from
> deterministic rules over a recorded event log, and model-judged support is kept and shown as a separate,
> labelled signal. AETHER then measures, by ablation, how much each layer reduces unsupported claims
> compared with the same model using plain citation-API RAG.*

This narrows the Phase 0 draft. The provenance graph itself is no longer claimed as a contribution
(LEDGER, the survey). The contribution is the **status semantics** (deterministic versus model-judged,
observed versus simulated), **answer-time execution of checks**, and the **evaluation**.

## 6. Consequences for the build plan

| Phase | Change |
|---|---|
| 2 | Use the **Claude Citations API** for span validity instead of custom span matching. Because citations can't be combined with structured outputs, run claim extraction as a separate structured-output call over the cited answer. Split the status vocabulary into `quote_verified` (deterministic) and `support_judged` (model, with judge id). Map tables to PROV-O terms. |
| 3 | Numeric-claim-versus-table checks are prior art (patent above). Implement them as a standard deterministic tool and don't present them as novel. |
| 4 | Frame the Hypothesis Arena as extending AutoSD from one hypothesis at a time to several competing hypotheses with explicit for and against evidence. Cite it. |
| 5 | Consider hash-chaining `tool_runs` (tamper evidence) to address the survey's "trace assurance" gap. Cheap to add. |
| 7 | Reuse subsets of **ALCE** (citations) and **AgentDojo** (injection) alongside our own cases. Report false-positive and false-negative rates for any LLM judge (from 2607.08700). Add a small user study (n ≈ 10–20): can people catch a planted unsupported claim faster or more accurately with Proof Packets than with a plain citation list? |

## 7. Next reading (before Phase 2 design freeze)

- [ ] LEDGER full paper: how statuses are assigned, whether checks are executed, any evaluation
- [ ] Provenance survey: Sections on trust functions and benchmarks; map AETHER onto the taxonomy
- [ ] ALCE: exact citation recall and precision definitions
- [ ] FActScore and SAFE: atomic-fact prompts and failure cases
- [ ] AutoSD: the hypothesis loop and the human-study design
- [ ] Official Perplexity and Elicit documentation, to replace the secondary sources
- [ ] US12353469B1 claims section (read only; not a legal opinion)
