"""Outcome analyses — breakdown of reaction outcomes."""

from __future__ import annotations

import pandas as pd

from genar.analysis.result import AnalysisResult

# Standard ICSR outcome codes mapped to readable labels
OUTCOME_MAP = {
    "recovered/resolved": "recovered_resolved",
    "recovering/resolving": "recovering_resolving",
    "not recovered/not resolved": "not_recovered",
    "recovered/resolved with sequelae": "sequelae",
    "fatal": "fatal",
    "unknown": "unknown",
}


def outcome_breakdown(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Breakdown of reaction outcomes across all reactions (reaction-level count).
    Also provides outcome breakdown for serious cases only.
    """
    def _map_outcome(val: str) -> str:
        return OUTCOME_MAP.get(str(val).lower().strip(), "other")

    all_outcomes = reactions_df["reactionoutcome"].apply(_map_outcome).value_counts().to_dict()
    total_rxns = len(reactions_df)

    # Serious-only outcomes
    serious_ids = set(cases_df[cases_df["serious"] == "serious"]["safetyreportid"])
    serious_rxns = reactions_df[reactions_df["safetyreportid"].isin(serious_ids)]
    serious_outcomes = serious_rxns["reactionoutcome"].apply(_map_outcome).value_counts().to_dict()

    # Fatal case count (by case, not reaction)
    fatal_rxn_ids = reactions_df[
        reactions_df["reactionoutcome"].str.lower().str.strip() == "fatal"
    ]["safetyreportid"].unique()
    fatal_cases = len(fatal_rxn_ids)

    return AnalysisResult(
        key="outcome_breakdown",
        value={
            "all_reactions": {
                outcome: {
                    "count": cnt,
                    "pct": round(cnt / total_rxns * 100, 1) if total_rxns else 0,
                }
                for outcome, cnt in all_outcomes.items()
            },
            "serious_cases_only": serious_outcomes,
            "fatal_case_count": fatal_cases,
            "total_reactions": total_rxns,
        },
    )
