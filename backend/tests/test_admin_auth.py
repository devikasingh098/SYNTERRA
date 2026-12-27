"""Security tests for admin authentication guard on ingestion/validation routes."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.test_pipeline_and_research import _write_synthetic_bundle


def test_production_blocks_unauthenticated_ingestion_when_admin_key_unset(tmp_path: Path) -> None:
    """In production with no SYNTERRA_ADMIN_API_KEY, admin routes fail closed with HTTP 403."""
    settings = Settings(
        env="production",
        duckdb_path=":memory:",
        pseudonym_salt="prod-strong-secret-salt-9876",
        admin_api_key=None,
    )
    with TestClient(create_app(settings_override=settings)) as client:
        r1 = client.post("/api/v1/pipeline/validate-dir", json={"input_dir": str(tmp_path)})
        r2 = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(tmp_path)})
        assert r1.status_code == 403
        assert r2.status_code == 403
        # Public health endpoint remains accessible
        assert client.get("/health").status_code == 200


def test_production_enforces_matching_admin_key_header(tmp_path: Path) -> None:
    """In production, /validate-dir and /ingest reject missing/wrong X-Admin-Key and accept the valid key."""
    data_dir = _write_synthetic_bundle(tmp_path / "prod_bundle", num_valid_patients=12)
    admin_secret = "synterra-prod-admin-key-2026"
    settings = Settings(
        env="production",
        duckdb_path=":memory:",
        pseudonym_salt="prod-strong-secret-salt-9876",
        admin_api_key=admin_secret,
    )
    with TestClient(create_app(settings_override=settings)) as client:
        # Missing header -> 403
        assert client.post("/api/v1/pipeline/validate-dir", json={"input_dir": str(data_dir)}).status_code == 403
        assert client.post("/api/v1/pipeline/ingest", json={"input_dir": str(data_dir)}).status_code == 403
        # Wrong header -> 403
        assert (
            client.post(
                "/api/v1/pipeline/ingest",
                json={"input_dir": str(data_dir)},
                headers={"X-Admin-Key": "wrong-key"},
            ).status_code
            == 403
        )
        # Correct header -> 200
        ok = client.post(
            "/api/v1/pipeline/ingest",
            json={"input_dir": str(data_dir)},
            headers={"X-Admin-Key": admin_secret},
        )
        assert ok.status_code == 200
        assert ok.json()["total_rows_accepted"] > 0
