"""Stage 3: Research Planner orchestrating NLU, Concept Resolution, and Follow-ups."""

from typing import List, Optional
import uuid

from app.agent.concept_catalog import ONTOLOGY_COVERAGE_DISCLAIMER
from app.agent.concept_resolver import ClinicalConceptResolver
from app.agent.nlu import NaturalLanguageUnderstanding
from app.agent.sql_compiler import ParameterizedSqlCompiler
from app.database import DuckDBManager
from app.schemas.agent import (
    AgeCriterion,
    ConceptMappingMatch,
    LabCriterion,
    MedicationCriterion,
    ResearchQueryPlan,
)


class ResearchAgentPlanner:
    """Translates natural-language clinical questions into validated ResearchQueryPlans."""

    def __init__(self, db_manager: DuckDBManager, min_cell_size: int = 10) -> None:
        self._db_manager = db_manager
        self._min_cell_size = min_cell_size
        self._nlu = NaturalLanguageUnderstanding()
        self._resolver = ClinicalConceptResolver(db_manager)
        self._compiler = ParameterizedSqlCompiler()

    def _load_parent_plan(self, parent_session_id: Optional[str]) -> Optional[ResearchQueryPlan]:
        if not parent_session_id:
            return None
        row = self._db_manager.fetch_one(
            "SELECT plan_json FROM research_sessions WHERE session_id = ?",
            [parent_session_id],
        )
        if not row:
            return None
        return ResearchQueryPlan.model_validate_json(str(row[0]))

    def build_plan(
        self,
        question: str,
        *,
        session_id: Optional[str] = None,
        parent_session_id: Optional[str] = None,
    ) -> ResearchQueryPlan:
        """Orchestrate NLU -> Concept Resolution -> Follow-up Merge -> Query Plan + SQL Preview."""
        intent = self._nlu.parse(question)
        new_session_id = session_id or f"SES-{uuid.uuid4().hex[:10].upper()}"
        plan_id = f"PLN-{uuid.uuid4().hex[:10].upper()}"

        if intent.security_violation_reason:
            return ResearchQueryPlan(
                plan_id=plan_id,
                session_id=new_session_id,
                parent_session_id=parent_session_id,
                original_question=intent.raw_question,
                status="rejected_security",
                intent="SECURITY_POLICY_VIOLATION",
                confidence_note="Blocked before concept resolution or SQL generation.",
                privacy_checks=[
                    "Prompt/SQL injection signature detected and rejected before parsing.",
                    "Zero SQL generated or executed.",
                ],
                rejection_or_unsupported_reason=intent.security_violation_reason,
                ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
            )

        if intent.privacy_violation_reason:
            return ResearchQueryPlan(
                plan_id=plan_id,
                session_id=new_session_id,
                parent_session_id=parent_session_id,
                original_question=intent.raw_question,
                status="rejected_privacy",
                intent="INDIVIDUAL_ISOLATION_REFUSED",
                confidence_note="Blocked by SYNTERRA privacy governance.",
                privacy_checks=[
                    "Individual-level identifier retrieval or row-level export is prohibited.",
                    f"Aggregate small-cell suppression (n >= {self._min_cell_size}) remains mandatory.",
                ],
                rejection_or_unsupported_reason=intent.privacy_violation_reason,
                ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
            )

        parent_plan = self._load_parent_plan(parent_session_id)
        is_follow_up = bool(parent_plan and (intent.has_anaphora or intent.is_short_followup_candidate))

        if intent.has_anaphora and parent_plan is None:
            return ResearchQueryPlan(
                plan_id=plan_id,
                session_id=new_session_id,
                original_question=intent.raw_question,
                status="needs_clarification",
                intent="MISSING_FOLLOW_UP_CONTEXT",
                confidence_note="Follow-up reference detected without a prior session.",
                clarification_prompt=(
                    "Your question refers to a previous cohort ('them' / 'same cohort'), but no active research session is selected."
                ),
                clarification_options=[
                    "Select a previous session in the Research Workspace before asking a follow-up.",
                    "Or ask a standalone question specifying the diagnosis, medication, or lab threshold.",
                ],
                ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
            )

        resolved = self._resolver.resolve(intent)

        if resolved.unsupported_reason:
            return ResearchQueryPlan(
                plan_id=plan_id,
                session_id=new_session_id,
                parent_session_id=parent_session_id,
                original_question=intent.raw_question,
                status="unsupported",
                intent="UNSUPPORTED_CLINICAL_DOMAIN",
                confidence_note="Requested concept is outside standardized DuckDB schema.",
                privacy_checks=[f"Small-cell threshold n >= {self._min_cell_size} active."],
                rejection_or_unsupported_reason=resolved.unsupported_reason,
                ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
            )

        if resolved.clarification_prompt:
            return ResearchQueryPlan(
                plan_id=plan_id,
                session_id=new_session_id,
                parent_session_id=parent_session_id,
                original_question=intent.raw_question,
                status="needs_clarification",
                intent=resolved.clarification_intent or "NEEDS_CLARIFICATION",
                confidence_note="Ambiguous or incomplete research specification detected.",
                extracted_concepts=resolved.extracted_concepts,
                clarification_prompt=resolved.clarification_prompt,
                clarification_options=resolved.clarification_options,
                ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
            )

        conditions = list(resolved.conditions)
        medications = list(resolved.medications)
        labs = list(resolved.labs)
        extracted_concepts = list(resolved.extracted_concepts)
        age_criterion = intent.age_criterion
        gender_filter = intent.gender_filter
        group_by = intent.group_by
        wants_before_after = intent.wants_before_after_comparison

        if age_criterion:
            extracted_concepts.append(
                ConceptMappingMatch(
                    concept_type="demographic",
                    matched_phrase=f"age {age_criterion.operator} {age_criterion.min_years or age_criterion.max_years}",
                    code_system="Calendar-Age",
                    code="AGE",
                    canonical_label=f"Age evaluated at {age_criterion.evaluated_at}",
                    unit="years",
                    present_in_dataset=True,
                )
            )
        if gender_filter:
            extracted_concepts.append(
                ConceptMappingMatch(
                    concept_type="demographic",
                    matched_phrase="female" if gender_filter == "F" else "male",
                    code_system="Demographic",
                    code=gender_filter,
                    canonical_label="Female" if gender_filter == "F" else "Male",
                    present_in_dataset=True,
                )
            )

        follow_up_notes: List[str] = []
        if is_follow_up and parent_plan is not None:
            if not conditions and parent_plan.conditions:
                conditions = list(parent_plan.conditions)
                follow_up_notes.append("inherited conditions")
            if not medications and parent_plan.medications:
                medications = list(parent_plan.medications)
                follow_up_notes.append("inherited medications")
            else:
                # If follow-up adds an exclusion medication (e.g. "exclude insulin"), retain parent required/index meds
                existing_meds = {m.generic_name for m in medications}
                for pm in parent_plan.medications:
                    if pm.generic_name not in existing_meds:
                        medications.append(pm)
                if len(medications) > len(resolved.medications):
                    follow_up_notes.append("merged parent medications")
            if not labs and parent_plan.labs:
                labs = list(parent_plan.labs)
                follow_up_notes.append("inherited lab criteria")
            elif labs and parent_plan.labs:
                for idx, lb in enumerate(labs):
                    if lb.temporal_relation == "any_date":
                        mp = next((p for p in parent_plan.labs if p.loinc_code == lb.loinc_code), None)
                        if mp and mp.temporal_relation != "any_date":
                            labs[idx] = lb.model_copy(update={"temporal_relation": mp.temporal_relation})
                follow_up_notes.append("updated lab criteria")
            if age_criterion is None and parent_plan.age_criterion is not None:
                age_criterion = parent_plan.age_criterion
                follow_up_notes.append("inherited age rule")
            if gender_filter is None and parent_plan.gender_filter is not None and "all genders" not in intent.normalized_question:
                gender_filter = parent_plan.gender_filter
            if group_by is None and parent_plan.group_by is not None:
                group_by = parent_plan.group_by
            wants_before_after = wants_before_after or parent_plan.wants_before_after_comparison

            existing_codes = {(c.concept_type, c.code) for c in extracted_concepts}
            for pc in parent_plan.extracted_concepts:
                if (pc.concept_type, pc.code) not in existing_codes:
                    extracted_concepts.append(pc)

        if not conditions and not medications and not labs and age_criterion is None and gender_filter is None:
            return ResearchQueryPlan(
                plan_id=plan_id,
                session_id=new_session_id,
                parent_session_id=parent_session_id,
                original_question=intent.raw_question,
                status="unsupported",
                intent="NO_CLINICAL_CONCEPTS_RECOGNIZED",
                confidence_note="Could not map any supported condition, medication, lab, or demographic filter.",
                clarification_options=[
                    "How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?",
                    "How many patients with hypertension prescribed lisinopril had systolic blood pressure above 140 mm[Hg]?",
                    "How many patients with prediabetes had BMI >= 30 kg/m2 stratified by gender?",
                ],
                rejection_or_unsupported_reason=(
                    "No recognized clinical conditions, normalized medications, LOINC labs, or demographic filters were found in the question."
                ),
                ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
            )

        if any(
            l.temporal_relation in ("after_index_medication", "before_index_medication", "before_and_after_index_medication")
            for l in labs
        ) and not any(m.role == "index_medication" for m in medications):
            for idx, m in enumerate(medications):
                if m.role == "required":
                    medications[idx] = m.model_copy(update={"role": "index_medication", "date_rule": "earliest_start_date"})
                    break

        date_rules = self._summarize_date_rules(medications, labs, age_criterion)
        privacy_checks = [
            f"Aggregate output only; cells strictly below {self._min_cell_size} suppressed as '<{self._min_cell_size} (suppressed)'.",
            "Complementary suppression applied if a single non-zero stratified bucket falls below threshold.",
            "Parent-child sequential differencing guard blocks narrowing deltas in [1, 9].",
            "Parameterized DuckDB SQL against pseudonymized tables only.",
        ]

        if wants_before_after:
            plan_intent = "BEFORE_AFTER_TREATMENT_COMPARISON"
        elif group_by:
            plan_intent = "COHORT_STRATIFIED"
        elif is_follow_up:
            plan_intent = "FOLLOW_UP_QUERY"
        else:
            plan_intent = "COHORT_COUNT"

        plan = ResearchQueryPlan(
            plan_id=plan_id,
            session_id=new_session_id,
            parent_session_id=parent_session_id if is_follow_up else None,
            original_question=intent.raw_question,
            is_follow_up=is_follow_up,
            follow_up_summary=(", ".join(follow_up_notes) if follow_up_notes else None),
            status="ready",
            intent=plan_intent,
            confidence_note="Validated across Stage 1 NLU, Stage 2 Concept Resolver, and Stage 3 Planner.",
            extracted_concepts=extracted_concepts,
            conditions=conditions,
            medications=medications,
            labs=labs,
            age_criterion=age_criterion,
            gender_filter=gender_filter,
            group_by=group_by,
            wants_before_after_comparison=wants_before_after,
            date_rules_summary=date_rules,
            privacy_checks=privacy_checks,
            ontology_coverage_note=ONTOLOGY_COVERAGE_DISCLAIMER,
        )
        compiled = self._compiler.compile(plan)
        plan.sql_preview = compiled.preview_sql
        return plan

    def _summarize_date_rules(
        self,
        medications: List[MedicationCriterion],
        labs: List[LabCriterion],
        age_criterion: Optional[AgeCriterion],
    ) -> List[str]:
        rules = [
            "Calendar dates interpreted as written in source files (YYYY-MM-DD; zero timezone shift)."
        ]
        for med in medications:
            if med.date_rule == "earliest_start_date":
                rules.append(
                    f"Index medication date = MIN(START) for normalized '{med.generic_name}'."
                )
        if age_criterion:
            if age_criterion.evaluated_at == "index_medication_start":
                rules.append(
                    "Age evaluated on the patient's earliest index medication START date via calendar interval."
                )
            else:
                rules.append(
                    "Age evaluated relative to dataset reference date via calendar interval."
                )
        for lb in labs:
            if lb.mode == "missing_observation":
                rules.append(f"Missing-observation check: zero standardized {lb.label} ({lb.loinc_code}) records.")
            elif lb.temporal_relation == "after_index_medication":
                rules.append(
                    f"{lb.label} ({lb.loinc_code}) counted only on a strictly later calendar day (observation_date > first_index_med_date)."
                )
            elif lb.temporal_relation == "before_index_medication":
                rules.append(
                    f"{lb.label} ({lb.loinc_code}) counted only on a strictly earlier calendar day (observation_date < first_index_med_date)."
                )
            elif lb.temporal_relation == "before_and_after_index_medication":
                rules.append(
                    f"Pre/post comparison splits {lb.label} ({lb.loinc_code}) at observation_date < first_index_med_date vs > first_index_med_date."
                )
            elif lb.temporal_relation == "after_condition":
                rules.append(
                    f"{lb.label} ({lb.loinc_code}) counted only after first diagnosis date."
                )
        return rules
