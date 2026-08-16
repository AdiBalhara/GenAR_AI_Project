# GenAR Architecture Diagram

## Version 0 — Component & Data Flow

```mermaid
graph TD
    CSV[("📄 CSV Dataset\n1,068 rows")]

    subgraph INGEST ["Ingest & Validate (genar/ingest.py)"]
        I1["Load pandas DataFrame"]
        I2["Schema validation\n(fail loud on drift)"]
        I3["Deduplicate:\n1,068 rows → 1,024 cases"]
        I4["Derive age_group\nNormalise sex, country"]
        I1 --> I2 --> I3 --> I4
    end

    subgraph ANALYSIS ["Deterministic Analysis Engine (genar/analysis/)"]
        A1["seriousness_split\ntotal_cases"]
        A2["age_group_breakdown\nsex_breakdown\ncountry_breakdown"]
        A3["top_reactions\ntop_serious_reactions"]
        A4["outcome_breakdown"]
        A5["case_volume_trend\nreaction_trend\nreporting_window"]
        A6[("AnalysisResult objects\n(stable evidence_ids)")]
        A1 & A2 & A3 & A4 & A5 --> A6
    end

    subgraph CONFIG ["Config + Evidence Assembly (genar/evidence.py)"]
        C1["Load report_types/pader.yaml\n8 sections defined"]
        C2["Per-section: pull ONLY\ndeclared analysis keys"]
        C3["EvidencePacket per section\n(typed, scoped)"]
        C1 --> C2 --> C3
    end

    subgraph LLM ["LLM Generation (Claude — prose ONLY)"]
        L1["System prompt:\ngrounding rules + tone"]
        L2["Section prompt:\ntask + evidence packet only"]
        L3["Claude call\n(3-retry with backoff)"]
        L4["generated_text per section"]
        L1 & L2 --> L3 --> L4
    end

    subgraph GROUNDING ["Grounding Validator (genar/eval/grounding_check.py)"]
        G1["Regex-extract numbers\nfrom generated prose"]
        G2["Verify each number\nexists in evidence packet"]
        G3{"All numbers\ngrounded?"}
        G4["✓ PASSED"]
        G5["✗ FAILED → flagged\nnever silently shipped"]
        G1 --> G2 --> G3
        G3 -->|"yes"| G4
        G3 -->|"no"| G5
    end

    subgraph REVIEW ["Human Review (LangGraph interrupt)"]
        R1["API: GET /reports/{id}/sections/{key}"]
        R2{"Reviewer decision"}
        R3["✓ Approve\n→ section marked final"]
        R4["⚑ Flag + note\n→ regenerate with note"]
        R1 --> R2
        R2 -->|"approve"| R3
        R2 -->|"flag"| R4
        R4 --> LLM
    end

    subgraph RENDER ["Report Renderer (genar/render/render.py)"]
        RN1["Jinja2 template\npader_report.md.j2"]
        RN2["Sections in config order"]
        RN3["📄 reports/pader_{run_id}.md"]
        RN1 & RN2 --> RN3
    end

    CSV --> INGEST
    INGEST --> ANALYSIS
    ANALYSIS --> CONFIG
    CONFIG --> LLM
    LLM --> GROUNDING
    GROUNDING --> REVIEW
    REVIEW --> RENDER

    style CSV fill:#e8f4f8,stroke:#2196F3
    style ANALYSIS fill:#e8f8e8,stroke:#4CAF50
    style LLM fill:#fff3e0,stroke:#FF9800
    style GROUNDING fill:#fce4ec,stroke:#E91E63
    style REVIEW fill:#f3e5f5,stroke:#9C27B0
    style RENDER fill:#e0f2f1,stroke:#009688
```

---

## Key Design Choices

| Decision | Choice | Alternative rejected | Why |
|---|---|---|---|
| Orchestration | LangGraph | Hand-rolled async | `interrupt()` + `SqliteSaver` give human review + audit trail free |
| Section generation | Sequential (v0) | `Send()` parallel | Simpler, auditable; parallel is v1 upgrade path |
| Evidence assembly | Keyed dict lookup from YAML config | RAG / embeddings | Not a retrieval problem — config knows exactly what each section needs |
| Grounding check | Regex number extraction | LLM self-check | Deterministic, no hallucination risk in validator |
| Report types | YAML config | Python `if/elif` | New report type = new YAML file, no code change |
| Number source | pandas only | LLM arithmetic | LLM arithmetic is unreliable; regulatory numbers must be exact |

---

## Version 1 Evolution

```
V0: one report type, one dataset, sequential sections
                    │
                    ▼
V1-A: Section/analysis dependency declarations
      (sections + analyses independently addable)
                    │
                    ▼
V1-B: report_types/psur.yaml (prove config-driven claim)
      re-uses existing analysis registry
                    │
                    ▼
V1-C: Evidence tracing UI
      click sentence → see AnalysisResult rows
                    │
                    ▼
V1-D: ReportRun versioning
      dataset + config + prompt + model version exposed via API
                    │
                    ▼
V1-E: Eval at scale
      perturbed/synthetic datasets → aggregate grounding accuracy
```

**How much of V0 survives the PSUR/PBRER request?**

- `genar/analysis/` — survives entirely (analyses are reusable by key)
- `genar/evidence.py` — survives entirely (assembler reads any config)
- `genar/graph/` — survives entirely (graph structure is report-type agnostic)
- `genar/eval/` — survives entirely (grounding check is section-agnostic)
- `genar/render/` — survives with a new Jinja2 template per report type
- `report_types/pader.yaml` — add `psur.yaml` alongside it
- `prompts/sections/` — add new section prompts as needed

**What requires new code for PSUR?**
Only new analysis functions if PSUR requires metrics not in the current registry.
Everything else is configuration and data.
