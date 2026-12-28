# Mini Clinical Data Platform

Profile four synthetic clinical CSVs, normalize selected fields in DuckDB and count eligible patients. The original CSVs stay unchanged.

## Setup

Use Python 3.11 or newer. Run these commands from the project root in PowerShell. Skip the first command if the virtual environment already exists.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Prepare the data and run the research query

Point `--data-dir` at a folder containing `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`.

```powershell
.\.venv\Scripts\python.exe -m profiling.data_profiling --data-dir .\coherent-clinical-data-csv --report
.\.venv\Scripts\python.exe -m ingestion --data-dir .\coherent-clinical-data-csv
.\.venv\Scripts\python.exe -m normalization
.\.venv\Scripts\python.exe -m privacy --data-dir .\coherent-clinical-data-csv
.\.venv\Scripts\python.exe -m research
.\.venv\Scripts\python.exe -m unittest -v
```

Profiling writes an aggregate report. Ingestion replaces the previous database only after validation. Run normalization after every ingestion to rebuild the `clean` schema in the same database. The privacy command checks the approved clinical columns, patient linkage and orphan records. It exits with a failure code if any check fails. Research reads the normalized tables and prints a privacy-checked result. The last command runs all test suites.

## Run the safety demonstration

Use this command from the project root. The API server does not need to be running.

```powershell
.\.venv\Scripts\python.exe -m safety_tests --data-dir .\coherent-clinical-data-csv
```

The suite builds temporary databases, runs ingestion, normalization and privacy checks, then sends requests through FastAPI in the same process. It leaves the source files and the demo database untouched. The command returns a nonzero exit code if any check fails.

| Demonstration | What must happen |
| --- | --- |
| Shuffled prescriptions and observations | Shuffle blocks of up to 4,096 records. Add two copies of one prescription and two copies of one lab. Verify four additional duplicate entries, identical normalization totals and the same research response on both API routes. |
| HbA1c in mg/dL | Normalization rejects the injected row as `unsupported_unit`. |
| 29 February 2021 | Normalization rejects the impossible date as `invalid_observation_date`. |
| Unknown patient | Ingestion rejects the lab as `unknown_patient`. |
| Threshold of ten | Controlled groups of zero and nine receive identical HTTP 403 refusals without a count. Ten returns HTTP 200 and the count. |
| Individual records or raw SQL | Both requests receive HTTP 422 without echoing the submitted values. |

Each bad row runs separately alongside ten valid synthetic controls. The suite checks the exact audit entry, the absence of the bad row from the clean table and the result for the controls. The known group sizes come from the test design. They reveal no suppressed counts from the supplied dataset.

Open [the safety report](safety_tests/report.md) for the demo. The same checks are available as [JSON](safety_tests/report.json) for the operator dashboard. Both reports are regenerated on each run. The ordinary unit test command uses a small temporary dataset to check the suite itself.

## Research question

Run `python -m research` with the project environment active. The command uses the existing database and returns a JSON count or a fixed status.

1. Find the earliest metformin start for each patient across formulations and combination products. Require the patient to have reached age 18 by that first day. A later prescription cannot change eligibility. DuckDB calendar arithmetic treats February 28 as the anniversary of a February 29 birth in non-leap years.
2. Require a type 2 diabetes diagnosis (SNOMED 44054006) on any date, even after the test.
3. Require a single HbA1c result (LOINC 4548-4) above 5.7% on a strictly later calendar day. Exactly 5.7% and same-day results are excluded. Count each patient once.

For a different question, override individual criteria. This example keeps the same drug, diagnosis and lab and changes the minimum age and threshold.

```powershell
.\.venv\Scripts\python.exe -m research --min-age-at-first-use 40 --lab-above 6.5
```

## Run CohortLab

After preparing the data, build the React frontend once with Node.js 24 and npm. Repeat the build after frontend changes. FastAPI serves the generated files and the API on the same port.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Start the app from the project root. Keep this terminal open and press Ctrl+C to stop it.

```powershell
.\.venv\Scripts\python.exe -m api
```

Open [Research Explorer](http://127.0.0.1:8000/). It runs the hackathon query against DuckDB on load. To demonstrate the privacy rule, change the HbA1c threshold to 500 and select **Run query**. The supplied dataset returns **Count withheld**. Use **Load preset** to restore the original question.

**Save query** stores the name and filters in this browser. The history holds the last 25 successful or suppressed results in the current tab. Rerunning a query always calls the server. For local UI development, keep FastAPI running and use `npm.cmd --prefix frontend run dev` in another terminal.

### Optional operator reports

Overview, Data quality and Privacy & safety are locked by default. To demonstrate them, start the server with a temporary token using these commands in the same PowerShell window.

```powershell
$env:COHORT_OPERATOR_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
$env:COHORT_OPERATOR_TOKEN | Set-Clipboard
.\.venv\Scripts\python.exe -m api
```

Select **Overview** and paste the token. Reports show aggregate ingestion and normalization totals from DuckDB and the last saved safety run. **Lock reports** or reload to clear the in-memory report. Keep the token private and clear the clipboard after use.

### Optional single-service container

The Dockerfile builds React and runs FastAPI. The image excludes the source CSVs, DuckDB database and linkage key. Mount the prepared synthetic database read-only. The container user needs read access to that file.

```powershell
docker build -t cohortlab .
$db = (Resolve-Path .\ingestion\.private\clinical.duckdb).Path
docker run --rm -p 127.0.0.1:8000:8000 --mount "type=bind,source=$db,target=/app/ingestion/.private/clinical.duckdb,readonly" cohortlab
```

For hosted use, provide the database at the same path on a private volume. The server reads `PORT` and defaults to 8000. Only operator reports require authentication. Keep the demo restricted to synthetic data.

## FastAPI routes

Open the [interactive API docs](http://127.0.0.1:8000/docs) or [run the research question as JSON](http://127.0.0.1:8000/api/research). Existing JSON clients can still use `/health`, `/research` and `/count`. Browser navigation to `/research` opens the explorer.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Check that the HTTP process is running. This does not query DuckDB. |
| `GET /api/catalog` | Read the reference query, supported ingredients, lab units and reporting threshold. |
| `GET /api/research` | Run the complete hackathon question through the same count service as the CLI. |
| `POST /api/count` | Accept a JSON object containing only the filters described below. Do not put filters in the URL. |
| `GET /api/operator` | Read aggregate pipeline reports with the server-configured bearer token. |

To run a custom query from another PowerShell terminal, use the following example.

```powershell
$filters = @{
    diagnosis = "44054006"
    ingredient = "metformin"
    min_age_at_first_use = 18
    lab_code = "4548-4"
    lab_above = 5.7
    lab_after_first_use = $true
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/count' -ContentType 'application/json' -Body $filters
```

An allowed count returns HTTP 200. A count below 10 returns HTTP 403 with `{"status":"suppressed"}`. Invalid filters return HTTP 422 and an unavailable database returns HTTP 503. These refusals contain no patient counts or submitted values. The launcher disables access logging and responses request no caching.

## Researcher access

Keep DuckDB, the source files, the linkage key, the audit tables and operator reports private. Direct filesystem access bypasses the application controls. The database contains dates and clinical text, even after patient IDs have been pseudonymized.

The internal Python interface accepts structured filters and returns only a distinct patient count or a fixed status. For example, this request counts patients with a numeric HbA1c above 5.7% at any time.

```python
from privacy.access import CountService

result = CountService().count({"lab_code": "4548-4", "lab_above": 5.7})
```

Combine a SNOMED `diagnosis`, a generic `ingredient` and a paired `lab_code` and `lab_above` as needed. Each condition must hold for the same patient. Lab thresholds use the normalized unit for the code. With an ingredient, set `min_age_at_first_use` to a whole number of years from 0 through 150. With both ingredient and lab filters, set `lab_after_first_use` to `True` to require a later test. Omit these optional filters for any-age, any-time queries. SQL, requested output columns, patient keys and arbitrary filters are refused. The database path is trusted application configuration.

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
| `requirements.txt` | Pins DuckDB, FastAPI, Pydantic, Uvicorn and the HTTPX test client. |
| `api/app.py` | Exposes the structured count API with generic refusals and interactive documentation. |
| `api/dashboard.py` | Serves the React build, filter catalog and restricted operator summaries. |
| `frontend/src/main.tsx` | Manages navigation, saved filters, session history and API requests. |
| `frontend/src/Explorer.tsx` | Builds queries and displays counts, suppression and plain-language summaries. |
| `frontend/src/Operations.tsx` | Displays operator reports and safety checks. |
| `frontend/src/data.ts` | Defines shared types, filter labels, presets and the count client. |
| `frontend/src/styles.css`, `Helix.tsx`, `mark.svg` | Provide responsive styling, the result illustration and the brand mark. |
| `api/__main__.py` | Starts Uvicorn on the local loopback address. |
| `api/test_api.py` | Tests requests, response privacy and the suppression threshold against temporary DuckDB data. |
| `safety_tests/fixtures.py` | Creates a shuffled copy and small controlled CSV inputs. |
| `safety_tests/runner.py` | Verifies audit reasons, clean records, cohort stability and HTTP responses. |
| `safety_tests/__main__.py` | Runs the safety suite and writes aggregate Markdown and JSON reports. |
| `safety_tests/test_safety.py` | Checks report generation, input preservation and failure redaction. |
| `profiling/data_profiling.py` | Checks the source files and generates `profiling/data_quality_report.md`. |
| `profiling/test_data_profiling.py` | Checks profiling rules and guards against disclosing source values. |
| `ingestion/__main__.py` | Accepts the input folder and prints aggregate counts. |
| `ingestion/load.py` | Validates headers and links, records removals and builds DuckDB tables. |
| `privacy/pseudonymization.py` | Manages the local secret and generates a stable pseudonym for each accepted patient before ingestion writes to DuckDB. |
| `privacy/test_pseudonymization.py` | Checks consistent pseudonyms and rejection of invalid keys. |
| `privacy/access.py` | Validates filters, binds query parameters and suppresses small counts. |
| `privacy/checks.py` | Checks the clinical schema and verifies patient pseudonyms against the source file. |
| `privacy/test_access.py` | Tests suppression, invalid filters, generic errors and broken patient links. |
| `research/cohort.py` | Defines the research question and builds a parameterized distinct-patient count. |
| `research/__main__.py` | Runs the question through the count service with optional overrides. |
| `research/test_cohort.py` | Checks timing, age, repeated events, drug combinations and suppression from CSV through DuckDB. |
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
- Reject unknown numeric codes, unsupported units and nonfinite numbers. Store text results separately from numeric values. Blank units on text results are acceptable. The private tables still contain clinical text and original calendar dates. The researcher interface only returns aggregate results.
