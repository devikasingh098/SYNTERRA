"""Stage 6: Safe DuckDB Query Execution, Dataset Fingerprinting, and Reproducibility."""

from datetime import datetime, timezone
import hashlib
from typing import List, Optional
import time

from app.agent.explainer import ResultExplainer
from app.agent.privacy_guard import AgentPrivacyValidator
from app.agent.sql_compiler import ParameterizedSqlCompiler, SqlCompilationError
from app.config import Settings
from app.database import DuckDBManager
from app.schemas.agent import (
    AgentExecutionResult,
    BeforeAfterTreatmentSummary,
    CompareSessionsResponse,
    ComparedSessionMetric,
    ExclusionFunnelStep,
    ReproduceSessionResponse,
    ResearchQueryPlan,
    ResearchSessionRecord,
)
from app.schemas.pipeline import CohortDimensionRow


class AgentExecutionError(ValueError):
    """Raised when a query plan is not executable or fails validation."""


class ResearchAgentExecutor:
    """Executes compiled DuckDB queries with privacy enforcement and reproducibility tracking."""

    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager
        self._compiler = ParameterizedSqlCompiler()
        self._privacy = AgentPrivacyValidator(min_cell_size=settings.privacy_min_cell_size)
        self._explainer = ResultExplainer(db_manager, min_cell_size=settings.privacy_min_cell_size)

    def get_dataset_fingerprint(self) -> str:
        """Compute deterministic content-based SHA-256 fingerprint across standardized tables.

        Excludes ingestion run metadata (run_id, timestamps) so identical standardized
        datasets produce the exact same DSFP-* hash across fresh ingestion runs while
        any change to clinical records produces a different fingerprint.
        """
        table_specs = (
            (
                "patients",
                "SELECT COUNT(*), COALESCE(BIT_XOR(h), 0), COALESCE(SUM(CAST(h AS HUGEINT)), 0) "
                "FROM (SELECT hash(patient_pseudonym, birth_date, death_date, gender, race, ethnicity, state) AS h "
                "FROM patients_standardized)",
            ),
            (
                "conditions",
                "SELECT COUNT(*), COALESCE(BIT_XOR(h), 0), COALESCE(SUM(CAST(h AS HUGEINT)), 0) "
                "FROM (SELECT hash(patient_pseudonym, start_date, stop_date, snomed_code, description) AS h "
                "FROM conditions_standardized)",
            ),
            (
                "medications",
                "SELECT COUNT(*), COALESCE(BIT_XOR(h), 0), COALESCE(SUM(CAST(h AS HUGEINT)), 0) "
                "FROM (SELECT hash(patient_pseudonym, start_date, stop_date, rxnorm_code, original_description, "
                "generic_name, normalization_status) AS h FROM medications_standardized)",
            ),
            (
                "observations",
                "SELECT COUNT(*), COALESCE(BIT_XOR(h), 0), COALESCE(SUM(CAST(h AS HUGEINT)), 0) "
                "FROM (SELECT hash(patient_pseudonym, observation_date, loinc_code, description, numeric_value, "
                "text_value, unit, is_hba1c, hba1c_pct, normalization_status) AS h FROM observations_standardized)",
            ),
        )
        parts: List[str] = []
        for name, sql in table_specs:
            row = self._db_manager.fetch_one(sql)
            cnt, xor_h, sum_h = row if row else (0, 0, 0)
            parts.append(f"{name}:{int(cnt)}:{int(xor_h)}:{int(sum_h)}")
        payload = "|".join(parts)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16].upper()
        return f"DSFP-{digest}"

    def _get_parent_raw_count(self, parent_session_id: Optional[str]) -> Optional[int]:
        if not parent_session_id:
            return None
        row = self._db_manager.fetch_one(
            "SELECT plan_json FROM research_sessions WHERE session_id = ?",
            [parent_session_id],
        )
        if not row:
            return None
        parent_plan = ResearchQueryPlan.model_validate_json(str(row[0]))
        if parent_plan.status != "ready":
            return None
        compiled = self._compiler.compile(parent_plan)
        cnt_row = self._db_manager.fetch_one(
            f"{compiled.cohort_cte_sql} SELECT COUNT(DISTINCT patient_pseudonym) FROM final_cohort",
            compiled.cohort_params,
        )
        return int(cnt_row[0] or 0) if cnt_row else 0

    def execute_plan(
        self,
        plan: ResearchQueryPlan,
        *,
        title: Optional[str] = None,
        save_session: bool = False,
        persist: bool = True,
    ) -> AgentExecutionResult:
        """Validate, compile, execute, apply privacy controls, explain, and persist session."""
        if plan.status != "ready":
            raise AgentExecutionError(
                plan.rejection_or_unsupported_reason
                or plan.clarification_prompt
                or f"Query plan status '{plan.status}' cannot be executed."
            )

        started = time.perf_counter()
        threshold = self._privacy.min_cell_size
        fingerprint = self.get_dataset_fingerprint()

        try:
            compiled = self._compiler.compile(plan)
        except SqlCompilationError as exc:
            raise AgentExecutionError(str(exc)) from exc

        # Measure step-by-step inclusion/exclusion funnel
        funnel_steps: List[ExclusionFunnelStep] = []
        funnel_diff_steps: List[str] = []
        prev_count = 0
        for fq in compiled.funnel_queries:
            row = self._db_manager.fetch_one(fq["sql"], fq["params"])
            curr_cnt = int(row[0] or 0) if row else 0
            excluded_cnt = 0 if fq["step_number"] == 0 else max(0, prev_count - curr_cnt)
            if (
                fq["step_number"] > 0
                and prev_count >= threshold
                and curr_cnt >= threshold
                and 0 < excluded_cnt < threshold
            ):
                funnel_diff_steps.append(f"Step {fq['step_number']} ({fq['label']})")
            funnel_steps.append(
                ExclusionFunnelStep(
                    step_number=fq["step_number"],
                    label=fq["label"],
                    included_patients=self._privacy.suppress_scalar(curr_cnt),
                    excluded_from_prior=self._privacy.suppress_scalar(excluded_cnt),
                    criterion_detail=fq["criterion_detail"],
                )
            )
            prev_count = curr_cnt
        funnel_differencing_note = (
            f"Funnel differencing risk: adjacent visible counts differ by fewer than {threshold} patients at "
            f"{', '.join(funnel_diff_steps)}; exact excluded counts are suppressed, though subtraction across visible steps remains a known residual risk."
            if funnel_diff_steps
            else None
        )

        total_row = self._db_manager.fetch_one(
            f"{compiled.cohort_cte_sql} SELECT COUNT(DISTINCT patient_pseudonym) FROM final_cohort",
            compiled.cohort_params,
        )
        raw_total = int(total_row[0] or 0) if total_row else 0

        # Sequential differencing guard for parent -> child narrowing queries
        parent_raw = self._get_parent_raw_count(plan.parent_session_id) if plan.is_follow_up else None
        total_sup, differencing_note = self._privacy.check_parent_child_differencing(
            parent_raw_count=parent_raw,
            child_raw_count=raw_total,
            is_stratified=bool(plan.group_by),
        )

        # Stratified breakdown with primary + complementary suppression
        stratified_rows: List[CohortDimensionRow] = []
        suppressed_buckets = 0
        complementary_applied = False
        if compiled.group_by_sql:
            grouped = self._db_manager.fetch_all(
                f"{compiled.cohort_cte_sql} {compiled.group_by_sql} LIMIT 100",
                compiled.cohort_params,
            )
            raw_buckets = [(str(lbl), int(cnt)) for lbl, cnt in grouped]
            stratified_rows, suppressed_buckets, complementary_applied = (
                self._privacy.apply_complementary_suppression(
                    raw_buckets,
                    total_suppressed=total_sup.suppressed,
                )
            )

        # Before/After treatment comparison if requested
        before_after: Optional[BeforeAfterTreatmentSummary] = None
        if compiled.before_after_sql and plan.labs:
            ba_row = self._db_manager.fetch_one(
                f"{compiled.cohort_cte_sql}{compiled.before_after_sql}",
                compiled.cohort_params,
            )
            lb = plan.labs[0]
            idx_med = next((m.generic_name for m in plan.medications if m.role == "index_medication"), "index_medication")
            if ba_row:
                pre_raw = int(ba_row[0] or 0)
                post_raw = int(ba_row[1] or 0)
                both_raw = int(ba_row[2] or 0)
                pre_obs_n = int(ba_row[3] or 0)
                post_obs_n = int(ba_row[4] or 0)
                pre_pt_mean = float(ba_row[5]) if ba_row[5] is not None and pre_raw >= threshold else None
                post_pt_mean = float(ba_row[6]) if ba_row[6] is not None and post_raw >= threshold else None
                pre_obs_mean = float(ba_row[7]) if ba_row[7] is not None and pre_raw >= threshold else None
                post_obs_mean = float(ba_row[8]) if ba_row[8] is not None and post_raw >= threshold else None
                warnings_parts: List[str] = []
                if both_raw < threshold:
                    warnings_parts.append(
                        f"Unpaired cohorts: fewer than {threshold} patients have both PRE and POST readings (suppressed); "
                        "do not interpret the PRE vs POST difference as a causal treatment effect."
                    )
                if (
                    post_obs_mean is not None
                    and post_pt_mean is not None
                    and abs(post_pt_mean - post_obs_mean) >= 0.4
                ):
                    warnings_parts.append(
                        f"Repeated-measure skew detected: POST observation-level mean ({post_obs_mean}{lb.unit}) differs materially "
                        f"from patient-level mean ({post_pt_mean}{lb.unit}) due to uneven observation counts per patient "
                        f"({post_obs_n:,} obs across {post_raw:,} patients)."
                    )
                elif (
                    pre_obs_mean is not None
                    and pre_pt_mean is not None
                    and abs(pre_pt_mean - pre_obs_mean) >= 0.4
                ):
                    warnings_parts.append(
                        f"Repeated-measure skew detected: PRE observation-level mean ({pre_obs_mean}{lb.unit}) differs materially "
                        f"from patient-level mean ({pre_pt_mean}{lb.unit}) due to uneven observation counts per patient "
                        f"({pre_obs_n:,} obs across {pre_raw:,} patients)."
                    )
                if lb.loinc_code == "4548-4" and post_pt_mean is not None and post_pt_mean < 4.5:
                    warnings_parts.append(
                        "Synthetic dataset artifact: source CSV contains repeated HbA1c values < 4.0% accepted verbatim within [2.0%, 25.0%]."
                    )
                before_after = BeforeAfterTreatmentSummary(
                    lab_label=lb.label,
                    loinc_code=lb.loinc_code,
                    unit=lb.unit,
                    index_medication=idx_med,
                    averaging_method="patient_level_mean",
                    patients_with_pre_observation=self._privacy.suppress_scalar(pre_raw),
                    patients_with_post_observation=self._privacy.suppress_scalar(post_raw),
                    patients_with_both_periods=self._privacy.suppress_scalar(both_raw),
                    pre_observation_count=pre_obs_n if pre_raw >= threshold else 0,
                    post_observation_count=post_obs_n if post_raw >= threshold else 0,
                    pre_mean_value=pre_pt_mean,
                    post_mean_value=post_pt_mean,
                    pre_obs_level_mean=pre_obs_mean,
                    post_obs_level_mean=post_obs_mean,
                    comparability_warning=" ".join(warnings_parts) if warnings_parts else None,
                )

        explanation = self._explainer.explain(
            plan=plan,
            total_sup=total_sup,
            funnel_steps=funnel_steps,
            before_after=before_after,
            differencing_note=differencing_note,
            complementary_applied=complementary_applied,
            funnel_differencing_note=funnel_differencing_note,
        )

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        now_ts = datetime.now(timezone.utc)

        result = AgentExecutionResult(
            session_id=plan.session_id,
            plan_id=plan.plan_id,
            dataset_fingerprint=fingerprint,
            executed_at=now_ts,
            execution_ms=elapsed_ms,
            min_cell_size=threshold,
            matching_patient_count=total_sup,
            suppressed_bucket_count=suppressed_buckets,
            complementary_suppression_applied=complementary_applied,
            differencing_guard_note=differencing_note,
            stratified_results=stratified_rows,
            before_after_comparison=before_after,
            exclusion_funnel=funnel_steps,
            explanation=explanation,
        )

        if persist:
            self._persist_session(
                plan=plan,
                result=result,
                fingerprint=fingerprint,
                title=title or plan.original_question[:90],
                saved=save_session,
                created_at=now_ts,
            )
        return result

    def _persist_session(
        self,
        *,
        plan: ResearchQueryPlan,
        result: AgentExecutionResult,
        fingerprint: str,
        title: str,
        saved: bool,
        created_at: datetime,
    ) -> None:
        self._db_manager.execute(
            """
            INSERT INTO research_sessions (
                session_id, parent_session_id, title, saved,
                question_text, status, dataset_fingerprint, plan_json, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (session_id) DO UPDATE SET
                title = excluded.title,
                saved = CASE WHEN research_sessions.saved THEN TRUE ELSE excluded.saved END,
                status = excluded.status,
                dataset_fingerprint = excluded.dataset_fingerprint,
                plan_json = excluded.plan_json,
                result_json = excluded.result_json
            """,
            [
                plan.session_id,
                plan.parent_session_id,
                title,
                saved,
                plan.original_question,
                plan.status,
                fingerprint,
                plan.model_dump_json(),
                result.model_dump_json(),
                created_at,
            ],
        )

    def list_sessions(self, limit: int = 25) -> List[ResearchSessionRecord]:
        """Return recent and saved research sessions from DuckDB."""
        rows = self._db_manager.fetch_all(
            """
            SELECT session_id, parent_session_id, title, saved, question_text, status,
                   dataset_fingerprint, created_at, plan_json, result_json
            FROM research_sessions
            ORDER BY saved DESC, created_at DESC
            LIMIT ?
            """,
            [limit],
        )
        records: List[ResearchSessionRecord] = []
        for r in rows:
            plan = ResearchQueryPlan.model_validate_json(str(r[8]))
            exec_res = AgentExecutionResult.model_validate_json(str(r[9])) if r[9] else None
            records.append(
                ResearchSessionRecord(
                    session_id=str(r[0]),
                    parent_session_id=str(r[1]) if r[1] else None,
                    title=str(r[2]),
                    saved=bool(r[3]),
                    question_text=str(r[4]),
                    status=str(r[5]),
                    dataset_fingerprint=str(r[6]) if r[6] else None,
                    created_at=r[7],
                    plan=plan,
                    execution=exec_res,
                )
            )
        return records

    def reproduce_session(self, session_id: str) -> Optional[ReproduceSessionResponse]:
        """Re-execute a saved/previous session plan and verify dataset fingerprint & count parity."""
        sessions = [s for s in self.list_sessions(limit=100) if s.session_id == session_id]
        if not sessions:
            return None
        original = sessions[0]
        reproduced = self.execute_plan(original.plan, persist=False)
        orig_fp = original.dataset_fingerprint or (
            original.execution.dataset_fingerprint if original.execution else None
        )
        orig_disp = original.execution.matching_patient_count.display if original.execution else None
        return ReproduceSessionResponse(
            session_id=session_id,
            original_dataset_fingerprint=orig_fp,
            current_dataset_fingerprint=reproduced.dataset_fingerprint,
            fingerprint_matched=(orig_fp == reproduced.dataset_fingerprint),
            original_count_display=orig_disp,
            reproduced_count_display=reproduced.matching_patient_count.display,
            counts_matched=(orig_disp == reproduced.matching_patient_count.display),
            reproduced_execution=reproduced,
        )

    def update_session_save_state(
        self,
        session_id: str,
        *,
        saved: bool,
        title: Optional[str] = None,
    ) -> Optional[ResearchSessionRecord]:
        """Bookmark or rename an existing research session."""
        existing = self._db_manager.fetch_one(
            "SELECT title FROM research_sessions WHERE session_id = ?",
            [session_id],
        )
        if not existing:
            return None
        new_title = title.strip() if title and title.strip() else str(existing[0])
        self._db_manager.execute(
            "UPDATE research_sessions SET saved = ?, title = ? WHERE session_id = ?",
            [saved, new_title, session_id],
        )
        sessions = [s for s in self.list_sessions(limit=50) if s.session_id == session_id]
        return sessions[0] if sessions else None

    def compare_sessions(self, session_ids: List[str]) -> CompareSessionsResponse:
        """Compare aggregate cohort sizes across multiple saved/executed sessions."""
        threshold = self._privacy.min_cell_size
        placeholders = ", ".join(["?"] * len(session_ids))
        rows = self._db_manager.fetch_all(
            f"""
            SELECT session_id, title, question_text, plan_json, result_json
            FROM research_sessions
            WHERE session_id IN ({placeholders})
            """,
            list(session_ids),
        )
        items: List[ComparedSessionMetric] = []
        for r in rows:
            plan = ResearchQueryPlan.model_validate_json(str(r[3]))
            exec_res = AgentExecutionResult.model_validate_json(str(r[4])) if r[4] else None
            cnt = exec_res.matching_patient_count if exec_res else self._privacy.suppress_scalar(0)
            items.append(
                ComparedSessionMetric(
                    session_id=str(r[0]),
                    title=str(r[1]),
                    question_text=str(r[2]),
                    matching_patient_count=cnt,
                    clinical_codes=[f"{c.code_system}:{c.code}" for c in plan.extracted_concepts],
                )
            )
        differencing_warnings: List[str] = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                if a.matching_patient_count.value is not None and b.matching_patient_count.value is not None:
                    delta = abs(a.matching_patient_count.value - b.matching_patient_count.value)
                    shared_codes = set(a.clinical_codes) & set(b.clinical_codes)
                    if shared_codes and 0 < delta < threshold:
                        differencing_warnings.append(
                            f"Differencing risk: '{a.session_id}' and '{b.session_id}' share clinical codes "
                            f"{sorted(shared_codes)[:3]} and differ by {delta} (<{threshold}) patients."
                        )
        return CompareSessionsResponse(
            min_cell_size=threshold,
            items=items,
            differencing_warnings=differencing_warnings,
        )

    def export_session_aggregate_csv(self, session_id: str) -> Optional[str]:
        """Generate a safe, aggregate-only CSV export for a research session (zero patient rows)."""
        def _csv_safe(text: str) -> str:
            cleaned = text.replace('"', "'").replace("\n", " ").replace("\r", " ")
            if cleaned and cleaned[0] in ("=", "+", "-", "@", "\t"):
                cleaned = "'" + cleaned
            return cleaned

        sessions = [s for s in self.list_sessions(limit=100) if s.session_id == session_id]
        if not sessions or not sessions[0].execution:
            return None
        s = sessions[0]
        ex = s.execution
        lines = [
            "section,label,count_display,suppressed,detail",
            f'summary,"Matching Cohort Total","{ex.matching_patient_count.display}",{str(ex.matching_patient_count.suppressed).lower()},"{_csv_safe(f"fingerprint={ex.dataset_fingerprint}; {s.question_text}")}"',
        ]
        for step in ex.exclusion_funnel:
            lines.append(
                f'funnel,"{_csv_safe(f"Step {step.step_number}: {step.label}")}","{step.included_patients.display}",{str(step.included_patients.suppressed).lower()},"{_csv_safe(f"excluded={step.excluded_from_prior.display}; {step.criterion_detail}")}"'
            )
        for row in ex.stratified_results:
            lines.append(
                f'stratified,"{_csv_safe(row.label)}","{row.patient_count.display}",{str(row.patient_count.suppressed).lower()},"{_csv_safe(f"group_by={s.plan.group_by}")}"'
            )
        if ex.before_after_comparison:
            ba = ex.before_after_comparison
            lines.append(
                f'before_after,"{_csv_safe(f"Pre-treatment ({ba.lab_label})")}","{ba.patients_with_pre_observation.display}",{str(ba.patients_with_pre_observation.suppressed).lower()},"{_csv_safe(f"patient_level_mean={ba.pre_mean_value} {ba.unit}; obs_mean={ba.pre_obs_level_mean} {ba.unit}")}"'
            )
            lines.append(
                f'before_after,"{_csv_safe(f"Post-treatment ({ba.lab_label})")}","{ba.patients_with_post_observation.display}",{str(ba.patients_with_post_observation.suppressed).lower()},"{_csv_safe(f"patient_level_mean={ba.post_mean_value} {ba.unit}; obs_mean={ba.post_obs_level_mean} {ba.unit}")}"'
            )
        return "\n".join(lines) + "\n"
