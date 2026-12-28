"""Integration checks against an isolated database using the ingestion schema."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import duckdb

from ingestion.load import create_tables
from ingestion.overview import render
from .normalize import normalize
from .rules import generic_name


class NormalizationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.duckdb"
        self.key = uuid4().hex
        with duckdb.connect(str(self.path)) as db:
            create_tables(db)
            db.execute("INSERT INTO patients VALUES (2, ?, '2000-02-29', '')", [self.key])

    def query(self, sql):
        with duckdb.connect(str(self.path), read_only=True) as db:
            return db.execute(sql).fetchall()

    def labs(self, rows):
        with duckdb.connect(str(self.path)) as db:
            db.executemany("INSERT INTO observations VALUES (?, ?, ?, ?, '', ?, ?, ?)",
                           [(i, self.key, *row) for i, row in enumerate(rows, 2)])

    def test_bad_inputs_are_audited_individually(self):
        self.labs([
            ("2023-02-29", "4548-4", "6", "%", "numeric"),
            ("2024-02-29", "4548-4", "6", "mg/dL", "numeric"),
            ("2024-02-29", "4548-4", "NaN", "%", "numeric"),
            ("2024-02-29", "4548-4", "6", "", "numeric"),
            ("2024-02-29", "33914-3", "77", "mL/min", "numeric"),
            ("2024-02-29T25:00:00Z", "4548-4", "6", "%", "numeric"),
            ("2024-02-29", "4548-4", "6", "%", "text"),
        ])
        summary, _ = normalize(self.path)
        self.assertIn(("observations.csv", 7, 0, 7, 0), summary)
        self.assertEqual(self.query("SELECT source_row, reason FROM clean.audit ORDER BY source_row"), [
            (2, "invalid_observation_date"), (3, "unsupported_unit"), (4, "invalid_numeric_value"),
            (5, "missing_unit"), (6, "ambiguous_egfr_unit"), (7, "invalid_observation_date"),
            (8, "expected_numeric_result")])

    def test_calendar_days_conversions_and_repeatability(self):
        self.labs([
            ("2024-01-01T23:55:00-05:00", "10834-0", "2.5", "g/dL", "numeric"),
            ("2024-01-01T00:05:00+05:30", "10834-0", "25", "g/L", "numeric"),
            ("2024-01-01", "1742-6", "12", "[iU]/L", "numeric"),
            ("2024-01-01", "text-code", "negative", "", "text"),
        ])
        self.assertEqual(normalize(self.path), normalize(self.path))
        self.assertEqual(self.query("""SELECT observation_date::VARCHAR, numeric_value,
            text_value, units FROM clean.observations ORDER BY source_row"""), [
            ("2024-01-01", 25, None, "g/L"), ("2024-01-01", 25, None, "g/L"),
            ("2024-01-01", 12, None, "U/L"), ("2024-01-01", None, "negative", None)])
        self.assertEqual(self.query("SELECT units FROM observations WHERE source_row=2"), [("g/dL",)])
        snapshot = render(self.path)
        self.assertIn("clean.observations", snapshot)
        self.assertIn("globulin to g per l", snapshot)
        self.assertNotIn(self.key, snapshot)
        self.assertNotIn("2024-01-01", snapshot)

    def test_invalid_patient_does_not_leave_orphan_events(self):
        with duckdb.connect(str(self.path)) as db:
            db.execute("UPDATE patients SET birthdate='2001-02-29'")
            db.execute("INSERT INTO conditions VALUES (2, ?, '2024-01-01', '', '44054006', 'Diabetes')",
                       [self.key])
        normalize(self.path)
        self.assertEqual(self.query("SELECT reason FROM clean.audit ORDER BY reason"),
                         [("invalid_birthdate",), ("patient_excluded",)])
        self.assertEqual(self.query("SELECT count(*) FROM clean.conditions"), [(0,)])

    def test_medication_ingredients_and_reversed_stop(self):
        with duckdb.connect(str(self.path)) as db:
            db.executemany("INSERT INTO medications VALUES (?, ?, '2024-01-02', ?, ?, ?, '', '')", [
                (2, self.key, "2024-01-01", "860975", "Metformin"),
                (3, self.key, "", "new-code", "Metformin 850 MG / Canagliflozin 50 MG"),
                (4, self.key, "", "unknown", "unrecognized product"),
            ])
        summary, _ = normalize(self.path)
        self.assertIn(("medications.csv", 3, 2, 1, 1), summary)
        self.assertEqual(self.query("SELECT ingredient FROM clean.medication_ingredients ORDER BY 1"),
                         [("canagliflozin",), ("metformin",), ("metformin",)])
        self.assertEqual(self.query("SELECT stop_date FROM clean.medications"), [(None,), (None,)])
        self.assertEqual(self.query("SELECT reason FROM clean.audit ORDER BY source_row"),
                         [("stop_before_start_to_null",), ("unmapped_drug",)])
        self.assertIsNone(generic_name("other", "notmetformin"))
        self.assertEqual(generic_name("new", "24 HR METFORMIN Hydrochloride 850 MG"), "metformin")
