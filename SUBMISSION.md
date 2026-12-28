# dumrooLab | Problem 3 submission notes

**Result.** The four supplied synthetic files yield **66 distinct patients**. Both API routes and the CLI agree. A separate calculation from the raw CSVs used medication descriptions and decimal lab values and selected the same patients.

## Design

Python reads the files and DuckDB stores staging and clean tables together. Exact duplicates are detected before timestamps are shortened, so two events on the same day can survive. Every removal has a private file, logical row number and reason. Of 1,891,032 input rows, 1,249 were repeats and 14,640 had ambiguous eGFR units. The clean tables retain 1,875,143 rows, including 70 prescriptions whose reversed stop dates were cleared.

The query finds the first metformin date across products before checking age. A diagnosis of diabetes on any date qualifies. At least one HbA1c must exceed 5.7% on a later calendar day. Multiple qualifying tests count once.

The loader drops unnecessary identifiers and links tables using keyed patient pseudonyms. FastAPI accepts structured filters. DuckDB suppresses counts below ten. The source verifier checks every retained event against its original patient, catching incorrect links even when the assigned patient exists.

## Limits and choices

The dictionary covers the supplied products. Ambiguous units remain in staging because the files do not establish a reliable conversion. Original dates and clinical text remain private. Optional date shifting was omitted to preserve the supplied dates and avoid changing age at first use.

Two allowed counts can expose a single person's membership by subtraction. A shared service should track released cohorts across users and block comparisons that isolate groups smaller than ten. This remains a design proposal. Direct database access bypasses the API.

The supplied repeats inspired the shuffle-and-duplicate test. It adds four duplicate rows and checks that the normalized totals and research result stay unchanged. Separate fixtures exercise an invalid date, wrong unit and unknown patient.

## AI use and corrections

ChatGPT and Codex assisted with the implementation review, SQL and CSV cross-checks, regression tests, pipeline launcher and documentation. Comparing the dictionary with all 239 descriptions for code 857005 exposed a hydrocodone product classified as oxycodone. The mapping was corrected and a conflict check added. An AI-assisted whitespace change also altered column casing. The privacy verifier caught the mismatch, and the lowercase schema was restored. The review kept unusual protein and globulin values at their stated scale because the data did not justify guessing a correction.
