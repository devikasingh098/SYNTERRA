# SYNTERRA — System Architecture

**Tagline:** Clinical data. Connected with precision.  
**Purpose:** Transform fragmented clinical records into standardized, privacy-preserving, research-ready datasets.

---

## 1. End-to-End Pipeline Architecture

```text
External Dataset Folder (--input-dir)
  ├─ patients.csv      (3,539 rows)
  ├─ conditions.csv    (35,874 rows)
  ├─ medications.csv   (371,210 rows)
  └─ observations.csv  (1,480,409 rows)
        │
        ▼
[1] Preflight & Header Inspection (app.pipeline.contracts)
        │
        ▼
[2] Streaming DuckDB Staging (read_csv C++ parser, bounded memory)
        │
        ├─► Missing Mandatory Fields ──────────────────► rejection_audit
        ├─► Calendar-Date Validation (YYYY-MM-DD) ─────► rejection_audit
        ├─► Referential Integrity (PATIENT -> Id) ─────► rejection_audit
        ├─► Deterministic Deduplication (ROW_NUMBER) ──► rejection_audit
        ├─► HbA1c (4548-4) Unit Norm (% / mmol/mol) ───► restricted_audit_quarantine
        └─► Verified RxNorm -> Generic Meds
        │
        ▼
[3] Keyed HMAC-SHA256 Pseudonymization (SYN-<16-HEX>) + Direct PII Stripping
        │  (Transient raw_id map dropped before commit)
        ▼
[4] Standardized DuckDB Analytical Store
  ├─ patients_standardized
  ├─ conditions_standardized
  ├─ medications_standardized
  └─ observations_standardized
        │
        ▼
[5] Privacy-Guarded FastAPI Layer (min_cell_size >= 10, HTTP 403 isolation blocks)
        │
        ▼
[6] React + TypeScript Clinical Workbench (6 Live Views)
```

---

## 2. Backend Modules (`backend/app/`)

| Module | Responsibility |
| :--- | :--- |
| `config.py` | Typed `SYNTERRA_*` environment settings enforcing `privacy_min_cell_size >= 10` |
| `database.py` | Thread-safe `DuckDBManager`, metadata & standardized analytical DDL |
| `logging_config.py` | Structured JSON logs with automatic redaction of identifying keys |
| `pipeline/contracts.py` | Required CSV file checks and safe directory resolution |
| `pipeline/normalizers.py` | Calendar-date normalization, verified RxNorm generic map, HbA1c IFCC-to-NGSP conversion |
| `pipeline/engine.py` | Vectorized streaming DuckDB ingestion, deduplication, audit accounting, and pseudonym linkage |
| `pipeline/run.py` | One-command CLI (`python -m app.pipeline.run --input-dir "..."`) |
| `security/pseudonymizer.py` | Deterministic keyed `HMAC-SHA256` (`SYN-*`) token generator |
| `security/privacy.py` | Small-cell suppression (`1..9 -> "<10 (suppressed)"`) |
| `services/quality_service.py` | Live quality, rejection audit, and privacy self-audit queries |
| `services/query_service.py` | Privacy-guarded cohort explorer, research question query, and date-shift invariance verification |

---

## 3. API Surface

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health`, `/api/v1/health` | `GET` | Runtime, DuckDB probe, and privacy policy readiness |
| `/api/v1/system/overview` | `GET` | Live dataset registry counts and recent ingestion runs |
| `/api/v1/pipeline/validate-dir` | `POST` | Preflight inspection of external CSV folder |
| `/api/v1/pipeline/ingest` | `POST` | Trigger full streaming ingestion pipeline |
| `/api/v1/quality/report` | `GET` | Per-file accounting, normalizations, and rejection breakdown |
| `/api/v1/privacy/report` | `GET` | Pseudonym verification, stripped PII list, and suppression policy |
| `/api/v1/query/summary` | `GET` | Live cohort overview + primary diabetes/metformin/HbA1c answer |
| `/api/v1/query/cohort` | `POST` | Privacy-guarded aggregate cohort query (`HTTP 403` on isolation attempts) |
| `/api/v1/query/date-shift-verification` | `GET` | Per-patient constant date-shift invariance verification |
