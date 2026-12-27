# SYNTERRA — Hackathon Submission Checklist

- [x] **One-Command Pipeline Execution:** `python -m app.pipeline.run --input-dir "<PATH>"` processes any compatible 4-file CSV folder with zero hardcoded paths or answers.
- [x] **All Four Real CSVs Inspected & Processed:** `patients.csv` (`3,539`), `conditions.csv` (`35,874`), `medications.csv` (`371,210`), `observations.csv` (`1,480,409`) -> `1,891,032` read, `1,889,620` accepted, `1,412` rejected with explicit reasons.
- [x] **No Silent Drops:** Every rejected row is recorded in `rejection_audit` by source file, stage, and reason code (`DUPLICATE_OBSERVATION_RECORD`: `1,249`; `DUPLICATE_MEDICATION_RECORD`: `93`; `INVALID_STOP_DATE`: `70`).
- [x] **Normalization Documented & Verified:** Calendar dates (`YYYY-MM-DD` as written), verified RxNorm generic medications (`371,047`), and HbA1c LOINC `4548-4` (`31,233`).
- [x] **Privacy & Pseudonymization:** Direct PII stripped; `HMAC-SHA256` (`SYN-*`) pseudonyms deterministic across reruns; `n < 10` suppression active; individual isolation blocked (`HTTP 403`).
- [x] **Primary Research Question Verified:** Independently verified on raw CSVs and standardized DuckDB tables (`382` T2D -> `215` adults >=18y starting metformin -> **`66`** with HbA1c > 5.7% strictly after first metformin date).
- [x] **Optional Bonuses Implemented:** Per-patient constant date-shift invariance verification (`66 == 66`) + interactive Validation Lab live guard probe runner.
- [x] **Automated Test Suite Passing:** `18/18` Pytest tests passing (including bad-input, malformed CSV, privacy leakage, repeatability, date-shift invariance, and 50k-row streaming load).
- [x] **Frontend Build & QA Verified:** `tsc --noEmit` (`0` errors), `vite build` (`0` errors), all 6 Studio pages verified in desktop & mobile viewports.
- [x] **Data & Secrets Excluded:** `.gitignore` excludes `*.csv`, `*.duckdb`, `.env`, `.env.*`, `.venv/`, `node_modules/`, and `submission/` contains documentation and instructions only (zero clinical data or secrets).
