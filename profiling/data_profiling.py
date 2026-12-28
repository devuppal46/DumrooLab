"""Read-only aggregate profiling for the four Coherent CSV files. Python 3.11+."""

import argparse
import csv
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path


PROFILE_DIR = Path(__file__).resolve().parent
SCHEMA = {
    "patients": (
        "Id BIRTHDATE DEATHDATE SSN DRIVERS PASSPORT PREFIX FIRST LAST SUFFIX "
        "MAIDEN MARITAL RACE ETHNICITY GENDER BIRTHPLACE ADDRESS CITY STATE COUNTY "
        "ZIP LAT LON HEALTHCARE_EXPENSES HEALTHCARE_COVERAGE"
    ).split(),
    "conditions": "START STOP PATIENT ENCOUNTER CODE DESCRIPTION".split(),
    "medications": (
        "START STOP PATIENT PAYER ENCOUNTER CODE DESCRIPTION BASE_COST PAYER_COVERAGE "
        "DISPENSES TOTALCOST REASONCODE REASONDESCRIPTION"
    ).split(),
    "observations": "DATE PATIENT ENCOUNTER CODE DESCRIPTION VALUE UNITS TYPE".split(),
}
DATES = {
    "patients": ("BIRTHDATE", "DEATHDATE"),
    "conditions": ("START", "STOP"),
    "medications": ("START", "STOP"),
    "observations": ("DATE",),
}
# Only known clinical labels may appear verbatim in a report. Never echo CSV text.
DISPLAY_CODES = {"33914-3", "10834-0", "6768-6", "1742-6", "1920-8", "4548-4"}
DISPLAY_UNITS = {"mL/min/{1.73_m2}", "mL/min", "g/L", "g/dL", "U/L", "[iU]/L", "%"}
# These grammars also run in DuckDB during normalization. Calendar validity and
# finite numeric range are checked separately after matching the syntax.
ISO = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ](?:[01][0-9]|2[0-3]):[0-5][0-9]"
    r"(?::[0-5][0-9](?:\.[0-9]+)?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):?[0-5][0-9])?)?"
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def date_kind(value):
    if not value:
        return "blank"
    if ISO.fullmatch(value):
        try:
            if len(value) == 10:
                date.fromisoformat(value)
                return "date"
            stamp = datetime.fromisoformat(value)
            return "zoned" if stamp.tzinfo else "local"
        except ValueError:
            pass
    return "invalid"


def inspect_lab(row, counts, units):
    code, unit = row["CODE"], row["UNITS"]
    kind = row["TYPE"].lower()
    numeric = kind == "numeric"
    valid = False
    counts[kind if kind in ("numeric", "text") else "other"] += 1
    if numeric:
        if not unit:
            counts["missing_numeric_unit"] += 1
        elif code:
            units[code][unit] += 1
        if NUMBER.fullmatch(row["VALUE"]):
            valid = math.isfinite(float(row["VALUE"]))
        if not valid:
            counts["invalid_number"] += 1
    elif kind == "text" and not unit:
        counts["unitless_text"] += 1
    if code == "4548-4":
        counts["a1c"] += 1
        if unit != "%" or not valid:
            counts["bad_a1c"] += 1


def scan(folder, name, patients):
    counts, missing = Counter(), Counter()
    dates = {key: Counter() for key in DATES[name]}
    drugs, units = defaultdict(set), defaultdict(Counter)
    metformin_codes = set()
    seen = set()
    with (folder / f"{name}.csv").open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if sorted(header) != sorted(SCHEMA[name]):
            raise ValueError("Unexpected schema")
        for fields in reader:
            counts["rows"] += 1
            if len(fields) != len(header):
                counts["wrong_width"] += 1
                continue
            # A single string preserves field boundaries and whitespace at lower
            # memory cost than retaining millions of lists of individual strings.
            key = repr(fields)
            if key in seen:
                counts["duplicates"] += 1
            else:
                seen.add(key)
            row = dict(zip(header, map(str.strip, fields)))
            missing.update(k for k, v in row.items() if not v)
            for col, totals in dates.items():
                totals[date_kind(row[col])] += 1

            if name == "patients":
                pid = row["Id"]
                if pid:
                    counts["reused_id"] += pid in patients
                    patients.add(pid)
            elif row["PATIENT"] and row["PATIENT"] not in patients:
                counts["unknown_patient"] += 1

            if name == "medications":
                code, label = row["CODE"], row["DESCRIPTION"].casefold()
                if code and label:
                    drugs[code].add(label)
                by_name = bool(re.search(r"\bmetformin\b", label))
                by_code = code == "860975"
                counts["metformin_name"] += by_name
                counts["metformin_code"] += by_code
                counts["discordant"] += by_name != by_code
                if by_name and code:
                    metformin_codes.add(code)
            elif name == "observations":
                inspect_lab(row, counts, units)

    counts["metformin_codes"] = len(metformin_codes)
    counts["drug_codes"] = len(drugs)
    counts["drug_names"] = len({label for names in drugs.values() for label in names})
    counts["multiple_names"] = sum(len(names) > 1 for names in drugs.values())
    return counts, missing, dates, units


def profile(folder):
    patients = set()
    results = {}
    for name in SCHEMA:
        try:
            results[name] = scan(folder, name, patients)
        except (OSError, ValueError, csv.Error):
            raise ValueError(f"Cannot read {name}.csv. Check file, header, encoding and CSV syntax.") from None

    lines = [
        "# Clinical data quality report",
        "",
        "Internal profiling of the four source files. Counts describe raw records, including repeats.",
        "No records were changed. These are quality checks, not patient query results.",
        "",
        "## File integrity",
        "",
        "| File | Rows | Columns | Wrong width | Exact repeats | Blank key | Unknown patient |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, (c, blanks, _, _) in results.items():
        key = "Id" if name == "patients" else "PATIENT"
        unknown = "n/a" if name == "patients" else f"{c['unknown_patient']:,}"
        lines.append(f"| {name}.csv | {c['rows']:,} | {len(SCHEMA[name])} | {c['wrong_width']:,} "
                     f"| {c['duplicates']:,} | {blanks[key]:,} | {unknown} |")
    lines += [
        "",
        f"Repeated nonblank patient keys beyond the first occurrence: {results['patients'][0]['reused_id']:,}.",
        "Exact repeats compare every parsed field before trimming. Rows of the wrong width are counted only in file totals and wrong width.",
        "",
        "## Blank fields",
        "",
        "Empty and whitespace-only cells are blank. Omitted columns have no blanks.",
        "",
    ]
    for name, (_, blanks, _, _) in results.items():
        summary = ", ".join(f"{k} ({blanks[k]:,})" for k in SCHEMA[name] if blanks[k])
        lines.append(f"- **{name}** — {summary or 'none'}")
    lines += [
        "",
        "## Calendar fields",
        "",
        "| Field | Date | Timestamp with zone | Timestamp without zone | Blank | Invalid or unsupported |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, (_, _, dates, _) in results.items():
        for col, d in dates.items():
            lines.append(f"| {name}.{col} | {d['date']:,} | {d['zoned']:,} | {d['local']:,} "
                         f"| {d['blank']:,} | {d['invalid']:,} |")

    med = results["medications"][0]
    lab, _, _, units = results["observations"]
    mixed = {code: u for code, u in units.items() if len(u) > 1}
    lines += [
        "",
        "## Drug mapping",
        "",
        f"- {med['drug_codes']:,} distinct codes and {med['drug_names']:,} case-insensitive descriptions in complete pairs.",
        f"- Codes with multiple descriptions: {med['multiple_names']:,}.",
        f"- Rows mentioning metformin: {med['metformin_name']:,}. Distinct nonblank codes: {med['metformin_codes']:,}.",
        f"- {med['metformin_code']:,} rows carry RxNorm 860975. The two checks disagree on {med['discordant']:,} rows.",
        "",
        "## Lab values and units",
        "",
        f"- {lab['numeric']:,} numeric, {lab['text']:,} text and {lab['other']:,} other or missing result types.",
        f"- {lab['invalid_number']:,} numeric values are blank, nonfinite or unparseable.",
        f"- {lab['missing_numeric_unit']:,} numeric and {lab['unitless_text']:,} text observations lack units.",
        f"- {lab['a1c']:,} HbA1c rows (LOINC 4548-4). Of these, {lab['bad_a1c']:,} lack a valid numeric percentage.",
        f"- {len(mixed):,} numeric lab codes use multiple nonblank units. Review compatibility before conversion.",
    ]
    for code in sorted(mixed.keys() & DISPLAY_CODES):
        parts = [f"`{u}` ({n:,})" for u, n in sorted(mixed[code].items()) if u in DISPLAY_UNITS]
        if len(parts) != len(mixed[code]):
            parts.append("additional unit labels withheld")
        lines.append(f"  - LOINC {code} — " + ", ".join(parts))
    if mixed.keys() - DISPLAY_CODES:
        lines.append("  - Additional code labels withheld. Only predefined clinical labels are printed.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=PROFILE_DIR.parent / "coherent-clinical-data-csv")
    parser.add_argument(
        "--report", type=Path, nargs="?", const=PROFILE_DIR / "data_quality_report.md",
        help="Write profiling/data_quality_report.md or supply a custom Markdown path",
    )
    args = parser.parse_args()
    if args.report and args.report.suffix.lower() != ".md":
        parser.error("Report must be a Markdown (.md) file.")
    try:
        report = profile(args.data_dir)
        if args.report:
            args.report.write_text(report, encoding="utf-8")
        else:
            print(report, end="")
    except ValueError as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Could not write report.")


if __name__ == "__main__":
    main()
