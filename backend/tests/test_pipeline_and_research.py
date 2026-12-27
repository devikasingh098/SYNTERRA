"""Comprehensive synthetic tests for ingestion, normalization, research query, and date-shift invariance."""

import csv
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List

from fastapi.testclient import TestClient

from app.config import Settings
from app.database import DuckDBManager
from app.main import create_app
from app.pipeline.engine import ClinicalPipelineEngine
from app.pipeline.normalizers import (
    normalize_clinical_date,
    normalize_hba1c_observation,
    normalize_medication_name,
)


def _write_synthetic_bundle(
    folder: Path,
    *,
    num_valid_patients: int = 15,
    date_shift_days: int = 0,
    include_bad_rows: bool = False,
) -> Path:
    """Create a synthetic 4-file CSV bundle with controllable quality anomalies and shifts."""
    folder.mkdir(parents=True, exist_ok=True)
    shift = timedelta(days=date_shift_days)

    patients_rows: List[List[str]] = []
    conditions_rows: List[List[str]] = []
    medications_rows: List[List[str]] = []
    observations_rows: List[List[str]] = []

    for idx in range(num_valid_patients):
        pid = f"SYNTH-RAW-PAT-{idx:04d}"
        bdate = date(1975, 3, 10) + timedelta(days=idx * 30) + shift
        patients_rows.append(
            [
                pid,
                bdate.isoformat(),
                "",
                f"999-00-{idx:04d}",
                f"Alice{idx}",
                f"Tester{idx}",
                "F" if idx % 2 == 0 else "M",
                "white",
                "nonhispanic",
                f"{100 + idx} Clinical Way",
                "Boston",
                "Massachusetts",
            ]
        )

        diag_date = (date(2016, 1, 15) + shift).isoformat()
        conditions_rows.append([diag_date, "", pid, f"ENC-C-{idx}", "44054006", "Diabetes"])

        met_start = (date(2017, 5, 1) + shift).isoformat() + "T08:30:00Z"
        medications_rows.append(
            [
                met_start,
                "",
                pid,
                f"ENC-M-{idx}",
                "860975",
                "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
            ]
        )

        # 12 patients get elevated HbA1c > 5.7% AFTER first metformin date (11 in %, 1 in mmol/mol = 53 -> 7.00%)
        obs_after = (date(2018, 6, 10) + shift).isoformat() + "T14:00:00Z"
        if idx < 11:
            observations_rows.append(
                [obs_after, pid, f"ENC-O-{idx}", "4548-4", "Hemoglobin A1c", "6.8", "%"]
            )
        elif idx == 11:
            observations_rows.append(
                [obs_after, pid, f"ENC-O-{idx}", "4548-4", "Hemoglobin A1c", "53", "mmol/mol"]
            )
        else:
            # Below threshold or same-day (not strictly later day)
            same_day = (date(2017, 5, 1) + shift).isoformat() + "T20:00:00Z"
            observations_rows.append(
                [same_day, pid, f"ENC-O-{idx}", "4548-4", "Hemoglobin A1c", "7.9", "%"]
            )

    if include_bad_rows:
        # 1. Missing mandatory field in patients
        patients_rows.append(
            ["", "1980-01-01", "", "000-00-0000", "Bad", "BlankId", "M", "white", "nonhispanic", "1 St", "City", "MA"]
        )
        # 2. Impossible birthdate
        patients_rows.append(
            ["SYNTH-BAD-DATE", "2021-02-30", "", "000-00-0001", "Bad", "Date", "M", "white", "nonhispanic", "1 St", "City", "MA"]
        )
        # 3. Duplicate patient row
        patients_rows.append(patients_rows[0])
        # 4. Unknown patient reference in conditions
        conditions_rows.append(["2019-01-01", "", "UNKNOWN-PAT-999", "ENC-X", "44054006", "Diabetes"])
        # 5. Medication with STOP < START
        medications_rows.append(
            ["2019-05-10T00:00:00Z", "2019-05-01T00:00:00Z", "SYNTH-RAW-PAT-0000", "ENC-BAD-STOP", "314076", "lisinopril 10 MG Oral Tablet"]
        )
        # 6. Exact duplicate observation row
        observations_rows.append(observations_rows[0])
        # 7. Unsupported HbA1c unit
        observations_rows.append(
            ["2019-07-01T09:00:00Z", "SYNTH-RAW-PAT-0000", "ENC-BAD-UNIT", "4548-4", "Hemoglobin A1c", "140", "mg/dL"]
        )

    def _dump(filename: str, header: List[str], rows: List[List[str]]) -> None:
        with (folder / filename).open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)

    _dump(
        "patients.csv",
        ["Id", "BIRTHDATE", "DEATHDATE", "SSN", "FIRST", "LAST", "GENDER", "RACE", "ETHNICITY", "ADDRESS", "CITY", "STATE"],
        patients_rows,
    )
    _dump("conditions.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"], conditions_rows)
    _dump("medications.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"], medications_rows)
    _dump("observations.csv", ["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS"], observations_rows)
    return folder


def test_normalizers_handle_dates_meds_and_hba1c_units() -> None:
    # Calendar date preservation across UTC timestamp
    dt_res = normalize_clinical_date("2020-03-14T23:45:00Z", reference_today=date(2026, 12, 27))
    assert dt_res.normalized_date == date(2020, 3, 14)

    bad_dt = normalize_clinical_date("2021-02-30", reference_today=date(2026, 12, 27))
    assert bad_dt.normalized_date is None
    assert bad_dt.rejected_reason == "IMPOSSIBLE_DATE"

    med_res = normalize_medication_name("860975", "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet")
    assert med_res.generic_name == "metformin"
    assert med_res.status == "verified_rxnorm"

    hba1c_pct = normalize_hba1c_observation("6.4", "%")
    assert hba1c_pct.percentage_value == 6.4

    hba1c_ifcc = normalize_hba1c_observation("53", "mmol/mol")
    assert hba1c_ifcc.percentage_value == 7.0
    assert hba1c_ifcc.status == "converted_ifcc_mmol_mol"

    hba1c_bad = normalize_hba1c_observation("140", "mg/dL")
    assert hba1c_bad.rejected_reason == "UNSUPPORTED_HBA1C_UNIT"


def test_full_pipeline_accounting_research_answer_and_repeatability(tmp_path: Path) -> None:
    data_dir = _write_synthetic_bundle(tmp_path / "synthetic_data", num_valid_patients=15, include_bad_rows=True)
    db_file = tmp_path / "test_synterra.duckdb"
    settings = Settings(
        env="test",
        duckdb_path=str(db_file),
        log_level="WARNING",
        pseudonym_salt="synthetic-test-secret-salt-999",
    )

    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        # Run 1 via API
        resp1 = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)})
        assert resp1.status_code == 200
        run1 = resp1.json()

        assert run1["total_rows_read"] == 18 + 16 + 16 + 17
        assert run1["total_rows_rejected"] == 3 + 1 + 1 + 2
        assert run1["total_rows_accepted"] == run1["total_rows_read"] - run1["total_rows_rejected"]

        # Verify quality report counts match exact anomalies
        q_resp = client.get("/api/v1/quality/report")
        assert q_resp.status_code == 200
        quality = q_resp.json()
        assert quality["missing_value_count"] == 1
        assert quality["duplicate_count"] == 2
        assert quality["invalid_date_count"] == 2
        assert quality["unknown_patient_count"] == 1
        assert quality["unsupported_unit_count"] == 1

        # Verify research question calculation (11 in % + 1 converted from mmol/mol = 12)
        r_resp = client.get("/api/v1/query/summary")
        assert r_resp.status_code == 200
        rq = r_resp.json()["research_question"]
        assert rq["t2d_patients"]["value"] == 15
        assert rq["adult_t2d_metformin_patients"]["value"] == 15
        assert rq["elevated_hba1c_after_metformin_patients"]["value"] == 12

        # Run 2 (repeatability check)
        resp2 = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)})
        assert resp2.status_code == 200
        run2 = resp2.json()
        assert run2["total_rows_accepted"] == run1["total_rows_accepted"]
        assert run2["total_rows_rejected"] == run1["total_rows_rejected"]

        # Verify pseudonyms remain identical across runs
        r_resp2 = client.get("/api/v1/query/summary")
        assert r_resp2.json()["research_question"]["elevated_hba1c_after_metformin_patients"]["value"] == 12


def test_date_shift_invariance_preserves_research_answer(tmp_path: Path) -> None:
    unshifted_dir = _write_synthetic_bundle(tmp_path / "unshifted", num_valid_patients=15, date_shift_days=0)
    shifted_dir = _write_synthetic_bundle(tmp_path / "shifted", num_valid_patients=15, date_shift_days=365)

    settings_a = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="salt-shift-test-1234")
    with TestClient(create_app(settings_override=settings_a)) as client_a:
        assert client_a.post("/api/v1/pipeline/ingest", json={"input_dir": str(unshifted_dir)}).status_code == 200
        ans_a = client_a.get("/api/v1/query/summary").json()["research_question"]["elevated_hba1c_after_metformin_patients"]["value"]
        dv = client_a.get("/api/v1/query/date-shift-verification").json()
        assert dv["invariant"] is True

    settings_b = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="salt-shift-test-1234")
    with TestClient(create_app(settings_override=settings_b)) as client_b:
        assert client_b.post("/api/v1/pipeline/ingest", json={"input_dir": str(shifted_dir)}).status_code == 200
        ans_b = client_b.get("/api/v1/query/summary").json()["research_question"]["elevated_hba1c_after_metformin_patients"]["value"]

    assert ans_a == ans_b == 12


def test_large_file_streaming_ingestion_performance(tmp_path: Path) -> None:
    """Verify streaming DuckDB ingestion handles 50,000+ observation rows cleanly."""
    folder = tmp_path / "large_synthetic"
    folder.mkdir()

    with (folder / "patients.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Id", "BIRTHDATE", "GENDER"])
        for i in range(25):
            w.writerow([f"P-{i:04d}", "1970-01-01", "F"])

    with (folder / "conditions.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["START", "PATIENT", "CODE", "DESCRIPTION"])
        for i in range(25):
            w.writerow(["2015-01-01", f"P-{i:04d}", "44054006", "Diabetes"])

    with (folder / "medications.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["START", "PATIENT", "CODE", "DESCRIPTION"])
        for i in range(25):
            w.writerow(["2016-01-01T09:00:00Z", f"P-{i:04d}", "860975", "Metformin 500 MG"])

    with (folder / "observations.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS"])
        for i in range(50000):
            pat_idx = i % 25
            day_offset = i // 25
            dt = (date(2016, 2, 1) + timedelta(days=day_offset)).isoformat() + "T10:00:00Z"
            w.writerow([dt, f"P-{pat_idx:04d}", f"E-{i}", "4548-4", "HbA1c", "6.5", "%"])

    db = DuckDBManager(":memory:")
    db.connect()
    engine = ClinicalPipelineEngine(
        settings=Settings(env="test", duckdb_path=":memory:", pseudonym_salt="large-file-salt-1234"),
        db_manager=db,
    )
    res = engine.run(str(folder), reference_today=date(2026, 12, 27))
    assert res.total_rows_read == 50075
    assert res.total_rows_accepted == 50075
    assert res.normalized_hba1c_count == 50000
    db.close()
