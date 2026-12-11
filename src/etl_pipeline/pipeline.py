"""Run the complete ETL pipeline: extract -> transform -> load."""

import argparse
import time
from pathlib import Path

from etl_pipeline.extract import extract
from etl_pipeline.load import load, save_metrics
from etl_pipeline.transform import transform

DEFAULT_INPUT = Path("data/penguins.csv")
DEFAULT_OUTPUT = Path("output")


def run_pipeline(input_path: str | Path, output_dir: str | Path) -> dict:
    """Extract ``input_path``, transform it, load results into ``output_dir``.

    Returns the run metrics, which are also saved as ``run_metrics.json``:
    records read, duplicates removed, records rejected, records written,
    summary rows and elapsed seconds.
    """
    start = time.perf_counter()

    raw = extract(input_path)
    result = transform(raw)
    load(result, output_dir)

    metrics = {
        "input_file": str(input_path),
        "records_read": len(raw),
        "duplicates_removed": result.duplicates_removed,
        "records_rejected": len(result.rejected),
        "records_written": len(result.clean),
        "summary_rows": len(result.summary),
    }
    metrics["elapsed_seconds"] = round(time.perf_counter() - start, 4)
    save_metrics(metrics, output_dir)
    return metrics


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="Clean Palmer Penguins data and summarize body mass by species and island."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help=f"input CSV (default: {DEFAULT_INPUT})")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help=f"output folder (default: {DEFAULT_OUTPUT})")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: run the pipeline and print the metrics."""
    args = parse_args(argv)
    metrics = run_pipeline(args.input, args.output)

    print(f"Read {metrics['records_read']} records from {args.input}")
    print(f"Removed {metrics['duplicates_removed']} duplicate(s)")
    print(f"Rejected {metrics['records_rejected']} record(s) (see {args.output}/penguins_rejected.csv)")
    print(f"Wrote {metrics['records_written']} clean records and {metrics['summary_rows']} summary rows to {args.output}/")
    print(f"Elapsed: {metrics['elapsed_seconds']} s")


if __name__ == "__main__":
    main()
