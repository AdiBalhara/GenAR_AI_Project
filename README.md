# GenAR — AI-Powered Safety Report Generator

> **Build Version:** 0.1.0 | **Challenge:** GenAR AI Engineering Challenge

GenAR is a system that transforms raw pharmaceutical adverse event data into structured, evidence-backed regulatory safety reports (PADER format). The core principle: **LLM is used only for prose interpretation — never for computation**. Every number in a generated report traces directly to Python-computed values.

---

## 📋 Table of Contents

- [Project Overview](#project-overview)
- [Quick Start](#quick-start)
- [System Architecture](#system-architecture)
- [Directory Structure](#directory-structure)
- [Key Components](#key-components)
- [Data Pipeline](#data-pipeline)
- [Running the System](#running-the-system)
- [Testing & Validation](#testing--validation)

---

## 🎯 Project Overview

### Problem

Regulatory safety reports (PADER, PSUR, PBRER, etc.) are compiled periodically from raw adverse-event case data. This process is currently:
- Manual and time-consuming
- Hard to audit and verify
- Error-prone in data aggregation and interpretation

### Solution

GenAR automates the report generation pipeline while maintaining **complete auditability**:

1. **Deterministic Analysis** — All computations happen in Python (pandas), never in the LLM
2. **Evidence-Scoped Prompts** — Each section receives only the data it needs, no full dataset
3. **Grounding Validation** — Every number in generated prose is verified against source computations
4. **Human Review** — No section is finalized without human approval
5. **Reproducibility** — Same data + config + prompts = same report structure

### Key Features

- ✅ Ingest & deduplicate CSV data (1,068 rows → 1,024 unique cases)
- ✅ Compute demographics, reactions, trends, and outcomes using pandas
- ✅ Generate 8+ regulatory report sections with LLM (prose only)
- ✅ Validate all numbers in generated text against computed evidence
- ✅ Human-in-the-loop review workflow (approve/flag/regenerate)
- ✅ Render final report in Markdown/DOCX
- ✅ Extensible config-driven architecture (add report types via YAML)

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Anthropic API key (for LLM generation)

### Installation & Setup

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env and add: ANTHROPIC_API_KEY=your_key_here

# 4. Prepare dataset
mkdir data
# Copy Bisoprolol_icsr_sample_1068rows.csv into data/
# (Dataset not included in repo — see DATA_USAGE_NOTICE)
```

### Run Examples

```bash
# Generate full PADER report (end-to-end)
python -m genar.run --data-path data/Bisoprolol_icsr_sample_1068rows.csv

# Analysis-only mode (no LLM, no API key needed)
python -m genar.run --data-path data/Bisoprolol_icsr_sample_1068rows.csv --no-llm

# Start interactive API server
uvicorn genar.api.main:app --reload

# Run full test suite
pytest tests/ -v

# Run specific test file
pytest tests/test_analysis.py -v
```

---

## 🏗️ System Architecture

### End-to-End Pipeline

```
CSV Dataset
    │
    ▼
┌─────────────────────────────────────────────────────────┐
│  INGEST (genar/ingest.py)                               │
│  ✓ Load CSV, validate schema                            │
│  ✓ Deduplicate 1,068 → 1,024 unique cases               │
│  ✓ Normalize age groups, sex codes, countries           │
└────────────────────────┬────────────────────────────────┘
                         │ cases_df, reactions_df
                         ▼
┌─────────────────────────────────────────────────────────┐
│  ANALYSIS ENGINE (genar/analysis/)                      │
│  Pure Python/pandas — LLM NOT involved                  │
│  ✓ Total cases, serious vs. non-serious                 │
│  ✓ Demographics (age group, sex, country)               │
│  ✓ Top reactions (common & serious)                     │
│  ✓ Outcomes breakdown                                   │
│  ✓ Trends (case volume, reaction freq over time)        │
│  → AnalysisResult objects with evidence_ids             │
└────────────────────────┬────────────────────────────────┘
                         │ dict[key → AnalysisResult]
                         ▼
┌─────────────────────────────────────────────────────────┐
│  EVIDENCE ASSEMBLY (genar/evidence.py)                  │
│  ✓ Load report config (report_types/pader.yaml)         │
│  ✓ Per section: extract ONLY declared analysis keys     │
│  ✓ Build scoped EvidencePacket per section              │
│  → dict[section_key → EvidencePacket]                   │
└────────────────────────┬────────────────────────────────┘
                         │ scoped, typed packets
                         ▼
┌─────────────────────────────────────────────────────────┐
│  LLM GENERATION (genar/graph/nodes.py)                  │
│  ✓ System prompt: grounding rules + regulatory tone     │
│  ✓ Section prompt: task + evidence packet (ONLY)        │
│  ✓ Claude generates prose (never computation)           │
│  ✓ Automatic retry with exponential backoff             │
│  → generated_text + evidence_ids per section            │
└────────────────────────┬────────────────────────────────┘
                         │ generated_text + evidence_ids
                         ▼
┌─────────────────────────────────────────────────────────┐
│  GROUNDING VALIDATOR (genar/eval/grounding_check.py)    │
│  ✓ Regex-extract all numbers from prose                 │
│  ✓ Verify each exists in section's evidence packet      │
│  ✓ Flag sections with ungrounded numbers                │
│  → GroundingResult(passed, ungrounded_numbers)          │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  HUMAN REVIEW (LangGraph interrupt / API)               │
│  ✓ POST /reports/{run_id}/sections/{key}/review         │
│  ✓ approve → section marked final                       │
│  ✓ flag (+ note) → section regenerated with context     │
│  ✓ --auto-approve → logs automated decision             │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  REPORT ASSEMBLY & RENDER (genar/render/)               │
│  ✓ Join approved sections                               │
│  ✓ Render with Jinja2 templates                         │
│  ✓ Output: Markdown or DOCX                             │
│  → Final report file                                    │
└─────────────────────────────────────────────────────────┘
```

### Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Core** | Python 3.11+, FastAPI, uvicorn | Async API, type-safe via Pydantic |
| **Orchestration** | LangGraph | Human-in-the-loop workflow, checkpointing, versioning |
| **Data** | pandas, Pydantic v2 | Deterministic analysis, typed schemas |
| **Persistence** | SQLite + LangGraph SqliteSaver | Zero-infra, audit trail for free |
| **Config** | PyYAML | Report definitions as data (extensible) |
| **Rendering** | Jinja2 | Deterministic templating (no LLM in layout) |
| **Testing** | pytest | Unit & integration tests; custom grounding checker |
| **LLM** | Claude (Anthropic SDK) | Prose interpretation only (never arithmetic) |

---

## 📁 Directory Structure & Component Guide

```
genar/
├── __init__.py
├── run.py                              # CLI entry point
├── evidence.py                         # Evidence packet assembly
│
├── analysis/                           # 📊 ANALYSIS ENGINE
│   ├── __init__.py
│   ├── registry.py                     # Function registry: analysis_key → function
│   ├── demographics.py                 # Age, sex, country breakdowns
│   ├── reactions.py                    # Top reactions (common & serious)
│   ├── seriousness.py                  # Serious/non-serious split
│   ├── outcomes.py                     # Outcome distribution
│   ├── trends.py                       # Temporal trends (case volume, reaction freq)
│   └── result.py                       # AnalysisResult typed schema
│
├── api/                                # 🌐 WEB API
│   ├── main.py                         # FastAPI app, routes registration
│   └── routes/
│       ├── __init__.py
│       └── reports.py                  # Endpoints: POST /reports, GET /status, etc.
│
├── graph/                              # 🔄 ORCHESTRATION (LangGraph)
│   ├── __init__.py
│   ├── state.py                        # TypedDict graph state definition
│   ├── nodes.py                        # Workflow nodes: ingest, analyze, generate, validate
│   └── build.py                        # StateGraph wiring, interrupt placement
│
├── models/                             # 💾 DATA MODELS
│   ├── __init__.py
│   ├── db.py                           # SQLModel tables: Case, AnalysisResult, etc.
│   └── schemas.py                      # Pydantic schemas: requests, responses, evidence
│
├── eval/                               # ✅ EVALUATION & GROUNDING
│   ├── __init__.py
│   ├── grounding_check.py              # Number extraction & verification
│   └── run_eval.py                     # Batch evaluation harness
│
├── render/                             # 📄 REPORT RENDERING
│   ├── __init__.py
│   ├── render.py                       # Markdown/DOCX assembly
│   └── templates/
│       └── pader_report.md.j2          # Jinja2 template for PADER report
│
├── ingest.py                           # 📥 DATA INGESTION
│   # Loads CSV, validates schema, deduplicates, normalizes
│
├── data/                               # 📋 DATASET (gitignored)
│   └── Bisoprolol_icsr_sample_1068rows.csv
│
└── prompts/                            # 🤖 LLM PROMPTS
    ├── system.md                       # Shared system instruction
    └── sections/
        ├── case_index.md
        ├── case_summary.md
        ├── history_of_actions.md
        ├── narrative_summary.md
        ├── reaction_analysis.md
        ├── reporting_period.md
        ├── serious_cases_alerts.md
        └── trends.md

report_types/                           # ⚙️ REPORT CONFIGURATION
└── pader.yaml                          # Section definitions, analysis requirements

tests/                                  # 🧪 TEST SUITE
├── __init__.py
├── test_analysis.py                    # Analysis engine tests
├── test_config.py                      # Configuration loading
├── test_grounding.py                   # Grounding validator tests
└── test_ingest.py                      # Data ingestion tests

├── README.md                           # This file
├── Architecture.md                     # Detailed tech stack & design decisions
├── Design.md                           # Design rationale & patterns
├── PRD.md                              # Product requirements & acceptance criteria
├── Phases.md                           # Development phases & milestones
├── Rules.md                            # Evaluation rules & grounding criteria
├── requirements.txt                    # Python dependencies
└── pytest.ini                          # Pytest configuration
```

---

## 🔧 Key Components Explained

### 1. **Ingestion & Data Loading** (`genar/ingest.py`)
- Loads CSV via pandas with strict schema validation
- Deduplicates 1,068 raw rows → 1,024 unique cases (by `safetyreportid`)
- Normalizes fields: age groups, sex codes, country codes
- Creates two linked tables: `cases` (1:M) `reactions`

### 2. **Analysis Engine** (`genar/analysis/`)
A pure Python/pandas computation layer that computes evidence without any LLM involvement:

| Module | Analyses |
|--------|----------|
| `demographics.py` | Age group, sex, country breakdowns |
| `reactions.py` | Top reactions, top serious reactions |
| `seriousness.py` | Serious vs. non-serious case counts |
| `outcomes.py` | Outcome distribution (recovered, fatal, etc.) |
| `trends.py` | Case volume trends, reaction frequency over time |
| `registry.py` | Maps analysis keys to functions |

**Output:** `AnalysisResult` objects with:
- `value`: computed data (int, float, list, dict)
- `evidence_id`: stable ID for linking in reports
- `method`: description of calculation

### 3. **Evidence Assembly** (`genar/evidence.py`)
- Reads report config (`report_types/pader.yaml`)
- For each section, extracts only the declared analysis keys (e.g., "narrative_summary" needs `total_cases`, `top_reactions`, etc.)
- Builds **scoped `EvidencePacket`** — LLM never sees the full dataset
- Prevents LLM from inventing data outside its evidence scope

### 4. **Report Configuration** (`report_types/pader.yaml`)
Declarative YAML that defines:
- Report sections (8 for PADER)
- Per-section analysis requirements
- Per-section prompt template references

Example:
```yaml
sections:
  - key: narrative_summary
    analyses: [total_cases, seriousness_split, top_reactions]
    prompt: prompts/sections/narrative_summary.md
```

This config-driven approach allows adding new report types (PSUR, PBRER, etc.) without code changes.

### 5. **LLM Generation** (`genar/graph/nodes.py`)
- **System prompt** (`prompts/system.md`): tone, grounding rules, regulatory guidance
- **Section prompt** + evidence packet → Claude generates prose
- Claude **never sees raw data** — only scoped evidence
- Automatic retry with exponential backoff on transient errors

### 6. **Grounding Validator** (`genar/eval/grounding_check.py`)
Post-generation validation:
1. Regex-extract all numbers from generated prose
2. Verify each number exists in that section's `EvidencePacket`
3. If any number is ungrounded → mark section for regeneration/review

Ensures **no invented numbers** in the report.

### 7. **Human Review Workflow** (LangGraph interrupt)
- Workflow pauses after each section generation
- Human can:
  - ✅ **Approve** → section becomes final
  - 🚩 **Flag** + leave a note → section regenerated with reviewer context appended
  - ✏️ **Edit** → manual override
- API endpoints:
  - `POST /reports/{run_id}/sections/{section_key}/review`
  - Payload: `{"action": "approve|flag|edit", "note": "...", "edited_text": "..."}`

### 8. **Report Rendering** (`genar/render/`)
- Collects approved sections
- Renders via Jinja2 template (`templates/pader_report.md.j2`)
- Outputs Markdown or DOCX

---

## 📊 Data Pipeline in Detail

### Step 1: Ingest
```
Bisoprolol_icsr_sample_1068rows.csv
        ↓
   [pandas read]
        ↓
   [schema validation]
        ↓
   [deduplicate by safetyreportid]
        ↓
   cases_df (1,024 rows)
   reactions_df (linked)
```

### Step 2: Analyze
```
cases_df + reactions_df
        ↓
   [registry.run_all_analyses()]
        ↓
   {
     "total_cases": AnalysisResult(value=1024, evidence_id="total_cases_v1"),
     "seriousness_split": AnalysisResult(value={"serious": 341, "non-serious": 683}, ...),
     "top_reactions": AnalysisResult(value=[{"reaction": "Fatigue", "count": 156}, ...], ...),
     ...
   }
```

### Step 3: Assemble Evidence
```
analyses dict + pader.yaml
        ↓
   [per section: extract required analyses]
        ↓
   {
     "narrative_summary": EvidencePacket(
       total_cases=1024,
       seriousness_split={...},
       top_reactions=[...],
       ...
     ),
     "reaction_analysis": EvidencePacket(
       top_reactions=[...],
       outcome_breakdown={...},
       ...
     ),
     ...
   }
```

### Step 4: Generate (LLM)
```
For each section:
  system_prompt + section_prompt + evidence_packet
        ↓
   [Claude generates prose]
        ↓
   generated_text (e.g., "In this reporting period, a total of 1,024 cases...")
```

### Step 5: Validate
```
generated_text
        ↓
   [regex extract numbers: 1024, 341, 683, 156, ...]
        ↓
   [check each in evidence_packet]
        ↓
   GroundingResult(passed=True/False, ungrounded=[...])
```

### Step 6: Review & Render
```
Human reviews:
  - approve → final
  - flag + note → regenerate with context
        ↓
   [join all final sections]
        ↓
   [render via Jinja2]
        ↓
   pader_<run_id>.md
```

---

## ▶️ Running the System

### Via CLI
```bash
python -m genar.run \
  --data-path data/Bisoprolol_icsr_sample_1068rows.csv \
  --report-type pader \
  --auto-approve
```

### Via API
```bash
# Start server
uvicorn genar.api.main:app --reload

# Trigger a report (in another terminal)
curl -X POST http://localhost:8000/reports \
  -H "Content-Type: application/json" \
  -d '{"data_path": "data/Bisoprolol_icsr_sample_1068rows.csv", "report_type": "pader"}'

# Check status
curl http://localhost:8000/reports/{run_id}/status

# Review and approve a section
curl -X POST http://localhost:8000/reports/{run_id}/sections/{section_key}/review \
  -H "Content-Type: application/json" \
  -d '{"action": "approve"}'

# Download final report
curl http://localhost:8000/reports/{run_id}/download > report.md
```

---

## 🧪 Testing & Validation

### Unit Tests
```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_analysis.py -v

# Run with coverage
pytest tests/ --cov=genar --cov-report=html
```

### Test Categories

| Test File | Purpose |
|-----------|---------|
| `test_ingest.py` | CSV loading, deduplication, schema validation |
| `test_analysis.py` | All analysis functions (demographics, reactions, etc.) |
| `test_config.py` | Report config loading & section validation |
| `test_grounding.py` | Number extraction & grounding validation |

### Grounding Evaluation
```bash
# Run batch grounding checks on generated reports
python -m genar.eval.run_eval --reports-dir reports/ --verbose
```

---

## 📖 Additional Documentation

- **[Architecture.md](Architecture.md)** — Tech stack deep-dive, design patterns
- **[Design.md](Design.md)** — Design decisions & rationale
- **[PRD.md](PRD.md)** — Product requirements & acceptance criteria
- **[Phases.md](Phases.md)** — Development roadmap
- **[Rules.md](Rules.md)** — Evaluation criteria & grounding rules

---

## 🤝 Contributing

To extend GenAR:

1. **Add a new analysis function**: Write in `genar/analysis/`, register in `registry.py`
2. **Add a new report type**: Create new YAML in `report_types/`, add section templates in `prompts/sections/`
3. **Add tests**: Write test file in `tests/`, run `pytest`
4. **Verify grounding**: Run grounding checks to ensure all numbers are traceable

---

## 📝 License & Data Usage

⚠️ **Dataset not included** — See DATA_USAGE_NOTICE for restrictions.

The codebase is provided for evaluation purposes. See individual file headers for license details.
                         │ all sections approved
                         ▼
┌─────────────────────────────────────────────────────────┐
│  RENDERER (genar/render/render.py)                      │
│  • Jinja2 template → Markdown report                    │
│  • Section order from pader.yaml config                 │
│  • No LLM involved in layout/formatting                 │
│  → reports/pader_{run_id}.md                            │
└─────────────────────────────────────────────────────────┘
```

---

## Where AI Is Used vs. Deterministic Code

| Component | Method | Rationale |
|---|---|---|
| CSV loading & validation | Python/pandas | Schema errors must fail loudly — no probabilistic behaviour |
| Case deduplication | Python/pandas | Exact count matters for regulatory accuracy |
| All numeric analyses | Python/pandas | Every number in the report must trace to here |
| Evidence packet assembly | Python dict lookup | Config-driven — no retrieval problem, no embeddings needed |
| Report section prose | Claude (LLM) | Interpretation, tone, regulatory language — where LLM earns its keep |
| Grounding validation | Python regex | Deterministic — must catch errors, not add new ones |
| Report rendering | Jinja2 template | Layout is deterministic; LLM would add non-determinism with no benefit |

**The LLM never sees:** raw CSV data, other sections' evidence, analysis code, or anything not in its scoped evidence packet.

---

## Key Prompts

### System Prompt (shared, `prompts/system.md`)

Encodes the non-negotiable grounding rules once:
- LLM never computes — all numbers come from the evidence packet
- Three-tier statement distinction: observed / derived / interpretation
- No safety conclusions unless the data supports them
- No SOC groupings (not in dataset)
- Regulatory, neutral tone

### Section Prompts (`prompts/sections/*.md`)

Each section receives a Jinja2 template that is rendered with the scoped evidence packet. The section prompt:
1. States what the section should cover
2. Names exactly which evidence values to use
3. Constrains what to say (and what NOT to say) for that section

**Example — what Claude actually receives for `narrative_summary`:**
```
[System]: You are a pharmacovigilance regulatory writer...
           [grounding rules, tone constraints]

[User]:   Section: narrative_summary
          Approved analysis results:
            total_cases: 1024
            seriousness_split: {"total_cases": 1024, "serious": {"count": 1023, "pct": 99.9}, ...}
            top_reactions: [{"reaction": "Acute Kidney Injury", "case_count": 22, ...}, ...]
            ...
          Task: Write the Narrative Summary covering overall case volume,
                top reactions, outcomes. Every number must come from above.
```

---

## Models Used

- **Claude claude-3-5-sonnet-20241022** (via Anthropic SDK) — prose generation only
- Configurable via `ANTHROPIC_MODEL` in `.env`

---

## Design Decisions

### Why LangGraph?
- `interrupt()` is a built-in pause/resume primitive — no custom polling state machine for human review
- `SqliteSaver` gives free run persistence and audit trail
- Graph is inspectable — each node maps to a clear pipeline stage

### Why sequential (not parallel) section generation?
- Simpler for v0 — auditable, easier to debug grounding failures
- `Send()` fan-out (parallel generation) is the v1 upgrade path, noted in Architecture.md

### Why regex for grounding, not LLM-based self-check?
- Deterministic — a regex either catches a number or it doesn't
- No hallucination risk in the validator itself
- Auditable — can inspect exactly which numbers were extracted

### Why config YAML for report types?
- Adding PSUR/PBRER = add `report_types/psur.yaml` + any new analysis functions
- No `if report_type == "psur":` branches in Python
- Section → analysis dependencies are declared as data, not code

### Why NOT RAG?
- Evidence assembly is a keyed dict lookup against pre-computed results
- There is no retrieval problem here — we know exactly what each section needs (config says so)

---

## API Endpoints

```bash
# Start a run
curl -X POST localhost:8000/reports \
  -H "Content-Type: application/json" \
  -d '{"report_type": "pader", "data_path": "data/Bisoprolol_icsr_sample_1068rows.csv"}'
# → {"run_id": "abc123...", "status": "running"}

# Poll status
curl localhost:8000/reports/{run_id}/status

# View a section + its evidence
curl localhost:8000/reports/{run_id}/sections/narrative_summary

# Approve a section
curl -X POST localhost:8000/reports/{run_id}/sections/narrative_summary/review \
  -d '{"decision": "approve"}'

# Flag a section with a note
curl -X POST localhost:8000/reports/{run_id}/sections/narrative_summary/review \
  -d '{"decision": "flag", "note": "The percentage for serious cases appears rounded incorrectly."}'

# Download the finished report
curl localhost:8000/reports/{run_id}/download -o pader_report.md

# View raw evidence for a claim (v1 traceability feature)
curl localhost:8000/reports/{run_id}/evidence/seriousness_split
```

---

## Running Tests

```bash
pytest tests/ -v

# Specific test files
pytest tests/test_analysis.py -v      # Analysis functions (synthetic data)
pytest tests/test_grounding.py -v     # Grounding checker (build-breaking)
pytest tests/test_ingest.py -v        # Ingestion + deduplication
pytest tests/test_config.py -v        # Config validation

# Eval harness (analysis + evidence, no LLM needed)
python -m genar.eval.run_eval --data-path data/Bisoprolol_icsr_sample_1068rows.csv
```

---

## Project Structure

```
genar/
├── analysis/
│   ├── registry.py       # analysis_key → function map
│   ├── demographics.py   # age_group, sex, country
│   ├── reactions.py      # top_reactions, top_serious_reactions
│   ├── seriousness.py    # serious/non-serious, alert counts
│   ├── outcomes.py       # outcome breakdown
│   └── trends.py         # case_volume_trend, reaction_trend
├── api/
│   ├── main.py           # FastAPI app
│   └── routes/reports.py # REST endpoints
├── eval/
│   ├── grounding_check.py # regex grounding validator
│   └── run_eval.py        # batch eval harness
├── graph/
│   ├── state.py           # TypedDict graph state
│   ├── nodes.py           # pipeline node functions
│   └── build.py           # StateGraph wiring
├── models/
│   ├── db.py              # SQLModel tables
│   └── schemas.py         # Pydantic request/response/evidence schemas
├── render/
│   ├── render.py          # Jinja2 → Markdown
│   └── templates/         # pader_report.md.j2
├── evidence.py            # Evidence packet assembler
├── ingest.py              # CSV loader + validator
└── run.py                 # CLI entry point
report_types/
└── pader.yaml             # PADER section definitions (config, not code)
prompts/
├── system.md              # Shared system instruction (grounding rules)
└── sections/              # Per-section prompt templates (8 files)
tests/                     # pytest suite
data/                      # Dataset goes here (gitignored)
reports/                   # Generated reports (gitignored)
```

---

## Known Limitations (v0)

1. **Sequential section generation** — sections generate one at a time. Fast enough for a single report; use `Send()` fan-out for production scale.
2. **Human review is synchronous** — the API blocks at the review interrupt. No timeout handling. Noted in Rules.md as a known v0 limitation.
3. **Grounding check is exact-match** — `1,024` in text must appear as `1024` in evidence. Rounding or reformatting by the LLM can cause false failures (surfaced to human reviewer, not silently accepted).
4. **No auth or multi-tenancy** — single-user prototype only.
5. **No DOCX output** — Markdown only in v0. python-docx is in requirements.txt for v1.
6. **No SOC analysis** — the dataset has no System Organ Class field. The report explicitly states this rather than inferring groupings.

---

## Version 1 Design (if implemented)

See `ARCHITECTURE_DIAGRAM.md` for the v1 evolution plan:

- **Section/analysis decoupling** — formal dependency declarations
- **Multi report type** — `report_types/psur.yaml` reusing existing analysis registry
- **Evidence tracing UI** — click a sentence, see the `AnalysisResult` rows
- **Versioning** — surface `ReportRun` metadata (dataset, config, prompt, model)
- **Evaluation at scale** — perturbed/synthetic dataset grounding accuracy
