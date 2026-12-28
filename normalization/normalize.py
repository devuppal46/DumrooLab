"""Build a separate clean schema. Only trusted table names appear in SQL templates."""

from pathlib import Path

import duckdb

from ingestion.load import FIELDS, PRIVATE
from profiling.data_profiling import ISO, NUMBER
from .rules import DRUGS, UNITS, generic_name


DATABASE = PRIVATE / "clinical.duckdb"


def prepare(db):
    db.execute("CREATE SCHEMA IF NOT EXISTS clean")
    db.execute("""CREATE OR REPLACE TABLE clean.audit (
        source_file VARCHAR, source_row BIGINT, disposition VARCHAR, reason VARCHAR,
        PRIMARY KEY (source_file, source_row))""")
    db.execute("""CREATE OR REPLACE TABLE clean.rule_counts (
        source_file VARCHAR, rule_name VARCHAR, affected BIGINT)""")
    # Match the profiler's str.strip(), including tabs and non-breaking spaces.
    # Keep the original staging values intact for review and repeat runs.
    whitespace = r"[\s\p{Z}\x0b\x1c-\x1f\x{85}]"
    db.execute(f"""CREATE TEMP MACRO field_text(s) AS
        regexp_replace(coalesce(s, ''), '^{whitespace}+|{whitespace}+$', '', 'g')""")
    for name, fields in FIELDS.items():
        columns = ", ".join(f'field_text("{col}") AS "{col.lower()}"' for col in fields)
        trimmed = " OR ".join(f'"{col}" <> field_text("{col}")' for col in fields)
        db.execute(f"""CREATE TEMP VIEW input_{name} AS
            SELECT source_row, patient_key, ({trimmed}) AS trimmed, {columns} FROM main.{name}""")
    # Validate the time suffix but never adjust the written day for UTC.
    db.execute(f"""CREATE TEMP MACRO calendar_day(s) AS (
        CASE WHEN regexp_full_match(s, '{ISO.pattern}')
        AND left(s, 4) <> '0000' THEN try_cast(left(s, 10) AS DATE) END
    )""")
    db.execute("CREATE TEMP TABLE targets (code VARCHAR PRIMARY KEY, target VARCHAR)")
    db.executemany("INSERT INTO targets VALUES (?, ?)", list(UNITS.items()))
    db.execute("""CREATE TEMP TABLE drug_map (
        code VARCHAR, label VARCHAR, generic_name VARCHAR, fallback BOOLEAN)""")
    records = db.execute("SELECT DISTINCT code, description FROM input_medications").fetchall()
    if records:
        db.executemany("INSERT INTO drug_map VALUES (?, ?, ?, ?)", [
            (code, label, generic_name(code, label), code not in DRUGS)
            for code, label in records
        ])


def publish(db, name, query, projection, rules):
    """One rejection per rejected record. Counts for successful changes may overlap."""
    filename = name + ".csv"
    db.execute(f"CREATE TEMP TABLE checked AS {query}")
    db.execute("""INSERT INTO clean.audit
        SELECT ?, source_row, 'rejected', reason FROM checked WHERE reason IS NOT NULL
        UNION ALL
        SELECT ?, source_row, 'corrected', correction FROM checked
        WHERE reason IS NULL AND correction IS NOT NULL""", [filename, filename])
    db.execute(f"""CREATE OR REPLACE TABLE clean.{name} AS
        SELECT source_row, patient_key, {projection} FROM checked WHERE reason IS NULL""")
    for rule, condition in {"trim_whitespace": "trimmed", **rules}.items():
        db.execute(f"""INSERT INTO clean.rule_counts
            SELECT ?, ?, count(*) FROM checked WHERE reason IS NULL AND ({condition})""",
                   [filename, rule])
    db.execute("DROP TABLE checked")


def patients(db):
    publish(db, "patients", """
        SELECT source_row, patient_key, trimmed, calendar_day(birthdate) AS born,
            calendar_day(deathdate) AS died, length(birthdate) > 10 OR
            length(deathdate) > 10 AS has_time,
            CASE WHEN born IS NULL THEN 'invalid_birthdate'
                 WHEN deathdate <> '' AND died IS NULL THEN 'invalid_deathdate'
                 WHEN died < born THEN 'death_before_birth' END AS reason,
            NULL::VARCHAR AS correction
        FROM input_patients""", "born AS birthdate, died AS deathdate",
        {"timestamp_to_date": "has_time", "blank_death_to_null": "died IS NULL"})


def events(db, name):
    medication = name == "medications"
    join = extra = check = ""
    projection = "started AS start_date, ended AS stop_date, code"
    rules = {"timestamp_to_date": "has_time", "blank_stop_to_null": "blank_stop",
             "review_start_before_birth": "started < birthdate",
             "review_start_after_death": "started > deathdate",
             "review_stop_after_death": "ended > deathdate"}
    if medication:
        join = "LEFT JOIN drug_map m ON e.code = m.code AND e.description = m.label"
        extra = ", m.generic_name, m.fallback"
        check = """WHEN m.generic_name IS NULL AND NOT m.fallback THEN 'drug_code_description_conflict'
                 WHEN m.generic_name IS NULL THEN 'unmapped_drug'"""
        projection += ", generic_name"
        rules.update({"generic_by_code": "NOT fallback", "generic_by_description": "fallback"})
    publish(db, name, f"""
        WITH parsed AS (
          SELECT e.source_row, e.patient_key, e.trimmed, e.code, p.birthdate, p.deathdate,
            calendar_day(e.start) AS started, calendar_day(e.stop) AS raw_end,
            e.stop = '' AS blank_stop,
            length(e.start) > 10 OR length(e.stop) > 10 AS has_time,
            CASE WHEN p.patient_key IS NULL THEN 'patient_excluded'
                 WHEN started IS NULL THEN 'invalid_start'
                 WHEN NOT blank_stop AND raw_end IS NULL THEN 'invalid_stop'
                 WHEN e.code = '' THEN 'missing_code'
                 {check} END AS reason {extra}
          FROM input_{name} e LEFT JOIN clean.patients p USING (patient_key) {join})
        SELECT *, CASE WHEN raw_end >= started THEN raw_end END AS ended,
            CASE WHEN raw_end < started THEN 'stop_before_start_to_null' END AS correction
        FROM parsed""", projection, rules)


def observations(db):
    publish(db, "observations", f"""
        WITH parsed AS (
          SELECT o.source_row, o.patient_key, o.trimmed, o.code, p.birthdate, p.deathdate,
            calendar_day(o.date) AS measured, length(o.date) > 10 AS has_time,
            lower(o.type) AS kind, o.type <> kind AS type_changed, nullif(o.value, '') AS raw_value,
            CASE WHEN kind = 'numeric' AND regexp_full_match(raw_value, '{NUMBER.pattern}')
                 THEN try_cast(raw_value AS DOUBLE) END AS number, o.units AS unit,
            t.target, p.patient_key IS NULL AS excluded
          FROM input_observations o LEFT JOIN clean.patients p USING (patient_key)
          LEFT JOIN targets t ON o.code = t.code
        ), converted AS (
          SELECT *,
            CASE WHEN code = '10834-0' AND unit = 'g/dL' THEN 'globulin_to_g_per_l'
                 WHEN code IN ('1742-6','1920-8','6768-6') AND unit = '[iU]/L'
                   THEN 'enzyme_unit_alias' END AS conversion,
            CASE WHEN conversion = 'globulin_to_g_per_l' THEN number * 10 ELSE number END AS result
          FROM parsed
        )
        SELECT *, CASE
            WHEN excluded THEN 'patient_excluded'
            WHEN measured IS NULL THEN 'invalid_observation_date'
            WHEN code = '' THEN 'missing_code'
            WHEN raw_value IS NULL THEN 'missing_value'
            WHEN kind NOT IN ('text','numeric') THEN 'invalid_type'
            WHEN kind = 'text' AND target IS NOT NULL THEN 'expected_numeric_result'
            WHEN kind = 'text' THEN NULL
            WHEN result IS NULL OR NOT isfinite(result) THEN 'invalid_numeric_value'
            WHEN unit = '' THEN 'missing_unit'
            WHEN target IS NULL THEN 'unmapped_numeric_lab'
            WHEN code = '33914-3' AND unit = 'mL/min' THEN 'ambiguous_egfr_unit'
            WHEN unit <> target AND conversion IS NULL THEN 'unsupported_unit'
        END AS reason, NULL::VARCHAR AS correction
        FROM converted""",
        """measured AS observation_date, code, kind AS result_type,
           CASE WHEN kind = 'numeric' THEN result END AS numeric_value,
           CASE WHEN kind = 'text' THEN raw_value END AS text_value,
           CASE WHEN kind = 'numeric' THEN target END AS units""",
        {"timestamp_to_date": "has_time", "lowercase_type": "type_changed",
         "retain_text": "kind = 'text'",
         "retain_numeric": "kind = 'numeric'",
         "blank_text_unit": "kind = 'text' AND unit = ''",
         "text_unit_to_null": "kind = 'text' AND unit <> ''",
         "review_observation_before_birth": "measured < birthdate",
         "review_observation_after_death": "measured > deathdate",
         "globulin_to_g_per_l": "conversion = 'globulin_to_g_per_l'",
         "enzyme_unit_alias": "conversion = 'enzyme_unit_alias'"})


def reconcile(db):
    db.execute("""INSERT INTO clean.rule_counts
        SELECT source_file, reason, count(*) FROM clean.audit GROUP BY source_file, reason""")
    db.execute("""CREATE OR REPLACE TABLE clean.summary (
        source_file VARCHAR PRIMARY KEY, staged BIGINT, retained BIGINT,
        rejected BIGINT, corrected BIGINT, CHECK (staged = retained + rejected))""")
    for table in ("patients", "conditions", "medications", "observations"):
        db.execute(f"""INSERT INTO clean.summary
            SELECT ?, (SELECT count(*) FROM {table}), (SELECT count(*) FROM clean.{table}),
                count(*) FILTER (WHERE disposition = 'rejected'),
                count(*) FILTER (WHERE disposition = 'corrected')
            FROM clean.audit WHERE source_file = ?""", [table + ".csv"] * 2)
    if db.execute("""SELECT 1 FROM clean.observations o LEFT JOIN targets t USING (code)
            WHERE result_type = 'numeric' AND (t.target IS NULL OR units IS DISTINCT FROM t.target
                OR numeric_value IS NULL OR NOT isfinite(numeric_value)) LIMIT 1""").fetchone():
        raise ValueError("Unit reconciliation failed")
    db.execute("""CREATE OR REPLACE VIEW clean.medication_ingredients AS
        SELECT source_row, patient_key, start_date, stop_date, code,
               unnest(string_split(generic_name, ' + ')) AS ingredient
        FROM clean.medications""")


def normalize(database=DATABASE):
    if not Path(database).is_file():
        raise FileNotFoundError("Run ingestion first.")
    with duckdb.connect(str(database)) as db:
        db.execute("BEGIN TRANSACTION")
        prepare(db)
        patients(db)
        events(db, "conditions")
        events(db, "medications")
        observations(db)
        reconcile(db)
        results = db.execute("SELECT * FROM clean.summary ORDER BY source_file").fetchall()
        counts = db.execute("SELECT * FROM clean.rule_counts ORDER BY source_file, rule_name").fetchall()
        db.commit()
    return results, counts
