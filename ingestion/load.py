"""Load the clinical fields required for later cleaning into private DuckDB tables."""

import csv
import os
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from privacy.pseudonymization import LinkageError, PatientPseudonymizer
from profiling.data_profiling import SCHEMA


PRIVATE = Path(__file__).resolve().parent / ".private"
# Compare the entire source row for duplicates before selecting these columns.
FIELDS = {
    "patients": ("BIRTHDATE", "DEATHDATE"),
    "conditions": ("START", "STOP", "CODE", "DESCRIPTION"),
    "medications": ("START", "STOP", "CODE", "DESCRIPTION", "REASONCODE", "REASONDESCRIPTION"),
    "observations": ("DATE", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"),
}


class LoadError(Exception):
    """Safe to display. No raw field values, local paths or database messages."""


def create_tables(db):
    db.execute("""CREATE TABLE audit (
        source_file VARCHAR, source_row BIGINT, reason VARCHAR NOT NULL,
        PRIMARY KEY (source_file, source_row))""")
    db.execute("""CREATE TABLE summary (
        source_file VARCHAR PRIMARY KEY, input_rows BIGINT, retained BIGINT,
        duplicates BIGINT, rejected BIGINT,
        CHECK (input_rows = retained + duplicates + rejected))""")
    for name, fields in FIELDS.items():
        columns = ", ".join(f'"{col}" VARCHAR' for col in fields)
        key = "PRIMARY KEY" if name == "patients" else "NOT NULL"
        db.execute(f"CREATE TABLE {name} (source_row BIGINT, patient_key VARCHAR {key}, {columns})")


class Batch:
    """Send columns to DuckDB in batches instead of inserting one record at a time."""

    def __init__(self, db, table):
        self.db = db
        self.table = table
        self.rows = []

    def add(self, *row):
        self.rows.append(row)
        if len(self.rows) >= 8192:
            self.flush()

    def flush(self):
        if self.rows:
            columns = [list(col) for col in zip(*self.rows)]
            values = ", ".join(["unnest(?)"] * len(columns))
            self.db.execute(f"INSERT INTO {self.table} SELECT {values}", columns)
            self.rows.clear()


def load_file(db, folder, name, patients, pseudonymizer):
    filename = name + ".csv"
    audit = Batch(db, "audit")
    accepted = Batch(db, name)
    candidates = defaultdict(list)
    seen = set()
    total = 0
    try:
        with (folder / filename).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, [])
            if sorted(header) != sorted(SCHEMA[name]):
                raise LoadError(f"Invalid header in {filename}.")
            id_index = header.index("Id" if name == "patients" else "PATIENT")
            positions = [header.index(field) for field in FIELDS[name]]
            for total, fields in enumerate(reader, start=1):
                # Logical CSV record number, including the header as record 1.
                number = total + 1
                if len(fields) != len(header):
                    audit.add(filename, number, "wrong_column_count")
                    continue
                # Match profiling exactly, before any trimming, date or unit change.
                raw = repr(fields)
                if raw in seen:
                    audit.add(filename, number, "exact_duplicate")
                    continue
                seen.add(raw)
                pid = fields[id_index].strip()
                if not pid:
                    audit.add(filename, number, "missing_patient_id")
                    continue
                values = tuple(fields[i] for i in positions)
                if name == "patients":
                    candidates[pid].append((number, values))
                elif pid not in patients:
                    audit.add(filename, number, "unknown_patient")
                else:
                    accepted.add(number, patients[pid], *values)
    except (OSError, UnicodeError, csv.Error) as exc:
        raise LoadError(f"Cannot safely read {filename}. Check file, encoding and CSV syntax.") from exc

    # Avoid choosing a patient based on file order when a key has conflicting rows.
    for pid, entries in candidates.items():
        if len(entries) > 1:
            for number, _ in entries:
                audit.add(filename, number, "conflicting_patient_id")
            continue
        number, values = entries[0]
        patients[pid] = pseudonymizer.patient_key(pid)
        accepted.add(number, patients[pid], *values)
    accepted.flush()
    audit.flush()
    reconcile(db, name, total)


def reconcile(db, name, total):
    filename = name + ".csv"
    retained = db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
    duplicates, rejected = db.execute("""
        SELECT count(*) FILTER (WHERE reason = 'exact_duplicate'),
               count(*) FILTER (WHERE reason <> 'exact_duplicate')
        FROM audit WHERE source_file = ?
    """, [filename]).fetchone()
    if total != retained + duplicates + rejected:
        raise LoadError(f"Row counts do not reconcile for {filename}.")
    if name != "patients" and db.execute(
        f"SELECT 1 FROM {name} ANTI JOIN patients USING (patient_key) LIMIT 1"
    ).fetchone():
        raise LoadError(f"Unlinked record in {filename}.")
    db.execute("INSERT INTO summary VALUES (?, ?, ?, ?, ?)",
               [filename, total, retained, duplicates, rejected])


def ingest(folder, directory=PRIVATE):
    """Build and verify a new database before replacing the last successful run."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = directory / "clinical.duckdb"
    try:
        pseudonymizer = PatientPseudonymizer(directory / "link.key", allow_create=not dest.exists())
    except LinkageError as exc:
        raise LoadError(str(exc)) from exc
    tag = pseudonymizer.linkage_tag()
    if dest.exists():
        with duckdb.connect(str(dest), read_only=True) as previous:
            # Databases built before this check acquire a tag on the next rebuild.
            if previous.execute("""SELECT 1 FROM information_schema.tables
                    WHERE table_schema='main' AND table_name='linkage'""").fetchone():
                if previous.execute("SELECT tag FROM main.linkage").fetchall() != [(tag,)]:
                    raise LoadError("Private linkage key changed. Restore it before rebuilding.")
    patients = {}
    with TemporaryDirectory(dir=directory) as tmp:
        staging = Path(tmp) / dest.name
        with duckdb.connect(str(staging)) as db:
            db.execute("BEGIN TRANSACTION")
            create_tables(db)
            db.execute("CREATE TABLE linkage (tag BLOB NOT NULL)")
            db.execute("INSERT INTO linkage VALUES (?)", [tag])
            for name in FIELDS:
                load_file(db, folder, name, patients, pseudonymizer)
            results = db.execute("SELECT * FROM summary ORDER BY source_file").fetchall()
            db.commit()
        os.replace(staging, dest)
    return results
