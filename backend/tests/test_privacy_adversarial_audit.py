"""Adversarial privacy tests for complementary suppression, sequential differencing, and exports."""

import csv
from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _write_imbalanced_gender_bundle(folder: Path, *, num_f: int, num_m: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p_rows, c_rows, m_rows, o_rows = [], [], [], []
    total = num_f + num_m
    for idx in range(total):
        pid = f"PRIV-PAT-{idx:04d}"
        gender = "F" if idx < num_f else "M"
        p_rows.append([pid, "1975-01-01", "", f"999-11-{idx:04d}", f"First{idx}", f"Last{idx}", gender, "white", "nonhispanic", "1 Ave", "Boston", "MA"])
        c_rows.append(["2016-01-01", "", pid, f"EC-{idx}", "44054006", "Diabetes"])
        m_rows.append(["2017-01-01T00:00:00Z", "", pid, f"EM-{idx}", "860975", "Metformin 500 MG"])
        # All F and M have HbA1c > 5.7%, EXCEPT 3 males without insulin so we can test differencing!
        o_rows.append(["2018-01-01T00:00:00Z", pid, f"EO-{idx}", "4548-4", "HbA1c", "6.9", "%"])
        if idx < 4:
            # 4 patients also on insulin -> excluding insulin removes 4 patients (delta = 4 < 10!)
            m_rows.append(["2018-02-01T00:00:00Z", "", pid, f"EI-{idx}", "865098", "Insulin Lispro"])

    def _dump(name: str, hdr: list[str], rows: list[list[str]]) -> None:
        with (folder / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(hdr)
            w.writerows(rows)

    _dump("patients.csv", ["Id", "BIRTHDATE", "DEATHDATE", "SSN", "FIRST", "LAST", "GENDER", "RACE", "ETHNICITY", "ADDRESS", "CITY", "STATE"], p_rows)
    _dump("conditions.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"], c_rows)
    _dump("medications.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"], m_rows)
    _dump("observations.csv", ["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS"], o_rows)
    return folder


def test_complementary_suppression_prevents_subtraction_recovery(tmp_path: Path) -> None:
    # 15 Female + 5 Male = 20 Total. Male=5 (<10), so Female=15 MUST also be complementary-suppressed!
    data_dir = _write_imbalanced_gender_bundle(tmp_path / "comp_sup", num_f=15, num_m=5)
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="comp-sup-salt-1234")
    with TestClient(create_app(settings_override=settings)) as client:
        assert client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)}).status_code == 200

        res = client.post(
            "/api/v1/agent/ask",
            json={"question": "How many patients with type 2 diabetes stratified by gender?", "auto_execute": True},
        )
        assert res.status_code == 200
        ex = res.json()["execution"]
        assert ex["matching_patient_count"]["value"] == 20
        assert ex["complementary_suppression_applied"] is True
        assert ex["suppressed_bucket_count"] == 2
        assert all(b["patient_count"]["suppressed"] is True for b in ex["stratified_results"])
        displays = [b["patient_count"]["display"] for b in ex["stratified_results"]]
        assert "<10 (complementary suppressed)" in displays


def test_sequential_differencing_guard_blocks_small_exclusion_delta(tmp_path: Path) -> None:
    # 20 total T2D patients; 4 on insulin -> narrowing follow-up "exclude insulin" yields 16 (delta = 4 < 10!)
    data_dir = _write_imbalanced_gender_bundle(tmp_path / "diff_guard", num_f=15, num_m=5)
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="diff-guard-salt-1234")
    with TestClient(create_app(settings_override=settings)) as client:
        assert client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)}).status_code == 200

        parent = client.post(
            "/api/v1/agent/ask",
            json={"question": "How many patients with type 2 diabetes?", "auto_execute": True, "save_session": True},
        )
        assert parent.status_code == 200
        assert parent.json()["execution"]["matching_patient_count"]["value"] == 20
        parent_sid = parent.json()["plan"]["session_id"]

        # Attempt sequential differencing via follow-up exclusion of 4 patients
        child = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "Also exclude patients on insulin",
                "parent_session_id": parent_sid,
                "auto_execute": True,
            },
        )
        assert child.status_code == 200
        c_exec = child.json()["execution"]
        assert c_exec["matching_patient_count"]["suppressed"] is True
        assert c_exec["matching_patient_count"]["value"] is None
        assert "differencing guard" in c_exec["matching_patient_count"]["display"]
        assert c_exec["differencing_guard_note"] is not None


def test_reproducibility_and_aggregate_only_exports(tmp_path: Path) -> None:
    data_dir = _write_imbalanced_gender_bundle(tmp_path / "repro_data", num_f=15, num_m=5)
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="repro-salt-1234")
    with TestClient(create_app(settings_override=settings)) as client:
        assert client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)}).status_code == 200

        res = client.post(
            "/api/v1/agent/ask",
            json={"question": "How many patients with type 2 diabetes?", "auto_execute": True, "save_session": True},
        )
        assert res.status_code == 200
        sid = res.json()["plan"]["session_id"]
        fp = res.json()["execution"]["dataset_fingerprint"]
        assert fp.startswith("DSFP-")

        repro = client.post(f"/api/v1/agent/sessions/{sid}/reproduce")
        assert repro.status_code == 200
        r_body = repro.json()
        assert r_body["fingerprint_matched"] is True
        assert r_body["counts_matched"] is True
        assert r_body["reproduced_count_display"] == "20"

        # Audit all session/compare/export endpoints for zero PII leakage
        sessions_txt = client.get("/api/v1/agent/sessions").text
        export_txt = client.get(f"/api/v1/agent/sessions/{sid}/export").text
        for secret in ("PRIV-PAT-", "999-11-", "First0", "Last0", "1 Ave"):
            assert secret not in sessions_txt
            assert secret not in export_txt
        assert fp in export_txt
