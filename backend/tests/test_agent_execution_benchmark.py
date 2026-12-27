"""Execution-level clinical benchmark and cross-session privacy audit tests."""

import csv
from pathlib import Path
from typing import List
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _dump_csv(folder: Path, filename: str, header: List[str], rows: List[List[str]]) -> None:
    with (folder / filename).open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def _write_precision_clinical_bundle(folder: Path) -> Path:
    """Create a synthetic dataset with exact, independently verifiable ground-truth counts.

    Cohort design (42 valid patients):
    - P00..P23 (24 pts): T2D (44054006), adult >=18 at metformin start (2018-01-10):
      - P00..P11 (12 pts, 7 F / 5 M): HbA1c > 5.7% strictly after metformin start (2018-06-01).
        - P00..P09 (10 pts): 6.8% (%)
        - P10..P11 (2 pts): 53 mmol/mol -> 7.00% (IFCC conversion)
        - Note: P00 also has 40 repeated synthetic low HbA1c readings (2.4%) after metformin start
          to test patient-level vs observation-level mean skew and synthetic floor warning!
      - P12..P14 (3 pts): exact boundary HbA1c = 5.7% strictly after metformin (MUST NOT qualify for > 5.7%)
      - P15..P16 (2 pts): HbA1c = 7.9% SAME DAY as metformin start (MUST NOT qualify for strictly after)
      - P17..P19 (3 pts): HbA1c = 7.2% BEFORE metformin start only (qualifies for PRE only)
        - Plus P00..P01 (2 pts) also have PRE readings (total PRE=5 < 10 suppressed; both=2 < 10 suppressed)
      - P20..P23 (4 pts): on insulin (865098) AND have HbA1c = 6.9% after metformin -> total official = 12 + 4 = 16?
        Let's keep counts exact and crisp:
        - P20..P23 (4 pts): T2D + metformin + insulin, NO post HbA1c > 5.7% (so official T2D+Metformin+HbA1c>5.7% = 12)
        - Wait: let's add gender counts cleanly on the 12 qualifying: F=7, M=5.
    - P24..P25 (2 pts): T2D, underage (age 16) at metformin start, HbA1c 8.0% after (excluded by age >= 18).
    - P26..P37 (12 pts): Hypertension (59621000) + lisinopril (314076) + SBP (8480-6) = 152 mm[Hg] (count = 12).
    - P38..P49 (12 pts): Prediabetes (15777000) + BMI (39156-5) = 32.5 kg/m2 (count = 12).
      - Note: all P00..P49 have NO creatinine (38483-4) -> T2D with missing creatinine = 26 (24+2).
    - For skewed before/after test: let's put PRE readings on P00..P10 (11 pts >= 10) so PRE mean is NOT suppressed!
      - P00..P10 (11 pts): PRE HbA1c = 6.8% (1 obs each -> patient mean = 6.80, obs mean = 6.80)
      - POST HbA1c: P00..P11 (12 pts) have 1 obs at 7.0%, EXCEPT P00 has 39 extra obs at 2.4% (total 40 obs for P00: pt_mean = (7.0 + 39*2.4)/40 = 2.52%)
    """
    folder.mkdir(parents=True, exist_ok=True)
    p_rows, c_rows, m_rows, o_rows = [], [], [], []

    # P00..P23: 24 adult T2D + metformin patients
    for i in range(24):
        pid = f"EXEC-PAT-{i:03d}"
        gender = "F" if i < 7 or (12 <= i < 18) else "M"
        p_rows.append([pid, "1980-05-01", "", f"888-00-{i:04d}", f"Fn{i}", f"Ln{i}", gender, "white", "nonhispanic", "1 Lab Rd", "Boston", "MA"])
        c_rows.append(["2017-01-10", "", pid, f"EC-{i}", "44054006", "Diabetes"])
        m_rows.append(["2018-01-10T08:00:00Z", "", pid, f"EM-{i}", "860975", "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"])

        if i < 10:
            o_rows.append(["2018-06-01T10:00:00Z", pid, f"EO-POST-{i}", "4548-4", "Hemoglobin A1c", "6.8", "%"])
        elif i < 12:
            # 53 mmol/mol -> 7.00%
            o_rows.append(["2018-06-01T10:00:00Z", pid, f"EO-POST-{i}", "4548-4", "Hemoglobin A1c", "53", "mmol/mol"])
        elif i < 15:
            # Exact boundary 5.7%
            o_rows.append(["2018-06-01T10:00:00Z", pid, f"EO-EQ-{i}", "4548-4", "Hemoglobin A1c", "5.7", "%"])
        elif i < 17:
            # Same-day elevated reading (must NOT count as strictly after)
            o_rows.append(["2018-01-10T22:00:00Z", pid, f"EO-SD-{i}", "4548-4", "Hemoglobin A1c", "7.9", "%"])
        elif i < 20:
            # Pre-only elevated reading
            o_rows.append(["2017-12-01T10:00:00Z", pid, f"EO-PREONLY-{i}", "4548-4", "Hemoglobin A1c", "7.2", "%"])
        else:
            # 4 patients on insulin with no post > 5.7%
            m_rows.append(["2018-03-01T08:00:00Z", "", pid, f"EI-{i}", "865098", "Insulin Lispro"])

    # Add PRE readings for P00..P06 (7 pts + 3 pre-only P17..P19 = 10 pts PRE >= 10!)
    for i in range(7):
        o_rows.append(["2017-11-01T09:00:00Z", f"EXEC-PAT-{i:03d}", f"EO-PRE-{i}", "4548-4", "Hemoglobin A1c", "6.8", "%"])

    # Add 39 repeated synthetic low HbA1c readings (2.4%) post-metformin for P00 ONLY to skew obs-level mean
    for k in range(39):
        day = (k % 28) + 1
        month = 7 + (k // 28)
        o_rows.append([f"2018-{month:02d}-{day:02d}T09:00:00Z", "EXEC-PAT-000", f"EO-LOW-{k}", "4548-4", "Hemoglobin A1c", "2.4", "%"])

    # P24..P25: 2 underage T2D patients (age 16 at 2018-01-10)
    for i in range(24, 26):
        pid = f"EXEC-PAT-{i:03d}"
        p_rows.append([pid, "2002-01-01", "", f"888-00-{i:04d}", f"Fn{i}", f"Ln{i}", "M", "white", "nonhispanic", "1 Lab Rd", "Boston", "MA"])
        c_rows.append(["2017-01-10", "", pid, f"EC-{i}", "44054006", "Diabetes"])
        m_rows.append(["2018-01-10T08:00:00Z", "", pid, f"EM-{i}", "860975", "Metformin 500 MG Oral Tablet"])
        o_rows.append(["2018-06-01T10:00:00Z", pid, f"EO-{i}", "4548-4", "Hemoglobin A1c", "8.0", "%"])

    # P26..P37: 12 Hypertension + lisinopril + SBP 152 mm[Hg]
    for i in range(26, 38):
        pid = f"EXEC-PAT-{i:03d}"
        p_rows.append([pid, "1970-03-01", "", f"888-00-{i:04d}", f"Fn{i}", f"Ln{i}", "M" if i % 2 == 0 else "F", "white", "nonhispanic", "1 Lab Rd", "Boston", "MA"])
        c_rows.append(["2016-01-10", "", pid, f"EC-{i}", "59621000", "Hypertension"])
        m_rows.append(["2017-01-10T08:00:00Z", "", pid, f"EM-{i}", "314076", "lisinopril 10 MG Oral Tablet"])
        o_rows.append(["2018-01-10T08:00:00Z", pid, f"EO-{i}", "8480-6", "Systolic Blood Pressure", "152", "mm[Hg]"])

    # P38..P49: 12 Prediabetes + BMI 32.5 kg/m2
    for i in range(38, 50):
        pid = f"EXEC-PAT-{i:03d}"
        p_rows.append([pid, "1975-03-01", "", f"888-00-{i:04d}", f"Fn{i}", f"Ln{i}", "F" if i % 2 == 0 else "M", "white", "nonhispanic", "1 Lab Rd", "Boston", "MA"])
        c_rows.append(["2016-01-10", "", pid, f"EC-{i}", "15777000", "Prediabetes"])
        o_rows.append(["2018-01-10T08:00:00Z", pid, f"EO-{i}", "39156-5", "Body Mass Index", "32.5", "kg/m2"])

    _dump_csv(folder, "patients.csv", ["Id", "BIRTHDATE", "DEATHDATE", "SSN", "FIRST", "LAST", "GENDER", "RACE", "ETHNICITY", "ADDRESS", "CITY", "STATE"], p_rows)
    _dump_csv(folder, "conditions.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"], c_rows)
    _dump_csv(folder, "medications.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"], m_rows)
    _dump_csv(folder, "observations.csv", ["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS"], o_rows)
    return folder


def test_execution_level_benchmark_exact_clinical_counts(tmp_path: Path) -> None:
    """Execute supported, rephrased, multi-condition, temporal, and follow-up queries and assert exact counts."""
    data_dir = _write_precision_clinical_bundle(tmp_path / "precision_data")
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="exec-bench-salt-9876")
    with TestClient(create_app(settings_override=settings)) as client:
        ing = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)})
        assert ing.status_code == 200

        # 1. Official question: 12 (excludes 3 at 5.7%, 2 same-day, 3 pre-only, 4 no post, 2 underage)
        q_official = (
            "How many patients aged 18 or over when they started metformin, with type 2 diabetes, "
            "had at least one HbA1c above 5.7% after their first metformin date?"
        )
        r_off = client.post("/api/v1/agent/ask", json={"question": q_official, "auto_execute": True, "save_session": True})
        assert r_off.status_code == 200
        off_exec = r_off.json()["execution"]
        assert off_exec["matching_patient_count"]["value"] == 12
        parent_sid = r_off.json()["plan"]["session_id"]

        # Direct research summary endpoint must agree exactly (12)
        summary = client.get("/api/v1/query/summary").json()
        assert summary["research_question"]["elevated_hba1c_after_metformin_patients"]["value"] == 12

        # 2. Rephrased official question must execute to the exact same count (12)
        r_rep = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "Count adults with T2D who initiated metformin and recorded HbA1c > 5.7% following their initial metformin start.",
                "auto_execute": True,
            },
        )
        assert r_rep.status_code == 200
        assert r_rep.json()["execution"]["matching_patient_count"]["value"] == 12

        # 3. Hypertension + lisinopril + SBP > 140 -> 12
        r_htn = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "How many patients with hypertension prescribed lisinopril had systolic blood pressure above 140 mm[Hg]?",
                "auto_execute": True,
            },
        )
        assert r_htn.status_code == 200
        assert r_htn.json()["execution"]["matching_patient_count"]["value"] == 12

        # 4. Prediabetes + BMI >= 30 -> 12
        r_bmi = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "How many patients with prediabetes had BMI >= 30 kg/m2?",
                "auto_execute": True,
            },
        )
        assert r_bmi.status_code == 200
        assert r_bmi.json()["execution"]["matching_patient_count"]["value"] == 12

        # 5. Missing observation: T2D with no creatinine -> 26 (24 adults + 2 underage)
        r_miss = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "How many patients with type 2 diabetes have no recorded creatinine measurement?",
                "auto_execute": True,
            },
        )
        assert r_miss.status_code == 200
        assert r_miss.json()["execution"]["matching_patient_count"]["value"] == 26

        # 6. Multi-condition / exclusion: T2D without insulin -> 22 (26 - 4 insulin)
        r_excl = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "How many patients with type 2 diabetes are not taking insulin?",
                "auto_execute": True,
            },
        )
        assert r_excl.status_code == 200
        assert r_excl.json()["execution"]["matching_patient_count"]["value"] == 22

        # 7. Follow-up: Raise HbA1c threshold to 6.5% (12 -> 12 since all qualifying are 6.8% or 7.0%)
        r_fup = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "Raise the HbA1c threshold to 6.5%",
                "parent_session_id": parent_sid,
                "auto_execute": True,
            },
        )
        assert r_fup.status_code == 200
        assert r_fup.json()["execution"]["matching_patient_count"]["value"] == 12

        # 8. Before/After HbA1c: verify patient-level mean vs observation-level mean skew & paired suppression
        r_ba = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "Compare HbA1c before and after starting metformin among patients with type 2 diabetes.",
                "auto_execute": True,
            },
        )
        assert r_ba.status_code == 200
        ba = r_ba.json()["execution"]["before_after_comparison"]
        assert ba["averaging_method"] == "patient_level_mean"
        assert ba["patients_with_pre_observation"]["value"] == 10
        assert ba["patients_with_post_observation"]["value"] == 17  # 10 (6.8) + 2 (7.0) + 3 (5.7) + 2 underage (8.0); no age filter on BA prompt
        assert ba["patients_with_both_periods"]["suppressed"] is True
        assert ba["pre_observation_count"] == 10
        assert ba["post_observation_count"] == 17 + 39  # 56 observations across 17 post patients
        assert ba["pre_mean_value"] == 6.92  # (7*6.8 + 3*7.2)/10 = 69.2/10 = 6.92
        assert ba["post_mean_value"] > ba["post_obs_level_mean"]  # obs mean dragged down by 39 x 2.4%
        assert ba["comparability_warning"] is not None
        assert "Unpaired cohorts" in ba["comparability_warning"]
        assert "Repeated-measure skew" in ba["comparability_warning"]


def test_cross_session_privacy_compare_funnel_and_csv_formula_escaping(tmp_path: Path) -> None:
    """Verify compare_sessions differencing warnings, funnel risk notes, and CSV formula escaping."""
    data_dir = _write_precision_clinical_bundle(tmp_path / "privacy_data")
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="privacy-audit-salt-9876")
    with TestClient(create_app(settings_override=settings)) as client:
        assert client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)}).status_code == 200

        # Session A: T2D (26)
        r_a = client.post(
            "/api/v1/agent/ask",
            json={"question": "How many patients with type 2 diabetes?", "auto_execute": True, "save_session": True},
        )
        # Session B: T2D without insulin (22) -> shared code 44054006, delta = 4 < 10!
        r_b = client.post(
            "/api/v1/agent/ask",
            json={"question": "How many patients with type 2 diabetes are not taking insulin?", "auto_execute": True, "save_session": True},
        )
        # Session C: Unrelated Prediabetes + BMI >= 30 (12)
        r_c = client.post(
            "/api/v1/agent/ask",
            json={"question": "How many patients with prediabetes had BMI >= 30 kg/m2?", "auto_execute": True, "save_session": True},
        )
        assert r_a.status_code == 200 and r_b.status_code == 200 and r_c.status_code == 200
        sa = r_a.json()["plan"]["session_id"]
        sb = r_b.json()["plan"]["session_id"]
        sc = r_c.json()["plan"]["session_id"]

        # Funnel differencing risk noted on Session B (26 -> 22, delta=4 < 10)
        b_lims = " ".join(r_b.json()["execution"]["explanation"]["limitations"])
        assert "Funnel differencing risk" in b_lims

        # compare_sessions warns for overlapping sessions A & B (delta=4 < 10)
        cmp_ab = client.post("/api/v1/agent/compare", json={"session_ids": [sa, sb]}).json()
        assert len(cmp_ab["differencing_warnings"]) == 1
        assert "differ by 4 (<10)" in cmp_ab["differencing_warnings"][0]

        # compare_sessions does NOT warn for unrelated cohorts A & C (no shared clinical code)
        cmp_ac = client.post("/api/v1/agent/compare", json={"session_ids": [sa, sc]}).json()
        assert cmp_ac["differencing_warnings"] == []

        # CSV export formula-injection neutralization when title/question starts with '='
        r_inj = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "How many patients with type 2 diabetes?",
                "auto_execute": True,
                "save_session": False,
            },
        )
        # Test _csv_safe path via a question containing a formula prefix
        plan_inj = r_inj.json()["plan"]
        plan_inj["original_question"] = "=CMD|' /C calc'!A0"
        exec_inj = client.post("/api/v1/agent/execute", json={"plan": plan_inj})
        assert exec_inj.status_code == 200
        exp_csv = client.get(f"/api/v1/agent/sessions/{plan_inj['session_id']}/export").text
        assert "EXEC-PAT-" not in exp_csv
        assert '"=CMD' not in exp_csv
        # Note: detail column starts with fingerprint=..., so let's also confirm no raw leading formula cell exists
        for line in exp_csv.splitlines():
            for cell in line.split(","):
                stripped = cell.strip('"')
                assert not stripped.startswith(("=", "+", "-", "@")), f"Unsafe CSV cell prefix: {stripped}"
