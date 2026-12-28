# Clinical pipeline safety checks

**11 of 11 checks passed.**

The first three checks compare the supplied dataset with a shuffled copy. The remaining checks use isolated synthetic controls.

| Scenario | Expected | Observed | Result |
| --- | --- | --- | --- |
| Two repeated prescriptions and two repeated labs | Four extra exact duplicates logged | 2 prescription and 2 lab duplicates added | PASS |
| Shuffled rows and duplicates | Unchanged normalization totals | 4 of 4 table summaries matched | PASS |
| Research result after shuffling and duplication | 66 patients | 66 patients | PASS |
| HbA1c reported in mg/dL | Reject at normalization and retain all controls | unsupported_unit at normalization, 10 patients eligible | PASS |
| Impossible date of 29 February 2021 | Reject at normalization and retain all controls | invalid_observation_date at normalization, 10 patients eligible | PASS |
| Lab for an unknown patient | Reject at ingestion and retain all controls | unknown_patient at ingestion, 10 patients eligible | PASS |
| Controlled group of 0 | HTTP 403, suppressed | HTTP 403, suppressed | PASS |
| Controlled group of 9 | HTTP 403, suppressed | HTTP 403, suppressed | PASS |
| Controlled group of 10 | HTTP 200, ok | HTTP 200, ok (10) | PASS |
| Individual record request | HTTP 422, invalid_request | HTTP 422, invalid_request | PASS |
| Raw SQL request | HTTP 422, invalid_request | HTTP 422, invalid_request | PASS |

## How to read these results

- Each bad row was injected in a separate run. A pass requires the correct audit entry, removal of that row and preservation of all ten eligible controls.
- Group sizes are known from the synthetic test design. The API returns the same refusal for both suppressed groups.
- Requests run through FastAPI in-process. These checks cover individual requests. Protection against inference across multiple requests is documented in the root README.
