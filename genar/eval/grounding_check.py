"""
Grounding checker — Phase 5.

Extracts numeric claims from generated prose and verifies each one
exists in the section's evidence packet.

Design:
  - Uses regex (not LLM) for extraction — deterministic and auditable.
  - A number "exists in the packet" if it appears anywhere in the JSON
    serialisation of the packet's analysis values.
  - Numbers with thousands commas (1,024) are normalised to plain integers (1024)
    for comparison against evidence which is stored as plain Python values.

The grounding check runs as a pytest fixture (tests/test_grounding.py) and
as a graph node (validate_grounding in nodes.py).
"""

from __future__ import annotations

import json
import re

from genar.models.schemas import GroundingResult

# Pattern to extract numbers from prose (with thousands commas or plain)
# Matches: 1024, 1,024, 99.9, 99.9%, 1.23
_PROSE_NUMBER_RE = re.compile(
    r'\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+\.\d+|\d+)%?\b'
)

# Pattern to extract numbers from JSON evidence (only plain numbers, no commas)
_EVIDENCE_NUMBER_RE = re.compile(r'\b(\d+(?:\.\d+)?)\b')


def _normalise(n: str) -> str:
    """Normalise a number string: strip commas and trailing percent."""
    return n.replace(",", "").rstrip("%").strip()


def _extract_numbers(text: str) -> list[str]:
    """
    Extract all numeric strings from prose text, normalised (commas removed).
    Returns deduplicated list preserving order.
    """
    raw = _PROSE_NUMBER_RE.findall(text)
    seen: set[str] = set()
    result = []
    for n in raw:
        clean = _normalise(n)
        if clean and clean not in seen:
            seen.add(clean)
            result.append(clean)
    return result


def _collect_evidence_numbers(packet_dict: dict) -> set[str]:
    """
    Collect all numbers present anywhere in the evidence packet.

    Serialises the entire packet analyses to JSON then extracts plain numbers.
    This catches numbers embedded in dicts and lists.
    """
    evidence_text = json.dumps(packet_dict.get("analyses", {}), default=str)
    raw = _EVIDENCE_NUMBER_RE.findall(evidence_text)
    return {_normalise(n) for n in raw if _normalise(n)}


def check_grounding(
    section_key: str,
    generated_text: str,
    packet_dict: dict,
) -> GroundingResult:
    """
    Check that every number in generated_text exists in packet_dict.

    Returns a GroundingResult with:
      - passed: True if no ungrounded numbers found
      - extracted_numbers: all numbers found in generated text
      - ungrounded_numbers: numbers in text but NOT in evidence
      - evidence_numbers: all numbers found in the evidence packet
    """
    extracted = _extract_numbers(generated_text)
    evidence_numbers = _collect_evidence_numbers(packet_dict)

    # Numbers we allow without checking
    # Keep this list minimal — prefer fixing prompts over allowlisting
    ALLOWLIST = {
        "100",  # "up to 100 cases" in case_index
        "15",   # "15-day" references
    }

    ungrounded = [
        n for n in extracted
        if n not in evidence_numbers and n not in ALLOWLIST
    ]

    return GroundingResult(
        section_key=section_key,
        passed=len(ungrounded) == 0,
        extracted_numbers=extracted,
        ungrounded_numbers=ungrounded,
        evidence_numbers=sorted(evidence_numbers),
    )
