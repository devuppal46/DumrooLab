"""Define the hackathon question and build counts from validated criteria."""

from normalization.rules import UNITS


CHALLENGE = {
    "diagnosis": "44054006",
    "ingredient": "metformin",
    "min_age_at_first_use": 18,
    "lab_code": "4548-4",
    "lab_above": 5.7,
    "lab_after_first_use": True,
}


def build_count(filters):
    """Return fixed SQL fragments and bound values for the privacy service."""
    source = "clean.patients p"
    conditions = []
    values = []

    if "ingredient" in filters:
        # Find the first exposure across all formulations BEFORE applying age.
        # A second prescription cannot make an underage first start eligible.
        source += """
            JOIN (
                SELECT patient_key, min(start_date) AS first_day
                FROM clean.medication_ingredients
                WHERE ingredient = ?
                GROUP BY patient_key
            ) exposure USING (patient_key)"""
        values.append(filters["ingredient"])
        if "min_age_at_first_use" in filters:
            conditions.append("exposure.first_day >= p.birthdate + to_years(?)")
            values.append(filters["min_age_at_first_use"])

    if "diagnosis" in filters:
        # The diagnosis may appear before or after treatment.
        conditions.append("""EXISTS (
            SELECT 1 FROM clean.conditions c
            WHERE c.patient_key = p.patient_key AND c.code = ?
        )""")
        values.append(filters["diagnosis"])

    if "lab_code" in filters:
        lab = filters["lab_code"]
        timing = "AND o.observation_date > exposure.first_day" if filters.get("lab_after_first_use") else ""
        # The SAME observation must meet the value, unit and date requirements.
        conditions.append(f"""EXISTS (
            SELECT 1 FROM clean.observations o
            WHERE o.patient_key = p.patient_key AND o.code = ?
              AND o.units = ? AND o.numeric_value > ? {timing}
        )""")
        values.extend([lab, UNITS[lab], filters["lab_above"]])

    where = " AND ".join(conditions) or "TRUE"
    return f"SELECT count(DISTINCT p.patient_key) AS n FROM {source} WHERE {where}", values
