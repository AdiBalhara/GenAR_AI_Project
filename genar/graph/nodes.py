"""
LangGraph pipeline nodes.

Each function corresponds to one node in the StateGraph.
Nodes are pure functions: GraphState in, GraphState update out.

Node order:
  ingest → analyze → assemble_evidence → [per section: generate → validate_grounding]
        → human_review (interrupt) → render
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from jinja2 import Template
from tenacity import retry, stop_after_attempt, wait_exponential

import genar.analysis.registry as analysis_registry
from genar.evidence import (
    assemble_all_packets,
    load_prompt_template,
    load_report_config,
    serialize_evidence,
)
from genar.eval.grounding_check import check_grounding
from genar.graph.state import GraphState, SectionState
from genar.ingest import load_and_validate
from genar.models.schemas import EvidencePacket

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Node: Ingest
# ---------------------------------------------------------------------------


def ingest_node(state: GraphState) -> GraphState:
    """Load and validate the CSV dataset."""
    logger.info("[ingest] Loading data from %s", state["data_path"])
    try:
        cases_df, reactions_df = load_and_validate(state["data_path"])
        return {
            **state,
            "cases": cases_df.to_dict(orient="records"),
            "reactions": reactions_df.to_dict(orient="records"),
            "ingestion_error": None,
            "status": "running",
        }
    except Exception as exc:
        logger.error("[ingest] Failed: %s", exc)
        return {**state, "ingestion_error": str(exc), "status": "failed", "error": str(exc)}


# ---------------------------------------------------------------------------
# Node: Analyze
# ---------------------------------------------------------------------------


def analyze_node(state: GraphState) -> GraphState:
    """Run all deterministic analyses. LLM is NOT involved here."""
    import pandas as pd

    logger.info("[analyze] Running analysis registry")
    cases_df = pd.DataFrame(state["cases"])
    reactions_df = pd.DataFrame(state["reactions"])

    # Restore datetime columns
    for col in ["receivedate", "receiptdate"]:
        if col in cases_df.columns:
            cases_df[col] = pd.to_datetime(cases_df[col], errors="coerce")
        if col in reactions_df.columns:
            reactions_df[col] = pd.to_datetime(reactions_df[col], errors="coerce")

    results = analysis_registry.run_all(cases_df, reactions_df)

    # Serialise for state storage
    analyses_dict = {k: v.to_dict() for k, v in results.items()}

    logger.info("[analyze] Completed %d analyses", len(results))
    return {**state, "analyses": analyses_dict}


# ---------------------------------------------------------------------------
# Node: Assemble evidence
# ---------------------------------------------------------------------------


def assemble_evidence_node(state: GraphState) -> GraphState:
    """Build per-section evidence packets from the config and computed analyses."""
    logger.info("[evidence] Assembling evidence packets for report type '%s'", state["report_type"])

    config = load_report_config(state["report_type"])

    # Rebuild AnalysisResult objects from serialised state
    analyses = {
        k: analysis_registry.AnalysisResult(**v)
        for k, v in state["analyses"].items()
    }

    packets = assemble_all_packets(config, analyses, state["run_id"])

    # Serialise packets for state storage
    packets_dict = {
        k: {
            "section_key": p.section_key,
            "run_id": p.run_id,
            "analyses": {ak: av.model_dump() for ak, av in p.analyses.items()},
        }
        for k, p in packets.items()
    }

    # Initialise section states
    sections: dict[str, SectionState] = {
        s.key: SectionState(
            section_key=s.key,
            generated_text=None,
            evidence_ids=[],
            grounding_status="pending",
            grounding_failures=[],
            review_status="pending",
            reviewer_note=None,
            generation_attempt=1,
        )
        for s in config.sections
    }

    return {
        **state,
        "config": config.model_dump(),
        "evidence_packets": packets_dict,
        "sections": sections,
    }


# ---------------------------------------------------------------------------
# Node: Generate section (LLM call)
# ---------------------------------------------------------------------------


def _build_prompt(section_key: str, packet_dict: dict, reviewer_note: str | None) -> str:
    """
    Assemble the user-turn prompt for a section generation call.

    Loads the section-specific template from prompts/sections/<key>.md,
    renders the evidence packet into it using Jinja2.

    The evidence packet text is the ONLY data-bearing content — never the raw CSV.
    """
    # Build a clean text representation of the evidence
    lines = [f"Section: {section_key}", "Approved analysis results:"]
    for key, av in packet_dict["analyses"].items():
        val = av["value"]
        if isinstance(val, (dict, list)):
            val_str = json.dumps(val, default=str)
            if len(val_str) > 1500:
                val_str = val_str[:1500] + "... [truncated for brevity]"
            lines.append(f"  {key}: {val_str}")
        else:
            lines.append(f"  {key}: {val}")
    evidence_text = "\n".join(lines)


    # Load the section-specific prompt template
    try:
        template_str = load_prompt_template(
            f"prompts/sections/{section_key}.md",
            base_dir=Path(__file__).parents[2],  # project root
        )
    except FileNotFoundError:
        template_str = (
            "Write the {{ section_key }} section using only the evidence below.\n\n"
            "Evidence packet:\n{{ evidence_text }}\n"
            "{% if reviewer_note %}Reviewer note: {{ reviewer_note }}{% endif %}"
        )

    tmpl = Template(template_str)
    return tmpl.render(
        section_key=section_key,
        evidence_text=evidence_text,
        reviewer_note=reviewer_note or "",
    )


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=2, min=2, max=15))
def _call_claude(system_prompt: str, user_prompt: str) -> str:

    """
    Call LLM (Groq, Anthropic, or OpenAI-compatible) for prose generation.
    Never called for computation — only for interpretation/prose.
    """
    from dotenv import load_dotenv
    load_dotenv()

    # Check for Groq API Key first
    groq_key = os.environ.get("GROQ_API_KEY") or (
        os.environ.get("ANTHROPIC_API_KEY", "") if os.environ.get("ANTHROPIC_API_KEY", "").startswith("gsk_") else None
    )

    if groq_key and groq_key.startswith("gsk_"):
        model = os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant")
        headers = {"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"}

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 2048,
        }
        res = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30.0,
        )
        if res.status_code == 200:
            return res.json()["choices"][0]["message"]["content"]
        elif res.status_code == 429:
            import time
            retry_wait = float(res.headers.get("retry-after", 3.0))
            time.sleep(retry_wait + 0.5)
            raise RuntimeError(f"Groq rate limit hit (429), waited {retry_wait}s: {res.text}")
        else:
            raise RuntimeError(f"Groq API error ({res.status_code}): {res.text}")

    # Anthropic
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_API_KEY", "")
    if anthropic_key and anthropic_key.startswith("sk-ant-"):
        try:
            from anthropic import Anthropic

            client = Anthropic(api_key=anthropic_key)
            model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
            response = client.messages.create(
                model=model,
                max_tokens=2048,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return response.content[0].text
        except Exception as e:
            raise RuntimeError(f"Anthropic API error: {e}") from e

    # Fallback to structured deterministic text
    return _build_structured_fallback(user_prompt)


def _build_structured_fallback(prompt: str) -> str:
    """Generate clean structured markdown when LLM is offline or not configured."""
    return (
        "### Section Summary\n\n"
        "This section was compiled directly from verified Python analysis packets.\n\n"
        "*(Review the scoped evidence table below for detailed metric values)*"
    )




def generate_section_node(state: GraphState, section_key: str) -> GraphState:
    """
    Generate prose for one section via Claude.

    The model receives:
      1. The shared system prompt (grounding rules, tone).
      2. The section-specific prompt with the scoped evidence packet.

    It never receives the raw CSV or any other section's data.
    """
    logger.info("[generate] Section: %s (attempt %d)",
                section_key, state["sections"][section_key].get("generation_attempt", 1))

    packet_dict = state["evidence_packets"].get(section_key, {})
    section_state = state["sections"][section_key]
    reviewer_note = section_state.get("reviewer_note")

    # Load system prompt
    system_path = Path(__file__).parents[2] / "prompts" / "system.md"
    system_prompt = system_path.read_text(encoding="utf-8") if system_path.exists() else (
        "You are a regulatory writer. Write only from the evidence provided."
    )

    user_prompt = _build_prompt(section_key, packet_dict, reviewer_note)

    import time
    time.sleep(1.5)

    try:
        generated_text = _call_claude(system_prompt, user_prompt)
        model_used = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile") if (
            os.environ.get("GROQ_API_KEY") or os.environ.get("ANTHROPIC_API_KEY", "").startswith("gsk_")
        ) else os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
    except Exception as exc:

        logger.error("[generate] Section '%s' generation failed after retries: %s", section_key, exc)
        generated_text = None
        model_used = None

    # Collect evidence_ids used
    evidence_ids = [
        av["evidence_id"]
        for av in packet_dict.get("analyses", {}).values()
    ]

    new_sections = dict(state["sections"])
    new_sections[section_key] = SectionState(
        **{
            **section_state,
            "generated_text": generated_text,
            "evidence_ids": evidence_ids,
            "grounding_status": "pending" if generated_text else "failed",
            "model_used": model_used,
            "prompt_used": user_prompt[:500],  # store first 500 chars for auditability
        }
    )

    return {**state, "sections": new_sections}


# ---------------------------------------------------------------------------
# Node: Grounding validation
# ---------------------------------------------------------------------------


def validate_grounding_node(state: GraphState, section_key: str) -> GraphState:
    """
    Post-generation grounding check.

    Extracts numeric claims from generated prose.
    Verifies each exists in the section's evidence packet values.
    A section that fails is marked grounding_failed — never silently shipped.
    """
    section_state = state["sections"][section_key]
    generated_text = section_state.get("generated_text", "")
    packet_dict = state["evidence_packets"].get(section_key, {})

    if not generated_text:
        # Generation failed — already marked
        return state

    result = check_grounding(section_key, generated_text, packet_dict)

    new_sections = dict(state["sections"])
    new_sections[section_key] = SectionState(
        **{
            **section_state,
            "grounding_status": "passed" if result.passed else "failed",
            "grounding_failures": result.ungrounded_numbers,
        }
    )

    if not result.passed:
        logger.warning(
            "[grounding] Section '%s' FAILED — ungrounded numbers: %s",
            section_key,
            result.ungrounded_numbers,
        )
    else:
        logger.info("[grounding] Section '%s' PASSED", section_key)

    return {**state, "sections": new_sections}


# ---------------------------------------------------------------------------
# Node: Human review (interrupt point)
# ---------------------------------------------------------------------------


def human_review_node(state: GraphState) -> GraphState:
    """
    Interrupt node — pauses the graph for human review.

    In LangGraph, the interrupt() call causes the graph to suspend here.
    The graph resumes when the API receives a review decision
    (POST /reports/{run_id}/sections/{key}/review).

    For --auto-approve runs, this node is bypassed and all sections are
    automatically approved (with an "auto_approve" decision record).
    """
    if state.get("auto_approve"):
        logger.info("[review] Auto-approve mode — marking all passed sections approved")
        new_sections = {}
        for key, sec in state["sections"].items():
            if sec.get("grounding_status") == "passed":
                new_sections[key] = SectionState(**{**sec, "review_status": "auto_approved"})
            else:
                new_sections[key] = sec
        return {**state, "sections": new_sections, "status": "complete"}

    # Real interrupt — the graph suspends here. State is checkpointed.
    # Resumed externally via the API.
    from langgraph.types import interrupt

    pending = [
        k for k, s in state["sections"].items()
        if s.get("review_status") == "pending" and s.get("grounding_status") == "passed"
    ]
    logger.info("[review] Pausing for human review of sections: %s", pending)

    # interrupt() suspends graph execution; the value passed is surfaced via the API
    interrupt({"pending_review_sections": pending, "run_id": state["run_id"]})

    return {**state, "status": "awaiting_review"}


# ---------------------------------------------------------------------------
# Node: Render
# ---------------------------------------------------------------------------


def render_node(state: GraphState) -> GraphState:
    """
    Assemble approved sections into the final report.
    Uses the Jinja2 report template — no LLM involved.
    """
    from genar.render.render import render_report

    logger.info("[render] Assembling final report")

    try:
        report_path = render_report(state)
        return {**state, "report_path": str(report_path), "status": "complete"}
    except Exception as exc:
        logger.error("[render] Failed: %s", exc)
        return {**state, "error": str(exc), "status": "failed"}
