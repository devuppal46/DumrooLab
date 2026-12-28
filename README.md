# Mini Clinical Data Platform

Profile four synthetic clinical CSVs and load selected fields into a private DuckDB database. The original CSVs stay unchanged.

## Setup

Use Python 3.11 or newer. Run these commands from the project root in PowerShell. Skip the first command if the virtual environment already exists.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run the four stages

Point `--data-dir` at a folder containing `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`.

```powershell
.\.venv\Scripts\python.exe -m profiling.data_profiling --data-dir .\coherent-clinical-data-csv --report
.\.venv\Scripts\python.exe -m ingestion --data-dir .\coherent-clinical-data-csv
.\.venv\Scripts\python.exe -m normalization
.\.venv\Scripts\python.exe -m privacy --data-dir .\coherent-clinical-data-csv
.\.venv\Scripts\python.exe -m unittest -v
```

Profiling writes an aggregate report. Ingestion replaces the previous database only after validation. Run normalization after every ingestion to rebuild the `clean` schema in the same database. The privacy command checks the approved clinical columns, patient linkage and orphan records. It exits with a failure code if any check fails. The last command runs all test suites.

## Researcher access

Keep DuckDB, the source files, the linkage key, the audit tables and operator reports private. Direct filesystem access bypasses the application controls. The database contains dates and clinical text, even after patient IDs have been pseudonymized.

The internal Python interface accepts structured filters and returns only a distinct patient count or a fixed status. For example, this request counts patients with a numeric HbA1c above 5.7% at any time.

```python
from privacy.access import CountService

result = CountService().count({"lab_code": "4548-4", "lab_above": 5.7})
```

Combine a SNOMED `diagnosis`, a generic `ingredient` and a paired `lab_code` and `lab_above` as needed. Each condition must hold for the same patient. Lab thresholds use the normalized unit for the code. These filters do not impose an event order or an age threshold. SQL, requested output columns, patient keys and arbitrary filters are refused. The database path is trusted application configuration.

DuckDB suppresses the count before returning results to Python. A match of 0 through 9 always returns `{"status": "suppressed"}`. A match of 10 returns `{"status": "ok", "count": 10}`. Duplicate events never increase the patient count.

### Overlapping queries

Two allowed groups can differ by one person. If a researcher knows who was excluded, subtracting the counts can disclose that person's membership. The single-query threshold alone cannot prevent this.

For a shared deployment, keep a protected history of released cohorts per dataset across accounts. Before releasing another count, compare the proposed cohort with prior releases, including intersections and differences. Refuse the query if the new partition isolates a nonempty group of fewer than ten. Apply query budgets, audit repeated attempts and require review when combinations cannot be checked reliably. This is a proposed safeguard. The current implementation enforces the individual count threshold only.

## Inspect DuckDB locally

Generate a read-only snapshot after each run. Open it in a browser to inspect row counts, removal reasons, normalization rules and column types. The snapshot omits individual records.

```powershell
.\.venv\Scripts\python.exe -m ingestion.overview
Invoke-Item .\ingestion\.private\overview.html
```

## Project files

| File | Role |
| --- | --- |
| `requirements.txt` | Pins the tested version of DuckDB. |
| `profiling/data_profiling.py` | Checks the source files and generates `profiling/data_quality_report.md`. |
| `profiling/test_data_profiling.py` | Checks profiling rules and guards against disclosing source values. |
| `ingestion/__main__.py` | Accepts the input folder and prints aggregate counts. |
| `ingestion/load.py` | Validates headers and links, records removals and builds DuckDB tables. |
| `privacy/pseudonymization.py` | Manages the local secret and generates a stable pseudonym for each accepted patient before ingestion writes to DuckDB. |
| `privacy/test_pseudonymization.py` | Checks consistent pseudonyms and rejection of invalid keys. |
| `privacy/access.py` | Validates filters, binds query parameters and suppresses small counts. |
| `privacy/checks.py` | Checks the clinical schema and verifies patient pseudonyms against the source file. |
| `privacy/test_access.py` | Tests suppression, invalid filters, generic errors and broken patient links. |
| `ingestion/overview.py` | Reads DuckDB in read-only mode and creates a local HTML snapshot. |
| `normalization/normalize.py` | Builds typed tables, audits and rule counts in one transaction. |
| `normalization/rules.py` | Maps medication codes to ingredients and numeric lab codes to target units. |
| `normalization/test_normalization.py` | Tests date boundaries, medication combinations, units, invalid inputs and repeatability. |
| `ingestion/test_ingestion.py` | Tests malformed rows, conflicts, duplicates, private linkage and failed rebuilds in temporary folders. |
| `ingestion/.private/clinical.duckdb` | Local staging database with four clinical tables, `audit` and `summary`. |
| `ingestion/.private/link.key` | Local secret used to derive consistent patient keys across runs. |

## How to interpret the counts

For each file, **input = retained + duplicates + rejected**. The loader uses the same headers as the profiler. Each removed record gets one reason in the private audit table, along with its filename and logical CSV record number. The header is record 1, even when a later record spans multiple lines.

1. Reject rows of the wrong width. A missing file, incorrect header or unreadable CSV aborts the rebuild to avoid publishing incomplete data.
2. Keep the first copy of each distinct full row. Compare all parsed fields before selecting columns, trimming keys or shortening dates, so different same-day events survive.
3. Reject blank patient keys. If distinct patient rows share a trimmed key, reject all conflicting versions. Reject events with no accepted patient.
4. Store only the selected clinical fields and a keyed patient pseudonym. Check every event link and reconcile totals before replacing the previous database. A successful run replaces the prior audit and summary as well.

**Keep the entire `.private` folder out of submissions.** It is ignored by Git. The staging database contains sensitive dates and clinical text and is not encrypted by this loader. Restrict local access. The linkage key must stay secret and stable. Losing it prevents consistent pseudonyms across rebuilds.

## Normalization decisions

The original staging tables are unchanged. Inspect `clean.summary` for retained and rejected totals, `clean.audit` for each correction or rejection and `clean.rule_counts` for overlapping rule counts.

- Dates use the calendar day written in the CSV. Invalid dates and missing required dates cause rejection. Blank death and stop dates become SQL NULL. If a stop predates its start, keep the start to preserve the first exposure and record the cleared stop in the audit.
- The local drug dictionary covers the supplied formulations. For new codes the fallback recognizes known ingredient names at the start of each component. Unrecognized products require review. Search `clean.medication_ingredients` to match individual ingredients in combination products.
- Numeric measurements use a target unit per code. For globulin, multiply g/dL by 10 to get g/L. Treat [iU]/L as an alias for U/L only for codes 1742-6, 1920-8 and 6768-6. For 33914-3, keep only results explicitly labeled mL/min/{1.73_m2}. The mL/min rows have conflicting label and unit information, so they stay in staging pending review.
- Reject unknown numeric codes, unsupported units and nonfinite numbers. Store text results separately from numeric values. Blank units on text results are acceptable. The private tables still contain clinical text and original calendar dates. Researcher access controls remain a later step.
