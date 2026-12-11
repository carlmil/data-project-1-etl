"""Automated tests for the penguins ETL pipeline: extract, transform, load and the full run."""

import json
from pathlib import Path

import pandas as pd
import pytest

from etl_pipeline.extract import EXPECTED_COLUMNS, extract
from etl_pipeline.load import load
from etl_pipeline.pipeline import run_pipeline
from etl_pipeline.transform import SUMMARY_COLUMNS, transform

TESTS_DIR = Path(__file__).parent
REPO_ROOT = TESTS_DIR.parent

# Fixed 8-row input used by most tests. Rows that matter (1-based):
#   row 3: exact duplicate of row 2            -> dropped
#   row 4: body_mass_g "NA"                    -> rejected (missing)
#   row 6: Gentoo 5700 g with sex "NA"         -> kept, sex = "unknown"
#   row 7: body_mass_g "heavy"                 -> rejected (invalid)
# So: 8 read, 1 duplicate removed, 2 rejected, 5 clean rows.
SMALL_CSV = TESTS_DIR / "data" / "penguins_small.csv"

# Summary of the 5 clean rows, worked out by hand:
#   Adelie/Torgersen: 3750 g and 3800 g -> (3.75 + 3.80) / 2 = 3.775 kg
#   Chinstrap/Dream:  3900 g only       ->                     3.900 kg
#   Gentoo/Biscoe:    4500 g and 5700 g -> (4.50 + 5.70) / 2 = 5.100 kg

EXPECTED_SUMMARY = pd.DataFrame(
    {
        "species": ["Adelie", "Chinstrap", "Gentoo"],
        "island": ["Torgersen", "Dream", "Biscoe"],
        "penguin_count": [2, 1, 2],
        "avg_body_mass_kg": [3.775, 3.900, 5.100],
    }
)


def write_csv(path: Path, body: str) -> Path:
    """Write a CSV with the standard penguins header plus ``body`` rows."""
    path.write_text(",".join(EXPECTED_COLUMNS) + "\n" + body)
    return path


# --- Extraction -------------------------------------------------------------


def test_extract_records():
    """The 8-row sample gives 8 records with the 8 expected columns, as raw text."""
    raw = extract(SMALL_CSV)

    # All 8 rows are read, including the duplicate and the bad ones.
    assert len(raw) == 8
    assert list(raw.columns) == EXPECTED_COLUMNS
    # Row 1 comes back exactly as written in the file, every value a string.
    assert raw.loc[0].to_dict() == {
        "species": "Adelie",
        "island": "Torgersen",
        "bill_length_mm": "39.1",
        "bill_depth_mm": "18.7",
        "flipper_length_mm": "181",
        "body_mass_g": "3750",
        "sex": "male",
        "year": "2007",
    }
    # Rows 4 and 7: missing and invalid values are not converted yet.
    assert raw.loc[3, "body_mass_g"] == "NA"
    assert raw.loc[6, "body_mass_g"] == "heavy"


def test_extract_missing_column(tmp_path):
    """A file without the body_mass_g column is refused with a ValueError naming it."""
    # Only 2 of the 8 required columns are present.
    bad = tmp_path / "bad.csv"
    bad.write_text("species,island\nAdelie,Torgersen\n")

    with pytest.raises(ValueError, match="body_mass_g"):
        extract(bad)


def test_extract_missing_file(tmp_path):
    """A path that does not exist raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        extract(tmp_path / "nope.csv")


# --- Transformation ---------------------------------------------------------


def test_transform_clean_rows():
    """Numbers are parsed, the duplicate row is dropped and 3750 g becomes 3.75 kg."""
    result = transform(extract(SMALL_CSV))
    clean = result.clean

    # 8 rows - 1 duplicate (row 3) - 2 rejected (rows 4 and 7) = 5 clean rows.
    assert result.duplicates_removed == 1
    assert len(clean) == 5
    # Text from the CSV is now numeric.
    assert clean["body_mass_g"].dtype == "float64"
    assert clean["flipper_length_mm"].dtype == "float64"
    # Row 1: 3750 g / 1000 = 3.75 kg.
    assert clean.loc[0, "body_mass_g"] == 3750.0
    assert clean.loc[0, "body_mass_kg"] == pytest.approx(3.75)
    assert clean.loc[0, "year"] == 2007
    # Rows 2 and 3 were both 3800 g; only one is left.
    assert (clean["body_mass_g"] == 3800.0).sum() == 1


def test_transform_summary():
    """Average mass by species and island matches values computed by hand."""
    summary = transform(extract(SMALL_CSV)).summary

    # Compared with EXPECTED_SUMMARY at the top of the file (3.775, 3.900, 5.100 kg).
    assert list(summary.columns) == SUMMARY_COLUMNS
    pd.testing.assert_frame_equal(summary, EXPECTED_SUMMARY, check_dtype=False)


# --- Invalid or missing data ------------------------------------------------


def test_reject_bad_mass():
    """NA mass and the text 'heavy' are rejected; each rejected row says why."""
    rejected = transform(extract(SMALL_CSV)).rejected

    # Row 4 ("NA") and row 7 ("heavy"), in file order, each with its reason.
    assert len(rejected) == 2
    assert list(rejected["reject_reason"]) == [
        "missing body_mass_g",
        "invalid body_mass_g: 'heavy'",
    ]
    assert list(rejected["species"]) == ["Adelie", "Chinstrap"]


def test_missing_sex_is_unknown():
    """A row with sex NA is kept, with sex set to 'unknown'."""
    clean = transform(extract(SMALL_CSV)).clean
    # Row 6 is the only 5700 g penguin; its sex is "NA" in the file.
    gentoo_5700 = clean[clean["body_mass_g"] == 5700.0]

    assert len(gentoo_5700) == 1
    assert gentoo_5700.iloc[0]["sex"] == "unknown"


def test_reject_zero_mass_no_species(tmp_path):
    """A mass of 0 g and a blank species are rejected; the valid row is kept."""
    # Three rows: mass 0 g, blank species, and a valid row padded with spaces.
    path = write_csv(
        tmp_path / "edge.csv",
        "Adelie,Dream,39.0,18.0,190,0,male,2008\n"
        ",Dream,39.0,18.0,190,3600,male,2008\n"
        " Adelie , Dream ,39.0,18.0,190,3600, MALE ,2008\n",
    )
    result = transform(extract(path))

    assert list(result.rejected["reject_reason"]) == [
        "non-positive body_mass_g: 0",
        "missing species",
    ]
    # Whitespace is trimmed and sex is lower-cased on the valid row.
    assert result.clean[["species", "island", "sex"]].iloc[0].tolist() == ["Adelie", "Dream", "male"]


# --- Loading ----------------------------------------------------------------


def test_load_files(tmp_path):
    """The saved summary CSV has the summary columns and the expected values."""
    # tmp_path is a fresh temporary folder, so nothing in output/ is touched.
    paths = load(transform(extract(SMALL_CSV)), tmp_path / "out")

    # All three CSV files are created.
    for key in ("summary", "clean", "rejected"):
        assert paths[key].is_file()

    # Reading the summary back gives the same values as EXPECTED_SUMMARY.
    saved = pd.read_csv(paths["summary"])
    assert list(saved.columns) == SUMMARY_COLUMNS
    pd.testing.assert_frame_equal(saved, EXPECTED_SUMMARY, check_dtype=False)

    # Mass is written with three decimals, e.g. 3.900 rather than 3.9.
    assert "Chinstrap,Dream,1,3.900" in paths["summary"].read_text()

    # The clean file keeps the new kg column; 5 clean rows and 2 rejected rows.
    clean = pd.read_csv(paths["clean"])
    assert "body_mass_kg" in clean.columns
    assert len(clean) == 5
    assert len(pd.read_csv(paths["rejected"])) == 2


# --- Complete pipeline ------------------------------------------------------


def test_pipeline_small_sample(tmp_path):
    """Extract -> transform -> load on the 8-row sample saves the 3 summary rows and metrics."""
    out = tmp_path / "output"
    metrics = run_pipeline(SMALL_CSV, out)

    # The counts match the notes on SMALL_CSV at the top of the file.
    assert {k: metrics[k] for k in ("records_read", "duplicates_removed", "records_rejected", "records_written", "summary_rows")} == {
        "records_read": 8,
        "duplicates_removed": 1,
        "records_rejected": 2,
        "records_written": 5,
        "summary_rows": 3,
    }
    assert metrics["elapsed_seconds"] >= 0

    # Both the summary file and the metrics file are written.
    saved = pd.read_csv(out / "mass_by_species_island.csv")
    pd.testing.assert_frame_equal(saved, EXPECTED_SUMMARY, check_dtype=False)
    assert json.loads((out / "run_metrics.json").read_text())["records_written"] == 5


def test_pipeline_full_sample(tmp_path):
    """The full data/penguins.csv run reproduces expected_output/ exactly."""
    out = tmp_path / "output"
    run_pipeline(REPO_ROOT / "data" / "penguins.csv", out)

    # Every output file must match the saved copy byte for byte.
    # (run_metrics.json is skipped: its elapsed time changes on each run.)
    for name in ("mass_by_species_island.csv", "penguins_clean.csv", "penguins_rejected.csv"):
        expected = (REPO_ROOT / "expected_output" / name).read_text()
        assert (out / name).read_text() == expected, f"{name} differs from expected_output/"
