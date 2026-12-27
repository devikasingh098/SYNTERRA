"""Tests for privacy suppression, pseudonymization, logging redaction, and config."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.logging_config import redact_sensitive_fields
from app.security.privacy import suppress_count
from app.security.pseudonymizer import pseudonymize_identifier


def test_small_cell_suppression_enforces_threshold_of_10() -> None:
    zero = suppress_count(0)
    assert zero.suppressed is False
    assert zero.display_value == 0

    for small in (1, 5, 9):
        res = suppress_count(small)
        assert res.suppressed is True
        assert res.display_value is None
        assert res.suppression_label == "<10 (suppressed)"

    boundary = suppress_count(10)
    assert boundary.suppressed is False
    assert boundary.display_value == 10


def test_pseudonymize_identifier_is_deterministic_and_never_leaks_raw_id() -> None:
    raw_id = "PAT-998877-RAW"
    salt = "unit-test-salt-1234"
    token_a = pseudonymize_identifier(raw_id, salt)
    token_b = pseudonymize_identifier(raw_id, salt)

    assert token_a == token_b
    assert token_a.startswith("SYN-")
    assert raw_id not in token_a
    assert "998877" not in token_a


def test_redact_sensitive_fields_scrubs_identifying_keys() -> None:
    payload = {
        "request_id": "req-1",
        "patient_id": "PAT-12345",
        "nested": {"birth_date": "1980-01-01", "status": "ok"},
    }
    sanitized = redact_sensitive_fields(payload)
    assert sanitized["request_id"] == "req-1"
    assert sanitized["patient_id"] == "[REDACTED]"
    assert sanitized["nested"]["birth_date"] == "[REDACTED]"
    assert sanitized["nested"]["status"] == "ok"


def test_settings_rejects_privacy_threshold_below_10() -> None:
    with pytest.raises(ValidationError):
        Settings(privacy_min_cell_size=5)
