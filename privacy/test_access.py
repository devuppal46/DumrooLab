"""Use the actual pipeline with controlled cohorts at the reporting threshold."""

import csv
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import duckdb

from ingestion.load import ingest
from normalization.normalize import normalize
from profiling.data_profiling import SCHEMA
from .access import CountService
from .checks import verify


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.database = cls.folder / "private" / "clinical.duckdb"
        rows = {name: [] for name in SCHEMA}
        for i in range(10):
            pid = str(uuid4())
            rows["patients"].append({"Id": pid, "FIRST": "SecretName", "BIRTHDATE": "1980-01-01"})
            event = {"PATIENT": pid, "START": "2020-01-01"}
            if i < 9:
                # Each of nine patients has two encounters. Row count must not decide release.
                for _ in range(2):
                    rows["conditions"].append(dict(event, CODE="44054006", ENCOUNTER=str(uuid4())))
            rows["medications"].append(dict(event, CODE="860975", DESCRIPTION="Metformin"))
            rows["observations"].append({
                "PATIENT": pid, "DATE": "2020-01-02", "CODE": "4548-4", "TYPE": "numeric",
                "VALUE": "6.2", "UNITS": "%"})
        for name, records in rows.items():
            with (cls.folder / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=SCHEMA[name])
                writer.writeheader()
                writer.writerows(records)
        ingest(cls.folder, cls.database.parent)
        normalize(cls.database)
        cls.service = CountService(cls.database)

    def test_zero_and_nine_indistinguishable_ten_allowed(self):
        blocked = {"status": "suppressed"}
        self.assertEqual(self.service.count({"diagnosis": "000000"}), blocked)
        self.assertEqual(self.service.count({"diagnosis": "44054006"}), blocked)
        filters = {"ingredient": "Metformin", "lab_code": "4548-4", "lab_above": 5.7}
        self.assertEqual(self.service.count(filters), {"status": "ok", "count": 10})
        self.assertEqual(self.service.count(dict(filters, diagnosis="44054006")), blocked)
        self.assertEqual(self.service.count(dict(filters, lab_above=6.2)), blocked)

    def test_rejects_unapproved_requests_without_echoing_input(self):
        for request in [
            None, {}, {"patient_key": "SecretName"}, {"source_row": 2}, {"birthdate": "1980-01-01"},
            {"sql": "SELECT * FROM clean.patients"}, {"ingredient": "metformin", "fields": ["text_value"]},
            {"lab_code": "4548-4"}, {"lab_above": 5.7}, {"lab_code": "4548-4", "lab_above": True},
            {"lab_code": "4548-4", "lab_above": float("nan")}, {"diagnosis": "SecretName"},
        ]:
            self.assertEqual(self.service.count(request), {"status": "invalid_request"})

    def test_database_errors_are_generic(self):
        missing = self.folder / "SecretName.duckdb"
        self.assertEqual(CountService(missing).count({"ingredient": "metformin"}),
                         {"status": "unavailable"})
        self.assertFalse(missing.exists())

    def test_wrong_known_patient_in_both_layers_is_detected(self):
        copy = self.database.with_name("swapped.duckdb")
        shutil.copyfile(self.database, copy)
        with duckdb.connect(str(copy)) as db:
            for layer in ("main", "clean"):
                db.execute(f"""UPDATE {layer}.observations
                    SET patient_key = (SELECT patient_key FROM main.patients WHERE source_row=3)
                    WHERE source_row=2""")
            db.execute("ALTER TABLE main.conditions ADD COLUMN encounter VARCHAR")
        checks = verify(self.folder, copy)
        self.assertTrue(checks["no orphan records"])
        self.assertFalse(checks["stable patient linkage"])
        self.assertFalse(checks["approved clinical columns"])

    def test_checks_detect_changed_key_and_unexpected_columns(self):
        self.assertTrue(all(verify(self.folder, self.database).values()))
        with duckdb.connect(str(self.database)) as db:
            db.execute("ALTER TABLE clean.patients ADD COLUMN address VARCHAR")
            db.execute("UPDATE clean.conditions SET patient_key='unlinked'")
        self.addCleanup(normalize, self.database)
        checks = verify(self.folder, self.database)
        self.assertFalse(any(checks.values()))
