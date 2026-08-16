"""
SQLModel table definitions.

Tables:
  Case          — one row per unique safetyreportid (deduplicated from CSV)
  Reaction      — one-to-many child of Case (a case may list multiple reactions)
  AnalysisResult— computed evidence store; every generated claim resolves here
  ReportRun     — one row per triggered report generation run
  ReportSection — one row per section per run (text, grounding status, review)
  Approval      — audit record for every human (or auto) review decision
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel


# ---------------------------------------------------------------------------
# Case & Reaction
# ---------------------------------------------------------------------------


class Case(SQLModel, table=True):
    """Deduplicated case record — one row per safetyreportid."""

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True)
    safetyreportid: str = Field(index=True)
    receivedate: Optional[str] = None
    receiptdate: Optional[str] = None
    patient_patientonsetage: Optional[float] = None
    patient_patientonsetageunit: Optional[str] = None
    patient_patientsex: Optional[str] = None
    occurcountry: Optional[str] = None
    serious: Optional[str] = None
    seriousnessdeath: Optional[int] = None
    seriousnesslifethreatening: Optional[int] = None
    seriousnesshospitalization: Optional[int] = None
    seriousnessdisabling: Optional[int] = None
    seriousnesscongenitalanomali: Optional[int] = None
    seriousnessother: Optional[int] = None
    age_group: Optional[str] = None  # derived: 0-17, 18-44, 45-64, 65-74, 75+

    reactions: list["Reaction"] = Relationship(back_populates="case")


class Reaction(SQLModel, table=True):
    """Reaction row — many per Case."""

    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: Optional[int] = Field(default=None, foreign_key="case.id")
    run_id: str = Field(index=True)
    safetyreportid: str = Field(index=True)
    reactionmeddrapt: str
    reactionoutcome: Optional[str] = None

    case: Optional[Case] = Relationship(back_populates="reactions")


# ---------------------------------------------------------------------------
# Analysis evidence store
# ---------------------------------------------------------------------------


class AnalysisResult(SQLModel, table=True):
    """
    One row per computed analysis per run.

    `value` stores JSON-serialised result (number, dict, list, etc.).
    `method` describes how it was computed (always 'pandas' for v0).
    `evidence_id` is stable within a run — prompts and grounding validator
    both reference this ID to link a claim back to its computation.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True)
    analysis_key: str = Field(index=True)
    value: str  # JSON string
    method: str = "pandas"
    computed_at: datetime = Field(default_factory=datetime.utcnow)
    evidence_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()), unique=True, index=True
    )


# ---------------------------------------------------------------------------
# Report run & section
# ---------------------------------------------------------------------------


class ReportRun(SQLModel, table=True):
    """One row per report generation run."""

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(default_factory=lambda: str(uuid.uuid4()), unique=True, index=True)
    report_type: str  # e.g. "pader"
    data_path: str
    config_version: Optional[str] = None
    prompt_version: Optional[str] = None
    model_used: Optional[str] = None
    status: str = "pending"  # pending | running | awaiting_review | complete | failed
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    sections: list["ReportSection"] = Relationship(back_populates="run")


class ReportSection(SQLModel, table=True):
    """One row per section per run."""

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True, foreign_key="reportrun.run_id")
    section_key: str  # e.g. "narrative_summary"
    generated_text: Optional[str] = None
    evidence_ids: Optional[str] = None  # JSON list of AnalysisResult.evidence_id
    grounding_status: str = "pending"  # pending | passed | failed
    grounding_failures: Optional[str] = None  # JSON list of ungrounded numbers
    review_status: str = "pending"  # pending | approved | flagged
    reviewer_note: Optional[str] = None
    generation_attempt: int = 1
    created_at: datetime = Field(default_factory=datetime.utcnow)

    run: Optional[ReportRun] = Relationship(back_populates="sections")
    approvals: list["Approval"] = Relationship(back_populates="section")


# ---------------------------------------------------------------------------
# Approval audit log
# ---------------------------------------------------------------------------


class Approval(SQLModel, table=True):
    """Every review decision, human or automated (--auto-approve)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    section_id: Optional[int] = Field(default=None, foreign_key="reportsection.id")
    run_id: str = Field(index=True)
    section_key: str
    decision: str  # "approve" | "flag" | "auto_approve"
    reviewer: str = "human"  # "human" | "system"
    note: Optional[str] = None
    decided_at: datetime = Field(default_factory=datetime.utcnow)

    section: Optional[ReportSection] = Relationship(back_populates="approvals")
