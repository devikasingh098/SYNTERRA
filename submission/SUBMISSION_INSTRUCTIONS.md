# SYNTERRA — Source-Code Submission Instructions

1. **Never include raw data, databases, or secrets:**
   - Do **not** upload `C:\Users\Hp\synterra-data\` (`patients.csv`, `conditions.csv`, `medications.csv`, `observations.csv`).
   - Do **not** upload `backend/synterra_local.duckdb`, `backend/.env`, `frontend/.env.local`, `backend/.venv/`, or `frontend/node_modules/`.
2. **Verify Git Staging Before Pushing:**
   - Run `git status` inside `C:\Users\Hp\.gemini\antigravity\scratch\synterra` to confirm only source code, tests, docs, and config templates (`.env.example`) are tracked.
3. **One-Command Evaluator Pipeline Execution:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   .\.venv\Scripts\python.exe -m app.pipeline.run --input-dir "<PATH_TO_EVALUATOR_DATA_FOLDER>"
   ```
4. **Launch Backend & Frontend:**
   - Backend: `.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
   - Frontend: `cd frontend; npm.cmd install; Copy-Item .env.example .env.local; npm.cmd run dev`
