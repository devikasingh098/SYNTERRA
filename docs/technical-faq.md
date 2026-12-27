# SYNTERRA — Technical FAQ (Judge Preparation)

### 1. Why DuckDB?
The synthetic clinical dataset totals ~340.9 MB across four CSVs, with `observations.csv` alone holding `1,480,409` rows (~244 MB). Loading 1.48M rows into Python objects or browser memory would exhaust memory or cause slow row-by-row loops. DuckDB executes C++ vectorized `read_csv`, window-function deduplication, referential joins, and cohort aggregations in-process inside a single file-backed or in-memory store, processing the full `1,891,032` rows in ~22–27 seconds with bounded memory.

### 2. Why FastAPI?
FastAPI gives SYNTERRA strongly typed Pydantic v2 request/response contracts, automatic OpenAPI schema generation (`/docs`), clean lifespan hooks for managing the DuckDB connection, middleware for request correlation IDs (`X-Request-ID`) and structured JSON logging, and explicit HTTP error semantics (`400` for bad directory/CSV inputs, `403` for privacy isolation violations).

### 3. Why pseudonymization instead of simple masking?
Simple masking (e.g., replacing all patient IDs with `"PATIENT"` or truncating prefixes) destroys the ability to link a patient's diagnosis in `conditions.csv` with their prescriptions in `medications.csv` and lab trends in `observations.csv`. Keyed `HMAC-SHA256` pseudonymization (`SYN-<16-HEX>`) deterministically maps the same patient across all four files—and across repeated pipeline runs using the same secret—without storing or leaking the original identifier.

### 4. How is privacy enforced?
Privacy operates in four layers:
1. **Identifier Stripping:** Twelve direct PII fields (`Id`, `FIRST`, `LAST`, `MAIDEN`, `SSN`, `DRIVERS`, `PASSPORT`, `ADDRESS`, `CITY`, `ZIP`, `LAT/LON`, `BIRTHPLACE`) are dropped prior to analytical storage, and the transient raw-to-pseudonym map is dropped before commit.
2. **Restricted Audit Isolation:** Rejected lab units/values are stored in `restricted_audit_quarantine` without patient IDs and never serialized to frontend tables.
3. **Small-Cell Suppression (`n >= 10`):** Any aggregate cell count in `1..9` returns `value: null` and display `"<10 (suppressed)"`.
4. **Individual-Isolation Guards:** Queries requesting row-level IDs (`include_patient_ids=true`), filtering by a specific `patient_pseudonym`, or specifying `limit < 10` fail immediately with `HTTP 403 Forbidden`.
5. **Log Redaction:** `StructuredJsonFormatter` automatically masks sensitive keys before writing logs.

### 5. How are duplicate rows handled?
Every table applies deterministic `ROW_NUMBER() OVER (PARTITION BY ...)` windowing in DuckDB before insertion, preserving the first occurrence and counting excess rows in `rejection_audit`:
- `observations.csv`: Deduplicated on the full clinical event tuple `(patient_pseudonym, raw_date, encounter_id, loinc_code, raw_value, raw_unit)` so exact full-row repeats (`1,249` rows) are removed without collapsing distinct encounters on the same day.
- `medications.csv`: Deduplicated on `(patient_pseudonym, start_date, stop_date, rxnorm_code, description)` (`93` duplicate rows removed).
- `patients.csv` and `conditions.csv`: `0` duplicates in the reference dataset.

### 6. How are medication names normalized?
All `164` distinct `(CODE, DESCRIPTION)` pairs observed in `medications.csv` were inspected and mapped in `VERIFIED_RXNORM_TO_GENERIC` (`backend/app/pipeline/normalizers.py`) to lowercase generic active ingredients (e.g., `860975` -> `"metformin"`, `314076` -> `"lisinopril"`, `308136` -> `"amlodipine"`). For unseen descriptions in compatible datasets, a deterministic regex strips dosage, route, and brand brackets without inventing RxNorm codes.

### 7. How are HbA1c units normalized?
HbA1c observations are identified via `LOINC 4548-4`. Values in `%`, `percent`, or `pct` are kept directly (`direct_percent`), while IFCC `mmol/mol` values are converted to NGSP `%` using the documented formula $\text{NGSP (\%)} = 0.09148 \times \text{IFCC} + 2.152$. Physiologically implausible values (`< 2.0%` or `> 25.0%`), non-numeric values, and unsupported units (such as `mg/dL`) are rejected and preserved in `restricted_audit_quarantine`.

### 8. How is the research answer calculated?
1. Identify distinct `patient_pseudonym`s in `conditions_standardized` with `snomed_code = '44054006'` (`382` patients).
2. Compute each patient's earliest `start_date` in `medications_standardized` where `LOWER(generic_name) = 'metformin'`.
3. Filter to adults aged 18 or over on that first metformin date using calendar-date arithmetic (`first_metformin_date >= birth_date + INTERVAL 18 YEAR`, yielding `215` patients).
4. Count distinct qualifying patients with at least one `observations_standardized` row where `loinc_code = '4548-4'`, `hba1c_pct > 5.7`, and `observation_date > first_metformin_date` (strictly later calendar day), yielding **`66`**.

*Note:* The interactive Cohort Explorer on the Research Query page (`72` with default filters) uses broad substring matching (`"Diabetes"` including Prediabetes/complications) and `>= 5.7%` across any date, whereas the Primary Research Question strictly enforces `SNOMED 44054006`, age `>= 18`, and `> 5.7%` strictly after `first_metformin_date`.

### 9. How does date-shift invariance work?
Because all clinical logic uses calendar dates as written (`YYYY-MM-DD` without timezone shifting) and evaluates relative durations (`first_metformin_date >= birth_date + 18 years`, `observation_date > first_metformin_date`), shifting all of a patient's dates across all four tables by the same constant offset $\Delta_p$ preserves every inequality. `GET /api/v1/query/date-shift-verification` executes the research query on both unshifted dates and a per-patient deterministic `0..364` day shift, confirming `66 == 66`.

### 10. What are the current limitations?
- **Pseudonymization != Anonymization:** Keyed `HMAC-SHA256` enables deterministic linkage while holding the secret salt; it is not formal anonymization.
- **Implemented vs. Remaining Multi-Query Differencing Limits:** SYNTERRA enforces small-cell suppression (`n < 10`), complementary bucket suppression on stratified views, parent→child sequential differencing blocking, session-comparison overlap warnings, funnel subtraction disclosures, individual-isolation refusal (`HTTP 403`), and CSV formula-injection escaping. However, arbitrary cross-session differencing across unrelated queries is **not** fully prevented without stateful differential-privacy noise.
- **Offline Medication Normalization:** Unseen RxNorm codes outside the verified lookup rely on deterministic string parsing rather than external UMLS/RxNav API calls.
- **Single-Node Storage:** DuckDB targets fast single-node analytical workloads; multi-tenant concurrent write scaling would require a server warehouse and RBAC layer.
