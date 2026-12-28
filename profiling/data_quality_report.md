# Clinical data quality report

Internal profiling of the four source files. Counts describe raw records, including repeats.
No records were changed. These are quality checks, not patient query results.

## File integrity

| File | Rows | Columns | Wrong width | Exact repeats | Blank key | Unknown patient |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| patients.csv | 3,539 | 25 | 0 | 0 | 0 | n/a |
| conditions.csv | 35,874 | 6 | 0 | 0 | 0 | 0 |
| medications.csv | 371,210 | 13 | 0 | 0 | 0 | 0 |
| observations.csv | 1,480,409 | 8 | 0 | 1,249 | 0 | 0 |

Repeated nonblank patient keys beyond the first occurrence: 0.
Exact repeats compare every parsed field before trimming. Rows of the wrong width are counted only in file totals and wrong width.

## Blank fields

Empty and whitespace-only cells are blank. Omitted columns have no blanks.

- **patients** — DEATHDATE (2,000), DRIVERS (55), PASSPORT (104), PREFIX (60), SUFFIX (3,477), MAIDEN (2,424), MARITAL (292), ZIP (1,660)
- **conditions** — STOP (22,007)
- **medications** — STOP (11,819), REASONCODE (83,270), REASONDESCRIPTION (83,270)
- **observations** — ENCOUNTER (69,531), UNITS (51,831)

## Calendar fields

| Field | Date | Timestamp with zone | Timestamp without zone | Blank | Invalid or unsupported |
| --- | ---: | ---: | ---: | ---: | ---: |
| patients.BIRTHDATE | 3,539 | 0 | 0 | 0 | 0 |
| patients.DEATHDATE | 1,539 | 0 | 0 | 2,000 | 0 |
| conditions.START | 35,874 | 0 | 0 | 0 | 0 |
| conditions.STOP | 13,867 | 0 | 0 | 22,007 | 0 |
| medications.START | 0 | 371,210 | 0 | 0 | 0 |
| medications.STOP | 0 | 359,391 | 0 | 11,819 | 0 |
| observations.DATE | 0 | 1,480,409 | 0 | 0 | 0 |

## Drug mapping

- 161 distinct codes and 161 case-insensitive descriptions in complete pairs.
- Codes with multiple descriptions: 0.
- Rows mentioning metformin: 28,065. Distinct nonblank codes: 1.
- 28,065 rows carry RxNorm 860975. The two checks disagree on 0 rows.

## Lab values and units

- 1,372,101 numeric, 108,308 text and 0 other or missing result types.
- 0 numeric values are blank, nonfinite or unparseable.
- 0 numeric and 51,831 text observations lack units.
- 31,234 HbA1c rows (LOINC 4548-4). Of these, 0 lack a valid numeric percentage.
- 5 numeric lab codes use multiple nonblank units. Review compatibility before conversion.
  - LOINC 10834-0 — `g/L` (12,773), `g/dL` (10)
  - LOINC 1742-6 — `U/L` (14,574), `[iU]/L` (10)
  - LOINC 1920-8 — `U/L` (14,574), `[iU]/L` (10)
  - LOINC 33914-3 — `mL/min` (14,640), `mL/min/{1.73_m2}` (17,164)
  - LOINC 6768-6 — `U/L` (14,574), `[iU]/L` (10)
