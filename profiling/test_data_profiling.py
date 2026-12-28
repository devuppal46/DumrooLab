"""Run with python -m unittest -v. No local patient files required."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

if __package__:
    from .data_profiling import SCHEMA, profile, scan
else:
    from data_profiling import SCHEMA, profile, scan


class ProfilingTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.key = str(uuid4())
        for table in SCHEMA:
            self.write(table)
        self.write("patients", {"Id": self.key, "BIRTHDATE": "2000-02-29", "FIRST": "PrivateName"})

    def write(self, table, *rows):
        with (self.folder / f"{table}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=SCHEMA[table])
            writer.writeheader()
            writer.writerows(rows)

    def test_dates_keys_and_duplicates(self):
        base = {"PATIENT": self.key, "START": "2020-01-01T23:00:00-05:00", "STOP": "  "}
        self.write("medications", base, base, dict(base, START="2020-01-01T23:59:00Z"),
                   {"PATIENT": str(uuid4()), "START": "2023-02-29"}, {"PATIENT": ""})
        counts, blanks, dates, _ = scan(self.folder, "medications", {self.key})
        self.assertEqual(counts["duplicates"], 1)
        self.assertEqual(counts["unknown_patient"], 1)
        self.assertEqual(blanks["PATIENT"], 1)
        self.assertEqual(dates["START"], {"zoned": 3, "invalid": 1, "blank": 1})
        self.assertEqual(dates["STOP"]["blank"], 5)

    def test_lab_checks_and_no_source_values(self):
        base = {"PATIENT": self.key, "CODE": "4548-4", "TYPE": "numeric",
                "UNITS": "%", "VALUE": "6.2", "DESCRIPTION": "PrivateDescription"}
        self.write("observations", base, dict(base, VALUE="NaN"),
                   dict(base, UNITS="PrivateUnit"), dict(base, TYPE="text", UNITS=""))
        report = profile(self.folder)
        for marker in (self.key, "PrivateName", "PrivateDescription", "PrivateUnit"):
            self.assertNotIn(marker, report)
        self.assertIn("3 lack a valid numeric percentage", report)
        self.assertIn("1 numeric lab codes", report)
        self.assertIn("1 text observations lack units", report)

    def test_profiler_uses_the_same_field_syntax_as_normalization(self):
        lab = {"PATIENT": self.key, "CODE": "4548-4", "TYPE": " NUMERIC\t", "UNITS": "\t%",
               "VALUE": " 5.8e0 ", "DATE": "\t2024-02-29T12:00:00+05:30"}
        self.write("observations", lab, dict(lab, VALUE="6_0", DATE="2024-02-29T12:00:00+00:60"))
        counts, _, dates, _ = scan(self.folder, "observations", {self.key})
        self.assertEqual(dates["DATE"], {"zoned": 1, "invalid": 1})
        self.assertEqual(counts["invalid_number"], 1)
        self.assertEqual(counts["bad_a1c"], 1)
        self.write("medications", {"PATIENT": self.key, "DESCRIPTION": "notmetformin"},
                   {"PATIENT": self.key, "DESCRIPTION": "Metformin/Canagliflozin"})
        counts, _, _, _ = scan(self.folder, "medications", {self.key})
        self.assertEqual(counts["metformin_name"], 1)

    def test_invalid_header_does_not_leak_input(self):
        (self.folder / "patients.csv").write_text(self.key, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "patients.csv") as error:
            profile(self.folder)
        self.assertNotIn(self.key, str(error.exception))


if __name__ == "__main__":
    unittest.main()
