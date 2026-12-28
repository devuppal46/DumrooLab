"""Operator-only checks of the private database and source linkage."""

import csv
from pathlib import Path

import duckdb

from normalization.normalize import DATABASE
from ingestion.load import FIELDS
from profiling.data_profiling import SCHEMA
from .pseudonymization import PatientPseudonymizer


APPROVED_COLUMNS = {
    "patients": "source_row patient_key birthdate deathdate",
    "conditions": "source_row patient_key start_date stop_date code",
    "medications": "source_row patient_key start_date stop_date code generic_name",
    "medication_ingredients": "source_row patient_key start_date stop_date code ingredient",
    "observations": "source_row patient_key observation_date code result_type numeric_value text_value units",
}


def source_links_match(db, data_dir, pseudonyms):
    """Compare every staged link with its CSV record, including gaps for removals."""
    keys = {}
    for name in FIELDS:
        filename = name + ".csv"
        rows = db.execute(f"""
            SELECT source_row, patient_key FROM main.{name}
            UNION ALL SELECT source_row, NULL FROM main.audit WHERE source_file = ?
            ORDER BY source_row
        """, [filename])
        with (Path(data_dir) / filename).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, [])
            if sorted(header) != sorted(SCHEMA[name]):
                return False
            index = header.index("Id" if name == "patients" else "PATIENT")
            expected_row = 2
            for batch in iter(lambda: rows.fetchmany(8192), []):
                for number, key in batch:
                    row = next(reader, None)
                    if row is None or number != expected_row:
                        return False
                    expected_row += 1
                    if key is None:  # Ingestion audit entry
                        continue
                    if len(row) != len(header) or not row[index].strip():
                        return False
                    pid = row[index].strip()
                    if name == "patients":
                        if pid in keys:
                            return False
                        keys[pid] = pseudonyms.patient_key(pid)
                    if keys.get(pid) != key:
                        return False
            if next(reader, None) is not None:
                return False
    return bool(keys) and len(set(keys.values())) == len(keys)


def verify(data_dir, database=DATABASE):
    """Return boolean checks only. Never print a mismatching ID or row."""
    pseudonyms = PatientPseudonymizer(Path(database).with_name("link.key"), allow_create=False)
    with duckdb.connect(str(database), read_only=True) as db:
        schema_ok = all(
            {r[0] for r in db.execute(f"DESCRIBE clean.{name}").fetchall()} == set(fields.split())
            for name, fields in APPROVED_COLUMNS.items()
        )
        linked = source_links_match(db, data_dir, pseudonyms)
        for name, fields in FIELDS.items():
            staged = {r[0] for r in db.execute(f"DESCRIBE main.{name}").fetchall()}
            schema_ok &= staged == {"source_row", "patient_key", *fields}
            if db.execute(f"""SELECT 1 FROM clean.{name} c
                ANTI JOIN main.{name} s USING (source_row, patient_key) LIMIT 1""").fetchone():
                linked = False
        no_orphans = all(
            not db.execute(f"""SELECT 1 FROM clean.{name}
                ANTI JOIN clean.patients USING (patient_key) LIMIT 1""").fetchone()
            for name in APPROVED_COLUMNS if name != "patients"
        )
    return {"approved clinical columns": schema_ok, "stable patient linkage": linked,
            "no orphan records": no_orphans}
