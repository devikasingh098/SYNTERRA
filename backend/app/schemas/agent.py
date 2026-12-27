"""Pydantic schemas for SYNTERRA's 7-stage Clinical Research Intelligence Agent."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.pipeline import CohortDimensionRow, SuppressedCountValue


AgentPlanStatus = Literal[
    "ready",
    "needs_clarification",
    "unsupported",
    "rejected_privacy",
    "rejected_security",
]


class ConceptMappingMatch(BaseModel):
    """Auditable mapping from a user phrase to a standardized dataset concept."""

    concept_type: Literal["condition", "medication", "observation", "demographic"]
    matched_phrase: str
    code_system: str
    code: str
    canonical_label: str
    unit: Optional[str] = None
    present_in_dataset: bool = True
    notes: Optional[str] = None


class AgeCriterion(BaseModel):
    """Validated patient age inclusion rule."""

    operator: Literal[">=", "<=", ">", "<", "between"]
    min_years: Optional[int] = Field(default=None, ge=0, le=130)
    max_years: Optional[int] = Field(default=None, ge=0, le=130)
    evaluated_at: Literal["index_medication_start", "first_condition_start", "reference_date"] = "reference_date"


class LabCriterion(BaseModel):
    """Validated laboratory observation inclusion, exclusion, or threshold rule."""

    loinc_code: str
    label: str
    mode: Literal["threshold", "missing_observation", "before_after_comparison"] = "threshold"
    operator: Optional[Literal[">", ">=", "<", "<="]] = None
    threshold_value: Optional[float] = None
    unit: str
    original_threshold_text: Optional[str] = None
    converted_from_unit: Optional[str] = None
    temporal_relation: Literal[
        "after_index_medication",
        "before_index_medication",
        "after_condition",
        "before_condition",
        "before_and_after_index_medication",
        "any_date",
    ] = "any_date"


class ConditionCriterion(BaseModel):
    """Validated diagnosis condition inclusion or exclusion criterion."""

    snomed_code: Optional[str] = None
    label: str
    role: Literal["required", "excluded"] = "required"
    match_mode: Literal["exact_snomed", "description_contains"] = "exact_snomed"


class MedicationCriterion(BaseModel):
    """Validated normalized medication criterion."""

    generic_name: str
    role: Literal["index_medication", "required", "excluded"] = "required"
    date_rule: Literal["earliest_start_date", "any_date"] = "any_date"


class ParsedResearchIntent(BaseModel):
    """Stage 1 NLU output capturing raw linguistic signals before concept resolution."""

    raw_question: str
    normalized_question: str
    security_violation_reason: Optional[str] = None
    privacy_violation_reason: Optional[str] = None
    has_anaphora: bool = False
    is_short_followup_candidate: bool = False
    wants_before_after_comparison: bool = False
    missing_observation_phrases: List[str] = []
    age_criterion: Optional[AgeCriterion] = None
    gender_filter: Optional[Literal["F", "M"]] = None
    group_by: Optional[Literal["gender", "state", "hba1c_band", "age_bracket"]] = None


class ResolvedClinicalConcepts(BaseModel):
    """Stage 2 Concept Resolver output mapping linguistic cues to dataset concepts."""

    extracted_concepts: List[ConceptMappingMatch] = []
    conditions: List[ConditionCriterion] = []
    medications: List[MedicationCriterion] = []
    labs: List[LabCriterion] = []
    unsupported_reason: Optional[str] = None
    clarification_intent: Optional[str] = None
    clarification_prompt: Optional[str] = None
    clarification_options: List[str] = []


class CompiledDuckDBQuery(BaseModel):
    """Stage 4 SQL Compiler output (strictly parameterized, read-only)."""

    preview_sql: str
    cohort_cte_sql: str
    cohort_params: List[Any] = []
    funnel_queries: List[Dict[str, Any]] = []
    group_by_sql: Optional[str] = None
    before_after_sql: Optional[str] = None


class BeforeAfterTreatmentSummary(BaseModel):
    """Aggregate before-vs-after index medication comparison for a lab analyte."""

    lab_label: str
    loinc_code: str
    unit: str
    index_medication: str
    averaging_method: str = "patient_level_mean"
    patients_with_pre_observation: SuppressedCountValue
    patients_with_post_observation: SuppressedCountValue
    patients_with_both_periods: SuppressedCountValue
    pre_observation_count: int = Field(default=0, ge=0)
    post_observation_count: int = Field(default=0, ge=0)
    pre_mean_value: Optional[float] = None
    post_mean_value: Optional[float] = None
    pre_obs_level_mean: Optional[float] = None
    post_obs_level_mean: Optional[float] = None
    comparability_warning: Optional[str] = None


class ResearchQueryPlan(BaseModel):
    """Stage 3 structured, auditable query plan translated from natural language."""

    plan_id: str
    session_id: str
    parent_session_id: Optional[str] = None
    original_question: str
    is_follow_up: bool = False
    follow_up_summary: Optional[str] = None
    status: AgentPlanStatus
    intent: str
    confidence_note: str
    extracted_concepts: List[ConceptMappingMatch] = []
    conditions: List[ConditionCriterion] = []
    medications: List[MedicationCriterion] = []
    labs: List[LabCriterion] = []
    age_criterion: Optional[AgeCriterion] = None
    gender_filter: Optional[Literal["F", "M"]] = None
    group_by: Optional[Literal["gender", "state", "hba1c_band", "age_bracket"]] = None
    wants_before_after_comparison: bool = False
    date_rules_summary: List[str] = []
    privacy_checks: List[str] = []
    sql_preview: Optional[str] = None
    clarification_prompt: Optional[str] = None
    clarification_options: List[str] = []
    rejection_or_unsupported_reason: Optional[str] = None
    ontology_coverage_note: str


class ExclusionFunnelStep(BaseModel):
    """Aggregate patient retention and exclusion step without patient identifiers."""

    step_number: int
    label: str
    included_patients: SuppressedCountValue
    excluded_from_prior: SuppressedCountValue
    criterion_detail: str


class MethodologyExplanation(BaseModel):
    """Stage 7 explainable research breakdown accompanying every executed query."""

    population_included: str
    conditions_applied: List[str]
    date_rules_used: List[str]
    clinical_codes_selected: List[str]
    missing_and_invalid_handling: str
    result_interpretation: str
    limitations: List[str]


class AgentExecutionResult(BaseModel):
    """Verified aggregate research execution output from DuckDB."""

    session_id: str
    plan_id: str
    dataset_fingerprint: str = "DSFP-LEGACY"
    executed_at: datetime
    execution_ms: float = Field(ge=0.0)
    min_cell_size: int = Field(ge=10)
    matching_patient_count: SuppressedCountValue
    suppressed_bucket_count: int = Field(ge=0)
    complementary_suppression_applied: bool = False
    differencing_guard_note: Optional[str] = None
    stratified_results: List[CohortDimensionRow] = []
    before_after_comparison: Optional[BeforeAfterTreatmentSummary] = None
    exclusion_funnel: List[ExclusionFunnelStep] = []
    explanation: MethodologyExplanation


class AgentPlanRequest(BaseModel):
    """Request to parse a clinical research question into an auditable query plan."""

    question: str = Field(..., min_length=2, max_length=600)
    session_id: Optional[str] = None
    parent_session_id: Optional[str] = None


class AgentExecuteRequest(BaseModel):
    """Request to validate and execute a previously generated query plan."""

    plan: ResearchQueryPlan
    title: Optional[str] = Field(default=None, max_length=140)
    save_session: bool = Field(default=False)


class AgentAskRequest(BaseModel):
    """One-step request that builds a query plan and optionally executes it."""

    question: str = Field(..., min_length=2, max_length=600)
    parent_session_id: Optional[str] = None
    auto_execute: bool = Field(default=True)
    save_session: bool = Field(default=False)


class AgentAskResponse(BaseModel):
    """Combined plan + optional execution result."""

    plan: ResearchQueryPlan
    execution: Optional[AgentExecutionResult] = None


class ResearchSessionRecord(BaseModel):
    """Saved or recent research session stored in DuckDB (aggregate-only)."""

    session_id: str
    parent_session_id: Optional[str] = None
    title: str
    saved: bool
    question_text: str
    status: str
    dataset_fingerprint: Optional[str] = None
    created_at: datetime
    plan: ResearchQueryPlan
    execution: Optional[AgentExecutionResult] = None


class ReproduceSessionResponse(BaseModel):
    """Result of re-executing a saved session against the active dataset."""

    session_id: str
    original_dataset_fingerprint: Optional[str] = None
    current_dataset_fingerprint: str
    fingerprint_matched: bool
    original_count_display: Optional[str] = None
    reproduced_count_display: str
    counts_matched: bool
    reproduced_execution: AgentExecutionResult


class SaveSessionRequest(BaseModel):
    """Bookmark/rename a research session."""

    title: Optional[str] = Field(default=None, max_length=140)
    saved: bool = True


class CompareSessionsRequest(BaseModel):
    """Compare aggregate cohort sizes across two or more executed sessions."""

    session_ids: List[str] = Field(..., min_length=2, max_length=6)


class ComparedSessionMetric(BaseModel):
    """Aggregate comparison item."""

    session_id: str
    title: str
    question_text: str
    matching_patient_count: SuppressedCountValue
    clinical_codes: List[str]


class CompareSessionsResponse(BaseModel):
    """Aggregate comparison payload with small-cell suppression enforced."""

    min_cell_size: int = Field(ge=10)
    items: List[ComparedSessionMetric]
    differencing_warnings: List[str] = []


class ConceptCatalogResponse(BaseModel):
    """Transparent view of supported dataset concepts and coverage limits."""

    coverage_disclaimer: str
    conditions: List[Dict[str, Any]]
    medications: List[Dict[str, Any]]
    observations: List[Dict[str, Any]]
