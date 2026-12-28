"""Check the local database without printing patient data."""

import argparse
import csv
import sys
from pathlib import Path

import duckdb

from .checks import verify
from .pseudonymization import LinkageError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("coherent-clinical-data-csv"))
    args = parser.parse_args()
    try:
        checks = verify(args.data_dir)
    except (OSError, ValueError, IndexError, csv.Error, duckdb.Error, LinkageError):
        sys.exit("Privacy verification failed. Check the input folder, database and linkage key.")
    for label, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {label}")
    if not all(checks.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
