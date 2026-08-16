"""Trend analyses — case volume and reaction frequency over time."""

from __future__ import annotations

import pandas as pd

from genar.analysis.result import AnalysisResult


def reporting_window(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """Return start and end dates of the reporting period."""
    if "receivedate" not in cases_df.columns or cases_df["receivedate"].isna().all():
        return AnalysisResult(
            key="reporting_window",
            value={"start": "Unknown", "end": "Unknown", "note": "receivedate column not available"},
        )
    start = cases_df["receivedate"].min()
    end = cases_df["receivedate"].max()
    total_cases = len(cases_df)
    return AnalysisResult(
        key="reporting_window",
        value={
            "start": start.strftime("%Y-%m-%d") if pd.notna(start) else "Unknown",
            "end": end.strftime("%Y-%m-%d") if pd.notna(end) else "Unknown",
            "total_cases_in_period": total_cases,
            "product": "Bisoprolol",
        },
    )


def case_volume_trend(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Monthly case volume over the reporting period.
    Counting unit: unique cases per calendar month.
    """
    if "receivedate" not in cases_df.columns or cases_df["receivedate"].isna().all():
        return AnalysisResult(
            key="case_volume_trend",
            value={"note": "receivedate not available — trend cannot be computed"},
        )

    df = cases_df.dropna(subset=["receivedate"]).copy()
    df["month"] = df["receivedate"].dt.to_period("M")
    monthly = df.groupby("month")["safetyreportid"].nunique().reset_index()
    monthly.columns = ["month", "case_count"]
    monthly["month"] = monthly["month"].astype(str)

    result = monthly.to_dict(orient="records")

    # Summary stats
    counts = monthly["case_count"].values
    peak_month = monthly.loc[monthly["case_count"].idxmax(), "month"] if len(monthly) else "N/A"
    peak_count = int(counts.max()) if len(counts) else 0

    return AnalysisResult(
        key="case_volume_trend",
        value={
            "monthly": result,
            "peak_month": peak_month,
            "peak_case_count": peak_count,
            "total_months": len(monthly),
        },
    )


def reaction_trend(cases_df: pd.DataFrame, reactions_df: pd.DataFrame) -> AnalysisResult:
    """
    Monthly frequency of the top 5 reactions over the reporting period.
    Useful for surfacing emerging signals.
    """
    if "receivedate" not in reactions_df.columns or reactions_df["receivedate"].isna().all():
        return AnalysisResult(
            key="reaction_trend",
            value={"note": "receivedate not available — trend cannot be computed"},
        )

    # Get top 5 reactions overall
    top5 = (
        reactions_df.groupby("reactionmeddrapt")["safetyreportid"]
        .nunique()
        .sort_values(ascending=False)
        .head(5)
        .index.tolist()
    )

    df = reactions_df[reactions_df["reactionmeddrapt"].isin(top5)].dropna(subset=["receivedate"]).copy()
    df["month"] = df["receivedate"].dt.to_period("M")

    trend = (
        df.groupby(["month", "reactionmeddrapt"])["safetyreportid"]
        .nunique()
        .reset_index()
    )
    trend.columns = ["month", "reaction", "case_count"]
    trend["month"] = trend["month"].astype(str)

    return AnalysisResult(
        key="reaction_trend",
        value={
            "top_reactions_tracked": top5,
            "monthly_by_reaction": trend.to_dict(orient="records"),
        },
    )
