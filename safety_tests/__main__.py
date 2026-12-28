"""Run the demonstration safety suite and write aggregate reports."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .runner import run_suite


def save_reports(report, folder):
    lines = [
        "# Clinical pipeline safety checks", "",
        f"**{report['passed']} of {report['total']} checks passed.**", "",
        "The first three checks compare the supplied dataset with a shuffled copy. "
        "The remaining checks use isolated synthetic controls.", "",
        "| Scenario | Expected | Observed | Result |",
        "| --- | --- | --- | --- |",
    ]
    for row in report["checks"]:
        status = "PASS" if row["passed"] else "FAIL"
        lines.append(f"| {row['test']} | {row['expected']} | {row['observed']} | {status} |")
    lines += [
        "", "## How to read these results", "",
        "- Each bad row was injected in a separate run. A pass requires the correct audit entry, "
        "removal of that row and preservation of all ten eligible controls.",
        "- Group sizes are known from the synthetic test design. The API returns the same refusal "
        "for both suppressed groups.",
        "- Requests run through FastAPI in-process. These checks cover individual requests. "
        "Protection against inference across multiple requests is documented in the root README.",
    ]
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("coherent-clinical-data-csv"))
    args = parser.parse_args()
    try:
        report = asyncio.run(run_suite(args.data_dir, progress=lambda message: print(message, flush=True)))
    except Exception:
        # A failed run must not leave a previous passing result looking current.
        report = {"passed": 0, "total": 1, "checks": [{
            "test": "Safety suite execution", "passed": False,
            "expected": "Complete run", "observed": "Run aborted. Check input files and local setup.",
        }]}
    save_reports(report, Path(__file__).resolve().parent)
    for item in report["checks"]:
        print("PASS" if item["passed"] else "FAIL", item["test"], "-", item["observed"])
    print(f"{report['passed']}/{report['total']} checks passed")
    if report["passed"] != report["total"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
