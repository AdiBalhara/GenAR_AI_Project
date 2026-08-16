"""Demographics analyses — age group, sex, country breakdowns."""

from __future__ import annotations

import pandas as pd

from genar.analysis.result import AnalysisResult


def age_group_breakdown(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Count cases by age group. Counting unit: unique cases."""
    counts = cases_df["age_group"].value_counts().to_dict()
    # Ensure all standard groups are present
    for grp in ["0-17", "18-44", "45-64", "65-74", "75+", "Unknown"]:
        counts.setdefault(grp, 0)
    total = sum(counts.values())
    result = {
        grp: {"count": cnt, "pct": round(cnt / total * 100, 1) if total else 0}
        for grp, cnt in sorted(counts.items())
    }
    return AnalysisResult(key="age_group_breakdown", value=result)


def sex_breakdown(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Count cases by sex. Counting unit: unique cases."""
    counts = cases_df["patient_patientsex"].value_counts().to_dict()
    total = sum(counts.values())
    result = {
        sex: {"count": cnt, "pct": round(cnt / total * 100, 1) if total else 0}
        for sex, cnt in counts.items()
    }
    return AnalysisResult(key="sex_breakdown", value=result)


def country_breakdown(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Top 15 countries by case count. Counting unit: unique cases."""
    counts = cases_df["occurcountry"].value_counts().head(15).to_dict()
    total = len(cases_df)
    result = {
        country: {"count": cnt, "pct": round(cnt / total * 100, 1) if total else 0}
        for country, cnt in counts.items()
    }
    return AnalysisResult(key="country_breakdown", value=result)
