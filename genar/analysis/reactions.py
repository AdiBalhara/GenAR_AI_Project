"""Reaction analyses — top reactions and top serious reactions."""

from __future__ import annotations

import pandas as pd

from genar.analysis.result import AnalysisResult

TOP_N = 20


def top_reactions(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Top N reactions by case count (not row count).
    Counting unit: unique safetyreportid per reaction term.
    """
    counts = (
        reactions_df.groupby("reactionmeddrapt")["safetyreportid"]
        .nunique()
        .sort_values(ascending=False)
        .head(TOP_N)
    )
    total_cases = reactions_df["safetyreportid"].nunique()
    result = [
        {
            "reaction": rxn,
            "case_count": int(cnt),
            "pct_of_cases": round(cnt / total_cases * 100, 1) if total_cases else 0,
        }
        for rxn, cnt in counts.items()
    ]
    return AnalysisResult(key="top_reactions", value=result)


def top_serious_reactions(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Top N reactions among serious cases only.
    Counting unit: unique safetyreportid per reaction term (serious cases only).
    """
    # Merge reactions with case seriousness
    serious_ids = set(cases_df[cases_df["serious"] == "serious"]["safetyreportid"])
    serious_rxns = reactions_df[reactions_df["safetyreportid"].isin(serious_ids)]

    if serious_rxns.empty:
        return AnalysisResult(key="top_serious_reactions", value=[])

    counts = (
        serious_rxns.groupby("reactionmeddrapt")["safetyreportid"]
        .nunique()
        .sort_values(ascending=False)
        .head(TOP_N)
    )
    total_serious = len(serious_ids)
    result = [
        {
            "reaction": rxn,
            "case_count": int(cnt),
            "pct_of_serious_cases": round(cnt / total_serious * 100, 1) if total_serious else 0,
        }
        for rxn, cnt in counts.items()
    ]
    return AnalysisResult(key="top_serious_reactions", value=result)


def reactions_by_age(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Top 5 reactions per age group."""
    rxn = reactions_df.drop(columns=["age_group"], errors="ignore")
    merged = rxn.merge(
        cases_df[["safetyreportid", "age_group"]], on="safetyreportid", how="left"
    )
    result = {}
    for grp, grp_df in merged.groupby("age_group"):
        top = (
            grp_df.groupby("reactionmeddrapt")["safetyreportid"]
            .nunique()
            .sort_values(ascending=False)
            .head(5)
        )
        result[str(grp)] = [{"reaction": r, "count": int(c)} for r, c in top.items()]
    return AnalysisResult(key="reactions_by_age", value=result)


def reactions_by_sex(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Top 5 reactions per sex category."""
    rxn = reactions_df.drop(columns=["patient_patientsex"], errors="ignore")
    merged = rxn.merge(
        cases_df[["safetyreportid", "patient_patientsex"]], on="safetyreportid", how="left"
    )
    result = {}
    for sex, sex_df in merged.groupby("patient_patientsex"):
        top = (
            sex_df.groupby("reactionmeddrapt")["safetyreportid"]
            .nunique()
            .sort_values(ascending=False)
            .head(5)
        )
        result[str(sex)] = [{"reaction": r, "count": int(c)} for r, c in top.items()]
    return AnalysisResult(key="reactions_by_sex", value=result)

