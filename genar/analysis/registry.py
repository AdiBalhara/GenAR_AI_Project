"""
Analysis registry — maps analysis_key -> function.

Each function signature:
    fn(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult

AnalysisResult carries:
  - key          : the analysis_key string
  - value        : the computed result (JSON-serialisable)
  - method       : always "pandas" in v0
  - evidence_id  : UUID generated once per run (stable within run)

Adding a new analysis: import its function here and add to REGISTRY.
Adding a new report type: reference its keys in the YAML — no code change here
unless the key doesn't exist yet.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

import pandas as pd

from genar.analysis.result import AnalysisResult


logger = logging.getLogger(__name__)


# Lazy import to avoid circular imports at module load time
def _load_analysis_functions():
    from genar.analysis.demographics import age_group_breakdown, country_breakdown, sex_breakdown
    from genar.analysis.outcomes import outcome_breakdown
    from genar.analysis.reactions import top_reactions, top_serious_reactions, reactions_by_age, reactions_by_sex
    from genar.analysis.seriousness import alert_cases, alert_outcomes, alert_seriousness, seriousness_split
    from genar.analysis.trends import case_volume_trend, reaction_trend, reporting_window
    return {
        "reporting_window": reporting_window,
        "seriousness_split": seriousness_split,
        "total_cases": lambda c, r: AnalysisResult(key="total_cases", value=int(c["safetyreportid"].nunique())),
        "age_group_breakdown": age_group_breakdown,
        "sex_breakdown": sex_breakdown,
        "country_breakdown": country_breakdown,
        "top_reactions": top_reactions,
        "top_serious_reactions": top_serious_reactions,
        "reactions_by_age": reactions_by_age,
        "reactions_by_sex": reactions_by_sex,
        "outcome_breakdown": outcome_breakdown,
        "alert_cases": alert_cases,
        "alert_seriousness": alert_seriousness,
        "alert_outcomes": alert_outcomes,
        "case_volume_trend": case_volume_trend,
        "reaction_trend": reaction_trend,
        "case_listing": lambda c, r: AnalysisResult(
            key="case_listing",
            value=c[[col for col in ["safetyreportid", "receivedate", "patient_patientsex",
                      "age_group", "occurcountry", "serious"] if col in c.columns]].head(15).to_dict(orient="records"),
        ),
        "history_of_actions": lambda c, r: AnalysisResult(
            key="history_of_actions",
            value="No history of actions data was supplied with this dataset.",
        ),
    }


AnalysisFn = Callable[[pd.DataFrame, pd.DataFrame], AnalysisResult]

_REGISTRY: dict[str, AnalysisFn] | None = None


def get_registry() -> dict[str, AnalysisFn]:
    """Return the full analysis registry dict (lazy-loaded to avoid circular imports)."""
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = _load_analysis_functions()
    return _REGISTRY


# Module-level REGISTRY alias for backward compatibility
class _RegistryProxy:
    """Proxy that lazily loads the registry on first access."""
    def __contains__(self, key):
        return key in get_registry()

    def __getitem__(self, key):
        return get_registry()[key]

    def keys(self):
        return get_registry().keys()

    def items(self):
        return get_registry().items()


REGISTRY = _RegistryProxy()


def run_all(
    cases_df: pd.DataFrame,
    reactions_df: pd.DataFrame,
    keys: list[str] | None = None,
) -> dict[str, AnalysisResult]:
    """
    Run all analyses (or a subset if keys is given).
    Returns dict[analysis_key -> AnalysisResult].

    Any analysis that fails returns an explicit error result (never silent).
    """
    registry = get_registry()
    target_keys = keys if keys is not None else list(registry.keys())
    results: dict[str, AnalysisResult] = {}

    for key in target_keys:
        if key not in registry:
            results[key] = AnalysisResult(
                key=key,
                value=f"ERROR: analysis key '{key}' not found in registry",
                method="error",
            )
            continue
        try:
            results[key] = registry[key](cases_df, reactions_df)
        except Exception as exc:  # noqa: BLE001
            results[key] = AnalysisResult(
                key=key,
                value=f"NOT_COMPUTABLE: {exc}",
                method="error",
            )

    return results

