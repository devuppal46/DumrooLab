# dumrooLab

A clinical data platform that lets researchers count patients by diagnosis, medication and lab result without exposing individual records. Built with Python, DuckDB, FastAPI and React.

## Research result

**66 of 215 patients prescribed metformin** met all three criteria in the supplied synthetic dataset.

```mermaid
flowchart TD
    A["Earliest metformin start per patient"] --> B{"Age 18 or older at first use?"}
    B -->|Yes| C{"Type 2 diabetes on any date?"}
    C -->|Yes| D{"HbA1c above 5.7% on a later day?"}
    D -->|Yes| E["Count the patient once"]
    B -->|No| F["Exclude"]
    C -->|No| F
    D -->|No| F
```

The [query](research/cohort.py) uses SNOMED `44054006` for diabetes and LOINC `4548-4` for HbA1c. It compares calendar dates as written. Same-day tests and results of exactly 5.7% do not qualify.

## Quick start

Use Python 3.11+ and run these PowerShell commands from the repository root. Point `--data-dir` to a folder containing `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pipeline --data-dir .\coherent-clinical-data-csv
```

The pipeline prints audit totals and returns `{"status":"ok","count":66}` for the supplied files.

### Run the web app

Build the frontend with Node.js 24 and npm, then start FastAPI.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m api
```

[Research Explorer](http://127.0.0.1:8000/) · [API docs](http://127.0.0.1:8000/docs) · [Research result](http://127.0.0.1:8000/api/research)

## Data pipeline

```mermaid
flowchart TD
    CSV["Four synthetic CSVs"] --> Load["Validate rows and patient links"]
    Load -->|Duplicates or invalid rows| Audit["Private audit log"]
    Load -->|Accepted rows| Stage[("DuckDB staging with patient pseudonyms")]
    Stage --> Normalize["Standardize dates, drug ingredients and lab units"]
    Normalize -->|Corrections or rejections| Audit
    Normalize -->|Retained rows| Clean[("Clean clinical tables")]
    Clean --> Verify{"Schema and patient links verified?"}
    Verify -->|Yes| Query["Run the research query"]
    Verify -->|No| Stop["Stop the pipeline"]
```

| Supplied data | Rows | Handling |
| --- | ---: | --- |
| Input | 1,891,032 | Check all four files against the expected schema |
| Exact duplicates | 1,249 | Remove before shortening timestamps to preserve distinct same-day events |
| Ambiguous kidney function units | 14,640 | Keep in staging because the units lack a clear conversion |
| Clean records | **1,875,143** | Include 70 prescriptions with invalid stop dates cleared and starts preserved |

[Data quality report](profiling/data_quality_report.md) · [Normalization rules](normalization/rules.py)

## API and privacy

Use `GET /api/research` for the reference question or `POST /api/count` for custom filters. `GET /api/catalog` lists supported ingredients and lab units.

```mermaid
flowchart LR
    A["Count request"] --> B{"Valid filters?"}
    B -->|No| C["422 Invalid request"]
    B -->|Yes| D{"At least 10 distinct patients?"}
    D -->|No| E["403 Count withheld"]
    D -->|Yes| F["200 Count only"]
```

The loader drops direct identifiers and replaces patient IDs with stable keyed pseudonyms. Keep `ingestion/.private/` private and preserve `link.key` across rebuilds. Only use synthetic data.

**Privacy limit.** Subtracting two allowed counts can reveal one person's membership. A shared deployment should track released groups across users and block comparisons that isolate fewer than ten people. The current API enforces the threshold per query.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover
.\.venv\Scripts\python.exe -m safety_tests --data-dir .\coherent-clinical-data-csv
```

The [safety report](safety_tests/report.md) covers invalid dates, wrong units, unknown patients, count suppression and result stability after shuffling and duplicating rows.

**Data source** · MITRE Coherent Data Set, synthetic clinical records under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
