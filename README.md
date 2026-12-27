# SYNTERRA

**Clinical data. Connected with precision.**

SYNTERRA is a clinical research data infrastructure and intelligence studio built for **Dumroo Hackathon 2026 (Problem 3: Mini Clinical Data Platform)**. It streams fragmented clinical CSV records into DuckDB, audits every rejected row, normalizes calendar dates, generic medications, and HbA1c labs (`LOINC 4548-4`), replaces direct identifiers via keyed `HMAC-SHA256` pseudonymization, and serves a privacy-guarded cohort API (`n >= 10` suppression) paired with an editorial React + TypeScript workbench.

---

## Screenshots

- Overview Studio: [overview-desktop.png](docs/screenshots/overview-desktop.png)
- Research Query Workspace: [research-query-desktop.png](docs/screenshots/research-query-desktop.png)
- Validation Lab: [validation-lab-desktop.png](docs/screenshots/validation-lab-desktop.png)

*(Captured against the live FastAPI + DuckDB backend populated from the synthetic Coherent clinical dataset.)*

---

## Key Features

- **Streaming DuckDB Pipeline:** Ingests ~340.9 MB (`1,891,032` rows across `patients.csv`, `conditions.csv`, `medications.csv`, `observations.csv`) in ~22–27 seconds without loading 1.48M observations into browser memory.
- **Zero Silent Drops:** Records every rejected or deduplicated row in `rejection_audit` (`1,249` duplicate observations, `93` duplicate medications, `70` `STOP < START` medication dates) and isolates malformed lab units in `restricted_audit_quarantine` without patient IDs.
- **Verified Clinical Normalization:**
  - Calendar dates extracted as written (`YYYY-MM-DD`, zero timezone drift).
  - Verified RxNorm-to-generic medication mapping across all 164 distinct drug pairs (`371,047` rows normalized).
  - HbA1c (`LOINC 4548-4`) standardized to `%` with documented IFCC `mmol/mol` conversion (`0.09148 * val + 2.152`).
- **Privacy Protections & Honest Limits:** Strips 12 direct PII fields, replaces patient keys with deterministic `SYN-*` `HMAC-SHA256` pseudonyms, redacts sensitive log keys, enforces `n >= 10` small-cell suppression, complementary bucket suppression, parent→child sequential differencing blocking, session-comparison overlap warnings, CSV formula-injection escaping, and individual-isolation refusal (`HTTP 403`). **Important:** pseudonymization is *not* formal anonymization, and arbitrary cross-session differencing across unrelated queries is *not* fully prevented without stateful differential-privacy noise.
- **Research Question & Date-Shift Invariance:** Dynamically computes `66` qualifying patients (`382` T2D -> `215` adults `>= 18y` starting metformin -> `66` with HbA1c `> 5.7%` on a later calendar day) and proves invariance under per-patient constant date shifting (`66 == 66`).

---

## Technology Stack

- **Backend:** Python 3.12, FastAPI, DuckDB, Pandas, Pydantic v2, Pytest
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React

---

## Setup & Execution

### Prerequisites
- Python 3.12+
- Node.js 20+ and npm
- External dataset folder containing `patients.csv`, `conditions.csv`, `medications.csv`, and `observations.csv` kept **outside** the Git repository (e.g., `C:\Users\Hp\synterra-data`)

### 1. Install Backend & Configure Environment
```powershell
cd C:\Users\Hp\.gemini\antigravity\scratch\synterra\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. One-Command Pipeline Execution (Any Compatible Folder)
```powershell
cd C:\Users\Hp\.gemini\antigravity\scratch\synterra\backend
.\.venv\Scripts\python.exe -m app.pipeline.run --input-dir "C:\Users\Hp\synterra-data"
```

### 3. Start Backend API & Frontend Studio
Terminal 1 (FastAPI + DuckDB on `127.0.0.1:8000`):
```powershell
cd C:\Users\Hp\.gemini\antigravity\scratch\synterra\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 (React + Vite on `127.0.0.1:5173`):
```powershell
cd C:\Users\Hp\.gemini\antigravity\scratch\synterra\frontend
npm.cmd install
Copy-Item .env.example .env.local
npm.cmd run dev
```

---

## API Documentation

Interactive Swagger UI is served at `http://127.0.0.1:8000/docs` when the backend is running.

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health`, `/api/v1/health` | `GET` | Runtime, DuckDB probe, and privacy policy readiness |
| `/api/v1/system/overview` | `GET` | Live dataset registry counts and recent ingestion runs |
| `/api/v1/pipeline/validate-dir` | `POST` | Preflight inspection of external CSV folder |
| `/api/v1/pipeline/ingest` | `POST` | Trigger full streaming DuckDB pipeline |
| `/api/v1/quality/report` | `GET` | Per-file accounting, normalizations, and rejection breakdown |
| `/api/v1/privacy/report` | `GET` | Pseudonym verification, stripped PII list, and suppression policy |
| `/api/v1/query/summary` | `GET` | Live cohort overview + primary diabetes/metformin/HbA1c answer |
| `/api/v1/query/cohort` | `POST` | Privacy-guarded cohort query (`n >= 10`, `HTTP 403` isolation blocks) |
| `/api/v1/query/date-shift-verification` | `GET` | Per-patient constant date-shift invariance verification |

---

## Testing Commands

```powershell
# Backend unit, privacy, bad-input, malformed CSV, date-shift, and streaming tests
cd C:\Users\Hp\.gemini\antigravity\scratch\synterra\backend
.\.venv\Scripts\pytest.exe -v

# Frontend TypeScript check and production build
cd C:\Users\Hp\.gemini\antigravity\scratch\synterra\frontend
npm.cmd run typecheck
npm.cmd run build
```

---

## Documentation Index

- Architecture Overview: [docs/architecture.md](docs/architecture.md)
- Design Decisions, Multi-Query Defense & Limitations: [docs/design-decisions-and-limitations.md](docs/design-decisions-and-limitations.md)
- Technical FAQ (Judge Prep): [docs/technical-faq.md](docs/technical-faq.md)
- Demo Scripts (5-Min & 90-Sec): [docs/demo-script.md](docs/demo-script.md)
- AI Usage Log: [docs/ai-usage-log.md](docs/ai-usage-log.md)
- Submission Checklist: [docs/hackathon-submission-checklist.md](docs/hackathon-submission-checklist.md)
