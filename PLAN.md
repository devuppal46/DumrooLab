# Mini Clinical Data Platform

**Dumroo.ai Hackathon | Problem 3 | Due 28 Dec 2026, 7 PM IST**

Build one private store from four synthetic CSVs. Researchers can count patients by diagnosis, medication or lab result without seeing individual records.

## Research question and reference result

**66 distinct patients** qualify in the supplied folder. Independent checks by drug description and RxNorm code agreed. Recompute on every run without hardcoded IDs or answers.

1. Find each patient's earliest metformin `START` across **all** prescriptions before filtering by age. Include anyone whose 18th birthday falls on or before that day.
2. Require a `Diabetes` diagnosis (SNOMED `44054006`) **on any date**, even after treatment began.
3. Require at least one HbA1c (LOINC `4548-4`) **strictly above 5.7%** on a **later calendar day**. Use dates as written, without timezone conversion. Count each patient once.

## Build order and acceptance criteria

| Workstream | What to implement and verify |
| --- | --- |
| 1. Ingestion | Load patients, conditions, medications and observations into DuckDB. Match every `PATIENT` to `patients.Id`. Privately log file, row number and reason for every removal. Reconcile each file's input with retained, rejected and duplicate rows. |
| 2. Cleaning | Remove exact duplicates before truncating timestamps to preserve distinct same-day events. Validate dates and store `YYYY-MM-DD`. Reject invalid required fields. Keep blank stop dates as unknown. Explain each rule and report rows affected. |
| 3. Drugs and labs | Map codes and descriptions to generic ingredients, including metformin beyond RxNorm `860975`. Standardize each numeric lab to one unit. Log and quarantine ambiguous conversions. Keep text results separate. |
| 4. Privacy | Replace identifying details, including names, addresses and all source IDs, with stable keyed pseudonyms. Drop unnecessary fields. Verify stable joins across reruns and check outputs, logs and errors for leaks. |
| 5. Count API | Use FastAPI and parameterized SQL. Allow diagnosis, drug and lab filters alone or combined, including age at first use and later labs. Return distinct counts only. Refuse all counts below 10 uniformly. |

**Data checks.** Observations contain 1,249 exact repeats. All 51,831 blank units belong to text results. Five numeric codes have multiple units. Convert g/dL to g/L by multiplying by 10. Never silently equate `mL/min` and `mL/min/{1.73_m2}`.

**Written privacy analysis.** Two permitted counts differing by one can reveal membership. Describe tracking overlapping queries across users and blocking comparisons that isolate fewer than ten people. Implementation is optional.

## How to demonstrate the scoring criteria

| Points | Evidence for the judges |
| --- | --- |
| 25 · Correctness | Show the computed answer and audit totals. Test the 18th birthday, an earlier underage start, a late diagnosis, same-day labs, exactly 5.7% and repeated qualifying labs. |
| 25 · Privacy and safety | Inject a wrong HbA1c unit, impossible date and unknown patient separately. Show each rejection reason. Demonstrate suppression at 0 and 9 and release at 10. |
| 20 · Code quality | Separate ingestion, rules, query logic and API. Automate tests. Rerun on a second derived folder with changed IDs and eligibility to prove reuse. |
| 15 · Original thinking | Add a test that duplicates prescriptions and labs, shuffles rows and verifies the same answer. The observed repeats inspired this check. |
| 15 · Demo and explanation | Record a short demo of the answer and failures. Submit one page covering design, limits, omissions and why, plus actual AI use, mistakes and changes or rejections. |

## Delivery

- Provide setup instructions and working code. Proposed command for any compatible folder is `python -m pipeline --data-dir <folder>`. Use only the supplied synthetic data and tests derived from it. Exclude data, databases, passwords and keys from submission.
- **Optional tie-breaker.** Shift every date for each patient by one consistent offset across all four files. Verify unchanged membership, especially around birthdays.
- **15-minute final.** Rehearse explaining the code, answering a new question and changing one rule live.
