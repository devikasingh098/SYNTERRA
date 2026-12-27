export type NavigationRoute =
  | "overview"
  | "ingestion"
  | "quality"
  | "privacy"
  | "query"
  | "validation";

export interface DatabaseHealth {
  connected: boolean;
  engine_version: string;
  storage_mode: "in_memory" | "file_backed";
}

export interface PrivacyPolicyStatus {
  small_cell_suppression_active: boolean;
  min_cell_size: number;
  pseudonymization_algorithm: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  uptime_seconds: number;
  database: DatabaseHealth;
  privacy: PrivacyPolicyStatus;
}

export interface DatasetSlotStatus {
  dataset_name: string;
  expected_filename: string;
  row_count: number;
  last_ingested_at: string | null;
  status: string;
  required_columns: string[];
  description: string;
}

export interface IngestionRunSummary {
  run_id: string;
  source_label: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  total_rows_read: number;
  total_rows_accepted: number;
  total_rows_rejected: number;
}

export interface SystemOverviewResponse {
  phase: string;
  has_ingested_data: boolean;
  total_standardized_records: number;
  total_rejected_records: number;
  privacy_min_cell_size: number;
  duckdb_storage_mode: "in_memory" | "file_backed";
  datasets: DatasetSlotStatus[];
  recent_runs: IngestionRunSummary[];
}

export interface FileInspectionInfo {
  dataset_name: string;
  filename: string;
  size_bytes: number;
  columns: string[];
}

export interface DirectoryValidationResponse {
  valid: boolean;
  input_dir: string;
  files: FileInspectionInfo[];
}

export interface FileQualityMetric {
  dataset_name: string;
  source_file: string;
  rows_loaded: number;
  rows_accepted: number;
  rows_rejected: number;
  missing_values: number;
  duplicate_rows: number;
  unknown_patient_refs: number;
  invalid_dates: number;
  unsupported_units: number;
  normalized_records: number;
}

export interface RejectionAuditEntry {
  source_file: string;
  processing_stage: string;
  reason_code: string;
  rejected_count: number;
  recorded_at: string;
}

export interface QualityReportResponse {
  has_run: boolean;
  run_id: string | null;
  source_label: string | null;
  completed_at: string | null;
  duration_seconds: number;
  total_rows_read: number;
  total_rows_accepted: number;
  total_rows_rejected: number;
  missing_value_count: number;
  duplicate_count: number;
  invalid_date_count: number;
  unknown_patient_count: number;
  unsupported_unit_count: number;
  normalized_meds_count: number;
  normalized_hba1c_count: number;
  file_metrics: FileQualityMetric[];
  rejection_breakdown: RejectionAuditEntry[];
}

export interface PipelineRunResponse {
  run_id: string;
  source_label: string;
  status: string;
  duration_seconds: number;
  total_rows_read: number;
  total_rows_accepted: number;
  total_rows_rejected: number;
  normalized_meds_count: number;
  normalized_hba1c_count: number;
  file_metrics: FileQualityMetric[];
}

export interface PrivacyReportResponse {
  pseudonymization_algorithm: string;
  secret_key_configured: boolean;
  pseudonym_format: string;
  standardized_patient_count: number;
  pseudonym_format_valid: boolean;
  direct_identifiers_stripped: string[];
  restricted_quarantine_rows: number;
  min_cell_size: number;
  small_cell_suppression_active: boolean;
  anonymization_disclaimer: string;
}

export interface SuppressedCountValue {
  value: number | null;
  suppressed: boolean;
  display: string;
}

export interface CohortDimensionRow {
  label: string;
  code?: string | null;
  patient_count: SuppressedCountValue;
  record_count: SuppressedCountValue;
}

export interface DiabetesMetforminResearchResult {
  question: string;
  t2d_snomed_code: string;
  hba1c_loinc_code: string;
  hba1c_threshold_pct: number;
  min_age_years: number;
  t2d_patients: SuppressedCountValue;
  adult_t2d_metformin_patients: SuppressedCountValue;
  elevated_hba1c_after_metformin_patients: SuppressedCountValue;
}

export interface ResearchSummaryResponse {
  has_data: boolean;
  min_cell_size: number;
  patient_count: SuppressedCountValue;
  condition_record_count: SuppressedCountValue;
  medication_record_count: SuppressedCountValue;
  observation_record_count: SuppressedCountValue;
  hba1c_observation_count: SuppressedCountValue;
  hba1c_mean_pct: number | null;
  research_question: DiabetesMetforminResearchResult | null;
  hba1c_bands: CohortDimensionRow[];
  top_conditions: CohortDimensionRow[];
  top_medications: CohortDimensionRow[];
}

export interface CohortQueryRequest {
  condition_keyword?: string | null;
  medication_generic?: string | null;
  gender?: string | null;
  hba1c_min?: number | null;
  hba1c_max?: number | null;
  group_by: string;
  patient_pseudonym?: string | null;
  include_patient_ids?: boolean;
  limit: number;
}

export interface CohortQueryResponse {
  group_by: string;
  min_cell_size: number;
  total_matching_patients: SuppressedCountValue;
  suppressed_bucket_count: number;
  buckets: CohortDimensionRow[];
}

export interface DateShiftVerificationResponse {
  has_data: boolean;
  invariant: boolean;
  shift_strategy: string;
  unshifted_count: SuppressedCountValue;
  shifted_count: SuppressedCountValue;
  patients_checked: number;
}

export type AgentPlanStatus =
  | "ready"
  | "needs_clarification"
  | "unsupported"
  | "rejected_privacy"
  | "rejected_security";

export interface ConceptMappingMatch {
  concept_type: "condition" | "medication" | "observation" | "demographic";
  matched_phrase: string;
  code_system: string;
  code: string;
  canonical_label: string;
  unit?: string | null;
  present_in_dataset: boolean;
  notes?: string | null;
}

export interface ResearchQueryPlan {
  plan_id: string;
  session_id: string;
  parent_session_id?: string | null;
  original_question: string;
  is_follow_up: boolean;
  follow_up_summary?: string | null;
  status: AgentPlanStatus;
  intent: string;
  confidence_note: string;
  extracted_concepts: ConceptMappingMatch[];
  group_by?: string | null;
  date_rules_summary: string[];
  privacy_checks: string[];
  sql_preview?: string | null;
  clarification_prompt?: string | null;
  clarification_options: string[];
  rejection_or_unsupported_reason?: string | null;
  ontology_coverage_note: string;
}

export interface ExclusionFunnelStep {
  step_number: number;
  label: string;
  included_patients: SuppressedCountValue;
  excluded_from_prior: SuppressedCountValue;
  criterion_detail: string;
}

export interface MethodologyExplanation {
  population_included: string;
  conditions_applied: string[];
  date_rules_used: string[];
  clinical_codes_selected: string[];
  missing_and_invalid_handling: string;
  result_interpretation: string;
  limitations: string[];
}

export interface BeforeAfterTreatmentSummary {
  lab_label: string;
  loinc_code: string;
  unit: string;
  index_medication: string;
  averaging_method: string;
  patients_with_pre_observation: SuppressedCountValue;
  patients_with_post_observation: SuppressedCountValue;
  patients_with_both_periods: SuppressedCountValue;
  pre_observation_count: number;
  post_observation_count: number;
  pre_mean_value: number | null;
  post_mean_value: number | null;
  pre_obs_level_mean: number | null;
  post_obs_level_mean: number | null;
  comparability_warning?: string | null;
}

export interface AgentExecutionResult {
  session_id: string;
  plan_id: string;
  dataset_fingerprint: string;
  executed_at: string;
  execution_ms: number;
  min_cell_size: number;
  matching_patient_count: SuppressedCountValue;
  suppressed_bucket_count: number;
  complementary_suppression_applied: boolean;
  differencing_guard_note?: string | null;
  stratified_results: CohortDimensionRow[];
  before_after_comparison?: BeforeAfterTreatmentSummary | null;
  exclusion_funnel: ExclusionFunnelStep[];
  explanation: MethodologyExplanation;
}

export interface ReproduceSessionResponse {
  session_id: string;
  original_dataset_fingerprint: string | null;
  current_dataset_fingerprint: string;
  fingerprint_matched: boolean;
  original_count_display: string | null;
  reproduced_count_display: string;
  counts_matched: boolean;
  reproduced_execution: AgentExecutionResult;
}

export interface AgentAskResponse {
  plan: ResearchQueryPlan;
  execution: AgentExecutionResult | null;
}

export interface ResearchSessionRecord {
  session_id: string;
  parent_session_id?: string | null;
  title: string;
  saved: boolean;
  question_text: string;
  status: string;
  created_at: string;
  plan: ResearchQueryPlan;
  execution: AgentExecutionResult | null;
}

export interface ComparedSessionMetric {
  session_id: string;
  title: string;
  question_text: string;
  matching_patient_count: SuppressedCountValue;
  clinical_codes: string[];
}

export interface CompareSessionsResponse {
  min_cell_size: number;
  items: ComparedSessionMetric[];
  differencing_warnings?: string[];
}

export interface ConceptCatalogResponse {
  coverage_disclaimer: string;
  conditions: { snomed_code: string; description: string; patient_count_display: string }[];
  medications: { generic_name: string; patient_count_display: string }[];
  observations: { loinc_code: string; description: string; unit: string | null; patient_count_display: string }[];
}
