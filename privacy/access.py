"""Count-only application boundary. The caller controls filters, never SQL or paths."""

import math
import re

import duckdb

from normalization.normalize import DATABASE
from normalization.rules import SINGLE_NAMES, UNITS
from research.cohort import build_count


MIN_PATIENTS = 10
FILTERS = {"diagnosis", "ingredient", "lab_code", "lab_above",
           "min_age_at_first_use", "lab_after_first_use"}


def _validated(filters):
    if type(filters) is not dict or not filters or not filters.keys() <= FILTERS:
        return None
    filters = filters.copy()
    if "min_age_at_first_use" in filters:
        age = filters["min_age_at_first_use"]
        if "ingredient" not in filters or type(age) is not int or not 0 <= age <= 150:
            return None
    if "lab_after_first_use" in filters:
        if type(filters["lab_after_first_use"]) is not bool or not {"ingredient", "lab_code"} <= filters.keys():
            return None
    if "diagnosis" in filters:
        code = filters["diagnosis"]
        if type(code) is not str or not re.fullmatch(r"[0-9]{6,18}", code):
            return None
    if "ingredient" in filters:
        drug = filters["ingredient"]
        if type(drug) is not str or drug.strip().casefold() not in SINGLE_NAMES:
            return None
        filters["ingredient"] = drug.strip().casefold()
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
        filters["lab_above"] = threshold
    return filters


class CountService:
    """Construct once with a trusted database path. Only pass request data to count()."""

    def __init__(self, database=DATABASE):
        self._database = str(database)

    def count(self, filters):
        validated = _validated(filters)
        if validated is None:
            return {"status": "invalid_request"}
        query, values = build_count(validated)
        # Only fixed SQL fragments enter this string. Suppress inside DuckDB so
        # Python never receives the small count, including when there are no matches.
        sql = f"SELECT CASE WHEN n >= ? THEN n END FROM ({query})"
        try:
            with duckdb.connect(self._database, read_only=True) as db:
                result = db.execute(sql, [MIN_PATIENTS, *values]).fetchone()[0]
        except (duckdb.Error, OSError):
            return {"status": "unavailable"}
        if result is None:
            return {"status": "suppressed"}
        return {"status": "ok", "count": result}
