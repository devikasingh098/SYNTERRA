"""Stage 4: Strictly parameterized DuckDB SQL Compiler for validated ResearchQueryPlans."""

from typing import Any, Dict, List

from app.schemas.agent import CompiledDuckDBQuery, ResearchQueryPlan


_ALLOWED_SQL_OPERATORS = {">", ">=", "<", "<="}


class SqlCompilationError(ValueError):
    """Raised when a query plan contains invalid operators or uncompilable criteria."""


class ParameterizedSqlCompiler:
    """Compiles a validated ResearchQueryPlan into read-only parameterized DuckDB SQL."""

    def compile(self, plan: ResearchQueryPlan) -> CompiledDuckDBQuery:
        """Build parameterized CTE chain, step-by-step funnel queries, and previews."""
        for lb in plan.labs:
            if lb.mode == "threshold":
                if lb.operator not in _ALLOWED_SQL_OPERATORS or lb.threshold_value is None:
                    raise SqlCompilationError(f"Invalid lab threshold operator or value: {lb.operator}")

        ctes: List[str] = [
            "step_0 AS (SELECT patient_pseudonym, birth_date, gender, state FROM patients_standardized)"
        ]
        params: List[Any] = []
        funnel_queries: List[Dict[str, Any]] = [
            {
                "step_number": 0,
                "label": "Standardized Patient Universe",
                "criterion_detail": "All pseudonymized patients in patients_standardized",
                "sql": "SELECT COUNT(*) FROM patients_standardized",
                "params": [],
            }
        ]

        prev_step = "step_0"
        step_num = 1

        # Condition steps (required first, then excluded)
        ordered_conds = sorted(plan.conditions, key=lambda c: 0 if c.role == "required" else 1)
        for idx, cond in enumerate(ordered_conds):
            step_name = f"step_{step_num}"
            if cond.role == "excluded":
                if cond.match_mode == "exact_snomed" and cond.snomed_code:
                    ctes.append(
                        f"""
                        {step_name} AS (
                            SELECT p.*
                            FROM {prev_step} p
                            WHERE NOT EXISTS (
                                SELECT 1 FROM conditions_standardized c
                                WHERE c.patient_pseudonym = p.patient_pseudonym
                                  AND c.snomed_code = ?
                            )
                        )
                        """
                    )
                    params.append(cond.snomed_code)
                    detail = f"Exclude SNOMED {cond.snomed_code} ({cond.label})"
                else:
                    ctes.append(
                        f"""
                        {step_name} AS (
                            SELECT p.*
                            FROM {prev_step} p
                            WHERE NOT EXISTS (
                                SELECT 1 FROM conditions_standardized c
                                WHERE c.patient_pseudonym = p.patient_pseudonym
                                  AND LOWER(c.description) LIKE ?
                            )
                        )
                        """
                    )
                    params.append(f"%{cond.label.lower()}%")
                    detail = f"Exclude condition '{cond.label}'"
                label_prefix = "Exclude Condition"
            else:
                if cond.match_mode == "exact_snomed" and cond.snomed_code:
                    ctes.append(
                        f"""
                        cond_match_{idx} AS (
                            SELECT patient_pseudonym, MIN(start_date) AS first_cond_date
                            FROM conditions_standardized
                            WHERE snomed_code = ?
                            GROUP BY patient_pseudonym
                        ),
                        {step_name} AS (
                            SELECT p.*, cm.first_cond_date
                            FROM {prev_step} p
                            JOIN cond_match_{idx} cm ON cm.patient_pseudonym = p.patient_pseudonym
                        )
                        """
                    )
                    params.append(cond.snomed_code)
                    detail = f"SNOMED {cond.snomed_code}"
                else:
                    ctes.append(
                        f"""
                        cond_match_{idx} AS (
                            SELECT patient_pseudonym, MIN(start_date) AS first_cond_date
                            FROM conditions_standardized
                            WHERE LOWER(description) LIKE ?
                            GROUP BY patient_pseudonym
                        ),
                        {step_name} AS (
                            SELECT p.*, cm.first_cond_date
                            FROM {prev_step} p
                            JOIN cond_match_{idx} cm ON cm.patient_pseudonym = p.patient_pseudonym
                        )
                        """
                    )
                    params.append(f"%{cond.label.lower()}%")
                    detail = cond.label
                label_prefix = "Condition"

            funnel_queries.append(
                {
                    "step_number": step_num,
                    "label": f"{label_prefix}: {cond.label}",
                    "criterion_detail": detail,
                    "sql": f"WITH {', '.join(ctes)} SELECT COUNT(DISTINCT patient_pseudonym) FROM {step_name}",
                    "params": list(params),
                }
            )
            prev_step = step_name
            step_num += 1

        # Medication steps (index_medication first so first_med_date is available)
        ordered_meds = sorted(plan.medications, key=lambda m: 0 if m.role == "index_medication" else 1)
        has_index_med_col = False
        index_med_name: str | None = None
        for idx, med in enumerate(ordered_meds):
            step_name = f"step_{step_num}"
            med_match_sql = (
                "LOWER(m.generic_name) LIKE ?"
                if med.generic_name.lower() == "insulin"
                else "LOWER(m.generic_name) = ?"
            )
            med_param = "%insulin%" if med.generic_name.lower() == "insulin" else med.generic_name.lower()

            if med.role == "excluded":
                ctes.append(
                    f"""
                    {step_name} AS (
                        SELECT p.*
                        FROM {prev_step} p
                        WHERE NOT EXISTS (
                            SELECT 1 FROM medications_standardized m
                            WHERE m.patient_pseudonym = p.patient_pseudonym
                              AND {med_match_sql}
                        )
                    )
                    """
                )
                params.append(med_param)
                detail = f"Exclude normalized generic '{med.generic_name}'"
            elif med.role == "index_medication":
                ctes.append(
                    f"""
                    med_idx_{idx} AS (
                        SELECT patient_pseudonym, MIN(start_date) AS first_med_date
                        FROM medications_standardized m
                        WHERE {med_match_sql}
                        GROUP BY patient_pseudonym
                    ),
                    {step_name} AS (
                        SELECT p.*, mi.first_med_date
                        FROM {prev_step} p
                        JOIN med_idx_{idx} mi ON mi.patient_pseudonym = p.patient_pseudonym
                    )
                    """
                )
                params.append(med_param)
                has_index_med_col = True
                index_med_name = med.generic_name
                detail = f"Earliest START date of normalized '{med.generic_name}'"
            else:
                ctes.append(
                    f"""
                    {step_name} AS (
                        SELECT p.*
                        FROM {prev_step} p
                        WHERE EXISTS (
                            SELECT 1 FROM medications_standardized m
                            WHERE m.patient_pseudonym = p.patient_pseudonym
                              AND {med_match_sql}
                        )
                    )
                    """
                )
                params.append(med_param)
                detail = f"Any prescription for normalized '{med.generic_name}'"

            funnel_queries.append(
                {
                    "step_number": step_num,
                    "label": f"Medication ({med.role}): {med.generic_name}",
                    "criterion_detail": detail,
                    "sql": f"WITH {', '.join(ctes)} SELECT COUNT(DISTINCT patient_pseudonym) FROM {step_name}",
                    "params": list(params),
                }
            )
            prev_step = step_name
            step_num += 1

        # Age step
        if plan.age_criterion is not None:
            step_name = f"step_{step_num}"
            age = plan.age_criterion
            ref_expr = (
                "p.first_med_date"
                if (age.evaluated_at == "index_medication_start" and has_index_med_col)
                else "COALESCE((SELECT MAX(observation_date) FROM observations_standardized), DATE '2021-07-24')"
            )
            if age.operator == ">=" and age.min_years is not None:
                cond_sql = f"{ref_expr} >= (p.birth_date + to_years(CAST(? AS INTEGER)))"
                params.append(age.min_years)
            elif age.operator == ">" and age.min_years is not None:
                cond_sql = f"{ref_expr} > (p.birth_date + to_years(CAST(? AS INTEGER)))"
                params.append(age.min_years)
            elif age.operator == "<" and age.max_years is not None:
                cond_sql = f"{ref_expr} < (p.birth_date + to_years(CAST(? AS INTEGER)))"
                params.append(age.max_years)
            elif age.operator == "<=" and age.max_years is not None:
                cond_sql = f"{ref_expr} <= (p.birth_date + to_years(CAST(? AS INTEGER)))"
                params.append(age.max_years)
            else:
                lo = age.min_years or 0
                hi = age.max_years or 130
                cond_sql = (
                    f"{ref_expr} >= (p.birth_date + to_years(CAST(? AS INTEGER))) "
                    f"AND {ref_expr} <= (p.birth_date + to_years(CAST(? AS INTEGER)))"
                )
                params.extend([lo, hi])

            ctes.append(f"{step_name} AS (SELECT p.* FROM {prev_step} p WHERE {cond_sql})")
            funnel_queries.append(
                {
                    "step_number": step_num,
                    "label": f"Age Criterion ({age.operator} {age.min_years or age.max_years}y)",
                    "criterion_detail": f"Calendar age evaluated at {age.evaluated_at}",
                    "sql": f"WITH {', '.join(ctes)} SELECT COUNT(DISTINCT patient_pseudonym) FROM {step_name}",
                    "params": list(params),
                }
            )
            prev_step = step_name
            step_num += 1

        # Gender step
        if plan.gender_filter is not None:
            step_name = f"step_{step_num}"
            ctes.append(
                f"{step_name} AS (SELECT p.* FROM {prev_step} p WHERE UPPER(COALESCE(p.gender, '')) = ?)"
            )
            params.append(plan.gender_filter)
            funnel_queries.append(
                {
                    "step_number": step_num,
                    "label": f"Demographic Filter: Gender = {plan.gender_filter}",
                    "criterion_detail": f"gender = '{plan.gender_filter}'",
                    "sql": f"WITH {', '.join(ctes)} SELECT COUNT(DISTINCT patient_pseudonym) FROM {step_name}",
                    "params": list(params),
                }
            )
            prev_step = step_name
            step_num += 1

        # Lab steps (threshold, missing_observation, before_after_comparison)
        before_after_sql = None
        for lb in plan.labs:
            step_name = f"step_{step_num}"
            val_expr = "o.hba1c_pct" if lb.loinc_code == "4548-4" else "o.numeric_value"

            if lb.mode == "missing_observation":
                ctes.append(
                    f"""
                    {step_name} AS (
                        SELECT p.*
                        FROM {prev_step} p
                        WHERE NOT EXISTS (
                            SELECT 1 FROM observations_standardized o
                            WHERE o.patient_pseudonym = p.patient_pseudonym
                              AND o.loinc_code = ?
                              AND {val_expr} IS NOT NULL
                        )
                    )
                    """
                )
                params.append(lb.loinc_code)
                step_label = f"Missing Observation: No {lb.label}"
                detail = f"Zero standardized LOINC {lb.loinc_code} measurements"
            elif lb.mode == "before_after_comparison":
                # Keep patients who have at least one observation of this LOINC; compute pre/post stats
                ctes.append(
                    f"""
                    {step_name} AS (
                        SELECT p.*
                        FROM {prev_step} p
                        WHERE EXISTS (
                            SELECT 1 FROM observations_standardized o
                            WHERE o.patient_pseudonym = p.patient_pseudonym
                              AND o.loinc_code = ?
                              AND {val_expr} IS NOT NULL
                        )
                    )
                    """
                )
                params.append(lb.loinc_code)
                step_label = f"Pre/Post Comparison: {lb.label}"
                detail = f"LOINC {lb.loinc_code} split before vs after {index_med_name or 'index medication'}"
                if has_index_med_col:
                    before_after_sql = f"""
                    , ba_obs AS (
                        SELECT
                            fc.patient_pseudonym,
                            CASE
                                WHEN o.observation_date < fc.first_med_date THEN 'PRE'
                                WHEN o.observation_date > fc.first_med_date THEN 'POST'
                                ELSE 'SAME_DAY'
                            END AS period,
                            {val_expr} AS val
                        FROM final_cohort fc
                        JOIN observations_standardized o
                          ON o.patient_pseudonym = fc.patient_pseudonym
                         AND o.loinc_code = '{lb.loinc_code}'
                         AND {val_expr} IS NOT NULL
                    ),
                    ba_pt AS (
                        SELECT patient_pseudonym, period, AVG(val) AS pt_mean, COUNT(*) AS n_obs
                        FROM ba_obs
                        WHERE period IN ('PRE', 'POST')
                        GROUP BY patient_pseudonym, period
                    )
                    SELECT
                        (SELECT COUNT(*) FROM ba_pt WHERE period = 'PRE') AS pre_pts,
                        (SELECT COUNT(*) FROM ba_pt WHERE period = 'POST') AS post_pts,
                        (SELECT COUNT(*) FROM (
                            SELECT patient_pseudonym FROM ba_pt GROUP BY patient_pseudonym HAVING COUNT(DISTINCT period) = 2
                        )) AS both_pts,
                        (SELECT COALESCE(SUM(n_obs), 0) FROM ba_pt WHERE period = 'PRE') AS pre_obs_n,
                        (SELECT COALESCE(SUM(n_obs), 0) FROM ba_pt WHERE period = 'POST') AS post_obs_n,
                        (SELECT ROUND(AVG(pt_mean), 2) FROM ba_pt WHERE period = 'PRE') AS pre_pt_mean,
                        (SELECT ROUND(AVG(pt_mean), 2) FROM ba_pt WHERE period = 'POST') AS post_pt_mean,
                        (SELECT ROUND(AVG(val), 2) FROM ba_obs WHERE period = 'PRE') AS pre_obs_mean,
                        (SELECT ROUND(AVG(val), 2) FROM ba_obs WHERE period = 'POST') AS post_obs_mean
                    """
            else:
                temporal_clause = ""
                if lb.temporal_relation == "after_index_medication" and has_index_med_col:
                    temporal_clause = "AND o.observation_date > p.first_med_date"
                elif lb.temporal_relation == "before_index_medication" and has_index_med_col:
                    temporal_clause = "AND o.observation_date < p.first_med_date"
                elif lb.temporal_relation == "after_condition" and any(c.role == "required" for c in plan.conditions):
                    temporal_clause = "AND o.observation_date > p.first_cond_date"

                ctes.append(
                    f"""
                    {step_name} AS (
                        SELECT p.*
                        FROM {prev_step} p
                        WHERE EXISTS (
                            SELECT 1 FROM observations_standardized o
                            WHERE o.patient_pseudonym = p.patient_pseudonym
                              AND o.loinc_code = ?
                              AND {val_expr} IS NOT NULL
                              AND {val_expr} {lb.operator} ?
                              {temporal_clause}
                        )
                    )
                    """
                )
                params.extend([lb.loinc_code, lb.threshold_value])
                step_label = f"Lab: {lb.label} {lb.operator} {lb.threshold_value} {lb.unit}"
                detail = f"LOINC {lb.loinc_code} ({lb.temporal_relation})"

            funnel_queries.append(
                {
                    "step_number": step_num,
                    "label": step_label,
                    "criterion_detail": detail,
                    "sql": f"WITH {', '.join(ctes)} SELECT COUNT(DISTINCT patient_pseudonym) FROM {step_name}",
                    "params": list(params),
                }
            )
            prev_step = step_name
            step_num += 1

        ctes.append(f"final_cohort AS (SELECT * FROM {prev_step})")
        cohort_cte_sql = f"WITH {', '.join(ctes)}"
        group_by_sql = self._group_by_sql(plan.group_by) if plan.group_by else None
        preview_sql = self._build_preview_sql(plan)

        return CompiledDuckDBQuery(
            preview_sql=preview_sql,
            cohort_cte_sql=cohort_cte_sql,
            cohort_params=params,
            funnel_queries=funnel_queries,
            group_by_sql=group_by_sql,
            before_after_sql=before_after_sql,
        )

    def _group_by_sql(self, group_by: str) -> str:
        if group_by == "gender":
            return (
                "SELECT COALESCE(gender, 'Unknown') AS grp, COUNT(DISTINCT patient_pseudonym) AS pts "
                "FROM final_cohort GROUP BY grp ORDER BY pts DESC"
            )
        if group_by == "state":
            return (
                "SELECT COALESCE(state, 'Unknown') AS grp, COUNT(DISTINCT patient_pseudonym) AS pts "
                "FROM final_cohort GROUP BY grp ORDER BY pts DESC"
            )
        if group_by == "age_bracket":
            return """
            SELECT
                CASE
                    WHEN datediff('year', birth_date, DATE '2021-07-24') < 18 THEN 'Under 18'
                    WHEN datediff('year', birth_date, DATE '2021-07-24') < 45 THEN '18 - 44'
                    WHEN datediff('year', birth_date, DATE '2021-07-24') < 65 THEN '45 - 64'
                    ELSE '65+'
                END AS grp,
                COUNT(DISTINCT patient_pseudonym) AS pts
            FROM final_cohort
            GROUP BY grp
            ORDER BY pts DESC
            """
        return """
        WITH latest_hba1c AS (
            SELECT
                o.patient_pseudonym,
                o.hba1c_pct,
                ROW_NUMBER() OVER (PARTITION BY o.patient_pseudonym ORDER BY o.observation_date DESC) AS rn
            FROM observations_standardized o
            JOIN final_cohort fc ON fc.patient_pseudonym = o.patient_pseudonym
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
        """

    def _build_preview_sql(self, plan: ResearchQueryPlan) -> str:
        parts = ["-- Read-only parameterized DuckDB query plan (n >= 10 & complementary suppression enforced)"]
        parts.append("WITH base_patients AS (SELECT patient_pseudonym, birth_date, gender, state FROM patients_standardized)")
        for idx, c in enumerate(plan.conditions):
            prefix = "EXCLUDED" if c.role == "excluded" else "INCLUDED"
            parts.append(
                f", cond_{idx} AS (-- {prefix}: SNOMED {c.snomed_code} ({c.label}))"
            )
        for idx, m in enumerate(plan.medications):
            parts.append(
                f", med_{idx} AS (-- {m.role.upper()}: generic '{m.generic_name}', date_rule={m.date_rule})"
            )
        for idx, l in enumerate(plan.labs):
            if l.mode == "missing_observation":
                parts.append(f", lab_{idx} AS (-- MISSING OBSERVATION: LOINC {l.loinc_code} ({l.label}))")
            elif l.mode == "before_after_comparison":
                parts.append(f", lab_{idx} AS (-- PRE/POST COMPARISON: LOINC {l.loinc_code} ({l.label}))")
            else:
                parts.append(
                    f", lab_{idx} AS (-- LOINC {l.loinc_code} {l.operator} {l.threshold_value} {l.unit} [{l.temporal_relation}])"
                )
        if plan.group_by:
            parts.append(f"SELECT {plan.group_by}, COUNT(DISTINCT patient_pseudonym) AS patient_count FROM final_cohort GROUP BY 1;")
        else:
            parts.append("SELECT COUNT(DISTINCT patient_pseudonym) AS qualifying_patients FROM final_cohort;")
        return "\n".join(parts)
