# Architecture — GenAR Safety Report Generator

## 1. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Core | Python 3.11+, FastAPI, uvicorn | Async API, pydantic-native, minimal ceremony for a prototype |
| Orchestration | LangGraph | Native human-in-the-loop `interrupt()`, checkpointer gives free run/version history, graph shape matches the actual pipeline |
| Data | pandas, pydantic v2 | pandas for deterministic analysis; pydantic for typed evidence/config/section schemas |
| Persistence | SQLite via LangGraph's `SqliteSaver` (graph/run state) + SQLModel (case data, analysis cache, report metadata) | Zero-infra persistence adequate for prototype scale; SqliteSaver doubles as versioning/audit log |
| Config | PyYAML — `report_types/pader.yaml` | Report-type/section definitions as data, not code — the reusability lever |
| Rendering | Jinja2 → Markdown; python-docx or pandoc for DOCX | Deterministic templating, no LLM involved in layout |
| Testing | pytest + custom grounding checker | Grounding checker regex-extracts numbers from generated text and verifies each exists in that section's evidence packet |
| LLM | Claude (via `langchain-anthropic` or raw Anthropic SDK) | Interpretation/prose only — never computation |

## 2. High-level pipeline

```
FastAPI (POST /reports)
  → Ingest & validate (pandas, pydantic)
    → Deterministic analysis engine (totals, breakdowns, trends)
      → Evidence packet assembler (config picks per-section data)
        → LLM section generation (Claude, scoped prompt only)
          → Grounding validator (checks numbers against evidence)
            → Human review (LangGraph interrupt: approve / flag / edit)
              ↻ flagged sections return to generation with reviewer notes
            → Report assembly & render (Jinja2 → Markdown/DOCX)
              → FastAPI (GET /reports/{id}/download)
```

Each arrow is a LangGraph node transition. Section generation, validation, and
review run **per section**, fanned out with `Send()`, then joined before final
assembly — sections are independent until the join.

## 3. Directory structure

```
genar/
├── analysis/
│   ├── registry.py        # name -> function map; each fn returns AnalysisResult(value, evidence_id, method)
│   ├── demographics.py     # age group, sex, country breakdowns
│   ├── reactions.py        # top reactions, top serious reactions
│   ├── seriousness.py      # serious/non-serious, 15-day alert counts
│   ├── outcomes.py         # outcome breakdown
│   └── trends.py           # case volume / reaction frequency over time
├── report_types/
│   └── pader.yaml           # sections list; each section's required analysis keys + prompt template ref
├── graph/
│   ├── state.py             # pydantic/TypedDict graph state (case_data, analyses, sections, approvals)
│   ├── nodes.py             # ingest, analyze, assemble_evidence, generate_section, validate, render
│   └── build.py             # StateGraph wiring, interrupt() placement, Send() fan-out
├── api/
│   ├── main.py
│   └── routes/
│       └── reports.py       # POST /reports, GET /status, POST /sections/{id}/review, GET /download
├── models/
│   ├── db.py                 # SQLModel tables: Case, AnalysisResult, ReportRun, ReportSection, Approval
│   └── schemas.py             # pydantic request/response + evidence packet schemas
├── prompts/
│   ├── system.md               # shared system instruction (tone, grounding rules)
│   └── sections/               # one template per section, versioned
├── render/
│   └── templates/               # Jinja2 templates for final report
├── eval/
│   ├── grounding_check.py        # regex-extract numbers, verify against evidence
│   └── run_eval.py                # batch eval harness (see Rules.md / eval notes)
├── data/                           # dataset lives here, gitignored (see DATA_USAGE_NOTICE)
├── tests/
├── requirements.txt
├── .env.example
└── README.md
```

## 4. Data model (SQLModel tables)

- **Case** — one row per `safetyreportid` (deduplicated), plus a **Reaction** child
  table for the one-to-many reaction rows. Deduplication logic lives once, here.
- **AnalysisResult** — `id`, `run_id`, `analysis_key`, `value` (JSON), `method`,
  `computed_at`. This is the evidence store — every generated sentence's claim
  should resolve to one or more rows here.
- **ReportRun** — `id`, `report_type`, `data_snapshot_ref`, `config_version`,
  `prompt_version`, `model_used`, `status`, `created_at`. This is what "versioning"
  (Version 1 feature) hangs off.
- **ReportSection** — `id`, `run_id`, `section_key`, `generated_text`,
  `evidence_ids` (FK list into AnalysisResult), `grounding_status`,
  `review_status` (pending/approved/flagged), `reviewer_note`.

## 5. Config schema (`report_types/pader.yaml`)

```yaml
report_type: pader
sections:
  - key: reporting_period
    analyses: [reporting_window]
    prompt: prompts/sections/reporting_period.md
  - key: narrative_summary
    analyses: [total_cases, seriousness_split, top_reactions, top_serious_reactions]
    prompt: prompts/sections/narrative_summary.md
  - key: case_summary
    analyses: [seriousness_split, age_group_breakdown, sex_breakdown, country_breakdown]
    prompt: prompts/sections/case_summary.md
  - key: reaction_analysis
    analyses: [top_reactions, reactions_by_age, reactions_by_sex, reactions_over_time]
    prompt: prompts/sections/reaction_analysis.md
  - key: serious_cases_alerts
    analyses: [alert_cases, alert_seriousness, alert_outcomes]
    prompt: prompts/sections/serious_cases_alerts.md
  - key: trends
    analyses: [case_volume_trend, reaction_trend]
    prompt: prompts/sections/trends.md
  - key: history_of_actions
    analyses: [history_of_actions]   # returns "none supplied" if absent — never invented
    prompt: prompts/sections/history_of_actions.md
  - key: case_index
    analyses: [case_listing]
    prompt: prompts/sections/case_index.md
```

Adding PSUR/PBRER means adding `report_types/psur.yaml` with a different section
list pointing at the same (or new) analysis keys — no code path changes required if
the analysis registry already covers the needed metrics.

## 6. Evidence tracing (Version 1 hook)

Every `AnalysisResult` has a stable `evidence_id`. Prompts instruct the LLM to
reference evidence implicitly (via the scoped packet, not by asking it to cite IDs
in prose — citation-in-prose is a hallucination risk). Instead, the grounding
validator maps generated numbers back to `AnalysisResult` rows *after* generation,
and that mapping is what a future "click a sentence, see the data" UI would read
from `ReportSection.evidence_ids`.

## 7. API surface

| Method | Path | Purpose |
|---|---|---|
| POST | `/reports` | Start a new run (report_type, data_path) → `run_id` |
| GET | `/reports/{run_id}/status` | Graph state, pending review sections |
| GET | `/reports/{run_id}/sections/{key}` | Section content + evidence used |
| POST | `/reports/{run_id}/sections/{key}/review` | approve / flag (+note) / edit — resumes graph |
| GET | `/reports/{run_id}/download` | Final rendered report |
| GET | `/reports/{run_id}/evidence/{analysis_key}` | Raw evidence behind a claim (v1) |

## 8. Why LangGraph over a hand-rolled pipeline

- `interrupt()` is a built-in pause/resume primitive for human review — no custom
  polling state machine.
- `SqliteSaver` checkpointer persists full graph state per run, which is versioning
  and audit trail with zero extra code.
- `Send()` gives section-level fan-out/join without manual thread/async
  orchestration.
- The graph is inspectable — for the live follow-up session, "walk through a design
  decision" maps directly onto "walk through a node in this graph."
