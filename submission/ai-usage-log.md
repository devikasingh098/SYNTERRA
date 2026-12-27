# SYNTERRA — AI Usage Log

This log documents how AI assistance was used during the design, implementation, and verification of SYNTERRA, including defects caught and adjustments made.

---

## 1. What AI Was Used For

- Scaffolding the monorepo structure (`backend/` FastAPI + DuckDB + Pytest; `frontend/` React + TypeScript + Vite + Tailwind CSS + Recharts).
- Authoring DuckDB SQL staging, deduplication, calendar-date parsing, and `HMAC-SHA256` pseudonymization pipelines.
- Writing Pytest unit, adversarial bad-input, privacy-leakage, and date-shift invariance test suites.
- Implementing the six clinical frontend views and documentation.

---

## 2. What AI Got Wrong & What Was Changed or Rejected

1. **Unverified RxNorm-to-Generic Mapping Guesses (Caught & Replaced):**
   - *Initial AI mistake:* Before inspecting the real `medications.csv`, an initial RxNorm dictionary mapped several codes from memory (e.g., mapping `308136` to `amoxicillin`, `197319` to `albuterol`, `197591` to `digoxin`, and `105078` to `losartan`).
   - *Fix applied:* Ran DuckDB discovery across all **164** distinct `(CODE, DESCRIPTION)` pairs in `medications.csv` (`371,210` rows) and replaced every entry in `VERIFIED_RXNORM_TO_GENERIC` with exact verified mappings (`308136 -> amlodipine`, `197319 -> allopurinol`, `197591 -> diazepam`, `105078 -> penicillin g`, etc.).

2. **DuckDB `ALTER TABLE ... ADD COLUMN IF NOT EXISTS ... NOT NULL` Failure (Caught & Fixed):**
   - *Initial AI mistake:* Added `NOT NULL` constraints inside forward-compatibility `ALTER TABLE` migration statements in `database.py`, which raised `ParserException: Adding columns with constraints not yet supported` when connecting to DuckDB.
   - *Fix applied:* Removed `NOT NULL` from `ALTER TABLE` migration statements while retaining `NOT NULL` in `CREATE TABLE IF NOT EXISTS`.

3. **DuckDB ART Index Constraint on Repeated In-Transaction Refresh (Caught & Fixed):**
   - *Initial AI mistake:* Defined `PRIMARY KEY` on standardized tables while executing `DELETE` + `INSERT` inside the same transaction for repeatable pipeline runs. Pytest's repeatability test caught `ConstraintException: Duplicate key` on Run 2 due to DuckDB's ART index behavior inside uncommitted transactions.
   - *Fix applied:* Removed redundant `PRIMARY KEY` constraints on the standardized analytical tables (since deduplication is already enforced deterministically via `ROW_NUMBER()` before insertion) and verified repeatable runs pass cleanly.

4. **Observation Deduplication Key Over-Collapsing Same-Day Encounters (Caught & Refined):**
   - *Initial AI mistake:* Initially partitioned `observations.csv` deduplication by `(patient_pseudonym, obs_date, loinc_code, raw_value, raw_unit)`, which would have collapsed distinct encounters occurring at different timestamps on the same calendar day (`1,581` vs `1,249` true exact duplicates).
   - *Fix applied:* Included `raw_date` (full timestamp) and `encounter_id` in the deduplication partition key so only the **1,249** true exact duplicate rows are removed while preserving distinct clinical encounters.

5. **Synthetic Data Fabrication Guard (Rejected):**
   - Prior to locating the official dataset, strict verification prevented generating placeholder clinical CSVs or mock statistics. All numbers reported by SYNTERRA come exclusively from DuckDB queries over real ingested data.
