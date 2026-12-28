"""Public vocabulary and operator-only summaries. No direct record access."""
import json
import os
import secrets
from pathlib import Path

import duckdb
from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from normalization.rules import SINGLE_NAMES, UNITS
from privacy.access import MIN_PATIENTS
from research.cohort import CHALLENGE

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"


def dashboard(database):
    with duckdb.connect(str(database), read_only=True) as db:
        data = db.execute("""
            SELECT s.source_file, s.input_rows, s.duplicates, s.rejected, c.retained,
                   c.rejected, c.corrected
            FROM main.summary s JOIN clean.summary c USING (source_file)
            ORDER BY s.source_file
        """).fetchall()
        rules = db.execute("""
            SELECT source_file, rule_name, affected FROM clean.rule_counts
            WHERE affected > 0 ORDER BY affected DESC, source_file, rule_name
        """).fetchall()
    tables = [dict(file=file, total=total, duplicates=duplicates, rejected=rejected,
                   retained=retained, excluded=excluded, corrected=corrected)
              for file, total, duplicates, rejected, retained, excluded, corrected in data]
    try:
        report = json.loads((ROOT / "safety_tests" / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        report = None
    return {"tables": tables, "rules": rules, "report": report}


def mount_dashboard(api, database, research):
    @api.get("/api/catalog", summary="List supported filters and the reference query")
    def catalog():
        return {"ingredients": sorted(SINGLE_NAMES), "units": UNITS,
                "preset": CHALLENGE, "threshold": MIN_PATIENTS}

    @api.get("/api/operator", include_in_schema=False)
    def operator(request: Request):
        token = os.getenv("COHORT_OPERATOR_TOKEN", "")
        header = request.headers.get("authorization", "")
        if not token or not secrets.compare_digest(header.encode(), f"Bearer {token}".encode()):
            return JSONResponse({"status": "unauthorized"}, status_code=401)
        try:
            return dashboard(database)
        except (OSError, duckdb.Error):
            return JSONResponse({"status": "unavailable"}, status_code=503)

    def frontend():
        index = DIST / "index.html"
        if not index.is_file():
            return JSONResponse({"status": "frontend_not_built"}, status_code=503)
        return FileResponse(index)

    @api.get("/research", include_in_schema=False)
    def explorer(request: Request):
        if "text/html" in request.headers.get("accept", ""):
            return frontend()
        return research()

    for path in ("/", "/saved", "/history", "/overview", "/quality", "/safety"):
        api.add_api_route(path, frontend, methods=["GET"], include_in_schema=False)
    if (DIST / "assets").is_dir():
        api.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
