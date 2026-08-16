# Rules — Guardrails, Conventions, Error Handling

This file is the standing set of rules for anyone (human or AI assistant) working on
this codebase. If a change conflicts with a rule here, the rule wins unless this
file is explicitly updated first.

## 1. Grounding guardrails (non-negotiable)

- **The LLM never computes.** No totals, percentages, counts, or trend deltas are
  ever asked of the model. If a number appears in generated prose, it came from
  `analysis/registry.py`, full stop.
- **The LLM never sees the raw dataframe.** Only the scoped evidence packet for the
  section being generated. If a prompt template is caught interpolating the full
  case dataset, that is a bug, not a shortcut.
- **The LLM must distinguish observed data / derived analysis / interpretation.**
  Prompts must instruct this explicitly per section (see `PADER_Starter_Guide.md`
  §2 for the three-tier example: "143 cases reported headache" vs. "headache was
  the most frequent reaction" vs. "this may warrant further review").
- **No invented content, ever**, specifically:
  - No fabricated case narratives beyond what's in the data.
  - No "history of actions" content when none is supplied — the section must state
    plainly that none were provided.
  - No safety conclusions ("no safety concerns identified," "confirmed emerging
    signal") unless the evidence packet contains something that actually
    establishes it. Default to descriptive language ("reports increased from 12 to
    31 cases") and let a human reviewer draw conclusions.
  - No SOC-level groupings — the dataset has no SOC field. State that SOC analysis
    is unavailable rather than inferring groupings.
- **Every generated section passes the grounding validator before human review.**
  A section that fails (contains a number not traceable to its evidence packet) is
  never shown to the reviewer as "ready" — it's marked failed and either
  auto-regenerated once or escalated.
- **Human approval is required before a section is final.** No code path marks a
  section "final" without a review record (approve/flag/edit) attached.

## 2. What to use

- pydantic models for every LLM input and output — never pass or accept raw
  dicts/strings across a module boundary where structure matters.
- Structured/JSON output from the LLM for anything downstream code will parse
  (grounding checks need machine-parseable claims where feasible).
- Config (YAML) for anything that varies by report type. If you're tempted to write
  `if report_type == "psur":` in Python, that's a signal it should be config
  instead.
- Explicit typed evidence packets per section — one pydantic model per section type
  is fine; don't share one giant "context blob" model across all sections.
- Retries with backoff for LLM API calls (transient errors only — see §4).
- Structured logging (not print) for every graph node transition, including which
  evidence packet was sent and which model/prompt version was used.

## 3. What to avoid

- **No RAG where a lookup suffices.** The evidence packet assembly is a config-driven
  lookup against already-computed analysis results — it is not a retrieval problem
  and does not need embeddings or a vector store.
- **No multi-agent frameworks for their own sake.** One LangGraph graph, one model,
  clear nodes. Don't add a "planner agent" or "critic agent" unless a concrete
  failure mode requires it and you can name that failure mode.
- **No silent fallbacks.** If an analysis can't be computed (missing field, empty
  slice), the section must say so explicitly — never substitute a placeholder
  number or omit it without a note.
- **No secrets in code or config committed to the repo.** `ANTHROPIC_API_KEY` and
  anything similar comes from `.env`, loaded via environment variables only.
  `.env` is gitignored.
- **No committing the dataset or anything derived from it for commercial use** —
  per `DATA_USAGE_NOTICE.md`, delete local copies once the exercise concludes; do
  not redistribute.
- **No skipping the human review step**, even for a "final" demo run — if you need
  an unattended path for the eval harness, that's a separate `--auto-approve` CLI
  flag that still records an automated-approval entry, not a code path that
  bypasses the review table entirely.
- **No prompt templates that dump the entire `PADER_Starter_Guide.md` or full CSV
  into context.** Assemble only what that section's config says it needs.

## 4. Error handling

Error categories and how each must be handled — pick the matching pattern, don't
invent a new one per call site.

| Category | Examples | Handling |
|---|---|---|
| Data validation errors | missing required CSV column, unparseable date, duplicate `safetyreportid` with conflicting fields | Fail the ingest step loudly with a specific message naming the field/row. Never proceed with partially-validated data. |
| Analysis errors | empty slice for a breakdown, division by zero in a percentage | Return an explicit "not computable" result (not `0` or `None` silently) so the section can say so, rather than fabricate a number. |
| LLM API errors | rate limit, timeout, transient 5xx | Retry with exponential backoff (max 3 attempts). If still failing, mark section `generation_failed` and surface to the run status — do not skip the section silently. |
| LLM output errors | malformed/unparseable structured output, refusal | Do not retry the exact same prompt blindly — log the raw output, retry once with a repair instruction, then escalate to human review as `generation_failed` if it still fails. |
| Grounding validation failure | a number in generated text isn't in the evidence packet | Section is marked `grounding_failed`, is not shown to the reviewer as ready, and is queued for one automatic regeneration attempt before manual escalation. |
| Rendering errors | Jinja2 template error, DOCX conversion failure | Fail the render step with the specific template/section identified; never emit a partial or corrupted report file. |
| Human review timeout/no-op | N/A for a synchronous prototype | Not handled in v0 — reviews are synchronous via the API. Note this as a known limitation. |

General principle: **every failure is visible somewhere** (run status, logs, or the
section's own state) — nothing fails silently, and nothing downstream treats a
failed step as if it succeeded.

## 5. Testing & eval guardrails

- The grounding checker (`eval/grounding_check.py`) runs as part of `pytest` on
  fixture data, not just ad hoc — treat a broken grounding check as a build-breaking
  test failure.
- Any change to a prompt template requires re-running the grounding check against
  at least the fixture dataset before merging.
- Config changes (new report type, changed section list) must be validated against
  the YAML schema before the graph will accept them — fail fast on a malformed
  config rather than failing deep inside graph execution.
