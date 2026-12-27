# SYNTERRA — Presentation & Demo Scripts

---

## Part A: 5-Minute Full Demonstration Script

### 0:00 – 0:45 | Introduction & Problem Statement
> "Hi everyone, I'm presenting **SYNTERRA** — a clinical research data infrastructure platform built for Problem 3.
>
> Clinical researchers rarely receive clean, unified tables. They receive fragmented exports—patient demographics loaded with direct identifiers like SSNs and addresses, diagnoses in SNOMED codes, prescriptions using full-string drug descriptions with UTC timestamps, and massive lab tables exceeding a million rows. If you drop malformed rows silently, your cohort counts drift; if you leak identifiers or small subgroup counts, you compromise patient privacy.
>
> SYNTERRA solves this by streaming all four clinical CSVs into an in-process DuckDB analytical engine, auditing every rejected row, normalizing dates, medications, and labs deterministically, pseudonymizing patient identities with keyed HMAC-SHA256, and enforcing a privacy-guarded query API with small-cell suppression below 10."

### 0:45 – 1:45 | Raw Dataset & One-Command Ingestion Pipeline
> "Let's look at the raw dataset: 340.9 MB across four files — `patients.csv` (3,539 rows), `conditions.csv` (35,874 rows), `medications.csv` (371,210 rows), and `observations.csv` (1,480,409 rows) — totaling 1,891,032 records.
>
> Notice there are no hardcoded paths or answers anywhere in the codebase. We run one command pointing `--input-dir` to any compatible folder:
> `python -m app.pipeline.run --input-dir "C:\Users\Hp\synterra-data"`
>
> In ~25 seconds, DuckDB streams all 1.89 million rows without ever loading them into browser memory. Every single row is accounted for: **1,889,620 accepted** and **1,412 rejected**—zero silent drops."

### 1:45 – 2:45 | Data Quality & Rejection Audit (Switch to `03 Data Quality` Tab)
> "Here in the **Data Quality** workspace, we see exact per-file accounting:
> - `observations.csv` had **1,249 exact full-row duplicates**, which were removed deterministically while preserving separate clinical encounters on the same day.
> - `medications.csv` had **93 duplicate prescription rows** and **70 rows where the `STOP` date preceded the `START` date** (`INVALID_STOP_DATE`), all explicitly logged in DuckDB's `rejection_audit` table with zero patient IDs exposed.
> - All **371,047** accepted medication rows were normalized to verified generic active ingredients, and **31,233** HbA1c observations (`LOINC 4548-4`) were standardized to `%`."

### 2:45 – 3:35 | Privacy Protection & Research Answer (Switch to `04 Privacy Center` & `05 Research Query` Tabs)
> "In **Privacy Center**, you can see all 12 direct identifiers—names, SSN, driver's license, passport, street address, coordinates—are stripped before persistence. Original IDs are replaced deterministically with `HMAC-SHA256` tokens (`SYN-*`) using a secret key from environment config, and we explicitly note that keyed pseudonymization is not guaranteed anonymization.
>
> Now let's answer the research question in **Overview** and **Research Query**:
> *How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?*
>
> Using calendar dates as written—so UTC timestamps never shift across midnight—DuckDB identifies **382** patients with Type 2 Diabetes (`SNOMED 44054006`), **215** who were adults aged 18+ when starting metformin, and **66** who had at least one HbA1c (`4548-4`) strictly above `5.7%` on a strictly later calendar day.
>
> In our **Cohort Explorer**, any subgroup with 1 to 9 patients—like the Diabetes Range `>= 6.5%` slice in the default filtered view—is automatically masked as `<10 (suppressed)`. And clicking **Verify Individual-Isolation Block** returns `HTTP 403 Forbidden` because row-level patient exports are blocked."

### 3:35 – 4:30 | Bad-Input Tests & Date-Shift Bonus (Switch to `06 Validation Lab` Tab)
> "Finally, in **Validation Lab**, let's click **Run All Live Guard Probes**. All 6 live backend probes pass: DuckDB health, pseudonym verification, bad-directory rejection (`HTTP 400`), individual-isolation block (`HTTP 403`), micro-limit `limit < 10` block (`HTTP 403`), and **Date-Shift Invariance**—which shifts every patient's dates across all four tables by a constant offset and confirms the answer stays **`66 == 66`**. Our automated Pytest suite also tests unsupported HbA1c units (`mg/dL` quarantined without PII), impossible dates (`2021-02-30`), malformed empty CSVs, unknown patient foreign keys, content-based fingerprinting, privacy/differencing guards, execution-level clinical benchmarks, and 50k-row streaming load."

### 4:30 – 5:00 | Architecture, Limitations & Close
> "Our architecture keeps DuckDB for vectorized analytics, FastAPI + Pydantic for typed contracts and privacy enforcement, and React + TypeScript for a focused clinical intelligence studio. Key honest limitations include single-node storage and documenting—rather than injecting differential privacy noise for—multi-query sequential differencing. Thank you!"

---

## Part B: 90-Second Elevator Demo Script

> "SYNTERRA turns fragmented, million-row clinical CSV exports into a standardized, privacy-guarded research platform.
>
> Using a single CLI command (`python -m app.pipeline.run --input-dir ...`), DuckDB streams all four files—340 MB and **1,891,032 rows**—in ~25 seconds. Nothing is silently dropped: **1,889,620** rows are standardized and **1,412** anomalies—1,249 duplicate observations, 93 duplicate prescriptions, and 70 invalid `STOP < START` medication dates—are quarantined in an auditable rejection log without exposing patient IDs.
>
> Direct identifiers like names, SSNs, and addresses are stripped, patient IDs are replaced via keyed `HMAC-SHA256` pseudonyms, medications are normalized to generic names, and HbA1c labs (`LOINC 4548-4`) are standardized to `%`.
>
> On the research question—*adults >=18 with Type 2 Diabetes (`SNOMED 44054006`) starting metformin who later had HbA1c > 5.7%*—DuckDB computes **382** T2D patients, **215** adult metformin starters, and **66** qualifying follow-up cases, an answer proven invariant under constant per-patient date shifting. Finally, our query API blocks individual-isolation requests (`HTTP 403`), suppresses counts below 10, and passes 18 automated Pytest checks across bad units, impossible dates, malformed CSVs, and privacy leakage."
