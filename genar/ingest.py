"""
Data ingestion and validation.

Responsibilities:
  1. Load the source CSV with pandas.
  2. Validate required fields are present; fail loudly on schema drift.
  3. Deduplicate: 1,068 CSV rows → 1,024 unique cases + their reactions.
     (The CSV has one row per reaction; cases with multiple reactions appear
      multiple times. Case-level counts use unique safetyreportid;
      reaction-level counts use all rows.)
  4. Derive age_group from patient_patientonsetage.
  5. Return (cases_df, reactions_df) as validated pandas DataFrames.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# Required columns that must be present in the CSV.
# The system fails loudly (not silently) if any are missing.
REQUIRED_COLUMNS = [
    "safetyreportid",
    "receivedate",
    "patient_patientsex",
    "occurcountry",
    "serious",
    "patient_reaction_reactionmeddrapt",
    "patient_reaction_reactionoutcome",
]

# Columns used when present but not strictly required (system notes absence)
OPTIONAL_COLUMNS = [
    "patient_patientonsetage",
    "patient_patientonsetageunit",
    "receiptdate",
    "seriousnessdeath",
    "seriousnesslifethreatening",
    "seriousnesshospitalization",
    "seriousnessdisabling",
    "seriousnesscongenitalanomali",
    "seriousnessother",
]

# Age group boundaries (years)
AGE_GROUPS = [
    (0, 17, "0-17"),
    (18, 44, "18-44"),
    (45, 64, "45-64"),
    (65, 74, "65-74"),
    (75, float("inf"), "75+"),
]


class IngestionError(Exception):
    """Raised on schema drift or data validation failure."""


def _derive_age_group(age: float | None) -> str | None:
    """Map a numeric age (in years) to an age group bucket."""
    if pd.isna(age):
        return "Unknown"
    for low, high, label in AGE_GROUPS:
        if low <= age <= high:
            return label
    return "Unknown"


def _normalise_age_to_years(age: float | None, unit: str | None) -> float | None:
    """
    Convert age to years based on the unit code.
    ICSR uses: 800=decade, 801=year, 802=month, 803=week, 804=day, 805=hour
    If unit is absent or unrecognised, assume years.
    """
    if pd.isna(age):
        return None
    unit = str(unit).strip() if unit and not pd.isna(unit) else "801"
    conversions = {
        "800": 10.0,   # decade
        "801": 1.0,    # year
        "802": 1 / 12, # month
        "803": 1 / 52, # week
        "804": 1 / 365,# day
        "805": 1 / 8760,# hour
    }
    factor = conversions.get(unit, 1.0)
    return float(age) * factor


def load_and_validate(data_path: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load the CSV, validate it, and return (cases_df, reactions_df).

    cases_df   — one row per unique safetyreportid (1,024 expected)
    reactions_df — one row per reaction (all 1,068 rows, cleaned)

    Raises IngestionError with a specific message on any validation failure.
    Never proceeds with partially-validated data.
    """
    path = Path(data_path)
    if not path.exists():
        raise IngestionError(f"Dataset not found: {path}. Place the CSV in the data/ directory.")

    logger.info("Loading dataset from %s", path)
    raw: pd.DataFrame = pd.read_csv(path, dtype=str, low_memory=False)
    logger.info("Loaded %d rows, %d columns", len(raw), len(raw.columns))

    # Normalise column names: lowercase, strip whitespace
    raw.columns = [c.lower().strip() for c in raw.columns]

    # --- 1. Validate required columns ---
    missing = [col for col in REQUIRED_COLUMNS if col not in raw.columns]
    if missing:
        raise IngestionError(
            f"Required columns missing from dataset: {missing}. "
            f"Available columns: {list(raw.columns)}"
        )

    # Warn (don't fail) on missing optional columns
    for col in OPTIONAL_COLUMNS:
        if col not in raw.columns:
            logger.warning("Optional column '%s' not present — related analyses will note this.", col)

    # --- 2. Validate safetyreportid is non-null ---
    null_ids = raw["safetyreportid"].isna().sum()
    if null_ids > 0:
        raise IngestionError(
            f"{null_ids} rows have null safetyreportid. Cannot deduplicate. "
            "Fix the source data before ingestion."
        )

    # --- 3. Clean up reactions_df (all rows) ---
    reactions_df = raw.copy()
    reactions_df["safetyreportid"] = reactions_df["safetyreportid"].str.strip()
    reactions_df["reactionmeddrapt"] = (
        reactions_df["patient_reaction_reactionmeddrapt"]
        .fillna("Unknown")
        .str.strip()
        .str.title()
    )
    reactions_df["reactionoutcome"] = (
        reactions_df["patient_reaction_reactionoutcome"]
        .fillna("Unknown")
        .str.strip()
        .str.lower()
    )
    reactions_df["serious"] = (
        reactions_df["serious"]
        .str.strip()
        .str.lower()
        .map({"1": "serious", "2": "non-serious", "serious": "serious", "non-serious": "non-serious"})
        .fillna("unknown")
    )

    # --- 4. Build cases_df (deduplicated to case level) ---
    # Take the first row per safetyreportid for case-level fields
    case_cols = [c for c in [
        "safetyreportid", "receivedate", "receiptdate",
        "patient_patientonsetage", "patient_patientonsetageunit",
        "patient_patientsex", "occurcountry", "serious",
        "seriousnessdeath", "seriousnesslifethreatening",
        "seriousnesshospitalization", "seriousnessdisabling",
        "seriousnesscongenitalanomali", "seriousnessother",
    ] if c in reactions_df.columns]

    cases_df = reactions_df[case_cols].drop_duplicates(subset=["safetyreportid"]).copy()

    # Normalise age to years
    if "patient_patientonsetage" in cases_df.columns:
        cases_df["patient_patientonsetage"] = pd.to_numeric(
            cases_df["patient_patientonsetage"], errors="coerce"
        )
        unit_col = "patient_patientonsetageunit" if "patient_patientonsetageunit" in cases_df.columns else None
        cases_df["age_years"] = cases_df.apply(
            lambda r: _normalise_age_to_years(
                r["patient_patientonsetage"],
                r[unit_col] if unit_col else None,
            ),
            axis=1,
        )
    else:
        cases_df["age_years"] = None

    cases_df["age_group"] = cases_df["age_years"].apply(_derive_age_group)

    # Normalise sex
    cases_df["patient_patientsex"] = (
        cases_df["patient_patientsex"]
        .str.strip()
        .str.lower()
        .map({"1": "male", "2": "female", "male": "male", "female": "female"})
        .fillna("unknown")
    )

    # Normalise country
    cases_df["occurcountry"] = cases_df["occurcountry"].str.strip().str.lower().fillna("unknown")

    # Parse receivedate for trend analysis
    for date_col in ["receivedate", "receiptdate"]:
        if date_col in cases_df.columns:
            cases_df[date_col] = pd.to_datetime(cases_df[date_col], errors="coerce", format="%Y%m%d")

    if "receivedate" in reactions_df.columns:
        reactions_df["receivedate"] = pd.to_datetime(
            reactions_df["receivedate"], errors="coerce", format="%Y%m%d"
        )

    n_cases = len(cases_df)
    n_reactions = len(reactions_df)
    logger.info(
        "Ingestion complete: %d unique cases, %d reaction rows (%.1f reactions/case avg)",
        n_cases,
        n_reactions,
        n_reactions / n_cases if n_cases else 0,
    )

    return cases_df, reactions_df


def get_reporting_window(cases_df: pd.DataFrame) -> tuple[str, str]:
    """Return (start_date, end_date) of the reporting period as ISO strings."""
    if "receivedate" not in cases_df.columns or cases_df["receivedate"].isna().all():
        return ("Unknown", "Unknown")
    start = cases_df["receivedate"].min()
    end = cases_df["receivedate"].max()
    return (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"))
