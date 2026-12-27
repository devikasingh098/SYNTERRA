"""Privacy-preserving DuckDB research query service with k>=10 small-cell suppression."""

from typing import Any, List, Tuple

from app.config import Settings
from app.database import DuckDBManager
from app.pipeline.normalizers import HBA1C_LOINC_CODE
from app.schemas.pipeline import (
    CohortDimensionRow,
    CohortQueryRequest,
    CohortQueryResponse,
    DateShiftVerificationResponse,
    DiabetesMetforminResearchResult,
    ResearchSummaryResponse,
    SuppressedCountValue,
)
from app.security.privacy import suppress_count


class PrivacyViolationError(ValueError):
    """Raised when a query attempts to isolate an individual or bypass suppression."""


ALLOWED_GROUP_BY = {"hba1c_band", "gender", "state", "medication_generic"}


def _to_suppressed(raw_count: int, min_cell_size: int) -> SuppressedCountValue:
    res = suppress_count(max(0, int(raw_count)), min_cell_size=min_cell_size)
    return SuppressedCountValue(
        value=res.display_value,
        suppressed=res.suppressed,
        display=res.suppression_label,
    )


class ResearchQueryService:
    """Executes analytical DuckDB queries with mandatory small-cell suppression."""

    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def get_research_summary(self) -> ResearchSummaryResponse:
        """Compute live standardized research overview metrics directly from DuckDB."""
        threshold = self._settings.privacy_min_cell_size

        p_cnt = int((self._db_manager.fetch_one("SELECT COUNT(*) FROM patients_standardized") or (0,))[0])
        c_cnt = int((self._db_manager.fetch_one("SELECT COUNT(*) FROM conditions_standardized") or (0,))[0])
        m_cnt = int((self._db_manager.fetch_one("SELECT COUNT(*) FROM medications_standardized") or (0,))[0])
        o_cnt = int((self._db_manager.fetch_one("SELECT COUNT(*) FROM observations_standardized") or (0,))[0])
        hba1c_cnt = int(
            (
                self._db_manager.fetch_one(
                    "SELECT COUNT(*) FROM observations_standardized WHERE is_hba1c = TRUE"
                )
                or (0,)
            )[0]
        )

        if p_cnt == 0:
            return ResearchSummaryResponse(
                has_data=False,
                min_cell_size=threshold,
                patient_count=_to_suppressed(0, threshold),
                condition_record_count=_to_suppressed(0, threshold),
                medication_record_count=_to_suppressed(0, threshold),
                observation_record_count=_to_suppressed(0, threshold),
                hba1c_observation_count=_to_suppressed(0, threshold),
            )

        hba1c_stats = self._db_manager.fetch_one(
            """
            SELECT COUNT(DISTINCT patient_pseudonym), ROUND(AVG(hba1c_pct), 2)
            FROM observations_standardized
            WHERE is_hba1c = TRUE AND hba1c_pct IS NOT NULL
            """
        )
        hba1c_patients = int(hba1c_stats[0] or 0) if hba1c_stats else 0
        hba1c_mean = (
            float(hba1c_stats[1])
            if hba1c_stats and hba1c_stats[1] is not None and hba1c_patients >= threshold
            else None
        )

        band_rows = self._db_manager.fetch_all(
            """
            WITH latest_hba1c AS (
                SELECT
                    patient_pseudonym,
                    hba1c_pct,
                    ROW_NUMBER() OVER (
                        PARTITION BY patient_pseudonym
                        ORDER BY observation_date DESC
                    ) AS rn
                FROM observations_standardized
                WHERE is_hba1c = TRUE AND hba1c_pct IS NOT NULL
            )
            SELECT
                CASE
                    WHEN hba1c_pct < 5.7 THEN 'Normal (< 5.7%)'
                    WHEN hba1c_pct < 6.5 THEN 'Prediabetes (5.7% - 6.4%)'
                    ELSE 'Diabetes Range (>= 6.5%)'
                END AS band,
                COUNT(DISTINCT patient_pseudonym) AS pts,
                COUNT(*) AS recs
            FROM latest_hba1c
            WHERE rn = 1
            GROUP BY band
            ORDER BY band
            """
        )

        top_cond_rows = self._db_manager.fetch_all(
            """
            SELECT description, snomed_code, COUNT(DISTINCT patient_pseudonym) AS pts, COUNT(*) AS recs
            FROM conditions_standardized
            GROUP BY description, snomed_code
            ORDER BY pts DESC, recs DESC
            LIMIT 10
            """
        )

        top_med_rows = self._db_manager.fetch_all(
            """
            SELECT generic_name, COUNT(DISTINCT patient_pseudonym) AS pts, COUNT(*) AS recs
            FROM medications_standardized
            GROUP BY generic_name
            ORDER BY pts DESC, recs DESC
            LIMIT 10
            """
        )

        rq_row = self._db_manager.fetch_one(
            """
            WITH diabetes_patients AS (
                SELECT DISTINCT patient_pseudonym
                FROM conditions_standardized
                WHERE snomed_code = '44054006'
            ),
            first_metformin AS (
                SELECT
                    m.patient_pseudonym,
                    MIN(m.start_date) AS first_metformin_date
                FROM medications_standardized m
                WHERE LOWER(m.generic_name) = 'metformin'
                GROUP BY m.patient_pseudonym
            ),
            eligible_adults AS (
                SELECT
                    p.patient_pseudonym,
                    fm.first_metformin_date
                FROM patients_standardized p
                JOIN diabetes_patients d ON d.patient_pseudonym = p.patient_pseudonym
                JOIN first_metformin fm ON fm.patient_pseudonym = p.patient_pseudonym
                WHERE fm.first_metformin_date >= (p.birth_date + INTERVAL 18 YEAR)
            ),
            elevated_followup AS (
                SELECT DISTINCT ea.patient_pseudonym
                FROM eligible_adults ea
                JOIN observations_standardized o
                  ON o.patient_pseudonym = ea.patient_pseudonym
                 AND o.is_hba1c = TRUE
                 AND o.hba1c_pct > 5.7
                 AND o.observation_date > ea.first_metformin_date
            )
            SELECT
                (SELECT COUNT(*) FROM diabetes_patients),
                (SELECT COUNT(*) FROM eligible_adults),
                (SELECT COUNT(*) FROM elevated_followup)
            """
        )

        rq_result = DiabetesMetforminResearchResult(
            question=(
                "How many patients aged 18 or over when they started metformin, with type 2 diabetes "
                "(SNOMED 44054006), had at least one HbA1c (LOINC 4548-4) above 5.7% after their first metformin date?"
            ),
            t2d_patients=_to_suppressed(int(rq_row[0] or 0) if rq_row else 0, threshold),
            adult_t2d_metformin_patients=_to_suppressed(int(rq_row[1] or 0) if rq_row else 0, threshold),
            elevated_hba1c_after_metformin_patients=_to_suppressed(int(rq_row[2] or 0) if rq_row else 0, threshold),
        )

        return ResearchSummaryResponse(
            has_data=True,
            min_cell_size=threshold,
            patient_count=_to_suppressed(p_cnt, threshold),
            condition_record_count=_to_suppressed(c_cnt, threshold),
            medication_record_count=_to_suppressed(m_cnt, threshold),
            observation_record_count=_to_suppressed(o_cnt, threshold),
            hba1c_observation_count=_to_suppressed(hba1c_cnt, threshold),
            hba1c_mean_pct=hba1c_mean,
            research_question=rq_result,
            hba1c_bands=[
                CohortDimensionRow(
                    label=str(r[0]),
                    patient_count=_to_suppressed(int(r[1]), threshold),
                    record_count=_to_suppressed(int(r[2]), threshold),
                )
                for r in band_rows
            ],
            top_conditions=[
                CohortDimensionRow(
                    label=str(r[0]),
                    code=str(r[1]),
                    patient_count=_to_suppressed(int(r[2]), threshold),
                    record_count=_to_suppressed(int(r[3]), threshold),
                )
                for r in top_cond_rows
            ],
            top_medications=[
                CohortDimensionRow(
                    label=str(r[0]),
                    patient_count=_to_suppressed(int(r[1]), threshold),
                    record_count=_to_suppressed(int(r[2]), threshold),
                )
                for r in top_med_rows
            ],
        )

    def run_cohort_query(self, req: CohortQueryRequest) -> CohortQueryResponse:
        """Execute an aggregate cohort query while blocking individual-level isolation."""
        threshold = self._settings.privacy_min_cell_size

        if req.include_patient_ids:
            raise PrivacyViolationError(
                "Row-level patient identifier exports are prohibited by SYNTERRA privacy policy."
            )
        if req.patient_pseudonym is not None and req.patient_pseudonym.strip():
            raise PrivacyViolationError(
                "Filtering by an individual patient pseudonym is prohibited to prevent single-subject isolation."
            )
        if req.group_by not in ALLOWED_GROUP_BY:
            raise PrivacyViolationError(
                f"Unsupported group_by '{req.group_by}'. Allowed aggregate dimensions: {sorted(ALLOWED_GROUP_BY)}."
            )
        if req.limit < threshold:
            raise PrivacyViolationError(
                f"Query limit below minimum cell size ({threshold}) is rejected to prevent micro-targeting."
            )

        where_clauses: List[str] = ["1 = 1"]
        params: List[Any] = []

        if req.gender and req.gender.strip():
            where_clauses.append("UPPER(COALESCE(p.gender, '')) = UPPER(?)")
            params.append(req.gender.strip())

        if req.condition_keyword and req.condition_keyword.strip():
            where_clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM conditions_standardized c
                    WHERE c.patient_pseudonym = p.patient_pseudonym
                      AND LOWER(c.description) LIKE ?
                )
                """
            )
            params.append(f"%{req.condition_keyword.strip().lower()}%")

        if req.medication_generic and req.medication_generic.strip():
            where_clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM medications_standardized m
                    WHERE m.patient_pseudonym = p.patient_pseudonym
                      AND LOWER(m.generic_name) LIKE ?
                )
                """
            )
            params.append(f"%{req.medication_generic.strip().lower()}%")

        if req.hba1c_min is not None or req.hba1c_max is not None:
            hba1c_sub = [
                "o.patient_pseudonym = p.patient_pseudonym",
                f"o.loinc_code = '{HBA1C_LOINC_CODE}'",
                "o.hba1c_pct IS NOT NULL",
            ]
            if req.hba1c_min is not None:
                hba1c_sub.append("o.hba1c_pct >= ?")
                params.append(req.hba1c_min)
            if req.hba1c_max is not None:
                hba1c_sub.append("o.hba1c_pct <= ?")
                params.append(req.hba1c_max)
            where_clauses.append(f"EXISTS (SELECT 1 FROM observations_standardized o WHERE {' AND '.join(hba1c_sub)})")

        where_sql = " AND ".join(where_clauses)

        total_row = self._db_manager.fetch_one(
            f"SELECT COUNT(DISTINCT p.patient_pseudonym) FROM patients_standardized p WHERE {where_sql}",
            params,
        )
        total_matching = int(total_row[0] or 0) if total_row else 0

        group_rows: List[Tuple[Any, ...]] = []
        if req.group_by == "gender":
            group_rows = self._db_manager.fetch_all(
                f"""
                SELECT COALESCE(p.gender, 'Unknown') AS grp, COUNT(DISTINCT p.patient_pseudonym) AS pts
                FROM patients_standardized p
                WHERE {where_sql}
                GROUP BY grp
                ORDER BY pts DESC
                LIMIT ?
                """,
                [*params, req.limit],
            )
        elif req.group_by == "state":
            group_rows = self._db_manager.fetch_all(
                f"""
                SELECT COALESCE(p.state, 'Unknown') AS grp, COUNT(DISTINCT p.patient_pseudonym) AS pts
                FROM patients_standardized p
                WHERE {where_sql}
                GROUP BY grp
                ORDER BY pts DESC
                LIMIT ?
                """,
                [*params, req.limit],
            )
        elif req.group_by == "medication_generic":
            group_rows = self._db_manager.fetch_all(
                f"""
                SELECT m.generic_name AS grp, COUNT(DISTINCT p.patient_pseudonym) AS pts
                FROM patients_standardized p
                JOIN medications_standardized m ON m.patient_pseudonym = p.patient_pseudonym
                WHERE {where_sql}
                GROUP BY grp
                ORDER BY pts DESC
                LIMIT ?
                """,
                [*params, req.limit],
            )
        elif req.group_by == "hba1c_band":
            group_rows = self._db_manager.fetch_all(
                f"""
                WITH cohort AS (
                    SELECT p.patient_pseudonym
                    FROM patients_standardized p
                    WHERE {where_sql}
                ),
                latest_hba1c AS (
                    SELECT
                        o.patient_pseudonym,
                        o.hba1c_pct,
                        ROW_NUMBER() OVER (PARTITION BY o.patient_pseudonym ORDER BY o.observation_date DESC) AS rn
                    FROM observations_standardized o
                    JOIN cohort c ON c.patient_pseudonym = o.patient_pseudonym
                    WHERE o.is_hba1c = TRUE AND o.hba1c_pct IS NOT NULL
                )
                SELECT
                    CASE
                        WHEN hba1c_pct < 5.7 THEN 'Normal (< 5.7%)'
                        WHEN hba1c_pct < 6.5 THEN 'Prediabetes (5.7% - 6.4%)'
                        ELSE 'Diabetes Range (>= 6.5%)'
                    END AS grp,
                    COUNT(DISTINCT patient_pseudonym) AS pts
                FROM latest_hba1c
                WHERE rn = 1
                GROUP BY grp
                ORDER BY pts DESC
                LIMIT ?
                """,
                [*params, req.limit],
            )

        buckets: List[CohortDimensionRow] = []
        suppressed_count = 0
        for grp_label, pts_cnt in group_rows:
            sup = _to_suppressed(int(pts_cnt), threshold)
            if sup.suppressed:
                suppressed_count += 1
            buckets.append(
                CohortDimensionRow(
                    label=str(grp_label),
                    patient_count=sup,
                    record_count=sup,
                )
            )

        return CohortQueryResponse(
            group_by=req.group_by,
            min_cell_size=threshold,
            total_matching_patients=_to_suppressed(total_matching, threshold),
            suppressed_bucket_count=suppressed_count,
            buckets=buckets,
        )

    def verify_date_shift_invariance(self) -> DateShiftVerificationResponse:
        """Verify that shifting each patient's dates by a constant offset preserves research results."""
        threshold = self._settings.privacy_min_cell_size
        p_cnt = int((self._db_manager.fetch_one("SELECT COUNT(*) FROM patients_standardized") or (0,))[0])
        if p_cnt == 0:
            zero = _to_suppressed(0, threshold)
            return DateShiftVerificationResponse(
                has_data=False,
                invariant=True,
                shift_strategy="per_patient_constant_offset_days (0 to +364)",
                unshifted_count=zero,
                shifted_count=zero,
                patients_checked=0,
            )

        counts = self._db_manager.fetch_one(
            """
            WITH patient_shifts AS (
                SELECT
                    patient_pseudonym,
                    birth_date,
                    CAST((ABS(HASH(patient_pseudonym)) % 365) AS INTEGER) AS shift_days
                FROM patients_standardized
            ),
            unshifted AS (
                SELECT DISTINCT p.patient_pseudonym
                FROM patients_standardized p
                JOIN conditions_standardized c
                  ON c.patient_pseudonym = p.patient_pseudonym AND c.snomed_code = '44054006'
                JOIN (
                    SELECT patient_pseudonym, MIN(start_date) AS first_met
                    FROM medications_standardized
                    WHERE LOWER(generic_name) = 'metformin'
                    GROUP BY patient_pseudonym
                ) fm ON fm.patient_pseudonym = p.patient_pseudonym
                JOIN observations_standardized o
                  ON o.patient_pseudonym = p.patient_pseudonym
                 AND o.is_hba1c = TRUE
                 AND o.hba1c_pct > 5.7
                 AND o.observation_date > fm.first_met
                WHERE fm.first_met >= (p.birth_date + INTERVAL 18 YEAR)
            ),
            shifted AS (
                SELECT DISTINCT ps.patient_pseudonym
                FROM patient_shifts ps
                JOIN conditions_standardized c
                  ON c.patient_pseudonym = ps.patient_pseudonym AND c.snomed_code = '44054006'
                JOIN (
                    SELECT
                        m.patient_pseudonym,
                        MIN(m.start_date + ps2.shift_days) AS shifted_first_met
                    FROM medications_standardized m
                    JOIN patient_shifts ps2 ON ps2.patient_pseudonym = m.patient_pseudonym
                    WHERE LOWER(m.generic_name) = 'metformin'
                    GROUP BY m.patient_pseudonym
                ) fm ON fm.patient_pseudonym = ps.patient_pseudonym
                JOIN observations_standardized o
                  ON o.patient_pseudonym = ps.patient_pseudonym
                 AND o.is_hba1c = TRUE
                 AND o.hba1c_pct > 5.7
                 AND (o.observation_date + ps.shift_days) > fm.shifted_first_met
                WHERE fm.shifted_first_met >= ((ps.birth_date + ps.shift_days) + INTERVAL 18 YEAR)
            )
            SELECT
                (SELECT COUNT(*) FROM unshifted),
                (SELECT COUNT(*) FROM shifted)
            """
        )

        unshifted_raw = int(counts[0] or 0) if counts else 0
        shifted_raw = int(counts[1] or 0) if counts else 0

        return DateShiftVerificationResponse(
            has_data=True,
            invariant=(unshifted_raw == shifted_raw),
            shift_strategy="per_patient_constant_offset_days (0 to +364)",
            unshifted_count=_to_suppressed(unshifted_raw, threshold),
            shifted_count=_to_suppressed(shifted_raw, threshold),
            patients_checked=p_cnt,
        )
