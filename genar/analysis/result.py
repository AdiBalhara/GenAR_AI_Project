"""
AnalysisResult dataclass — the typed evidence object.

Separated from registry.py to avoid circular imports.
Every number that appears in generated prose must trace back to an AnalysisResult.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AnalysisResult:
    """
    Typed evidence object.

    Every number that appears in generated prose must trace back to one of these.
    The evidence_id is stable within a run and links generated text to its source.
    """
    key: str
    value: Any
    method: str = "pandas"
    evidence_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "value": self.value,
            "method": self.method,
            "evidence_id": self.evidence_id,
        }
