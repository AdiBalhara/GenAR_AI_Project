"""Seriousness analyses — serious/non-serious split, 15-day alert cases."""

from __future__ import annotations

import pandas as pd

from genar.analysis.result import AnalysisResult


def seriousness_split(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Serious vs non-serious case counts and percentages.
    Counting unit: unique cases (safetyreportid).
    """
    total = len(cases_df)
    serious = int((cases_df["serious"] == "serious").sum())
    non_serious = int((cases_df["serious"] == "non-serious").sum())
    unknown = total - serious - non_serious

    return AnalysisResult(
        key="seriousness_split",
        value={
            "total_cases": total,
            "serious": {"count": serious, "pct": round(serious / total * 100, 1) if total else 0},
            "non_serious": {"count": non_serious, "pct": round(non_serious / total * 100, 1) if total else 0},
            "unknown": {"count": unknown, "pct": round(unknown / total * 100, 1) if total else 0},
        },
    )


def alert_cases(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Identify serious cases that qualify as 15-day expedited alerts.
    """
    serious_cases = cases_df[cases_df["serious"] == "serious"]
    ids = serious_cases["safetyreportid"].tolist()[:10]
    return AnalysisResult(
        key="alert_cases",
        value={
            "total_alert_cases": int(len(serious_cases)),
            "sample_ids": ids,
        },
    )



def alert_seriousness(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Breakdown of seriousness criteria among serious cases.
    Fields: death, life-threatening, hospitalisation, disabling, congenital, other.
    """
    cols = {
        "seriousnessdeath": "death",
        "seriousnesslifethreatening": "life_threatening",
        "seriousnesshospitalization": "hospitalisation",
        "seriousnessdisabling": "disabling",
        "seriousnesscongenitalanomali": "congenital_anomaly",
        "seriousnessother": "other",
    }
    serious_cases = cases_df[cases_df["serious"] == "serious"]
    result = {}
    for col, label in cols.items():
        if col in serious_cases.columns:
            val = pd.to_numeric(serious_cases[col], errors="coerce").fillna(0)
            result[label] = int((val == 1).sum())
        else:
            result[label] = "not_available"
    return AnalysisResult(key="alert_seriousness", value=result)


def alert_outcomes(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Outcome distribution among serious cases."""
    serious_ids = set(cases_df[cases_df["serious"] == "serious"]["safetyreportid"])
    serious_rxns = reactions_df[reactions_df["safetyreportid"].isin(serious_ids)]
    counts = serious_rxns["reactionoutcome"].value_counts().to_dict()
    return AnalysisResult(key="alert_outcomes", value=counts)
