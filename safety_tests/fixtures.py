"""Prepare private test inputs. All writes target disposable directories."""

import csv
import random
import shutil
from itertools import islice
from uuid import uuid4

from profiling.data_profiling import SCHEMA


def shuffled_copy(source, destination):
    """Shuffle within bounded blocks and append a real prescription and lab twice."""
    rng = random.Random(42)
    destination.mkdir()
    for table in SCHEMA:
        original = source / f"{table}.csv"
        target = destination / original.name
        if table in ("patients", "conditions"):
            shutil.copyfile(original, target)
            continue
        with original.open(encoding="utf-8-sig", newline="") as src, target.open(
            "w", encoding="utf-8", newline=""
        ) as out:
            reader, writer = csv.reader(src, strict=True), csv.writer(out)
            header = next(reader)
            writer.writerow(header)
            code_index = header.index("CODE")
            wanted = "860975" if table == "medications" else "4548-4"
            example = fallback = None
            while block := list(islice(reader, 4096)):
                if example is None:
                    for row in block:
                        if len(row) != len(header):
                            continue
                        fallback = fallback or row
                        if row[code_index].strip() == wanted:
                            example = row
                            break
                rng.shuffle(block)
                writer.writerows(block)
            example = example or fallback
            if example is None:
                raise ValueError("Duplicate test requires a prescription and an observation.")
            writer.writerows([example, example])


def controlled_csvs(folder, fault=None):
    """Ten eligible synthetic controls, nine above 6.0 and none above 7.0."""
    folder.mkdir()
    rows = {name: [] for name in SCHEMA}
    for i in range(10):
        pid = str(uuid4())
        rows["patients"].append({"Id": pid, "BIRTHDATE": "1980-01-01"})
        rows["conditions"].append({"PATIENT": pid, "START": "2021-01-01",
                                   "CODE": "44054006", "DESCRIPTION": "Diabetes"})
        rows["medications"].append({"PATIENT": pid, "START": "2020-01-01",
                                    "CODE": "860975", "DESCRIPTION": "Metformin"})
        rows["observations"].append({
            "PATIENT": pid, "DATE": "2020-01-02", "CODE": "4548-4", "TYPE": "numeric",
            "DESCRIPTION": "Hemoglobin A1c", "VALUE": "6.1" if i < 9 else "5.8", "UNITS": "%"})
    if fault:
        changes = {
            "wrong_unit": {"UNITS": "mg/dL"},
            "bad_date": {"DATE": "2021-02-29"},
            "unknown_patient": {"PATIENT": str(uuid4())},
        }
        rows["observations"].append(rows["observations"][0] | changes[fault])
    for table, records in rows.items():
        with (folder / f"{table}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SCHEMA[table])
            writer.writeheader()
            writer.writerows(records)
    # Return the CSV record number of the final observation, including the header.
    return len(rows["observations"]) + 1
