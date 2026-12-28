# Mini Clinical Data Platform

Profile four synthetic clinical CSVs and load selected fields into a private DuckDB database. The original CSVs stay unchanged.

## Setup

Use Python 3.11 or newer. Run these commands from the project root in PowerShell. Skip the first command if the virtual environment already exists.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run the two stages

Point `--data-dir` at a folder containing `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`.

```powershell
.\.venv\Scripts\python.exe -m profiling.data_profiling --data-dir .\coherent-clinical-data-csv --report
.\.venv\Scripts\python.exe -m ingestion --data-dir .\coherent-clinical-data-csv
.\.venv\Scripts\python.exe -m unittest -v
```

The first command writes an aggregate report. The second builds a temporary database with `duckdb.connect()` and replaces the previous database only after validation. The last command runs all test suites.

## Inspect DuckDB locally

Generate a read-only snapshot after each ingestion run. Open it in a browser to inspect row counts, removal reasons and the column names and types of all six tables. The snapshot omits individual records.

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
| `ingestion/overview.py` | Reads DuckDB in read-only mode and creates a local HTML snapshot. |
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

This step preserves the original clinical values. Date validation, generic drug names, lab unit conversion and researcher-facing access controls belong to later steps.
