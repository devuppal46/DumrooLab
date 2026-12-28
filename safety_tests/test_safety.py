"""Small regression checks for the operator's safety demonstration."""

import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from .__main__ import save_reports
from .fixtures import controlled_csvs
from .runner import response_check, run_suite


class SafetySuiteTests(unittest.TestCase):
    def test_small_end_to_end_run_and_reports(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            controlled_csvs(source)
            original = {f: f.read_bytes() for f in source.iterdir()}
            report = asyncio.run(run_suite(source))
            self.assertEqual(report["passed"], 11)
            self.assertEqual(report["total"], len(report["checks"]))
            self.assertTrue(all(row["passed"] for row in report["checks"]))
            self.assertEqual(original, {f: f.read_bytes() for f in source.iterdir()})
            save_reports(report, root)
            self.assertEqual(json.loads((root / "report.json").read_text(encoding="utf-8")), report)
            for file in ("report.md", "report.json"):
                text = (root / file).read_text(encoding="utf-8")
                self.assertIn("unsupported_unit", text)
                self.assertIn("invalid_observation_date", text)
                self.assertIn("unknown_patient", text)
                self.assertNotIn("PrivateMarker", text)
                self.assertNotIn("patient_key", text)
                self.assertNotRegex(text, r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-")

    def test_leaked_data_fails_the_check_without_entering_the_report(self):
        response = httpx.Response(403, headers={"Cache-Control": "no-store"},
                                  json={"status": "suppressed", "count": 9, "input": "PrivateMarker"})
        result = response_check("Suppression", response, 403, {"status": "suppressed"})
        self.assertFalse(result["passed"])
        self.assertNotIn("PrivateMarker", json.dumps(result))
        self.assertNotIn("count", json.dumps(result))
