"""Run the clinical pipeline from one synthetic CSV folder."""

import argparse
import json
import sys
from pathlib import Path

from ingestion.load import PRIVATE, LoadError, ingest
from normalization.normalize import normalize
from privacy.access import CountService
from privacy.checks import verify
from research.cohort import CHALLENGE


def run(folder, directory=PRIVATE):
    database = directory / "clinical.duckdb"
    intake = ingest(folder, directory)
    summary, rules = normalize(database)
    if not all(verify(folder, database).values()):
        raise ValueError("Privacy verification failed")
    result = CountService(database).count(CHALLENGE)
    if result["status"] not in {"ok", "suppressed"}:
        raise ValueError("Query failed")
    for name, total, _, duplicates, rejected in intake:
        print(f"{name}  input={total}  duplicates={duplicates}  rejected={rejected}", file=sys.stderr)
    for name, _, retained, rejected, corrected in summary:
        print(f"{name}  clean={retained}  excluded={rejected}  corrected={corrected}", file=sys.stderr)
    for name, rule, affected in rules:
        if affected:
            print(f"{name}  {rule}={affected}", file=sys.stderr)
    print("Privacy checks passed", file=sys.stderr)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.data_dir)))
    except LoadError as exc:
        sys.exit(str(exc))
    except Exception:
        # Backend exceptions may include private paths, identifiers or field values.
        sys.exit("Pipeline failed. Check the source files, database lock, key and individual stages.")
