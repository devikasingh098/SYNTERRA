"""Tests for health-check and system overview endpoints."""

from fastapi.testclient import TestClient


def test_root_health_check_returns_healthy_duckdb(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers

    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "SYNTERRA"
    assert data["environment"] == "test"
    assert data["database"]["connected"] is True
    assert data["database"]["storage_mode"] == "in_memory"
    assert data["privacy"]["small_cell_suppression_active"] is True
    assert data["privacy"]["min_cell_size"] == 10


def test_versioned_api_health_matches_root_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["privacy"]["pseudonymization_algorithm"] == "HMAC-SHA256"


def test_system_overview_reports_authentic_empty_state(client: TestClient) -> None:
    response = client.get("/api/v1/system/overview")
    assert response.status_code == 200
    data = response.json()

    assert data["has_ingested_data"] is False
    assert data["total_standardized_records"] == 0
    assert data["total_rejected_records"] == 0
    assert data["privacy_min_cell_size"] == 10
    assert data["recent_runs"] == []

    expected_files = [item["expected_filename"] for item in data["datasets"]]
    assert expected_files == [
        "patients.csv",
        "conditions.csv",
        "medications.csv",
        "observations.csv",
    ]
    assert all(item["row_count"] == 0 for item in data["datasets"])
    assert all(item["status"] == "awaiting_ingestion" for item in data["datasets"])
