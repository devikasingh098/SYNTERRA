# SYNTERRA — Design Decisions, Limitations & Omissions

## 1. Core Design Decisions

1. **In-Process Analytical Execution (DuckDB):**  
   Rather than loading `1,891,032` rows (~340.9 MB across four CSVs) into Python lists or browser memory, SYNTERRA uses DuckDB's C++ vectorized `read_csv` streaming reader and SQL engine. Temporary staging tables exist only inside the ingestion transaction, processing the full dataset in ~22–27 seconds with bounded memory.
2. **Calendar-Date Preservation:**  
   `patients.csv` and `conditions.csv` store date-only strings (`YYYY-MM-DD`), while `medications.csv` and `observations.csv` store UTC timestamps (`YYYY-MM-DDTHH:MM:SSZ`). SYNTERRA extracts the leading `YYYY-MM-DD` substring directly as written without timezone conversion so local offsets never shift a clinical event across calendar midnight.
3. **Auditable Quarantine Instead of Silent Drops:**  
   Every rejected row is accounted for by `(source_file, processing_stage, reason_code)` in `rejection_audit` (`INVALID_STOP_DATE`: `70` rows in `medications.csv` where `STOP < START`; `DUPLICATE_MEDICATION_RECORD`: `93`; `DUPLICATE_OBSERVATION_RECORD`: `1,249`). Unsupported HbA1c units also preserve `(original_value, original_unit)` in `restricted_audit_quarantine` without patient IDs.
4. **Verified Drug & Lab Normalization:**  
   All 164 distinct `(CODE, DESCRIPTION)` medication pairs observed in `medications.csv` are mapped to lowercase generic active substances via verified RxNorm mappings (with deterministic suffix stripping for unseen descriptions). HbA1c (`LOINC 4548-4`) retains `%` directly and converts `mmol/mol` using the documented IFCC-to-NGSP equation ($\text{NGSP \%} = 0.09148 \times \text{IFCC} + 2.152$).
5. **Keyed Pseudonymization + Small-Cell Suppression (`n >= 10`):**  
   Direct identifiers (`Id`, `FIRST`, `LAST`, `MAIDEN`, `SSN`, `DRIVERS`, `PASSPORT`, `ADDRESS`, `CITY`, `ZIP`, `LAT`, `LON`, `BIRTHPLACE`) are stripped before persistence. Patient IDs are replaced deterministically with `HMAC-SHA256` tokens (`SYN-<16-HEX>`) using `SYNTERRA_PSEUDONYM_SALT`. Staging/production configs reject the default development placeholder salt (`config.py`). Aggregate queries refuse individual-isolation parameters (`HTTP 403`) and suppress counts `1–9` as `<10 (suppressed)`.
6. **Research Question vs. Exploratory Cohort Builder:**  
   The Primary Research Question computes **66** strictly from `SNOMED 44054006`, age `>= 18` at earliest `metformin` `START`, and `HbA1c > 5.7%` on a strictly later calendar day. The separate interactive Cohort Explorer intentionally supports broad substring filtering (e.g., `LOWER(description) LIKE '%diabetes%'`, including Prediabetes/complications) and inclusive `HbA1c >= 5.7%` across any date (`72` patients under default filters).

---

## 2. Defending Against Multi-Query Differencing Attacks (Written Design)

While SYNTERRA blocks single-query small-cell disclosure (`n < 10`) and individual filters, an adversary could issue two overlapping aggregate queries whose counts differ by 1 (e.g., *"patients with Diabetes"* = `382` vs. *"patients with Diabetes excluding one narrow demographic slice"* = `381`) to infer attributes of that excluded individual. To defend against sequential differencing in production:

1. **Query-Set Overlap & Difference Auditing:** Track query predicate bitsets per analyst session and reject any new query whose symmetric cohort difference $|Q_{\text{new}} \triangle Q_{\text{prev}}|$ against prior queries falls in `[1, 9]`.
2. **Per-Session Privacy Budget (Differential Privacy):** Inject calibrated Laplace/Gaussian noise into aggregate counts under a bounded per-analyst $\varepsilon$-budget so sequential differencing yields bounded statistical uncertainty instead of exact single-patient inference.
3. **Coarse Attribute Binning:** Restrict demographic filters to coarse intervals (10-year age brackets, state-level geography) and cap simultaneous filter conjunction depth.

---

## 3. Limitations & Intentional Omissions

- **Pseudonymization Is Not Guaranteed Anonymization:** Keyed HMAC-SHA256 links longitudinal events deterministically when the secret salt is held, so protecting `SYNTERRA_PSEUDONYM_SALT` and suppressing small cells remain mandatory.
- **Unmapped Free-Text Medications:** Unseen medications outside the verified RxNorm table fall back to deterministic formulation-suffix stripping rather than calling external UMLS/RxNav APIs at runtime (keeping ingestion offline-capable and reproducible).
- **Single-Node DuckDB Storage:** DuckDB excels at multi-million-row single-node analytics for this ~340 MB scale; multi-tenant concurrent writes or enterprise RBAC would require a server database and auth gateway.
- **Multi-Query Differencing Noise:** While SYNTERRA enforces minimum cell suppression (`n < 10`), complementary suppression on stratified buckets, parent→child sequential differencing blocking, overlap warnings in `compare_sessions`, and funnel subtraction risk disclosures, exact cross-session differencing across arbitrary unrelated queries cannot be eliminated without stateful differential-privacy noise.
- **Content-Based Dataset Fingerprint:** `get_dataset_fingerprint()` computes an order-independent, duplicate-sensitive SHA-256 hash (`COUNT(*)`, `BIT_XOR(hash)`, `SUM(CAST(hash AS HUGEINT))`) over the clinical content of all four standardized tables, excluding `run_id` and ingestion timestamps. Identical standardized datasets yield the exact same `DSFP-*` fingerprint across fresh runs, while any content change yields a different hash. `run_id` remains preserved separately in `ingestion_runs` for ingestion history.
- **Synthetic HbA1c Floor & Before/After Comparability:** Raw `observations.csv` contains repeated HbA1c (`LOINC 4548-4`) values below `4.0%` (minimum `2.3%`), accepted verbatim within `[2.0%, 25.0%]`. In the T2D + metformin before/after summary, SYNTERRA computes **patient-level means** (`PRE = 6.74%` across `10` pts / `38` obs; `POST = 4.28%` across `206` pts / `9,562` obs) alongside observation-level means (`6.70%` / `3.58%`) and suppresses the paired cohort (`<10 (suppressed)`), warning judges not to interpret unpaired synthetic averages as causal treatment effects.
