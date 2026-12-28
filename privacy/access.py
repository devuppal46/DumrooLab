"""Count-only application boundary. The caller controls filters, never SQL or paths."""

import math
import re

import duckdb

from normalization.normalize import DATABASE
from normalization.rules import SINGLE_NAMES, UNITS


MIN_PATIENTS = 10
FILTERS = {"diagnosis", "ingredient", "lab_code", "lab_above"}


def _predicates(filters):
    if type(filters) is not dict or not filters or not filters.keys() <= FILTERS:
        return None
    clauses, values = [], []
    if "diagnosis" in filters:
        code = filters["diagnosis"]
        if type(code) is not str or not re.fullmatch(r"[0-9]{6,18}", code):
            return None
        clauses.append("""EXISTS (SELECT 1 FROM clean.conditions c
                          WHERE c.patient_key = p.patient_key AND c.code = ?)""")
        values.append(code)
    if "ingredient" in filters:
        drug = filters["ingredient"]
        if type(drug) is not str or drug.strip().casefold() not in SINGLE_NAMES:
            return None
        clauses.append("""EXISTS (SELECT 1 FROM clean.medication_ingredients m
                          WHERE m.patient_key = p.patient_key AND m.ingredient = ?)""")
        values.append(drug.strip().casefold())
    if "lab_code" in filters or "lab_above" in filters:
        lab, threshold = filters.get("lab_code"), filters.get("lab_above")
        if type(lab) is not str or lab not in UNITS or type(threshold) not in (int, float):
            return None
        try:
            threshold = float(threshold)
        except OverflowError:
            return None
        if not math.isfinite(threshold):
            return None
        clauses.append("""EXISTS (SELECT 1 FROM clean.observations o
                          WHERE o.patient_key = p.patient_key AND o.code = ?
                          AND o.units = ? AND o.numeric_value > ?)""")
        values.extend([lab, UNITS[lab], threshold])
    return " AND ".join(clauses), values


class CountService:
    """Construct once with a trusted database path. Only pass request data to count()."""

    def __init__(self, database=DATABASE):
        self._database = str(database)

    def count(self, filters):
        predicates = _predicates(filters)
        if predicates is None:
            return {"status": "invalid_request"}
        where, values = predicates
        # Only fixed SQL fragments enter this string. Suppress inside DuckDB so
        # Python never receives the small count, including when there are no matches.
        sql = f"""SELECT CASE WHEN n >= ? THEN n END FROM (
            SELECT count(DISTINCT p.patient_key) AS n FROM clean.patients p
            WHERE {where})"""
        try:
            with duckdb.connect(self._database, read_only=True) as db:
                result = db.execute(sql, [MIN_PATIENTS, *values]).fetchone()[0]
        except (duckdb.Error, OSError):
            return {"status": "unavailable"}
        if result is None:
            return {"status": "suppressed"}
        return {"status": "ok", "count": result}
