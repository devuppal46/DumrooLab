"""Test the HTTP interface against a temporary, normalized DuckDB database."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import duckdb
import httpx

from ingestion.load import create_tables
from normalization.normalize import normalize
from privacy.access import CountService
from research.cohort import CHALLENGE
from .app import create_app


class ApiTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.path = Path(folder.name) / "clinical.duckdb"
        with duckdb.connect(str(cls.path)) as db:
            create_tables(db)
            for i in range(10):
                key = uuid4().hex
                db.execute("INSERT INTO patients VALUES (?, ?, '2000-01-01', '')", [i + 2, key])
                db.execute("INSERT INTO conditions VALUES (?, ?, '2021-01-01', '', '44054006', 'Diabetes')",
                           [i + 2, key])
                db.execute("""INSERT INTO medications VALUES
                    (?, ?, '2018-01-01', '', '860975', 'Metformin', '', '')""", [i + 2, key])
                # All ten meet the challenge. Only nine exceed 6.0%.
                for j in range(2):
                    db.execute("""INSERT INTO observations VALUES
                        (?, ?, '2018-01-02', '4548-4', 'HbA1c', ?, '%', 'numeric')""",
                               [2 * i + j + 2, key, "6.1" if i < 9 else "5.8"])
        normalize(cls.path)
        cls.app = create_app(CountService(cls.path))

    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                        base_url="http://testserver")
        self.addAsyncCleanup(self.client.aclose)

    async def test_challenge_and_custom_filters(self):
        responses = [await self.client.get("/research")]
        for body in [CHALLENGE, {"ingredient": "metformin"}, {"diagnosis": "44054006"},
                     {"lab_code": "4548-4", "lab_above": 5.7}]:
            responses.append(await self.client.post("/count", json=body))
        for response in responses:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok", "count": 10})
            self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_small_counts_have_identical_responses(self):
        for threshold in (6.0, 7.0):
            result = await self.client.post("/count", json=dict(CHALLENGE, lab_above=threshold))
            self.assertEqual(result.status_code, 403)
            self.assertEqual(result.json(), {"status": "suppressed"})

    async def test_invalid_input_is_never_echoed(self):
        responses = [
            await self.client.get("/research?patient_key=PrivateMarker"),
            await self.client.post("/count", content=b'{"PrivateMarker":',
                                   headers={"Content-Type": "application/json"}),
        ]
        for body in [{}, {"ingredient": "metformin", "patient_key": "PrivateMarker"},
                     {"diagnosis": "PrivateMarker"}, {"sql": "PrivateMarker"},
                     {"lab_code": "4548-4"}, {"ingredient": None},
                     dict(CHALLENGE, lab_above=True), dict(CHALLENGE, lab_after_first_use="true")]:
            responses.append(await self.client.post("/count", json=body))
        for response in responses:
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {"status": "invalid_request"})
            self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_database_unavailable(self):
        app = create_app(CountService(self.path.with_name("PrivateMarker.duckdb")))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://testserver") as client:
            result = await client.get("/research")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.json(), {"status": "unavailable"})

    async def test_only_aggregate_endpoints_documented(self):
        self.assertEqual((await self.client.get("/health")).json(), {"status": "ok"})
        schema = (await self.client.get("/openapi.json")).json()
        self.assertEqual(set(schema["paths"]), {"/health", "/count", "/research"})
        self.assertEqual((await self.client.get("/patients")).status_code, 404)
