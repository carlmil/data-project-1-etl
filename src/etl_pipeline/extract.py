"""Extract stage: read the raw penguins CSV into a DataFrame."""

from pathlib import Path

import pandas as pd

#: Columns the pipeline expects to find in the input file.
EXPECTED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]


def extract(input_path: str | Path) -> pd.DataFrame:
    """Read the penguins CSV at ``input_path`` and return its raw rows.

    Every column is read as text (``dtype=str``) and nothing is converted to
    a missing value yet, so the transform stage decides how to parse numbers
    and how to treat ``NA`` or blank cells.

    Raises:
        FileNotFoundError: if ``input_path`` does not exist.
        ValueError: if any column in ``EXPECTED_COLUMNS`` is missing.
    """
    path = Path(input_path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")

    df = pd.read_csv(path, dtype=str, keep_default_na=False)

    missing = [col for col in EXPECTED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Input file {path} is missing columns: {missing}")

    return df[EXPECTED_COLUMNS]
