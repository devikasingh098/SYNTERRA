"""Shared Pytest fixtures for SYNTERRA backend tests."""

import sys
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated in-memory settings for testing."""
    return Settings(
        env="test",
        duckdb_path=":memory:",
        log_level="WARNING",
        privacy_min_cell_size=10,
        pseudonym_salt="test-only-synthetic-salt-value",
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient with active lifespan (DuckDB initialized)."""
    app = create_app(settings_override=test_settings)
    with TestClient(app) as test_client:
        yield test_client
