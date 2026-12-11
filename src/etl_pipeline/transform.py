"""Transform stage: clean the raw penguin rows and summarize body mass.

The steps, in order:

1. Standardize text: trim whitespace, treat ``NA`` and blank cells as missing,
   and lower-case ``sex`` (a missing ``sex`` becomes ``"unknown"``).
2. Remove exact duplicate rows.
3. Convert measurement columns to numbers and ``year`` to an integer.
4. Reject rows that cannot be used for the summary: a missing species or
   island, or a body mass that is missing, not a number, or not positive.
   Each rejected row keeps a ``reject_reason``.
5. Calculate ``body_mass_kg`` from ``body_mass_g``.
6. Summarize: penguin count and average body mass (kg) by species and island.
"""

from dataclasses import dataclass

import pandas as pd

NUMERIC_COLUMNS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
TEXT_COLUMNS = ["species", "island", "sex"]
MISSING_MARKERS = {"", "NA", "N/A", "NaN", "nan", "null"}

SUMMARY_COLUMNS = ["species", "island", "penguin_count", "avg_body_mass_kg"]


@dataclass
class TransformResult:
    """Output of :func:`transform`.

    Attributes:
        clean: valid, de-duplicated rows with typed columns and ``body_mass_kg``.
        rejected: rows that failed validation, with a ``reject_reason`` column.
        summary: one row per species and island (see ``SUMMARY_COLUMNS``).
        duplicates_removed: number of exact duplicate rows dropped.
    """

    clean: pd.DataFrame
    rejected: pd.DataFrame
    summary: pd.DataFrame
    duplicates_removed: int


def standardize_text(df: pd.DataFrame) -> pd.DataFrame:
    """Trim every cell, turn missing markers into ``None``, normalize ``sex``."""
    out = df.copy()
    for col in out.columns:
        stripped = out[col].astype(str).str.strip()
        out[col] = stripped.where(~stripped.isin(MISSING_MARKERS), None)
    out["sex"] = out["sex"].str.lower().fillna("unknown")
    return out


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop exact duplicate rows; return the rows kept and how many were dropped."""
    deduped = df.drop_duplicates().reset_index(drop=True)
    return deduped, len(df) - len(deduped)


def convert_types(df: pd.DataFrame) -> pd.DataFrame:
    """Parse measurements as floats and ``year`` as a nullable integer.

    Text that is not a number (for example ``"heavy"``) becomes ``NaN``; the
    original text is kept in ``body_mass_raw`` so a rejection can name it.
    """
    out = df.copy()
    out["body_mass_raw"] = out["body_mass_g"]
    for col in NUMERIC_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    return out


def _reject_reason(row: pd.Series) -> str | None:
    """Return why ``row`` cannot be used, or ``None`` if it is valid."""
    if pd.isna(row["species"]):
        return "missing species"
    if pd.isna(row["island"]):
        return "missing island"
    if pd.isna(row["body_mass_raw"]):
        return "missing body_mass_g"
    if pd.isna(row["body_mass_g"]):
        return f"invalid body_mass_g: {row['body_mass_raw']!r}"
    if row["body_mass_g"] <= 0:
        return f"non-positive body_mass_g: {row['body_mass_g']:g}"
    return None


def split_valid(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split typed rows into (valid, rejected); rejected rows get ``reject_reason``."""
    reasons = df.apply(_reject_reason, axis=1)
    is_valid = reasons.isna()

    valid = df[is_valid].drop(columns="body_mass_raw").reset_index(drop=True)
    rejected = df[~is_valid].copy()
    rejected["reject_reason"] = reasons[~is_valid]
    rejected = rejected.drop(columns="body_mass_raw").reset_index(drop=True)
    return valid, rejected


def add_body_mass_kg(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``body_mass_kg`` = ``body_mass_g`` / 1000."""
    out = df.copy()
    out["body_mass_kg"] = out["body_mass_g"] / 1000
    return out


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Count penguins and average body mass (kg, 3 decimals) by species and island."""
    summary = (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
        )
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    summary["avg_body_mass_kg"] = summary["avg_body_mass_kg"].round(3)
    return summary[SUMMARY_COLUMNS]


def transform(raw: pd.DataFrame) -> TransformResult:
    """Run every transform step on the raw rows from :func:`extract`."""
    standardized = standardize_text(raw)
    deduped, duplicates_removed = remove_duplicates(standardized)
    typed = convert_types(deduped)
    valid, rejected = split_valid(typed)
    clean = add_body_mass_kg(valid)
    return TransformResult(
        clean=clean,
        rejected=rejected,
        summary=summarize(clean),
        duplicates_removed=duplicates_removed,
    )
