# Phases — Build Sequence

Each phase has a goal, deliverables, and an exit criterion. Do not start a phase
until the previous one's exit criterion is met — the grounding architecture depends
on strict ordering (you cannot assemble evidence packets before the analysis
registry exists, and you cannot generate sections before evidence packets exist).

## Phase 0 — Project setup
**Goal:** repo skeleton, environment, dependencies installable.
- Deliverables: directory structure per `Architecture.md`, `requirements.txt`,
  `.env.example`, empty FastAPI app that boots.
- Exit criterion: `uvicorn api.main:app --reload` runs and returns 200 on a health
  check.

## Phase 1 — Data ingestion & validation
**Goal:** raw CSV → validated, typed case data.
- Deliverables: CSV loader, schema validation (required fields present, types
  correct), case-level vs. reaction-level deduplication logic with an explicit,
  documented decision (see `PADER_Starter_Guide.md` Appendix B: 1,068 rows / 1,024
  unique `safetyreportid`s).
- Exit criterion: loading the sample CSV produces a validated `Case`/`Reaction`
  dataset with correct counts (1,024 cases), and malformed input fails loudly with
  a specific error.

## Phase 2 — Deterministic analysis engine
**Goal:** every "minimum analysis" the challenge requires, in pure Python.
- Deliverables: `analysis/registry.py` and the analysis modules — totals,
  serious/non-serious, age/sex/country breakdowns, top reactions and top serious
  reactions, outcomes, at least one time trend.
- Exit criterion: each analysis function has a unit test against the sample data
  with a known expected value; results are stored as typed `AnalysisResult` objects
  with stable `evidence_id`s.

## Phase 3 — Config & evidence packet assembly
**Goal:** report-type definitions as data, and per-section evidence scoping.
- Deliverables: `report_types/pader.yaml`, the evidence packet assembler that reads
  a section's config and pulls only the listed analysis results.
- Exit criterion: given the config and computed analyses, the assembler produces a
  correctly-scoped packet per section — verified by inspecting packet contents
  directly (no LLM involved yet).

## Phase 4 — LangGraph graph & LLM section generation
**Goal:** wire ingestion → analysis → evidence assembly → LLM generation into a
LangGraph `StateGraph`, one node per pipeline stage, fanned out per section.
- Deliverables: `graph/state.py`, `graph/nodes.py`, `graph/build.py`; prompt
  templates per section in `prompts/sections/`; a shared system prompt in
  `prompts/system.md` encoding the grounding rules from `Rules.md` §1.
- Exit criterion: running the graph end-to-end (no review yet, auto-approve stub)
  produces prose for every section, sourced only from evidence packets.

## Phase 5 — Grounding validation
**Goal:** automated check that generated numbers trace to evidence.
- Deliverables: `eval/grounding_check.py` — extracts numeric claims from generated
  text, verifies each against the section's evidence packet; wired as a graph node
  before human review.
- Exit criterion: a deliberately ungrounded test section (manually injected wrong
  number) is correctly flagged as failing; a correct section passes.

## Phase 6 — Human review loop
**Goal:** real approve/flag/edit gate using LangGraph `interrupt()`.
- Deliverables: interrupt node, `ReportSection.review_status` state transitions,
  API endpoint to submit a review decision and resume the graph, flagged-section
  regeneration path (with reviewer note appended to context).
- Exit criterion: a full run pauses at review, resumes correctly on approval, and
  correctly regenerates on a flag with the note visibly influencing the new output.

## Phase 7 — Report rendering
**Goal:** approved sections → one readable report file.
- Deliverables: Jinja2 templates matching the section list from
  `PADER_Starter_Guide.md`; Markdown output required, DOCX optional (python-docx or
  pandoc — decide here, not earlier).
- Exit criterion: a fully-approved run produces a single report file with all
  required sections present, section order matching config.

## Phase 8 — FastAPI wiring
**Goal:** the full API surface from `Architecture.md` §7 usable end-to-end.
- Deliverables: `POST /reports`, `GET /status`, `POST /sections/{key}/review`,
  `GET /download` all working against a real graph run.
- Exit criterion: the full `curl` sequence in `PRD.md` §6 works against a running
  server, from trigger to downloaded report.

## Phase 9 — Testing & eval harness
**Goal:** confidence the system is correct beyond eyeballing one report.
- Deliverables: pytest suite covering analysis functions, grounding checker, config
  validation; a batch eval script that can run the pipeline against synthetic
  variations of the dataset and report pass/fail on grounding.
- Exit criterion: `pytest` green; eval script runs and produces a pass/fail summary,
  even if only exercised against the one supplied dataset for v0.

## Phase 10 — Packaging & documentation
**Goal:** submission-ready.
- Deliverables: README answering every question in `Submission_Guide.md` §4,
  architecture diagram, generated report committed as the example output, zip
  assembled per size/exclusion rules.
- Exit criterion: a fresh clone + the documented setup steps reproduces the report
  with one command, and every README question has a direct, honest answer
  (including known limitations).

---

## Version 1 (optional, post-Phase 10)

Pick from — not all required:

- **Phase V1-A — Section/analysis decoupling.** Formalize section→analysis
  dependency declarations so sections and analyses are independently addable.
- **Phase V1-B — Multi report type.** Add `report_types/psur.yaml` (or similar)
  reusing the existing analysis registry, proving the config-driven claim.
- **Phase V1-C — Evidence tracing UI.** A minimal endpoint/UI to click a sentence
  and see the `AnalysisResult` rows behind it.
- **Phase V1-D — Versioning surfacing.** Expose `ReportRun` metadata (dataset,
  config, prompt, model versions) via API, not just stored in the DB.
- **Phase V1-E — Evaluation at scale.** Extend the eval harness to run against
  perturbed/synthetic datasets and report aggregate grounding accuracy, not just
  single-run pass/fail.

If time runs out before Version 1, stop after Phase 10 and instead write the
one-page design doc the challenge allows in place of Version 1 — a diagram plus a
short explanation of how Version 0 would evolve into the above.
