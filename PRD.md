# PRD — GenAR Safety Report Generator (PADER v0)

## 1. Problem

Regulatory safety reports (PADER, and eventually PSUR/PBRER/DSUR/CSR) are compiled
periodically from raw adverse-event case data. The compilation is currently manual,
slow, and hard to audit. We are building a system that turns a raw case-safety-report
dataset into a structured, evidence-backed report, with an LLM used only for
interpretation and prose — never for arithmetic, and never able to state something
the data does not support.

This is a hiring/technical evaluation exercise (GenAR AI Engineering Challenge). The
PRD describes both **what we're building** and **how someone runs it**.

## 2. Goals

- Go from raw CSV → validated case data → deterministic analysis → evidence-scoped
  LLM prose → human-reviewed → rendered report, for one product (Bisoprolol) over
  one reporting period.
- Every number in the generated report must trace back to a Python-computed value,
  never to LLM arithmetic or invention.
- A human must be able to review and approve/flag generated content before it is
  final.
- The system must be extensible to other report types (PSUR, PBRER, DSUR, CSR) by
  adding **configuration and data**, not by rewriting code.

## 3. Non-goals (v0)

- No auth, no multi-tenant infra, no production deployment.
- No SOC-level MedDRA grouping (not present in source data — out of scope, must be
  stated explicitly rather than inferred).
- No expectedness/label-comparison logic (no product label supplied).
- No history-of-actions content (none supplied — must say so, not invent it).
- Hardcoding one report type (PADER) and one dataset is acceptable for v0.

## 4. Users

- **Primary (for this exercise):** the evaluator reviewing the submission, and the
  candidate in a live follow-up who must explain/extend the system on the spot.
- **Conceptual future user:** a pharmacovigilance reviewer who approves/flags
  generated sections before a report is finalized.

## 5. Functional requirements

### 5.1 Data ingestion & validation
- Load `Bisoprolol_icsr_sample_1068rows.csv`.
- Deduplicate to case-level (`safetyreportid`) vs. reaction-level rows explicitly;
  document which counting mode each analysis uses.
- Validate required fields are present; fail loudly (not silently) on schema drift.

### 5.2 Minimum deterministic analyses
- Total cases, serious vs. non-serious.
- Breakdown by age group, sex, country.
- Most common reactions, and most common *serious* reactions.
- Outcomes breakdown.
- At least one trend over time (e.g. monthly case volume, or a reaction's
  frequency over the reporting period).
- All of the above computed in Python (pandas), never by the LLM.

### 5.3 Report generation
- Sections: Reporting Period, Narrative Summary and Analysis, Summary Analysis of
  Cases, Reaction/Adverse Event Analysis, Serious Cases / 15-Day Alerts, Trends and
  Important Observations, History of Actions, Case Index/Listing.
- Each section receives a scoped **evidence packet** (only the analysis results it
  needs, per config) — never the raw dataframe.
- The LLM must distinguish observed data, derived analysis, and interpretation, and
  must not upgrade an observation into a safety conclusion unsupported by the data.
- History of Actions section must explicitly state no actions were supplied (per
  dataset notice), not invent any.

### 5.4 Grounding
- A post-generation validator extracts every number in generated prose and checks it
  exists in that section's evidence packet.
- Sections that fail validation are flagged for regeneration or human correction —
  never silently shipped.

### 5.5 Human review
- Every generated section pauses for human approve/flag/edit before being included
  in the final report.
- Flagged sections can be regenerated with reviewer notes appended to context.

### 5.6 Output
- Render approved sections into one report (Markdown, optionally DOCX).
- Report is reproducible: same data + same config + same prompts → same structure.

## 6. How to use it (once built)

```bash
# 1. Setup
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env         # set ANTHROPIC_API_KEY

# 2. Place the dataset
#    data/Bisoprolol_icsr_sample_1068rows.csv  (not committed — see DATA_USAGE_NOTICE)

# 3. Run the API
uvicorn api.main:app --reload

# 4. Trigger a report run
curl -X POST localhost:8000/reports \
  -H "Content-Type: application/json" \
  -d '{"report_type": "pader", "data_path": "data/Bisoprolol_icsr_sample_1068rows.csv"}'
# → {"run_id": "..."}

# 5. Poll status / review sections
curl localhost:8000/reports/{run_id}/status
curl -X POST localhost:8000/reports/{run_id}/sections/{section_id}/review \
  -d '{"decision": "approve"}'   # or "flag" with a note

# 6. Download the finished report
curl localhost:8000/reports/{run_id}/download -o pader_report.md
```

A single CLI command (`python -m genar.run --report-type pader --auto-approve`) should
also exist for regenerating a report end-to-end without manual review, for demoing
and for the eval harness.

## 7. Success criteria

Mirrors the challenge's evaluation table — the build should let someone answer "yes"
to each:

| Area | Question |
|---|---|
| AI fundamentals | Does the system use the LLM only where interpretation, not computation, is needed? |
| Context engineering | Does each section see only the evidence it needs? |
| Prompt design | Are prompts section-specific, explicit about tone/constraints, and shown in the README? |
| Architecture | Is the pipeline decomposed, not one giant LLM call? |
| Grounding | Is every claim traceable to a specific analysis result? |
| Evaluation | Is there an automated grounding check, not just eyeballing? |
| Generalization | Can a new report type be added via config/data alone? |
| Execution | Does it actually run and produce a report? |

## 8. Open questions to resolve during build

- Sequential vs. parallel (`Send()`-fanned) section generation for v0 — see
  Architecture.md.
- Exact numeric-extraction strategy for the grounding validator (regex vs. LLM-based
  self-check) — start with regex, it's deterministic and auditable.
- DOCX rendering: pandoc vs. python-docx — decide when Phase 7 (Rendering) starts.

See `Phases.md` for the build sequence, `Architecture.md` for structure, `Rules.md`
for guardrails, `Design.md` for UI/report styling, and `Memory.md` for current
project state.
