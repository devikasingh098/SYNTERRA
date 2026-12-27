"""Tests verifying privacy leakage prevention, individual-isolation blocks, and small-cell suppression."""

import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.test_pipeline_and_research import _write_synthetic_bundle


def test_no_raw_pii_or_original_ids_in_any_api_output(tmp_path: Path) -> None:
    data_dir = _write_synthetic_bundle(tmp_path / "pii_check", num_valid_patients=15, include_bad_rows=True)
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="privacy-leak-salt-1234")

    with TestClient(create_app(settings_override=settings)) as client:
        ingest_resp = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)})
        assert ingest_resp.status_code == 200

        endpoints_payloads = [
            client.get("/api/v1/system/overview").text,
            client.get("/api/v1/quality/report").text,
            client.get("/api/v1/privacy/report").text,
            client.get("/api/v1/query/summary").text,
            client.post("/api/v1/query/cohort", json={"group_by": "gender", "limit": 20}).text,
        ]

        forbidden_substrings = [
            "SYNTH-RAW-PAT",
            "UNKNOWN-PAT-999",
            "Alice0",
            "Tester0",
            "999-00-0000",
            "100 Clinical Way",
        ]

        for payload in endpoints_payloads:
            for secret in forbidden_substrings:
                assert secret not in payload, f"Sensitive identifier '{secret}' leaked in API output"

        privacy = client.get("/api/v1/privacy/report").json()
        assert privacy["standardized_patient_count"] == 15
        assert privacy["pseudonym_format_valid"] is True
        assert privacy["restricted_quarantine_rows"] == 1  # The quarantined mg/dL HbA1c row
        assert "not guaranteed anonymization" in privacy["anonymization_disclaimer"].lower()


def test_query_blocks_individual_isolation_and_suppresses_small_cells(tmp_path: Path) -> None:
    data_dir = _write_synthetic_bundle(tmp_path / "suppression_check", num_valid_patients=15, include_bad_rows=False)
    settings = Settings(env="test", duckdb_path=":memory:", pseudonym_salt="suppression-salt-1234")

    with TestClient(create_app(settings_override=settings)) as client:
        assert client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)}).status_code == 200

        # 1. Attempt to export individual patient IDs -> 403 Forbidden
        r_export = client.post(
            "/api/v1/query/cohort",
            json={"group_by": "gender", "include_patient_ids": True, "limit": 20},
        )
        assert r_export.status_code == 403

        # 2. Attempt to filter by individual patient pseudonym -> 403 Forbidden
        r_single = client.post(
            "/api/v1/query/cohort",
            json={"group_by": "gender", "patient_pseudonym": "SYN-1234567890ABCDEF", "limit": 20},
        )
        assert r_single.status_code == 403

        # 3. Attempt limit < 10 -> 403 Forbidden
        r_limit = client.post(
            "/api/v1/query/cohort",
            json={"group_by": "gender", "limit": 1},
        )
        assert r_limit.status_code == 403

        # 4. Small-cell disclosure attempt: 15 patients split by gender -> 8 F and 7 M (both < 10!)
        r_small = client.post(
            "/api/v1/query/cohort",
            json={"group_by": "gender", "limit": 20},
        )
        assert r_small.status_code == 200
        body = r_small.json()
        assert body["total_matching_patients"]["value"] == 15
        assert body["suppressed_bucket_count"] == 2
        for bucket in body["buckets"]:
            assert bucket["patient_count"]["suppressed"] is True
            assert bucket["patient_count"]["value"] is None
            assert bucket["patient_count"]["display"] == "<10 (suppressed)"
