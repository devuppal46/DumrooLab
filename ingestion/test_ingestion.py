"""Exercise the real DuckDB loader with temporary files using the supplied schema."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import duckdb

from .load import LoadError, SCHEMA, ingest
from .overview import render


class IngestionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.output = self.folder / "private"
        self.dbfile = self.output / "clinical.duckdb"
        self.pid = str(uuid4())
        self.patient = {"Id": self.pid, "FIRST": "NeverExport", "BIRTHDATE": "1990-01-01"}
        self.event = {"PATIENT": self.pid, "DATE": "2020-01-01T12:34:00Z", "VALUE": "6.2",
                      "CODE": "4548-4", "UNITS": "%", "TYPE": "numeric"}
        for name in SCHEMA:
            self.write(name)
        self.write("patients", self.patient)

    def write(self, name, *rows):
        with (self.folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(reversed(SCHEMA[name])))
            writer.writeheader()
            writer.writerows(rows)

    def query(self, sql):
        with duckdb.connect(str(self.dbfile), read_only=True) as db:
            return db.execute(sql).fetchall()

    def test_every_removed_row_has_a_reason(self):
        self.write("observations", self.event, self.event, dict(self.event, PATIENT=" "),
                   dict(self.event, PATIENT=str(uuid4())), dict(self.event, ENCOUNTER=str(uuid4())))
        with (self.folder / "observations.csv").open("a", encoding="utf-8") as f:
            f.write("short,row\n")
        summary = ingest(self.folder, self.output)
        self.assertIn(("observations.csv", 6, 2, 1, 3), summary)
        self.assertEqual(self.query("SELECT source_row, reason FROM audit ORDER BY source_row"), [
            (3, "exact_duplicate"), (4, "missing_patient_id"),
            (5, "unknown_patient"), (7, "wrong_column_count")])
        self.assertEqual(self.query("SELECT count(*) FROM observations JOIN patients USING(patient_key)"), [(2,)])

    def test_conflicting_patient_is_excluded_with_all_links(self):
        self.write("patients", self.patient, self.patient, dict(self.patient, BIRTHDATE="1991-01-01"))
        self.write("conditions", {"PATIENT": self.pid})
        summary = ingest(self.folder, self.output)
        self.assertIn(("patients.csv", 3, 0, 1, 2), summary)
        self.assertIn(("conditions.csv", 1, 0, 0, 1), summary)
        self.assertEqual(self.query("SELECT count(*) FROM audit WHERE reason='conflicting_patient_id'"), [(2,)])

    def test_stable_private_keys_and_clean_rebuild(self):
        self.write("observations", self.event, self.event)
        ingest(self.folder, self.output)
        first = self.query("SELECT patient_key FROM patients")
        self.assertNotEqual(first[0][0], self.pid)
        self.write("observations", self.event)
        ingest(self.folder, self.output)
        self.assertEqual(first, self.query("SELECT patient_key FROM observations"))
        self.assertEqual(self.query("SELECT count(*) FROM audit"), [(0,)])
        data = self.dbfile.read_bytes()
        for marker in (self.pid.encode(), b"NeverExport"):
            self.assertNotIn(marker, data)

    def test_invalid_last_file_preserves_previous_database(self):
        ingest(self.folder, self.output)
        before = self.dbfile.read_bytes()
        (self.folder / "observations.csv").write_text(self.pid, encoding="utf-8")
        with self.assertRaisesRegex(LoadError, "observations.csv") as caught:
            ingest(self.folder, self.output)
        self.assertNotIn(self.pid, str(caught.exception))
        self.assertEqual(before, self.dbfile.read_bytes())

    def test_missing_key_prevents_relinking_existing_database(self):
        ingest(self.folder, self.output)
        before = self.dbfile.read_bytes()
        key = self.output / "link.key"
        key.unlink()
        with self.assertRaisesRegex(LoadError, "Missing private linkage key"):
            ingest(self.folder, self.output)
        self.assertFalse(key.exists())
        self.assertEqual(before, self.dbfile.read_bytes())

    def test_different_valid_length_key_cannot_relink_patients(self):
        ingest(self.folder, self.output)
        before = self.dbfile.read_bytes()
        (self.output / "link.key").write_bytes(uuid4().bytes + uuid4().bytes)
        with self.assertRaisesRegex(LoadError, "linkage key changed"):
            ingest(self.folder, self.output)
        self.assertEqual(self.dbfile.read_bytes(), before)

    def test_overview_shows_schema_without_patient_values(self):
        self.write("observations", self.event, self.event)
        ingest(self.folder, self.output)
        pseudonym = self.query("SELECT patient_key FROM patients")[0][0]
        page = render(self.dbfile)
        self.assertEqual(page.count("<details>"), 6)
        self.assertIn("Exact duplicate (1)", page)
        self.assertIn("BIRTHDATE", page)
        for marker in (self.pid, pseudonym, self.patient["BIRTHDATE"], self.event["DATE"]):
            self.assertNotIn(marker, page)
