"""Adversarial bad-input tests for contracts, malformed CSVs, security, and API."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from app.pipeline.contracts import InputDirectoryValidationError, validate_input_directory
from app.security.privacy import suppress_count
from app.security.pseudonymizer import pseudonymize_identifier


def test_adversarial_nonexistent_and_empty_input_directory_rejected() -> None:
    with pytest.raises(InputDirectoryValidationError):
        validate_input_directory("")

    with pytest.raises(InputDirectoryValidationError):
        validate_input_directory("/nonexistent/synterra/dataset/folder")


def test_adversarial_incomplete_dataset_directory_rejected(tmp_path: Path) -> None:
    # Only create 2 of the 4 required synthetic CSV files
    (tmp_path / "patients.csv").write_text("Id,BIRTHDATE,GENDER\n", encoding="utf-8")
    (tmp_path / "conditions.csv").write_text("START,PATIENT,CODE,DESCRIPTION\n", encoding="utf-8")

    with pytest.raises(InputDirectoryValidationError) as exc_info:
        validate_input_directory(str(tmp_path))

    message = str(exc_info.value)
    assert "medications.csv" in message
    assert "observations.csv" in message


def test_adversarial_negative_count_and_weak_salt_rejected() -> None:
    with pytest.raises(ValueError):
        suppress_count(-1)

    with pytest.raises(ValueError):
        suppress_count(12, min_cell_size=3)

    with pytest.raises(ValueError):
        pseudonymize_identifier("   ", "valid-salt-value")

    with pytest.raises(ValueError):
        pseudonymize_identifier("PAT-1", "short")


def test_adversarial_malformed_empty_csv_and_missing_header_rejected(tmp_path: Path) -> None:
    # Empty CSV file (0 bytes) fails header inspection cleanly
    (tmp_path / "patients.csv").write_text("", encoding="utf-8")
    (tmp_path / "conditions.csv").write_text("START,PATIENT,CODE,DESCRIPTION\n", encoding="utf-8")
    (tmp_path / "medications.csv").write_text("START,PATIENT,CODE,DESCRIPTION\n", encoding="utf-8")
    (tmp_path / "observations.csv").write_text("DATE,PATIENT,CODE,VALUE,UNITS\n", encoding="utf-8")

    with TestClient(create_app(Settings(env="test", duckdb_path=":memory:", pseudonym_salt="salt-malformed-123"))) as client:
        resp_empty = client.post("/api/v1/pipeline/validate-dir", json={"input_dir": str(tmp_path)})
        assert resp_empty.status_code == 400

        # Non-empty patients.csv missing required BIRTHDATE column fails ingestion cleanly
        (tmp_path / "patients.csv").write_text("Id,GENDER\nPAT-1,F\n", encoding="utf-8")
        resp_missing_col = client.post("/api/v1/pipeline/ingest", json={"input_dir": str(tmp_path)})
        assert resp_missing_col.status_code == 400
        assert "BIRTHDATE" in resp_missing_col.json()["detail"]


def test_production_env_rejects_default_placeholder_salt() -> None:
    with pytest.raises(ValidationError):
        Settings(env="production", pseudonym_salt="dev-local-ephemeral-salt-change-me")
