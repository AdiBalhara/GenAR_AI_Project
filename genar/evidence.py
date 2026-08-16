"""
Evidence packet assembler.

Reads a section's config (list of analysis_key strings) and pulls only
those results from the computed analyses dict.

This is a config-driven lookup — NOT a retrieval problem. No embeddings,
no vector store, no RAG. Just a keyed dict lookup per section definition.

The LLM never sees analysis results for sections other than its own.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import yaml

from genar.analysis.result import AnalysisResult
from genar.models.schemas import AnalysisValue, EvidencePacket, ReportTypeConfig, SectionConfig

logger = logging.getLogger(__name__)


def load_report_config(report_type: str, config_dir: str | Path = "report_types") -> ReportTypeConfig:
    """
    Load and validate a report type configuration from YAML.
    Raises ValueError with a specific message on malformed config.
    Fails fast rather than failing deep inside graph execution.
    """
    config_dir = Path(config_dir)
    config_path = config_dir / f"{report_type}.yaml"

    if not config_path.exists():
        raise ValueError(
            f"No config found for report type '{report_type}' at {config_path}. "
            f"Available: {[p.stem for p in config_dir.glob('*.yaml')]}"
        )

    with config_path.open() as f:
        raw = yaml.safe_load(f)

    try:
        config = ReportTypeConfig(**raw)
    except Exception as exc:
        raise ValueError(f"Malformed config at {config_path}: {exc}") from exc

    logger.info(
        "Loaded config for '%s' — %d sections: %s",
        report_type,
        len(config.sections),
        [s.key for s in config.sections],
    )
    return config


def assemble_evidence_packet(
    section: SectionConfig,
    analyses: dict[str, AnalysisResult],
    run_id: str,
) -> EvidencePacket:
    """
    Build a scoped evidence packet for one section.

    Only the analysis_keys listed in section.analyses are included.
    Missing keys produce an explicit placeholder — never silently omitted.
    """
    packet_analyses: dict[str, AnalysisValue] = {}

    for key in section.analyses:
        if key not in analyses:
            logger.warning(
                "Section '%s' requests analysis '%s' but it is not in computed analyses. "
                "Adding explicit 'not_available' placeholder.",
                section.key,
                key,
            )
            packet_analyses[key] = AnalysisValue(
                key=key,
                value="NOT_AVAILABLE: this analysis was not computed for this run",
                evidence_id="missing",
                method="missing",
            )
        else:
            ar = analyses[key]
            packet_analyses[key] = AnalysisValue(
                key=ar.key,
                value=ar.value,
                evidence_id=ar.evidence_id,
                method=ar.method,
            )

    packet = EvidencePacket(
        section_key=section.key,
        run_id=run_id,
        analyses=packet_analyses,
    )

    logger.debug(
        "Assembled evidence packet for '%s': keys=%s",
        section.key,
        list(packet_analyses.keys()),
    )
    return packet


def assemble_all_packets(
    config: ReportTypeConfig,
    analyses: dict[str, AnalysisResult],
    run_id: str,
) -> dict[str, EvidencePacket]:
    """Build evidence packets for all sections in the report config."""
    return {
        section.key: assemble_evidence_packet(section, analyses, run_id)
        for section in config.sections
    }


def load_prompt_template(prompt_path: str, base_dir: str | Path = ".") -> str:
    """Load a section prompt template from disk."""
    path = Path(base_dir) / prompt_path
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8")


def serialize_evidence(packet: EvidencePacket) -> str:
    """Render the evidence packet as a JSON string for DB storage."""
    return json.dumps({
        k: {"value": v.value, "evidence_id": v.evidence_id}
        for k, v in packet.analyses.items()
    }, default=str)
