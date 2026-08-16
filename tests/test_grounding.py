"""Tests for the grounding checker."""

from __future__ import annotations

import pytest

from genar.eval.grounding_check import (
    _collect_evidence_numbers,
    _extract_numbers,
    check_grounding,
)


# ---------------------------------------------------------------------------
# Number extraction
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("1,024 cases were received", ["1024"]),
    ("99.9% of cases were serious", ["99.9"]),
    ("There were 1023 serious and 1 non-serious", ["1023", "1"]),
    ("No numbers here", []),
    ("The 3 most common reactions occurred in 22 cases (2.1%)", ["3", "22", "2.1"]),
])
def test_extract_numbers(text, expected):
    result = _extract_numbers(text)
    assert result == expected, f"Expected {expected}, got {result}"


# ---------------------------------------------------------------------------
# Grounding check — pass cases
# ---------------------------------------------------------------------------

def _make_packet(values: dict) -> dict:
    return {
        "analyses": {
            k: {"value": v, "evidence_id": "ev-001", "key": k, "method": "pandas"}
            for k, v in values.items()
        }
    }


def test_grounding_passes_when_numbers_in_evidence():
    """Numbers in text that are present in the evidence packet should pass."""
    packet = _make_packet({"total_cases": 1024, "serious": 1023})
    text = "During the period, 1,024 cases were received, of which 1,023 were serious."
    result = check_grounding("narrative_summary", text, packet)
    assert result.passed, f"Should pass. Failures: {result.ungrounded_numbers}"


def test_grounding_fails_when_number_not_in_evidence():
    """A number not in the evidence packet should be flagged as ungrounded."""
    packet = _make_packet({"total_cases": 1024})
    text = "There were 999 cases."  # 999 is not in the evidence
    result = check_grounding("narrative_summary", text, packet)
    assert not result.passed
    assert "999" in result.ungrounded_numbers


def test_grounding_passes_empty_section():
    """Sections with no numbers always pass grounding."""
    packet = _make_packet({"history": "None supplied"})
    text = "No history of actions was provided for this reporting period."
    result = check_grounding("history_of_actions", text, packet)
    assert result.passed


def test_grounding_nested_evidence():
    """Numbers inside nested dicts/lists in the evidence should be found."""
    packet = _make_packet({
        "seriousness_split": {
            "total_cases": 1024,
            "serious": {"count": 1023, "pct": 99.9}
        }
    })
    text = "Of the 1,024 total cases, 1,023 (99.9%) were serious."
    result = check_grounding("narrative_summary", text, packet)
    assert result.passed, f"Failures: {result.ungrounded_numbers}"


# ---------------------------------------------------------------------------
# Evidence number collection
# ---------------------------------------------------------------------------

def test_collect_evidence_numbers():
    packet = _make_packet({"total": 500, "pct": 72.5})
    nums = _collect_evidence_numbers(packet)
    assert "500" in nums
    assert "72.5" in nums
