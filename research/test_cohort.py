"""Exercise the full path from four temporary CSVs to a privacy-checked count."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from ingestion.load import ingest
from normalization.normalize import normalize
from privacy.access import CountService
from profiling.data_profiling import SCHEMA
from .cohort import CHALLENGE


class CohortTests(unittest.TestCase):
    def setUp(self):
        self.rows = {name: [] for name in SCHEMA}
        # Ten controls keep the result reportable even if a boundary case fails.
        for _ in range(10):
            self.patient()

    def patient(self, *, birth="1980-01-01", diagnosis="44054006",
                starts=("2020-06-15",), labs=(("2020-06-16", "6.1"),),
                drug="Metformin", drug_code="860975"):
        pid = str(uuid4())
        self.rows["patients"].append({"Id": pid, "BIRTHDATE": birth})
        # Deliberately later than treatment and lab observations.
        self.rows["conditions"].append({"PATIENT": pid, "START": "2022-01-01", "CODE": diagnosis})
        for day in starts:
            self.rows["medications"].append({"PATIENT": pid, "START": day,
                                             "CODE": drug_code, "DESCRIPTION": drug})
        for day, value in labs:
            self.rows["observations"].append({
                "PATIENT": pid, "DATE": day, "CODE": "4548-4", "VALUE": value,
                "UNITS": "%", "TYPE": "numeric"})

    def load(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        for name, records in self.rows.items():
            with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=SCHEMA[name])
                writer.writeheader()
                writer.writerows(records)
        ingest(folder, folder / "private")
        database = folder / "private" / "clinical.duckdb"
        normalize(database)
        return CountService(database)

    def test_birthday_and_earliest_start_regardless_of_order(self):
        self.patient(birth="2002-06-15")
        self.patient(birth="2002-06-15", starts=("2020-06-15", "2020-06-14"))
        service = self.load()
        self.assertEqual(service.count(CHALLENGE), {"status": "ok", "count": 11})
        self.assertEqual(service.count(dict(CHALLENGE, min_age_at_first_use=17)),
                         {"status": "ok", "count": 12})
        self.assertEqual(service.count(dict(CHALLENGE, min_age_at_first_use=19)),
                         {"status": "ok", "count": 10})

    def test_lab_must_qualify_by_date_and_value_on_one_record(self):
        self.patient(labs=(("2020-06-14", "7"), ("2020-06-16", "5.7")))
        self.patient(labs=(("2020-06-15T23:59:59-05:00", "7"),))
        self.patient(labs=(("2020-06-16T00:00:01+05:30", "5.71"),))
        service = self.load()
        self.assertEqual(service.count(CHALLENGE), {"status": "ok", "count": 11})
        self.assertEqual(service.count(dict(CHALLENGE, lab_after_first_use=False)),
                         {"status": "ok", "count": 13})
        self.assertEqual(service.count(dict(CHALLENGE, lab_above=6.1)), {"status": "suppressed"})

    def test_late_diagnosis_repeated_events_and_combination_drugs(self):
        self.patient(starts=("2020-06-15", "2020-06-17"),
                     labs=(("2020-06-16", "7"), ("2020-06-18", "8")),
                     drug_code="new-form", drug="Canagliflozin 50 MG / Metformin 850 MG")
        self.patient(diagnosis="000000")
        self.patient(starts=())
        self.patient(labs=())
        service = self.load()
        self.assertEqual(service.count(CHALLENGE), {"status": "ok", "count": 11})
        self.assertEqual(service.count(dict(CHALLENGE, ingredient="canagliflozin")),
                         {"status": "suppressed"})

    def test_rejects_incomplete_or_invalid_timing_filters(self):
        service = CountService()
        for request in [
            {"min_age_at_first_use": 18},
            {"ingredient": "metformin", "lab_after_first_use": True},
            {"lab_code": "4548-4", "lab_above": 5.7, "lab_after_first_use": True},
            dict(CHALLENGE, min_age_at_first_use=-1),
            dict(CHALLENGE, min_age_at_first_use=True),
            dict(CHALLENGE, lab_after_first_use="true"),
        ]:
            self.assertEqual(service.count(request), {"status": "invalid_request"})
