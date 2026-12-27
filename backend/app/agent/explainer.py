"""Stage 7: Structured Result & Methodology Explainer."""

from typing import List, Optional

from app.agent.concept_catalog import ONTOLOGY_COVERAGE_DISCLAIMER
from app.database import DuckDBManager
from app.schemas.agent import (
    BeforeAfterTreatmentSummary,
    ExclusionFunnelStep,
    MethodologyExplanation,
    ResearchQueryPlan,
)
from app.schemas.pipeline import SuppressedCountValue


class ResultExplainer:
    """Produces auditable methodology, clinical code, and limitation explanations."""

    def __init__(self, db_manager: DuckDBManager, min_cell_size: int = 10) -> None:
        self._db_manager = db_manager
        self._min_cell_size = min_cell_size

    def explain(
        self,
        *,
        plan: ResearchQueryPlan,
        total_sup: SuppressedCountValue,
        funnel_steps: List[ExclusionFunnelStep],
        before_after: Optional[BeforeAfterTreatmentSummary] = None,
        differencing_note: Optional[str] = None,
        complementary_applied: bool = False,
        funnel_differencing_note: Optional[str] = None,
    ) -> MethodologyExplanation:
        rej_row = self._db_manager.fetch_one(
            """
            SELECT total_rows_rejected, duplicate_count, invalid_date_count, unsupported_unit_count
            FROM ingestion_runs
            ORDER BY started_at DESC
            LIMIT 1
            """
        )
        if rej_row:
            missing_handling = (
                f"Upstream pipeline quarantined {int(rej_row[0] or 0):,} malformed/duplicate rows "
                f"(duplicates={int(rej_row[1] or 0):,}, invalid_dates={int(rej_row[2] or 0):,}, "
                f"unsupported_units={int(rej_row[3] or 0):,}). Missing or non-numeric lab readings are excluded from numeric thresholds "
                "and explicitly queryable via missing-observation criteria."
            )
        else:
            missing_handling = "Missing, malformed, and unsupported lab observations are quarantined before analytical querying."

        codes = [f"{c.code_system} {c.code} ({c.canonical_label})" for c in plan.extracted_concepts]
        conds = (
            [f"{c.role}: {c.label} (SNOMED {c.snomed_code})" for c in plan.conditions]
            + [f"{m.role}: {m.generic_name}" for m in plan.medications]
            + [
                (
                    f"missing {l.label} (LOINC {l.loinc_code})"
                    if l.mode == "missing_observation"
                    else f"pre/post {l.label} (LOINC {l.loinc_code})"
                    if l.mode == "before_after_comparison"
                    else f"{l.label} {l.operator} {l.threshold_value} {l.unit}"
                )
                for l in plan.labs
            ]
        )
        if plan.age_criterion:
            conds.append(
                f"Age {plan.age_criterion.operator} {plan.age_criterion.min_years or plan.age_criterion.max_years}y "
                f"(at {plan.age_criterion.evaluated_at})"
            )
        if plan.gender_filter:
            conds.append(f"Gender = {plan.gender_filter}")

        if differencing_note:
            interpretation = differencing_note
        elif before_after is not None:
            interpretation = (
                f"Across {total_sup.display} qualifying patients on {before_after.index_medication}: "
                f"pre-treatment {before_after.lab_label} cohort = {before_after.patients_with_pre_observation.display} "
                f"(patient-level mean={before_after.pre_mean_value} {before_after.unit}; obs-level={before_after.pre_obs_level_mean} {before_after.unit}), "
                f"post-treatment cohort = {before_after.patients_with_post_observation.display} "
                f"(patient-level mean={before_after.post_mean_value} {before_after.unit}; obs-level={before_after.post_obs_level_mean} {before_after.unit})."
            )
            if before_after.comparability_warning:
                interpretation = f"{interpretation} Note: {before_after.comparability_warning}"
        else:
            interpretation = (
                f"Across the standardized DuckDB dataset, {total_sup.display} distinct patients satisfy all specified clinical, temporal, and demographic criteria."
            )

        limitations = [
            ONTOLOGY_COVERAGE_DISCLAIMER,
            "Keyed HMAC-SHA256 pseudonymization enables longitudinal linkage and is NOT formal anonymization.",
            f"Minimum cell suppression (n < {self._min_cell_size}) and complementary bucket suppression cannot alone eliminate all cross-session differencing without stateful differential-privacy noise.",
        ]
        if before_after is not None and before_after.comparability_warning:
            limitations.append(before_after.comparability_warning)
        if complementary_applied:
            limitations.append(
                "Complementary suppression was applied to the next-smallest non-zero stratified bucket to reduce single-table subtraction recovery (not a guarantee against arbitrary cross-session differencing)."
            )
        if funnel_differencing_note:
            limitations.append(funnel_differencing_note)

        return MethodologyExplanation(
            population_included=(
                f"Pseudonymized patients in patients_standardized ({funnel_steps[0].included_patients.display} total subjects) "
                "satisfying all structured inclusion and exclusion criteria."
            ),
            conditions_applied=conds or ["Standardized patient cohort"],
            date_rules_used=plan.date_rules_summary,
            clinical_codes_selected=codes,
            missing_and_invalid_handling=missing_handling,
            result_interpretation=interpretation,
            limitations=limitations,
        )
