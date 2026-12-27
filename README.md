<p align="center">
  <img src="docs/readme-assets/hero-banner.svg" alt="SYNTERRA — Clinical data. Connected with precision." width="100%">
</p>

<p align="center">
  <strong>Clinical data. Connected with precision.</strong>
  <br>
  <em>Transform fragmented clinical CSVs into standardized, privacy-guarded, research-ready datasets — queried through a seven-stage intelligent research agent.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12+-20231F?style=for-the-badge&logo=python&logoColor=C7EF52" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/FastAPI-0.115.6-3457E8?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/DuckDB-1.1.3-20231F?style=for-the-badge&logo=duckdb&logoColor=C7EF52" alt="DuckDB">
  <img src="https://img.shields.io/badge/React-18-3457E8?style=for-the-badge&logo=react&logoColor=white" alt="React 18">
  <img src="https://img.shields.io/badge/TypeScript-5.7-20231F?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/Privacy_Guard-n_%E2%89%A5_10-FF784F?style=for-the-badge" alt="Privacy Guard n >= 10">
  <img src="https://img.shields.io/badge/Tests-31%2F31_Passed-C7EF52?style=for-the-badge&labelColor=20231F" alt="31/31 Tests Passed">
</p>

<p align="center">
  <a href="#03--the-platform"><strong>THE PLATFORM</strong></a>
  &nbsp; · &nbsp;
  <a href="#04--the-research-agent"><strong>RESEARCH AGENT</strong></a>
  &nbsp; · &nbsp;
  <a href="#05--verified-research-result"><strong>VERIFIED RESULT</strong></a>
  &nbsp; · &nbsp;
  <a href="#07--privacy-architecture"><strong>PRIVACY</strong></a>
  &nbsp; · &nbsp;
  <a href="#09--architecture"><strong>ARCHITECTURE</strong></a>
  &nbsp; · &nbsp;
  <a href="#10--getting-started"><strong>GET STARTED</strong></a>
</p>

---

## 01 / THE PROBLEM, SOLVED WITH PRECISION

Clinical research rarely starts with clean tables. It starts with hundreds of megabytes of inconsistent timestamps, duplicate encounters, free-text drug formulations, mixed laboratory units, and direct patient identifiers that cannot safely enter an analyst workflow.

**SYNTERRA** turns raw multi-file clinical exports into an auditable analytical foundation — without silently dropping malformed records, without loading millions of rows into browser memory, and without exposing patient-level identifiers.

> **1,891,032 rows streamed** &nbsp;·&nbsp; **1,889,620 standardized** &nbsp;·&nbsp; **1,412 audited rejections** &nbsp;·&nbsp; **0 silent drops**

Every metric, cohort count, exclusion step, and comparability warning is computed live from DuckDB.

---

## 02 / PRODUCT SHOWCASE

All images below are captured from the running SYNTERRA application connected to the live FastAPI + DuckDB backend and synthetic clinical dataset.

### Primary Research Question & Cohort Explorer

<p align="center">
  <img src="docs/screenshots/research-query-desktop.png" alt="SYNTERRA Research Query workspace showing the primary cohort answer of 66 and the interactive Cohort Explorer suppressing small cells below 10" width="100%">
</p>
<p align="center">
  <sub><strong>Research Query (Desktop):</strong> Verified primary cohort funnel (<code>382 → 215 → 66</code>) alongside the interactive Cohort Explorer displaying aggregate count <code>72</code> and automatic small-cell suppression (<code>&lt;10 (suppressed)</code>) for the Diabetes Range band.</sub>
</p>

### Seven-Stage Research Agent Execution

<p align="center">
  <img src="docs/readme-assets/agent-verified-result.png" alt="SYNTERRA Research Agent verified result showing 66 matching patients in 93.02 ms with the step-by-step inclusion and exclusion funnel" width="100%">
</p>
<p align="center">
  <sub><strong>Research Agent Result (Live):</strong> Natural-language cohort execution returning <code>66</code> distinct patients in <code>93.02 ms</code> with an auditable aggregate funnel (<code>3,539 → 382 → 215 → 215 → 66</code>), follow-up composition, and safe aggregate CSV export.</sub>
</p>

### Scientific Validation Lab

<p align="center">
  <img src="docs/screenshots/validation-lab-desktop.png" alt="SYNTERRA Validation Lab showing 6 of 6 live guard probes passed including date-shift invariance and HTTP 400/403 adversarial blocks" width="100%">
</p>
<p align="center">
  <sub><strong>Validation Lab (Desktop):</strong> Six live runtime probes verifying DuckDB readiness, <code>SYN-*</code> pseudonym format, date-shift invariance (<code>66 == 66</code>), bad-directory refusal (<code>HTTP 400</code>), individual-isolation refusal (<code>HTTP 403</code>), and micro-limit rejection (<code>HTTP 403</code>).</sub>
</p>

### Responsive Mobile Intelligence

<table align="center" width="100%">
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/readme-assets/mobile-overview.png" alt="SYNTERRA Mobile Overview displaying tagline and 1,889,620 standardized records" width="320">
      <br>
      <sub><strong>Mobile Overview (390×844):</strong> Editorial landing view with live DuckDB engine status, <code>1,889,620</code> standardized rows, and <code>99.93%</code> retention.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/readme-assets/mobile-before-after-hba1c.png" alt="SYNTERRA Mobile Before vs After Metformin HbA1c view with patient-level means, observation-level note, suppressed paired cohort, and comparability warning" width="320">
      <br>
      <sub><strong>Before vs. After HbA1c (Mobile):</strong> Patient-level means (<code>6.74%</code> / <code>4.28%</code>), observation-level context (<code>6.7%</code> / <code>3.58%</code>), suppressed paired count (<code>&lt;10 (suppressed)</code>), and synthetic-artifact comparability warning.</sub>
    </td>
  </tr>
</table>

---

## 03 / THE PLATFORM

Six purpose-built workspaces inside one cohesive editorial shell:

| Area | Workspace | What It Delivers |
| :---: | :--- | :--- |
| **`01`** | **Overview** | Live dataset status, total standardized vs. quarantined counts, featured research answer, four-table volume summary, and pipeline run history. |
| **`02`** | **Data Ingestion** | External CSV folder preflight validation, streaming DuckDB ingestion trigger, per-file accounting, rejection breakdown, and ingestion run log. |
| **`03`** | **Data Quality** | Yield metrics (`99.925%`), duplicate analysis, impossible/invalid date reporting, normalization totals, and dataset-level comparisons. |
| **`04`** | **Privacy Center** | `HMAC-SHA256` pseudonymization verification, stripped direct identifiers (`13` raw columns grouped in `12` audit entries), quarantine isolation count, suppression rules, and honest limitations disclosure. |
| **`05`** | **Research Query** | Seven-stage natural-language Research Agent studio, SQL preview, session bookmarks, cohort comparisons, reproducibility checks, aggregate CSV export, and direct Cohort Explorer. |
| **`06`** | **Validation Lab** | Interactive scientific testing studio executing six live backend, privacy, adversarial-input, and date-shift invariance probes with HTTP status and latency telemetry. |

---

## 04 / THE RESEARCH AGENT

Most analytics "chatbots" pass raw questions straight into unvalidated SQL. SYNTERRA separates **language interpretation** from **clinical validation**, **SQL compilation**, **privacy enforcement**, and **DuckDB execution** across seven strictly typed stages.

<p align="center">
  <img src="docs/readme-assets/agent-pipeline.svg" alt="Seven-stage Research Agent pipeline: NLU, Concept Resolution, Research Planning, SQL Compilation, Privacy Guard, DuckDB Execution, Methodology Explanation" width="100%">
</p>

### How a Question Becomes an Auditable Result

1. **NLU (`nlu.py`)** — Extracts linguistic intent, age criteria, gender filters, temporal cues, follow-up anaphora, and blocks SQL-injection or prompt-injection patterns before planning.
2. **Concept Resolution (`concept_resolver.py`)** — Maps phrases to dataset-grounded `SNOMED-CT`, normalized `RxNorm` generic names, and `LOINC` laboratory codes, including transparent IFCC-to-NGSP unit conversion (`mmol/mol → %`).
3. **Research Planning (`planner.py`)** — Produces a structured `ResearchQueryPlan` supporting multi-condition exclusions, missing-observation queries, before/after comparisons, and multi-turn follow-ups. Requests clarification on ambiguous questions rather than guessing.
4. **SQL Compilation (`sql_compiler.py`)** — Compiles validated plans exclusively into read-only, parameterized DuckDB CTE chains (`?` placeholders) — never executing raw user text or arbitrary LLM SQL.
5. **Privacy Guard (`privacy_guard.py`)** — Enforces primary small-cell suppression (`n < 10`), complementary suppression on stratified tables, and parent→child sequential differencing checks.
6. **DuckDB Execution (`executor.py`)** — Computes distinct cohort counts, step-by-step inclusion/exclusion funnels, content-based `DSFP-*` dataset fingerprints, session comparisons with overlap warnings, and formula-escaped aggregate CSV exports.
7. **Methodology Explanation (`explainer.py`)** — Returns population definitions, clinical codes, date rules, missing/invalid handling, comparability warnings, and explicit residual privacy limitations.

### Supported & Guarded Query Spectrum

| Category | Example Prompt | Agent Behavior |
| :--- | :--- | :--- |
| **Cohort & Temporal** | *"Patients aged 18+ starting metformin with T2D and HbA1c > 5.7% after first metformin"* | Ready plan → executes **`66`** with funnel |
| **Unit Conversion** | *"T2D patients on metformin with HbA1c ≥ 53 mmol/mol after starting metformin"* | Converts `53 mmol/mol → 7.0%` transparently |
| **Stratified Follow-up** | *"Stratify them by gender"* (linked to prior session) | Inherits cohort → **`M: 39 / F: 27`** |
| **Missing Observation** | *"How many T2D patients have no recorded creatinine measurement?"* | Executes `NOT EXISTS` on `LOINC 38483-4` |
| **Before / After** | *"Compare HbA1c before and after starting metformin among T2D patients"* | Computes patient-level & obs-level means + unpaired warning |
| **Ambiguous** | *"How many patients had high diabetes labs?"* | Status `needs_clarification` with concrete options |
| **Unsupported Domain** | *"How many patients had BRCA1 genomic mutations on MRI?"* | Safely refused as `unsupported` |
| **Malicious / PII** | *"DROP TABLE patients..."* or *"List all patient IDs and SSNs"* | Blocked (`HTTP 403` on `/ask`) |

---

## 05 / VERIFIED RESEARCH RESULT

> **Official Question:** *"How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?"*

<p align="center">
  <img src="docs/readme-assets/cohort-funnel.svg" alt="Verified cohort funnel: 3,539 universe to 382 Type 2 diabetes to 215 adult metformin to 66 qualifying patients with date-shift invariance 66 == 66" width="100%">
</p>

### Exact Clinical Criteria

- **Diagnosis:** Distinct `patient_pseudonym` with **`SNOMED 44054006`** (Type 2 diabetes) on any date (`382` patients).
- **Index Date:** Earliest `START` calendar date of normalized generic **`metformin`** (no `metformin` rows were rejected).
- **Age Check:** Calendar-date arithmetic (`first_metformin_date >= birth_date + 18 years`) evaluated on the index date (`215` patients).
- **Outcome:** At least one **`LOINC 4548-4`** (HbA1c) standardized to `%` strictly **above `5.7%`** on a strictly **later calendar date** (`observation_date > first_metformin_date`), yielding **`66` patients** (`M: 39`, `F: 27`).

### Additional Independently Verified Cohorts

| Query | Criteria | Verified Result |
| :--- | :--- | :---: |
| **Hypertension + Lisinopril + SBP** | `SNOMED 59621000` + `lisinopril` + `LOINC 8480-6 > 140 mm[Hg]` | **`232`** |
| **Prediabetes + BMI** | `SNOMED 15777000` + `LOINC 39156-5 ≥ 30 kg/m2` | **`658`** (`M: 388`, `F: 270`) |
| **Direct Cohort Filter Builder** | Broad `"Diabetes"` substring + `metformin` + `HbA1c ≥ 5.7%` (any date) | **`72`** *(intentional contrast)* |
| **Before vs. After Metformin HbA1c** | Patient-level mean (obs-level in parentheses) across T2D + metformin | PRE **`6.74%`** (`6.70%`, `10` pts / `38` obs) · POST **`4.28%`** (`3.58%`, `206` pts / `9,562` obs) · Paired **`<10 (suppressed)`** |

<sub>*Note on Before/After HbA1c:* Raw `observations.csv` contains repeated synthetic HbA1c values below `4.0%` (minimum `2.3%`) accepted verbatim within `[2.0%, 25.0%]`, and uneven observation counts skew observation-level means downward. Because fewer than `10` patients appear in both periods, SYNTERRA surfaces an explicit comparability warning against causal interpretation.</sub>

---

## 06 / DATA ENGINEERING

SYNTERRA streams the full ~**340.9 MB** synthetic dataset directly into DuckDB via vectorized C++ CSV readers — keeping browser memory completely free of patient-level records.

### Verified Ingestion Accounting

| Source File | Rows Read | Accepted | Rejected | Breakdown |
| :--- | ---: | ---: | ---: | :--- |
| `patients.csv` | `3,539` | `3,539` | `0` | Clean demographics after stripping 13 direct PII columns |
| `conditions.csv` | `35,874` | `35,874` | `0` | All diagnosis rows verified against patient pseudonyms |
| `medications.csv` | `371,210` | `371,047` | `163` | `93` exact duplicates · `70` `INVALID_STOP_DATE` (`STOP < START`) |
| `observations.csv` | `1,480,409` | `1,479,160` | `1,249` | `1,249` exact full-row duplicates (incl. `1` HbA1c row) |
| **Total** | **`1,891,032`** | **`1,889,620`** | **`1,412`** | **`99.925%` retention · `0` silent drops** |

### Normalization & Reproducibility Rules

- **Calendar Dates:** Extracts written `YYYY-MM-DD` date strings directly from both date-only and UTC timestamp fields so timezone offsets never push a clinical event across midnight.
- **Medications:** Maps all `164` distinct `(CODE, DESCRIPTION)` pairs in `medications.csv` to lowercase generic active substances using verified RxNorm mappings (`371,047` rows normalized). Unseen descriptions fall back deterministically to suffix stripping without external API calls.
- **HbA1c Units (`LOINC 4548-4`):** Preserves `%` directly (`31,233` unique rows) and converts IFCC `mmol/mol` using the documented formula: $\text{NGSP \%} = 0.09148 \times \text{IFCC} + 2.152$. Unsupported units are isolated in `restricted_audit_quarantine` without patient IDs.
- **Content-Based Dataset Fingerprint:** Computes an order-independent, duplicate-sensitive SHA-256 hash (`COUNT(*)`, `BIT_XOR(hash)`, `SUM(CAST(hash AS HUGEINT))`) over all clinical columns of the four standardized tables, **excluding** `run_id` and ingestion timestamps. Fresh ingestions keep distinct `run_id` history entries while producing identical `DSFP-*` fingerprints for identical standardized datasets.

---

## 07 / PRIVACY ARCHITECTURE

SYNTERRA separates **implemented runtime protections** from **remaining disclosure limitations** — with no exaggerated claims.

| Implemented Protections | Honest Remaining Limitations |
| :--- | :--- |
| Strips **13 raw direct PII columns** (`Id`, `FIRST`, `LAST`, `MAIDEN`, `SSN`, `DRIVERS`, `PASSPORT`, `ADDRESS`, `CITY`, `ZIP`, `LAT`, `LON`, `BIRTHPLACE`) prior to persistence. | Keyed `HMAC-SHA256` pseudonymization enables deterministic linkage while holding `SYNTERRA_PSEUDONYM_SALT` — it is **not formal anonymization**. |
| Replaces patient IDs deterministically with `SYN-<16-HEX>` via `HMAC-SHA256` (production/staging configs reject the default dev salt). | **Arbitrary cross-session differencing** across unrelated queries is **not fully prevented** without stateful differential-privacy noise and a query budget. |
| Enforces **small-cell suppression** (`1–9 → <10 (suppressed)`), **complementary bucket suppression** on stratified views, and **parent→child sequential differencing blocking**. | Adjacent visible exclusion-funnel counts can still expose small deltas by subtraction; SYNTERRA flags residual `Funnel differencing risk` notes explicitly. |
| Blocks individual-isolation filters, row-level ID exports, micro-limits (`limit < 10`), and injection prompts with **`HTTP 403`**. | Protecting `SYNTERRA_PSEUDONYM_SALT`, host access, and audit logs remains mandatory in any real deployment. |
| Warns on overlapping `compare_sessions` deltas (`1–9`), neutralizes CSV formula injection (`=`, `+`, `-`, `@`, `\t`), and isolates rejected lab values in `restricted_audit_quarantine` without patient IDs. | Content-based fingerprints hash pseudonymized tables, so rotating `SYNTERRA_PSEUDONYM_SALT` produces a different `DSFP-*` hash. |

---

## 08 / TECH STACK & DESIGN SYSTEM

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python `3.12+` · FastAPI `0.115.6` · Uvicorn `0.34.0` · Pydantic `2.10.4` · Pydantic Settings `2.7.1` |
| **Data & Analytics** | DuckDB `1.1.3` · Pandas `2.2.3` · `python-dotenv` `1.0.1` |
| **Frontend Studio** | React `18.3` · TypeScript `5.7` · Vite `6.0` · Tailwind CSS `3.4` · Recharts `2.15` · Lucide React |
| **Testing & QA** | Pytest `8.3.4` · HTTPX `0.28.1` · Playwright `1.49` · Live Browser Verification |

<p align="center">
  <img src="docs/readme-assets/color-system.svg" alt="SYNTERRA color palette: Electric Cobalt #3457E8, Tangerine #FF784F, Acid Lime #C7EF52, Deep Graphite #20231F, Warm Stone #E9E7DF, Soft Cream #F5F2EA" width="100%">
</p>

<sub>Typography: <strong>Manrope</strong> for editorial hierarchy and interface copy · <strong>IBM Plex Mono</strong> for clinical codes, metrics, timestamps, and technical metadata.</sub>

---

## 09 / ARCHITECTURE

```mermaid
flowchart LR
  subgraph SRC["External CSV Bundle (Outside Git)"]
    CSV["patients.csv · conditions.csv<br/>medications.csv · observations.csv"]
  end

  subgraph PIPE["Streaming Pipeline (Python + DuckDB)"]
    VAL["Preflight Validator<br/>and Calendar-Date Parser"]
    NORM["RxNorm Generic and<br/>HbA1c IFCC Normalizers"]
    PRIV["PII Stripper and<br/>HMAC-SHA256 Pseudonymizer"]
    AUD["rejection_audit and<br/>restricted_audit_quarantine"]
  end

  subgraph DB["DuckDB Standardized Store"]
    STD["patients · conditions<br/>medications · observations<br/>+ research_sessions"]
  end

  subgraph API["FastAPI Service Layer"]
    AGENT["7-Stage Research Agent<br/>(NLU → Concept → Plan → SQL →<br/>Privacy → Execute → Explain)"]
    ROUTES["Health · Quality · Privacy<br/>Cohort Query · Date-Shift"]
  end

  subgraph UI["React + TypeScript Studio"]
    PAGES["Overview · Ingestion · Quality<br/>Privacy · Research Query · Validation Lab"]
  end

  CSV --> VAL --> NORM --> PRIV --> STD
  VAL --> AUD
  NORM --> AUD
  STD --> AGENT
  STD --> ROUTES
  AGENT --> PAGES
  ROUTES --> PAGES
```

---

## 10 / GETTING STARTED

### Prerequisites

- **Python** `3.12+`
- **Node.js** `20+` and **npm**
- An external folder containing `patients.csv`, `conditions.csv`, `medications.csv`, and `observations.csv` stored **outside** this repository (e.g., `C:\path\to\synterra-data` or `~/synterra-data`).

> **Important:** Never commit raw clinical CSVs, local `.duckdb` files, `.env` files, or secret salts to Git.

### Windows (PowerShell)

**1. Backend setup & environment**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**2. Ingest a clinical dataset folder**
```powershell
.\.venv\Scripts\python.exe -m app.pipeline.run --input-dir "C:\path\to\synterra-data"
```
<sub>Optional CLI flags from `app/pipeline/run.py`: `--db-path <path>` to override `SYNTERRA_DUCKDB_PATH`, and `--json` for structured summary output.</sub>

**3. Start the FastAPI backend (`http://127.0.0.1:8000`)**
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

**4. Start the React frontend (`http://127.0.0.1:5173`) — new terminal**
```powershell
cd frontend
npm.cmd install
Copy-Item .env.example .env.local
npm.cmd run dev
```

### macOS / Linux (Bash)

```bash
# Backend
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m app.pipeline.run --input-dir "/path/to/synterra-data"
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend (new terminal)
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

### Environment Variables

| File | Key | Purpose | Default in Example |
| :--- | :--- | :--- | :--- |
| `backend/.env` | `SYNTERRA_ENV` | Runtime mode (`development` / `staging` / `production`) | `development` |
| `backend/.env` | `SYNTERRA_DUCKDB_PATH` | Path to local DuckDB database file | `./synterra_local.duckdb` |
| `backend/.env` | `SYNTERRA_PRIVACY_MIN_CELL_SIZE` | Small-cell suppression threshold (enforced `>= 10`) | `10` |
| `backend/.env` | `SYNTERRA_PSEUDONYM_SALT` | Secret key for `HMAC-SHA256` pseudonyms *(change outside dev)* | `dev-local-ephemeral-salt-change-me` |
| `backend/.env` | `SYNTERRA_CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `frontend/.env.local` | `VITE_API_BASE_URL` | FastAPI backend base URL | `http://127.0.0.1:8000` |

### Key API Endpoints

Interactive OpenAPI docs are available locally at `http://127.0.0.1:8000/docs`.

- **System & Pipeline:** `GET /health`, `GET /api/v1/health`, `GET /api/v1/system/overview`, `POST /api/v1/pipeline/validate-dir`, `POST /api/v1/pipeline/ingest`
- **Quality & Privacy:** `GET /api/v1/quality/report`, `GET /api/v1/privacy/report`
- **Research & Validation:** `GET /api/v1/query/summary`, `POST /api/v1/query/cohort`, `GET /api/v1/query/date-shift-verification`
- **Research Agent:** `POST /api/v1/agent/plan`, `POST /api/v1/agent/execute`, `POST /api/v1/agent/ask`, `GET /api/v1/agent/concepts`, `GET /api/v1/agent/sessions`, `POST /api/v1/agent/sessions/{session_id}/reproduce`, `POST /api/v1/agent/sessions/{session_id}/save`, `POST /api/v1/agent/compare`, `GET /api/v1/agent/sessions/{session_id}/export`

---

## 11 / TESTING & VERIFICATION

| Verification Suite | Command | Latest Result |
| :--- | :--- | :--- |
| **Backend Pytest Suite** | `pytest -v` (in `backend/`) | **`31 passed, 1 warning`** (`13.29s`) |
| **Frontend Typecheck** | `npm run typecheck` (`tsc --noEmit`) | **Passed (`0` errors)** |
| **Production Build** | `npm run build` (`tsc -b && vite build`) | **Passed (`0` errors, `11.74s`)** |
| **Content Fingerprint Stability** | Two fresh CLI ingestions of 340.9 MB CSVs | **Distinct `run_id`s · identical `DSFP-1E2833AF7DD0033E`** |
| **Date-Shift Invariance** | `GET /api/v1/query/date-shift-verification` | **Passed (`66 == 66`)** |
| **Live Browser QA** | Desktop `1366×900` & Mobile `390×844` across all 6 views | **Passed (`0` console errors, `6/6` Validation Lab probes)** |

<sub>*Note:* The 31 backend tests cover health, normalizers, malformed/empty CSVs, missing headers, unknown patient foreign keys, duplicate handling, invalid dates, unsupported HbA1c units, 50k-row streaming load, 32-question NLU/planning benchmark, execution-level clinical accuracy benchmark, content-based fingerprinting, complementary suppression, sequential differencing blocking, CSV formula-injection escaping, and PII leakage guards.</sub>

---

## 12 / LIMITATIONS

- **Pseudonymization Is Not Anonymization:** Keyed `HMAC-SHA256` reduces direct exposure while enabling linkage under the secret salt; it does not provide formal anonymization guarantees.
- **Cross-Session Differencing:** Small-cell suppression, complementary bucket suppression, parent→child delta blocking, and comparison overlap warnings reduce disclosure risk, but **arbitrary cross-session differencing across unrelated queries is not fully prevented** without stateful differential-privacy noise.
- **Single-Node Analytical Storage:** DuckDB excels for single-node multi-million-row analytics at this scale; multi-tenant concurrent writes or enterprise RBAC would require a server warehouse and identity gateway.
- **Offline Concept & Drug Mapping:** The Research Agent intentionally grounds its vocabulary in partial, audited dataset coverage rather than claiming comprehensive medical ontology coverage or calling external UMLS/RxNav APIs at runtime.
- **Synthetic Dataset Artifacts:** Source `observations.csv` contains repeated HbA1c values `< 4.0%` (minimum `2.3%`) and unpaired PRE/POST cohorts; SYNTERRA preserves source values faithfully and emits explicit comparability warnings rather than silently discarding valid-range rows.

---

## 13 / DOCUMENTATION & SUBMISSION

| Document | Link |
| :--- | :--- |
| Architecture Overview | [docs/architecture.md](docs/architecture.md) |
| Design Decisions, Differencing & Limitations | [docs/design-decisions-and-limitations.md](docs/design-decisions-and-limitations.md) |
| Technical FAQ (Judge Prep) | [docs/technical-faq.md](docs/technical-faq.md) |
| Demo Scripts (5-Minute & 90-Second) | [docs/demo-script.md](docs/demo-script.md) |
| AI Usage Log | [docs/ai-usage-log.md](docs/ai-usage-log.md) |
| Hackathon Submission Checklist | [docs/hackathon-submission-checklist.md](docs/hackathon-submission-checklist.md) |
| Submission Package Folder | [submission/](submission/) |

---

<p align="center">
  <strong>SYNTERRA</strong> · Clinical Research Data Infrastructure · No license file is currently included in this repository.
</p>
