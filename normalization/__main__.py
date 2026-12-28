"""Normalize the existing private staging database."""

import sys

import duckdb

from .normalize import normalize


def main():
    try:
        summary, counts = normalize()
    except FileNotFoundError:
        sys.exit("No staging database. Run ingestion first.")
    except (ValueError, duckdb.Error, OSError):
        sys.exit("Normalization failed. Check the staging schema, database locks and normalization rules.")
    print(f"{'Source':<20} {'Staged':>12} {'Retained':>12} {'Rejected':>12} {'Corrected':>12}")
    for name, *values in summary:
        print(f"{name:<20}", *(f"{n:>12,}" for n in values))
    print("\nRule counts (one row may satisfy several rules)")
    for name, rule, count in counts:
        print(f"{name:<20} {rule:<30} {count:>12,}")


if __name__ == "__main__":
    main()
