"""Tests for data ingestion and validation."""

from __future__ import annotations

import io
import pytest
import pandas as pd

from genar.ingest import (
    IngestionError,
    _derive_age_group,
    _normalise_age_to_years,
    load_and_validate,
)


# ---------------------------------------------------------------------------
# Age group derivation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("age,expected", [
    (5, "0-17"),
    (17, "0-17"),
    (18, "18-44"),
    (44, "18-44"),
    (45, "45-64"),
    (64, "45-64"),
    (65, "65-74"),
    (74, "65-74"),
    (75, "75+"),
    (90, "75+"),
    (None, "Unknown"),
    (float("nan"), "Unknown"),
])
def test_derive_age_group(age, expected):
    assert _derive_age_group(age) == expected


@pytest.mark.parametrize("age,unit,expected_approx", [
    (30, "801", 30.0),    # years
    (360, "802", 30.0),   # months → years
    (1560, "803", 30.0),  # weeks → years (approx)
    (70, "801", 70.0),
    (None, "801", None),
])
def test_normalise_age_to_years(age, unit, expected_approx):
    result = _normalise_age_to_years(age, unit)
    if expected_approx is None:
        assert result is None
    else:
        assert result == pytest.approx(expected_approx, rel=0.1)


# ---------------------------------------------------------------------------
# Ingestion failures — schema drift
# ---------------------------------------------------------------------------

def test_missing_file_raises():
    with pytest.raises(IngestionError, match="not found"):
        load_and_validate("data/nonexistent_file.csv")


def test_missing_required_column_raises(tmp_path):
    """A CSV missing 'safetyreportid' must fail loudly."""
    csv_content = "age,sex\n30,male\n"
    csv_path = tmp_path / "bad.csv"
    csv_path.write_text(csv_content)
    with pytest.raises(IngestionError, match="safetyreportid"):
        load_and_validate(csv_path)


def test_null_safetyreportid_raises(tmp_path):
    """Null safetyreportid must fail loudly, not silently drop rows."""
    csv_content = (
        "safetyreportid,receivedate,patient_patientsex,occurcountry,"
        "serious,patient_reaction_reactionmeddrapt,patient_reaction_reactionoutcome\n"
        ",20230101,female,us,1,Headache,recovered/resolved\n"
    )
    csv_path = tmp_path / "null_id.csv"
    csv_path.write_text(csv_content)
    with pytest.raises(IngestionError, match="null safetyreportid"):
        load_and_validate(csv_path)


def test_deduplication(tmp_path):
    """
    CSV with 3 rows for 2 unique case IDs should produce:
      - cases_df with 2 rows
      - reactions_df with 3 rows
    """
    csv_content = (
        "safetyreportid,receivedate,patient_patientsex,occurcountry,"
        "serious,patient_reaction_reactionmeddrapt,patient_reaction_reactionoutcome\n"
        "CASE001,20230101,female,us,1,Headache,recovered/resolved\n"
        "CASE001,20230101,female,us,1,Nausea,recovered/resolved\n"
        "CASE002,20230115,male,uk,1,Dizziness,ongoing\n"
    )
    csv_path = tmp_path / "test.csv"
    csv_path.write_text(csv_content)

    cases_df, reactions_df = load_and_validate(csv_path)
    assert len(cases_df) == 2, f"Expected 2 unique cases, got {len(cases_df)}"
    assert len(reactions_df) == 3, f"Expected 3 reaction rows, got {len(reactions_df)}"
    assert set(cases_df["safetyreportid"]) == {"CASE001", "CASE002"}


def test_sex_normalisation(tmp_path):
    """Sex codes 1/2 must be normalised to male/female."""
    csv_content = (
        "safetyreportid,receivedate,patient_patientsex,occurcountry,"
        "serious,patient_reaction_reactionmeddrapt,patient_reaction_reactionoutcome\n"
        "C001,20230101,1,us,1,Headache,recovered/resolved\n"
        "C002,20230101,2,us,1,Nausea,recovered/resolved\n"
    )
    csv_path = tmp_path / "sex.csv"
    csv_path.write_text(csv_content)
    cases_df, _ = load_and_validate(csv_path)
    assert "male" in cases_df["patient_patientsex"].values
    assert "female" in cases_df["patient_patientsex"].values
