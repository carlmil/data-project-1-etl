"""Load stage: write the transformed data and run metrics to the output folder."""

import json
from pathlib import Path

from etl_pipeline.transform import TransformResult

CLEAN_FILE = "penguins_clean.csv"
REJECTED_FILE = "penguins_rejected.csv"
SUMMARY_FILE = "mass_by_species_island.csv"
METRICS_FILE = "run_metrics.json"


def load(result: TransformResult, output_dir: str | Path) -> dict[str, Path]:
    """Save the outputs of :func:`etl_pipeline.transform.transform` as CSV files.

    Creates ``output_dir`` if needed and writes the summary, the cleaned rows
    and the rejected rows. Returns the path of each file written, keyed by
    ``"summary"``, ``"clean"`` and ``"rejected"``.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    paths = {
        "summary": out / SUMMARY_FILE,
        "clean": out / CLEAN_FILE,
        "rejected": out / REJECTED_FILE,
    }
    result.summary.to_csv(paths["summary"], index=False, float_format="%.3f")
    result.clean.to_csv(paths["clean"], index=False)
    result.rejected.to_csv(paths["rejected"], index=False)
    return paths


def save_metrics(metrics: dict, output_dir: str | Path) -> Path:
    """Write the run metrics as ``run_metrics.json`` in ``output_dir``."""
    path = Path(output_dir) / METRICS_FILE
    path.write_text(json.dumps(metrics, indent=2) + "\n")
    return path
