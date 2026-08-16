"""Tests for YAML config loading and validation."""

from __future__ import annotations

import pytest

from genar.evidence import load_report_config


def test_pader_config_loads():
    """pader.yaml should load without error."""
    config = load_report_config("pader")
    assert config.report_type == "pader"
    assert len(config.sections) == 8


def test_pader_config_has_required_sections():
    """All 8 required PADER sections must be present."""
    config = load_report_config("pader")
    section_keys = {s.key for s in config.sections}
    required = {
        "reporting_period",
        "narrative_summary",
        "case_summary",
        "reaction_analysis",
        "serious_cases_alerts",
        "trends",
        "history_of_actions",
        "case_index",
    }
    assert required == section_keys, f"Missing: {required - section_keys}"


def test_pader_sections_reference_valid_analyses():
    """Every analysis key referenced in pader.yaml must exist in the registry."""
    from genar.analysis.registry import REGISTRY

    config = load_report_config("pader")
    for section in config.sections:
        for key in section.analyses:
            assert key in REGISTRY, (
                f"Section '{section.key}' references analysis '{key}' "
                f"which is not in the registry. "
                f"Available: {list(REGISTRY.keys())}"
            )


def test_unknown_report_type_raises():
    """Loading a non-existent report type should fail with a clear message."""
    with pytest.raises(ValueError, match="psur"):
        load_report_config("psur")  # doesn't exist yet


def test_pader_sections_have_prompts():
    """Each section in pader.yaml should reference an existing prompt file."""
    from pathlib import Path

    config = load_report_config("pader")
    project_root = Path(__file__).parents[1]

    for section in config.sections:
        prompt_path = project_root / section.prompt
        assert prompt_path.exists(), (
            f"Section '{section.key}' references prompt '{section.prompt}' "
            f"but the file does not exist at {prompt_path}"
        )
