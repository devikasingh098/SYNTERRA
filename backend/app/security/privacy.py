"""Small-cell suppression and privacy enforcement utilities."""

from dataclasses import dataclass
from typing import Optional


DEFAULT_MIN_CELL_SIZE = 10


@dataclass(frozen=True)
class SuppressedCountResult:
    """Represents a privacy-checked aggregate count."""

    display_value: Optional[int]
    suppressed: bool
    suppression_label: str
    threshold: int


def suppress_count(raw_count: int, min_cell_size: int = DEFAULT_MIN_CELL_SIZE) -> SuppressedCountResult:
    """Suppress non-zero counts strictly below min_cell_size (default 10).

    Zero counts (0) are safe to report as 0 because no individual record exists.
    Any count in [1, min_cell_size - 1] must be suppressed to reduce re-identification risk.
    """
    if raw_count < 0:
        raise ValueError("Count cannot be negative.")
    if min_cell_size < 10:
        raise ValueError("Privacy threshold min_cell_size must be at least 10.")

    if 0 < raw_count < min_cell_size:
        return SuppressedCountResult(
            display_value=None,
            suppressed=True,
            suppression_label=f"<{min_cell_size} (suppressed)",
            threshold=min_cell_size,
        )

    return SuppressedCountResult(
        display_value=raw_count,
        suppressed=False,
        suppression_label=str(raw_count),
        threshold=min_cell_size,
    )
