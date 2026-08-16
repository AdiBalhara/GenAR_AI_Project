"""
FastAPI routes for report management.

Endpoints:
  POST /reports                           — start a new report run
  GET  /reports/{run_id}/status          — run state + pending review sections
  GET  /reports/{run_id}/sections/{key}  — section content + evidence
  POST /reports/{run_id}/sections/{key}/review  — approve/flag
  GET  /reports/{run_id}/download        — download the finished report
  GET  /reports/{run_id}/evidence/{key}  — raw evidence for a claim (v1)
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from genar.models.schemas import (
    ReviewRequest,
    ReviewResponse,
    RunStatusResponse,
    SectionDetailResponse,
    SectionSummary,
    StartRunRequest,
    StartRunResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["reports"])

# In-memory run registry for v0 (SqliteSaver handles persistent graph state)
# Maps run_id -> {graph, checkpointer, config, thread_config}
_RUNS: dict[str, dict] = {}


def _get_run(run_id: str) -> dict:
    if run_id not in _RUNS:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return _RUNS[run_id]


def _run_graph(run_id: str, initial_state: dict, graph, thread_config: dict):
    """Execute the graph in the background until it hits the review interrupt."""
    try:
        for event in graph.stream(initial_state, config=thread_config):
            logger.debug("[graph:%s] event: %s", run_id, list(event.keys()))
    except Exception as exc:
        logger.error("[graph:%s] Execution error: %s", run_id, exc)


@router.post("", response_model=StartRunResponse)
async def start_report_run(request: StartRunRequest, background_tasks: BackgroundTasks):
    """
    Start a new report generation run.
    Returns a run_id immediately; the pipeline runs in the background.
    """
    from genar.graph.build import build_graph

    run_id = str(uuid.uuid4())

    try:
        graph, checkpointer = build_graph(request.report_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    thread_config = {"configurable": {"thread_id": run_id}}

    initial_state = {
        "run_id": run_id,
        "report_type": request.report_type,
        "data_path": request.data_path,
        "auto_approve": request.auto_approve,
        "status": "running",
    }

    _RUNS[run_id] = {
        "graph": graph,
        "checkpointer": checkpointer,
        "thread_config": thread_config,
        "report_type": request.report_type,
        "data_path": request.data_path,
    }

    background_tasks.add_task(_run_graph, run_id, initial_state, graph, thread_config)

    logger.info("Started run %s (type=%s, auto_approve=%s)", run_id, request.report_type, request.auto_approve)
    return StartRunResponse(
        run_id=run_id,
        status="running",
        message=f"Report run started. Poll GET /reports/{run_id}/status for progress.",
    )


@router.get("/{run_id}/status", response_model=RunStatusResponse)
async def get_run_status(run_id: str):
    """Get the current status of a report run including section review states."""
    run = _get_run(run_id)
    graph = run["graph"]
    thread_config = run["thread_config"]

    try:
        state = graph.get_state(thread_config)
        values = state.values if state else {}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not retrieve run state: {exc}")

    sections = values.get("sections", {})
    section_summaries = [
        SectionSummary(
            section_key=k,
            grounding_status=v.get("grounding_status", "pending"),
            review_status=v.get("review_status", "pending"),
            generation_attempt=v.get("generation_attempt", 1),
            has_text=bool(v.get("generated_text")),
        )
        for k, v in sections.items()
    ]

    pending_review = sum(
        1 for s in section_summaries
        if s.review_status == "pending" and s.grounding_status == "passed"
    )

    return RunStatusResponse(
        run_id=run_id,
        report_type=run["report_type"],
        status=values.get("status", "running"),
        created_at="",  # not tracked in graph state; check DB for full metadata
        completed_at=None,
        sections=section_summaries,
        pending_review_count=pending_review,
    )


@router.get("/{run_id}/sections/{section_key}", response_model=SectionDetailResponse)
async def get_section(run_id: str, section_key: str):
    """Get the generated text and evidence for a specific section."""
    run = _get_run(run_id)
    state = run["graph"].get_state(run["thread_config"])
    values = state.values if state else {}

    sections = values.get("sections", {})
    if section_key not in sections:
        raise HTTPException(status_code=404, detail=f"Section '{section_key}' not found")

    sec = sections[section_key]
    packet_dict = values.get("evidence_packets", {}).get(section_key, {})
    evidence_used = {
        k: v.get("value") for k, v in packet_dict.get("analyses", {}).items()
    }

    return SectionDetailResponse(
        section_key=section_key,
        generated_text=sec.get("generated_text"),
        grounding_status=sec.get("grounding_status", "pending"),
        grounding_failures=sec.get("grounding_failures", []),
        review_status=sec.get("review_status", "pending"),
        reviewer_note=sec.get("reviewer_note"),
        evidence_used=evidence_used,
        generation_attempt=sec.get("generation_attempt", 1),
    )


@router.post("/{run_id}/sections/{section_key}/review", response_model=ReviewResponse)
async def review_section(run_id: str, section_key: str, review: ReviewRequest, background_tasks: BackgroundTasks):
    """
    Submit a review decision for a section (approve or flag).

    Approving all sections resumes the graph toward rendering.
    Flagging a section queues it for regeneration with the reviewer note.
    """
    if review.decision not in ("approve", "flag"):
        raise HTTPException(status_code=400, detail="decision must be 'approve' or 'flag'")
    if review.decision == "flag" and not review.note:
        raise HTTPException(status_code=400, detail="A note is required when flagging a section")

    run = _get_run(run_id)
    graph = run["graph"]
    thread_config = run["thread_config"]

    state = graph.get_state(thread_config)
    values = state.values if state else {}
    sections = dict(values.get("sections", {}))

    if section_key not in sections:
        raise HTTPException(status_code=404, detail=f"Section '{section_key}' not found")

    if review.decision == "approve":
        sections[section_key] = {**sections[section_key], "review_status": "approved"}
        logger.info("[review] Section '%s' approved for run %s", section_key, run_id)
    else:
        sections[section_key] = {
            **sections[section_key],
            "review_status": "flagged",
            "reviewer_note": review.note,
        }
        logger.info("[review] Section '%s' flagged for run %s: %s", section_key, run_id, review.note)

    # Update graph state
    graph.update_state(thread_config, {"sections": sections})

    # If all sections are approved, resume graph from interrupt
    all_approved = all(
        s.get("review_status") in ("approved", "auto_approved")
        for s in sections.values()
        if s.get("grounding_status") == "passed"
    )

    new_status = "running"
    if all_approved:
        logger.info("[review] All sections approved — resuming graph for render")
        background_tasks.add_task(_resume_graph, run_id, graph, thread_config)
        new_status = "rendering"

    return ReviewResponse(
        section_key=section_key,
        decision=review.decision,
        run_status=new_status,
    )


def _resume_graph(run_id: str, graph, thread_config: dict):
    """Resume the graph after human review to complete rendering."""
    try:
        for event in graph.stream(None, config=thread_config):
            logger.debug("[graph:%s] resume event: %s", run_id, list(event.keys()))
    except Exception as exc:
        logger.error("[graph:%s] Resume error: %s", run_id, exc)


@router.get("/{run_id}/download")
async def download_report(run_id: str):
    """Download the final rendered report file."""
    run = _get_run(run_id)
    state = run["graph"].get_state(run["thread_config"])
    values = state.values if state else {}

    report_path = values.get("report_path")
    if not report_path or not Path(report_path).exists():
        raise HTTPException(
            status_code=404,
            detail="Report not yet rendered. Ensure all sections are approved.",
        )

    return FileResponse(
        path=report_path,
        filename=Path(report_path).name,
        media_type="text/markdown",
    )


@router.get("/{run_id}/evidence/{analysis_key}")
async def get_evidence(run_id: str, analysis_key: str):
    """
    Return the raw evidence for a specific analysis key (v1 feature).
    This is the foundation for 'click a sentence, see the data'.
    """
    run = _get_run(run_id)
    state = run["graph"].get_state(run["thread_config"])
    values = state.values if state else {}

    analyses = values.get("analyses", {})
    if analysis_key not in analyses:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_key}' not found")

    return analyses[analysis_key]
