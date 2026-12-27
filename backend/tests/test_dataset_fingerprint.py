"""Automated tests for deterministic content-based dataset fingerprinting."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.test_pipeline_and_research import _write_synthetic_bundle


def _ingest_and_ask_official(db_path: Path, data_dir: Path, salt: str = "fp-test-salt-1234"):
    settings = Settings(env="test", duckdb_path=str(db_path), pseudonym_salt=salt, log_level="WARNING")
    with TestClient(create_app(settings_override=settings)) as client:
        ing = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)})
        assert ing.status_code == 200
        run_id = ing.json()["run_id"]
        ask = client.post(
            "/api/v1/agent/ask",
            json={
                "question": (
                    "How many patients aged 18 or over when they started metformin, with type 2 diabetes, "
                    "had at least one HbA1c above 5.7% after their first metformin date?"
                ),
                "auto_execute": True,
                "save_session": True,
            },
        )
        assert ask.status_code == 200
        body = ask.json()
        sid = body["plan"]["session_id"]
        fp = body["execution"]["dataset_fingerprint"]
        count = body["execution"]["matching_patient_count"]["value"]
        repro = client.post(f"/api/v1/agent/sessions/{sid}/reproduce").json()
        return run_id, fp, count, repro


def test_content_based_fingerprint_stable_across_fresh_ingestion_runs(tmp_path: Path) -> None:
    """Identical standardized datasets ingested into separate fresh DBs produce identical fingerprints with distinct run_ids."""
    data_dir = _write_synthetic_bundle(tmp_path / "same_data", num_valid_patients=15, include_bad_rows=True)
    run1, fp1, count1, repro1 = _ingest_and_ask_official(tmp_path / "db_run1.duckdb", data_dir)
    run2, fp2, count2, repro2 = _ingest_and_ask_official(tmp_path / "db_run2.duckdb", data_dir)

    assert run1 != run2, "Ingestion run_id must remain distinct per run for history tracking"
    assert fp1.startswith("DSFP-") and len(fp1) == 21
    assert fp1 == fp2, "Identical standardized datasets must produce the exact same content-based fingerprint"
    assert count1 == count2 == 12
    assert repro1["fingerprint_matched"] is True and repro1["counts_matched"] is True
    assert repro2["fingerprint_matched"] is True and repro2["counts_matched"] is True
    assert repro1["reproduced_count_display"] == "12"


def test_content_based_fingerprint_changes_when_dataset_content_changes(tmp_path: Path) -> None:
    """Changing standardized dataset content (e.g., row count or observation date shift) produces a different fingerprint."""
    dir_a = _write_synthetic_bundle(tmp_path / "data_a", num_valid_patients=15, date_shift_days=0)
    dir_b = _write_synthetic_bundle(tmp_path / "data_b", num_valid_patients=15, date_shift_days=7)
    dir_c = _write_synthetic_bundle(tmp_path / "data_c", num_valid_patients=16, date_shift_days=0)

    _, fp_a, count_a, _ = _ingest_and_ask_official(tmp_path / "db_a.duckdb", dir_a)
    _, fp_b, count_b, _ = _ingest_and_ask_official(tmp_path / "db_b.duckdb", dir_b)
    _, fp_c, count_c, _ = _ingest_and_ask_official(tmp_path / "db_c.duckdb", dir_c)

    assert fp_a != fp_b, "Same row counts with shifted clinical dates must yield different fingerprints"
    assert count_a == count_b == 12, "Date-shifted clinical cohort count must stay invariant"
    assert fp_a != fp_c, "Different patient count must yield a different fingerprint"
    assert count_c == 12
