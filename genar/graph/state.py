"""
LangGraph graph state definition.

Using TypedDict so LangGraph can manage the full state across nodes.
All fields are optional to allow partial updates per node.
"""

from __future__ import annotations

from typing import Any, Optional

from typing_extensions import TypedDict


class GraphState(TypedDict, total=False):
    """
    Full state passed through the LangGraph pipeline.

    Fields are set progressively — each node adds/updates its outputs.
    """
    # Run metadata
    run_id: str
    report_type: str
    data_path: str
    auto_approve: bool

    # Phase 1: Ingestion
    cases: list[dict]          # serialised cases_df rows
    reactions: list[dict]      # serialised reactions_df rows
    ingestion_error: Optional[str]

    # Phase 2: Analysis
    analyses: dict[str, Any]   # analysis_key -> AnalysisResult.to_dict()

    # Phase 3: Evidence
    evidence_packets: dict[str, Any]  # section_key -> EvidencePacket dict
    config: dict[str, Any]            # loaded ReportTypeConfig dict

    # Phase 4+: Section generation
    # sections: dict of section_key -> section state dict
    sections: dict[str, SectionState]

    # Final output
    report_markdown: Optional[str]
    report_path: Optional[str]
    status: str  # running | awaiting_review | complete | failed
    error: Optional[str]


class SectionState(TypedDict, total=False):
    """State for a single report section."""
    section_key: str
    generated_text: Optional[str]
    evidence_ids: list[str]
    grounding_status: str       # pending | passed | failed
    grounding_failures: list[str]
    review_status: str          # pending | approved | flagged | auto_approved
    reviewer_note: Optional[str]
    generation_attempt: int
    prompt_used: Optional[str]
    model_used: Optional[str]
