"""Test the HTTP interface against a temporary, normalized DuckDB database."""

import os
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import duckdb
import httpx

from ingestion.load import create_tables
from normalization.normalize import normalize
from privacy.access import CountService
from research.cohort import CHALLENGE
from .app import create_app
from .dashboard import DIST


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
        cls.app = create_app(database=cls.path)

    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                        base_url="http://testserver")
        self.addAsyncCleanup(self.client.aclose)

    async def test_challenge_and_custom_filters(self):
        responses = [await self.client.get("/research"), await self.client.get("/api/research"),
                     await self.client.post("/api/count", json=CHALLENGE)]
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
            await self.client.get("/api/research?patient_key=PrivateMarker"),
            await self.client.post("/api/count?patient_key=PrivateMarker", json=CHALLENGE),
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

    async def test_public_api_and_catalog(self):
        self.assertEqual((await self.client.get("/health")).json(), {"status": "ok"})
        self.assertEqual((await self.client.get("/api/health")).json(), {"status": "ok"})
        schema = (await self.client.get("/openapi.json")).json()
        self.assertEqual(set(schema["paths"]), {"/api/health", "/api/count", "/api/research", "/api/catalog"})
        catalog = (await self.client.get("/api/catalog")).json()
        self.assertEqual(catalog["preset"], CHALLENGE)
        self.assertEqual(catalog["threshold"], 10)
        self.assertEqual(catalog["units"]["4548-4"], "%")
        self.assertIn("metformin", catalog["ingredients"])
        for path in ("/patients", "/ingestion/.private/clinical.duckdb", "/safety_tests/report.json",
                     "/assets/%2e%2e/%2e%2e/api/app.py", "/frontend/src/main.tsx"):
            self.assertEqual((await self.client.get(path)).status_code, 404)

    async def test_operator_reports_require_server_token(self):
        token = uuid4().hex
        headers = {"Authorization": "Bearer " + token}
        with patch.dict(os.environ, COHORT_OPERATOR_TOKEN=""):
            self.assertEqual((await self.client.get("/api/operator", headers=headers)).status_code, 401)
        with patch.dict(os.environ, COHORT_OPERATOR_TOKEN=token):
            for auth in ({}, {"Authorization": "Bearer invalid"}):
                self.assertEqual((await self.client.get("/api/operator", headers=auth)).status_code, 401)
            result = await self.client.get("/api/operator", headers=headers)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertEqual(set(result.json()), {"tables", "rules", "report"})
        self.assertNotIn(token, result.text)
        self.assertNotIn(str(self.path), result.text)

    @unittest.skipUnless((DIST / "index.html").is_file(), "Build React to check browser routes")
    async def test_dashboard_and_assets(self):
        for path in ("/", "/research", "/saved", "/history", "/overview", "/quality", "/safety"):
            response = await self.client.get(path, headers={"Accept": "text/html"})
            self.assertEqual(response.status_code, 200)
            self.assertIn("text/html", response.headers["content-type"])
            self.assertIn('id="root"', response.text)
        assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', response.text)
        self.assertTrue(assets)
        for path in assets:
            self.assertEqual((await self.client.get(path)).status_code, 200)
