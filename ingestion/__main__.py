"""Run with python -m ingestion --data-dir <folder> from the project root."""

import argparse
import sys
from pathlib import Path

from .load import LoadError, ingest


def main():
    parser = argparse.ArgumentParser(description="Load clinical CSVs into private DuckDB staging.")
    parser.add_argument("--data-dir", type=Path, default=Path("coherent-clinical-data-csv"))
    args = parser.parse_args()
    try:
        rows = ingest(args.data_dir)
    except LoadError as exc:
        sys.exit(str(exc))
    except Exception:
        # Backend errors can include paths or source values.
        sys.exit("Ingestion failed. Check DuckDB, file permissions, storage and database locks.")
    print("Private database: ingestion/.private/clinical.duckdb")
    print(f"{'Source':<20} {'Input':>12} {'Retained':>12} {'Duplicates':>12} {'Rejected':>12}")
    for name, total, retained, duplicate, rejected in rows:
        print(f"{name:<20} {total:>12,} {retained:>12,} {duplicate:>12,} {rejected:>12,}")


if __name__ == "__main__":
    main()
