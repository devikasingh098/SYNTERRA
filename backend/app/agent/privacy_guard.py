"""Stage 5: Privacy Validator enforcing small-cell, complementary, and differencing protections."""

from typing import List, Optional, Tuple

from app.schemas.pipeline import CohortDimensionRow, SuppressedCountValue
from app.security.privacy import suppress_count


class AgentPrivacyValidator:
    """Applies statistical disclosure controls across agent counts, stratifications, and follow-ups."""

    def __init__(self, min_cell_size: int = 10) -> None:
        if min_cell_size < 10:
            raise ValueError("Privacy threshold min_cell_size must be >= 10.")
        self._min_cell_size = min_cell_size

    @property
    def min_cell_size(self) -> int:
        return self._min_cell_size

    def suppress_scalar(self, raw_count: int) -> SuppressedCountValue:
        """Apply primary small-cell suppression (1..9 -> '<10 (suppressed)')."""
        res = suppress_count(max(0, int(raw_count)), min_cell_size=self._min_cell_size)
        return SuppressedCountValue(
            value=res.display_value,
            suppressed=res.suppressed,
            display=res.suppression_label,
        )

    def apply_complementary_suppression(
        self,
        raw_buckets: List[Tuple[str, int]],
        *,
        total_suppressed: bool,
    ) -> Tuple[List[CohortDimensionRow], int, bool]:
        """Suppress stratified buckets and apply complementary suppression if needed.

        When an un-suppressed total is shown and exactly ONE non-zero bucket is suppressed
        (1..min_cell_size-1), publishing all other buckets would allow recovery of the
        suppressed cell via (total - sum(visible)). Complementary suppression masks the
        next-smallest non-zero bucket to reduce single-cell subtraction recovery within
        that stratified table (it does not guarantee prevention of arbitrary cross-session
        differencing).
        """
        primary_suppressed_indices = [
            idx for idx, (_, cnt) in enumerate(raw_buckets) if 0 < cnt < self._min_cell_size
        ]

        complementary_idx: Optional[int] = None
        if not total_suppressed and len(primary_suppressed_indices) == 1:
            non_zero_remaining = [
                (idx, cnt)
                for idx, (_, cnt) in enumerate(raw_buckets)
                if cnt >= self._min_cell_size
            ]
            if non_zero_remaining:
                complementary_idx = min(non_zero_remaining, key=lambda pair: pair[1])[0]

        rows: List[CohortDimensionRow] = []
        suppressed_count = 0
        for idx, (label, cnt) in enumerate(raw_buckets):
            if idx == complementary_idx:
                sup = SuppressedCountValue(
                    value=None,
                    suppressed=True,
                    display=f"<{self._min_cell_size} (complementary suppressed)",
                )
            else:
                sup = self.suppress_scalar(cnt)

            if sup.suppressed:
                suppressed_count += 1

            rows.append(
                CohortDimensionRow(
                    label=label,
                    patient_count=sup,
                    record_count=sup,
                )
            )

        return rows, suppressed_count, (complementary_idx is not None)

    def check_parent_child_differencing(
        self,
        *,
        parent_raw_count: Optional[int],
        child_raw_count: int,
        is_stratified: bool,
    ) -> Tuple[SuppressedCountValue, Optional[str]]:
        """Guard against sequential differencing between a parent cohort and a narrowed follow-up.

        If a non-stratified follow-up reduces a parent cohort of size N to child size M
        where 0 < |N - M| < 10, publishing both exact counts would reveal the identity/count
        of the excluded 1-9 individuals by subtraction.
        """
        child_sup = self.suppress_scalar(child_raw_count)
        if child_sup.suppressed or is_stratified or parent_raw_count is None:
            return child_sup, None

        if parent_raw_count < self._min_cell_size:
            return child_sup, None

        delta = abs(parent_raw_count - child_raw_count)
        if 0 < delta < self._min_cell_size:
            guarded = SuppressedCountValue(
                value=None,
                suppressed=True,
                display=f"<{self._min_cell_size} (differencing guard)",
            )
            note = (
                f"Sequential differencing guard suppressed exact count because the cohort delta from parent session "
                f"({delta} individuals) is below minimum cell threshold {self._min_cell_size}."
            )
            return guarded, note

        return child_sup, None
