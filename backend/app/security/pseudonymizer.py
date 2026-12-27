"""Deterministic keyed pseudonymization for clinical identifiers."""

import hashlib
import hmac


def pseudonymize_identifier(raw_identifier: str, salt: str, prefix: str = "SYN") -> str:
    """Generate a stable, irreversible pseudonymous identifier using HMAC-SHA256.

    Never returns or embeds the original raw identifier.
    """
    cleaned_id = raw_identifier.strip()
    if not cleaned_id:
        raise ValueError("Cannot pseudonymize an empty identifier.")
    if not salt or len(salt) < 8:
        raise ValueError("Pseudonymization salt must be at least 8 characters.")

    digest = hmac.new(
        salt.encode("utf-8"),
        cleaned_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{prefix}-{digest[:16].upper()}"
