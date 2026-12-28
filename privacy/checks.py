"""Operator-only checks of the private database and source linkage."""

import csv
from pathlib import Path

import duckdb

from normalization.normalize import DATABASE
from .pseudonymization import PatientPseudonymizer


APPROVED_COLUMNS = {
    "patients": "source_row patient_key birthdate deathdate",
    "conditions": "source_row patient_key start_date stop_date code",
    "medications": "source_row patient_key start_date stop_date code generic_name",
    "medication_ingredients": "source_row patient_key start_date stop_date code ingredient",
    "observations": "source_row patient_key observation_date code result_type numeric_value text_value units",
}


def verify(data_dir, database=DATABASE):
    """Return boolean checks only. Never print a mismatching ID or row."""
    pseudonyms = PatientPseudonymizer(Path(database).with_name("link.key"), allow_create=False)
    with duckdb.connect(str(database), read_only=True) as db:
        schema_ok = all(
            {r[0] for r in db.execute(f"DESCRIBE clean.{name}").fetchall()} == set(fields.split())
            for name, fields in APPROVED_COLUMNS.items()
        )
        expected = dict(db.execute("SELECT source_row, patient_key FROM main.patients").fetchall())
        linked = bool(expected) and len(set(expected.values())) == len(expected)
        with (Path(data_dir) / "patients.csv").open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            id_index = next(reader, []).index("Id")
            for number, row in enumerate(reader, 2):
                if number in expected:
                    linked &= expected.pop(number) == pseudonyms.patient_key(row[id_index])
        linked &= not expected
        for name in ("patients", "conditions", "medications", "observations"):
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
