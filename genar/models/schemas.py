"""
Pydantic schemas for API requests/responses and evidence packets.

Evidence packets are typed per section — each section receives ONLY the
analysis keys it declares in pader.yaml. This prevents prompt contamination
and keeps grounding verifiable.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# API request/response
# ---------------------------------------------------------------------------


class StartRunRequest(BaseModel):
    report_type: str = Field(default="pader", description="Report type key (must match report_types/<key>.yaml)")
    data_path: str = Field(description="Path to the source CSV dataset")
    auto_approve: bool = Field(default=False, description="Skip human review (records automated approval)")


class StartRunResponse(BaseModel):
    run_id: str
    status: str
    message: str


class SectionSummary(BaseModel):
    section_key: str
    grounding_status: str
    review_status: str
    generation_attempt: int
    has_text: bool


class RunStatusResponse(BaseModel):
    run_id: str
    report_type: str
    status: str
    created_at: str
    completed_at: Optional[str]
    sections: list[SectionSummary]
    pending_review_count: int


class SectionDetailResponse(BaseModel):
    section_key: str
    generated_text: Optional[str]
    grounding_status: str
    grounding_failures: list[str]
    review_status: str
    reviewer_note: Optional[str]
    evidence_used: dict[str, Any]  # analysis_key -> value
    generation_attempt: int


class ReviewRequest(BaseModel):
    decision: str = Field(description="'approve' or 'flag'")
    note: Optional[str] = Field(default=None, description="Required when decision='flag'")


class ReviewResponse(BaseModel):
    section_key: str
    decision: str
    run_status: str


# ---------------------------------------------------------------------------
# Evidence packet schemas (one per section)
# Typed — prevents dumping the full analysis blob into every prompt.
# ---------------------------------------------------------------------------


class AnalysisValue(BaseModel):
    """Wrapper around a single analysis result value."""
    key: str
    value: Any
    evidence_id: str
    method: str = "pandas"


class EvidencePacket(BaseModel):
    """
    Scoped evidence packet delivered to one section's generation call.
    Contains ONLY the AnalysisValues declared in that section's config.
    """
    section_key: str
    run_id: str
    analyses: dict[str, AnalysisValue]  # analysis_key -> value

    def as_text_block(self) -> str:
        """Render the packet as a clean text block for inclusion in a prompt."""
        lines = [f"Section: {self.section_key}", "Approved analysis results:"]
        for key, av in self.analyses.items():
            lines.append(f"  {key}: {av.value}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Grounding check result
# ---------------------------------------------------------------------------


class GroundingResult(BaseModel):
    section_key: str
    passed: bool
    extracted_numbers: list[str]
    ungrounded_numbers: list[str]
    evidence_numbers: list[str]


# ---------------------------------------------------------------------------
# Config schemas
# ---------------------------------------------------------------------------


class SectionConfig(BaseModel):
    key: str
    analyses: list[str]
    prompt: str
    description: Optional[str] = None


class ReportTypeConfig(BaseModel):
    report_type: str
    version: Optional[str] = None
    sections: list[SectionConfig]
