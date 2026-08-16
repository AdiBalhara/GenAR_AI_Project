"""Tests for analysis functions using synthetic fixture data."""

from __future__ import annotations

import pandas as pd
import pytest

from genar.analysis.demographics import age_group_breakdown, country_breakdown, sex_breakdown
from genar.analysis.reactions import top_reactions, top_serious_reactions
from genar.analysis.seriousness import seriousness_split
from genar.analysis.outcomes import outcome_breakdown
from genar.analysis.trends import case_volume_trend, reporting_window


@pytest.fixture
def cases_df():
    """Minimal fixture with 5 cases covering key demographics."""
    return pd.DataFrame({
        "safetyreportid": ["C001", "C002", "C003", "C004", "C005"],
        "receivedate": pd.to_datetime(["2023-01-15", "2023-03-10", "2023-06-01", "2023-09-20", "2023-11-05"]),
        "patient_patientsex": ["female", "male", "female", "male", "unknown"],
        "age_group": ["65-74", "45-64", "75+", "18-44", "Unknown"],
        "occurcountry": ["us", "uk", "us", "de", "us"],
        "serious": ["serious", "serious", "serious", "non-serious", "serious"],
    })


@pytest.fixture
def reactions_df(cases_df):
    """Reaction fixture — 7 rows across 5 cases."""
    return pd.DataFrame({
        "safetyreportid": ["C001", "C001", "C002", "C003", "C004", "C005", "C005"],
        "receivedate": pd.to_datetime(["2023-01-15", "2023-01-15", "2023-03-10",
                                       "2023-06-01", "2023-09-20", "2023-11-05", "2023-11-05"]),
        "reactionmeddrapt": ["Headache", "Nausea", "Headache", "Dizziness", "Headache", "Fatigue", "Nausea"],
        "reactionoutcome": ["recovered/resolved", "recovered/resolved", "fatal",
                            "ongoing", "recovered/resolved", "recovered/resolved", "recovered/resolved"],
    })


# ---------------------------------------------------------------------------
# Seriousness split
# ---------------------------------------------------------------------------

def test_seriousness_split(cases_df, reactions_df):
    result = seriousness_split(cases_df, reactions_df)
    v = result.value
    assert v["total_cases"] == 5
    assert v["serious"]["count"] == 4
    assert v["non_serious"]["count"] == 1
    assert v["serious"]["pct"] == pytest.approx(80.0)
    assert result.key == "seriousness_split"
    assert result.method == "pandas"
    assert result.evidence_id  # should have a UUID


# ---------------------------------------------------------------------------
# Demographics
# ---------------------------------------------------------------------------

def test_sex_breakdown(cases_df, reactions_df):
    result = sex_breakdown(cases_df, reactions_df)
    v = result.value
    assert v["female"]["count"] == 2
    assert v["male"]["count"] == 2
    assert v["unknown"]["count"] == 1


def test_country_breakdown_top_countries(cases_df, reactions_df):
    result = country_breakdown(cases_df, reactions_df)
    v = result.value
    # US appears 3 times
    assert v["us"]["count"] == 3
    assert v["uk"]["count"] == 1


def test_age_group_breakdown(cases_df, reactions_df):
    result = age_group_breakdown(cases_df, reactions_df)
    v = result.value
    assert v["65-74"]["count"] == 1
    assert v["45-64"]["count"] == 1
    assert v["75+"]["count"] == 1
    assert v["18-44"]["count"] == 1
    assert v["Unknown"]["count"] == 1


# ---------------------------------------------------------------------------
# Reactions
# ---------------------------------------------------------------------------

def test_top_reactions_by_case_count(cases_df, reactions_df):
    """Headache appears in 3 cases (C001, C002, C004) — should be top reaction."""
    result = top_reactions(cases_df, reactions_df)
    v = result.value
    assert v[0]["reaction"] == "Headache"
    assert v[0]["case_count"] == 3


def test_top_serious_reactions_excludes_nonserious(cases_df, reactions_df):
    """Headache in C004 (non-serious) should be excluded from top_serious_reactions."""
    result = top_serious_reactions(cases_df, reactions_df)
    v = result.value
    # C001 (serious): Headache, Nausea; C002 (serious): Headache; C005 (serious): Fatigue, Nausea
    headache_entry = next((r for r in v if r["reaction"] == "Headache"), None)
    assert headache_entry is not None
    # Headache appears in C001 and C002 (both serious) = 2 serious cases
    assert headache_entry["case_count"] == 2


# ---------------------------------------------------------------------------
# Trends
# ---------------------------------------------------------------------------

def test_reporting_window(cases_df, reactions_df):
    result = reporting_window(cases_df, reactions_df)
    v = result.value
    assert v["start"] == "2023-01-15"
    assert v["end"] == "2023-11-05"
    assert v["total_cases_in_period"] == 5


def test_case_volume_trend_monthly(cases_df, reactions_df):
    result = case_volume_trend(cases_df, reactions_df)
    v = result.value
    assert "monthly" in v
    assert len(v["monthly"]) > 0
    # Each month should have at least 1 case
    for month_entry in v["monthly"]:
        assert month_entry["case_count"] >= 1


# ---------------------------------------------------------------------------
# Analysis result properties
# ---------------------------------------------------------------------------

def test_analysis_result_has_stable_evidence_id(cases_df, reactions_df):
    """Each AnalysisResult should have a non-empty evidence_id."""
    result = seriousness_split(cases_df, reactions_df)
    assert result.evidence_id
    assert len(result.evidence_id) == 36  # UUID length
