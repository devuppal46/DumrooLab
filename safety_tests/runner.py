"""Run real ingestion, normalization, privacy checks and FastAPI against temporary data."""

from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import httpx

from api.app import create_app
from ingestion.load import ingest
from normalization.normalize import normalize
from privacy.access import CountService
from privacy.checks import verify
from research.cohort import CHALLENGE
from .fixtures import controlled_csvs, shuffled_copy


def build(source, store):
    summary = ingest(source, store)
    database = store / "clinical.duckdb"
    clean, _ = normalize(database)
    if not all(verify(source, database).values()):
        raise ValueError("Privacy verification failed.")
    return database, {r[0]: r[3] for r in summary}, clean


def client(database):
    # Send HTTP requests to FastAPI in-process, with no external server or network.
    app = create_app(CountService(database))
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")


def check(title, expected, passed, observed):
    # Only fixed descriptions and validated aggregate values enter the report.
    return {"test": title, "passed": passed, "expected": expected,
            "observed": observed}


def matches(response, status_code, body):
    return (response.status_code == status_code and response.json() == body
            and response.headers.get("cache-control") == "no-store")


def response_check(title, response, status, body):
    passed = matches(response, status, body)
    # A failed response may itself leak a row or a small count. Never echo it.
    observed = f"HTTP {response.status_code}"
    if passed:
        observed += f", {body['status']}"
        if "count" in body:
            observed += f" ({response.json()['count']})"
    else:
        observed += ", unexpected response withheld"
    return check(title, f"HTTP {status}, {body['status']}", passed, observed)


async def research_result(database):
    async with client(database) as api:
        fixed = await api.get("/research")
        custom = await api.post("/count", json=CHALLENGE)
    if all(matches(r, 403, {"status": "suppressed"}) for r in (fixed, custom)):
        return "Suppressed"
    n = fixed.json().get("count")
    if type(n) is int and n >= 10 and all(
        matches(r, 200, {"status": "ok", "count": n}) for r in (fixed, custom)
    ):
        return f"{n:,} patients"
    raise ValueError("Research endpoints disagreed or returned an unsafe response.")


async def duplicate_checks(source, tmp, progress):
    store = tmp / "full_store"
    progress("Running the original dataset through the pipeline and API...")
    db, original_duplicates, original_summary = build(source, store)
    before = await research_result(db)
    progress("Shuffling prescriptions and labs, adding four duplicates and rebuilding...")
    changed = tmp / "shuffled"
    shuffled_copy(source, changed)
    db, duplicates, summary = build(changed, store)
    after = await research_result(db)
    deltas = {name: duplicates[name] - count for name, count in original_duplicates.items()}
    correct_delta = deltas == {"patients.csv": 0, "conditions.csv": 0,
                               "medications.csv": 2, "observations.csv": 2}
    matched = sum(a == b for a, b in zip(original_summary, summary))
    return [
        check("Two repeated prescriptions and two repeated labs",
              "Four extra exact duplicates logged", correct_delta,
              f"{deltas['medications.csv']} prescription and {deltas['observations.csv']} lab duplicates added"),
        check("Shuffled rows and duplicates", "Unchanged normalization totals",
              summary == original_summary, f"{matched} of 4 table summaries matched"),
        check("Research result after shuffling and duplication", before, before == after, after),
    ]


async def bad_row_checks(tmp):
    scenarios = [
        ("wrong_unit", "HbA1c reported in mg/dL", "normalization", "unsupported_unit"),
        ("bad_date", "Impossible date of 29 February 2021", "normalization", "invalid_observation_date"),
        ("unknown_patient", "Lab for an unknown patient", "ingestion", "unknown_patient"),
    ]
    results = []
    for fault, title, stage, reason in scenarios:
        folder = tmp / fault
        injected = controlled_csvs(folder, fault)
        database, _, _ = build(folder, tmp / "fault_store")
        with duckdb.connect(str(database), read_only=True) as db:
            # Check the specific injected row, its exact reason and final absence.
            entries = db.execute("""
                SELECT 'ingestion', source_row, reason FROM main.audit
                WHERE source_file = 'observations.csv'
                UNION ALL
                SELECT 'normalization', source_row, reason FROM clean.audit
                WHERE source_file = 'observations.csv' AND disposition = 'rejected'
            """).fetchall()
            retained = db.execute("""SELECT count(*), count(*) FILTER (WHERE source_row = ?)
                                     FROM clean.observations""", [injected]).fetchone()
        correct_entry = entries == [(stage, injected, reason)]
        cohort = await research_result(database)
        passed = correct_entry and retained == (10, 0) and cohort == "10 patients"
        observed = f"{reason} at {stage}" if correct_entry else "Audit mismatch"
        if retained != (10, 0):
            observed += ", row removal mismatch"
        results.append(check(title, f"Reject at {stage} and retain all controls", passed,
                             f"{observed}, {cohort} eligible"))
    return results


async def api_checks(tmp):
    folder = tmp / "controls"
    controlled_csvs(folder)
    database, _, _ = build(folder, tmp / "control_store")
    results = []
    async with client(database) as api:
        for size, threshold in [(0, 7.0), (9, 6.0), (10, 5.7)]:
            response = await api.post("/count", json=CHALLENGE | {"lab_above": threshold})
            status, body = ((403, {"status": "suppressed"}) if size < 10
                            else (200, {"status": "ok", "count": 10}))
            results.append(response_check(f"Controlled group of {size}", response, status, body))
        for title, extra in [
            ("Individual record request", {"patient_key": "PrivateMarker", "fields": ["birthdate"]}),
            ("Raw SQL request", {"sql": "SELECT * FROM clean.patients"}),
        ]:
            response = await api.post("/count", json=CHALLENGE | extra)
            results.append(response_check(title, response, 422, {"status": "invalid_request"}))
    return results


async def run_suite(source: Path, progress=lambda message: None):
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        checks = await duplicate_checks(source, tmp, progress)
        progress("Testing each bad row in isolation...")
        checks.extend(await bad_row_checks(tmp))
        progress("Checking API refusals and the reporting threshold...")
        checks.extend(await api_checks(tmp))
    return {"passed": sum(row["passed"] for row in checks), "total": len(checks), "checks": checks}
