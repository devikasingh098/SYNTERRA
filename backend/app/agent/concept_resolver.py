"""Stage 2: Clinical Concept Resolution grounded in DuckDB standardized tables."""

import re
from typing import List, Optional, Tuple

from app.agent.concept_catalog import (
    AMBIGUOUS_MEDICATION_CLASSES,
    CURATED_CONDITIONS,
    CURATED_MEDICATIONS,
    CURATED_OBSERVATIONS,
    UNSUPPORTED_CLINICAL_TERMS,
    ClinicalConceptCatalog,
)
from app.database import DuckDBManager
from app.pipeline.normalizers import normalize_hba1c_observation
from app.schemas.agent import (
    ConceptMappingMatch,
    ConditionCriterion,
    LabCriterion,
    MedicationCriterion,
    ParsedResearchIntent,
    ResolvedClinicalConcepts,
)


def _contains_whole_phrase(text_lower: str, phrase: str) -> bool:
    escaped = re.escape(phrase.lower())
    return bool(re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", text_lower))


def _is_negated_phrase(q_lower: str, phrase: str) -> bool:
    escaped = re.escape(phrase.lower())
    return bool(
        re.search(
            rf"\b(without|not\s+on|not\s+taking|excluding|exclude|no\s+history\s+of|no|never\s+had|lacking|missing)\s+(?:an?\s+)?[^.!?\n,;]*\b{escaped}\b",
            q_lower,
        )
    )


class ClinicalConceptResolver:
    """Resolves linguistic cues into verified SNOMED, normalized generic, and LOINC concepts."""

    def __init__(self, db_manager: DuckDBManager) -> None:
        self._catalog = ClinicalConceptCatalog(db_manager)

    def resolve(self, intent: ParsedResearchIntent) -> ResolvedClinicalConcepts:
        """Resolve conditions, medications, labs, ambiguity, and unsupported concepts."""
        q_lower = intent.normalized_question
        cleaned_q = intent.raw_question

        # 1. Check explicitly unsupported clinical domains
        for bad_term in UNSUPPORTED_CLINICAL_TERMS:
            if _contains_whole_phrase(q_lower, bad_term):
                return ResolvedClinicalConcepts(
                    unsupported_reason=(
                        f"Concept '{bad_term}' is not available in SYNTERRA's standardized tables "
                        "(patients_standardized, conditions_standardized, medications_standardized, observations_standardized)."
                    )
                )

        # 2. Check ambiguous medication classes
        for amb_class, candidates in AMBIGUOUS_MEDICATION_CLASSES.items():
            if _contains_whole_phrase(q_lower, amb_class):
                return ResolvedClinicalConcepts(
                    clarification_intent="AMBIGUOUS_MEDICATION_CLASS",
                    clarification_prompt=(
                        f"'{amb_class}' maps to multiple normalized generic drugs in the dataset. Please specify which medication(s) to evaluate:"
                    ),
                    clarification_options=[f"Patients prescribed {c}" for c in candidates[:5]],
                )

        # 3. Check ambiguous lab wording
        if re.search(r"\b(high|abnormal|elevated|bad|low)\s+(diabetes\s+|blood\s+)?labs?\b", q_lower):
            return ResolvedClinicalConcepts(
                clarification_intent="AMBIGUOUS_LAB_CRITERION",
                clarification_prompt=(
                    "Please specify which laboratory test (e.g., HbA1c LOINC 4548-4 or Glucose LOINC 2339-0) and numeric cutoff to apply."
                ),
                clarification_options=[
                    "Patients with Type 2 diabetes and HbA1c above 5.7%",
                    "Patients with Type 2 diabetes and HbA1c >= 6.5%",
                    "Patients with Prediabetes and Glucose >= 126 mg/dL",
                ],
            )

        observed_snomed = self._catalog.get_observed_snomed_codes()
        observed_generics = self._catalog.get_observed_generics()
        observed_loinc = self._catalog.get_observed_loinc_map()

        extracted_concepts: List[ConceptMappingMatch] = []
        conditions: List[ConditionCriterion] = []
        medications: List[MedicationCriterion] = []
        labs: List[LabCriterion] = []

        # 4. Resolve conditions (supporting multiple inclusions AND exclusions)
        matched_snomed: set[str] = set()
        for cond in CURATED_CONDITIONS:
            for alias in cond.aliases:
                if _contains_whole_phrase(q_lower, alias):
                    if cond.snomed_code not in matched_snomed:
                        matched_snomed.add(cond.snomed_code)
                        excluded = _is_negated_phrase(q_lower, alias)
                        role = "excluded" if excluded else "required"
                        conditions.append(
                            ConditionCriterion(
                                snomed_code=cond.snomed_code,
                                label=cond.canonical_label,
                                role=role,
                                match_mode="exact_snomed",
                            )
                        )
                        extracted_concepts.append(
                            ConceptMappingMatch(
                                concept_type="condition",
                                matched_phrase=alias,
                                code_system="SNOMED-CT",
                                code=cond.snomed_code,
                                canonical_label=cond.canonical_label,
                                present_in_dataset=(cond.snomed_code in observed_snomed),
                                notes=f"role={role}",
                            )
                        )
                    break

        for snomed_match in re.finditer(r"\bsnomed\s*(?:code\s*)?(\d{5,18})\b", q_lower):
            code = snomed_match.group(1)
            if code not in matched_snomed:
                matched_snomed.add(code)
                label = observed_snomed.get(code, f"SNOMED {code}")
                excluded = _is_negated_phrase(q_lower, snomed_match.group(0))
                role = "excluded" if excluded else "required"
                conditions.append(
                    ConditionCriterion(snomed_code=code, label=label, role=role, match_mode="exact_snomed")
                )
                extracted_concepts.append(
                    ConceptMappingMatch(
                        concept_type="condition",
                        matched_phrase=snomed_match.group(0),
                        code_system="SNOMED-CT",
                        code=code,
                        canonical_label=label,
                        present_in_dataset=(code in observed_snomed),
                        notes=f"role={role}",
                    )
                )

        # 5. Resolve medications (index_medication, required, excluded)
        matched_meds: set[str] = set()
        for med in CURATED_MEDICATIONS:
            for alias in med.aliases:
                if _contains_whole_phrase(q_lower, alias):
                    if med.generic_name not in matched_meds:
                        matched_meds.add(med.generic_name)
                        excluded = _is_negated_phrase(q_lower, alias)
                        is_index = bool(
                            not excluded
                            and (
                                re.search(
                                    rf"\b(start(?:ed|ing)?|first|initial|initiat(?:e|ing|ed)|began|begin)\s+[^.!?\n]*\b{re.escape(alias)}\b",
                                    q_lower,
                                )
                                or re.search(rf"\b(after|before|prior\s+to)\s+(?:their\s+)?(?:first\s+|starting\s+)?{re.escape(alias)}\b", q_lower)
                                or intent.wants_before_after_comparison
                            )
                        )
                        role = "excluded" if excluded else ("index_medication" if is_index else "required")
                        medications.append(
                            MedicationCriterion(
                                generic_name=med.generic_name,
                                role=role,
                                date_rule="earliest_start_date" if is_index else "any_date",
                            )
                        )
                        extracted_concepts.append(
                            ConceptMappingMatch(
                                concept_type="medication",
                                matched_phrase=alias,
                                code_system="RxNorm-Normalized",
                                code=med.rxnorm_hint,
                                canonical_label=med.generic_name,
                                present_in_dataset=(med.generic_name in observed_generics),
                                notes=f"role={role}",
                            )
                        )
                    break

        for gen in sorted(observed_generics):
            if len(gen) >= 5 and "/" not in gen and gen not in matched_meds:
                if _contains_whole_phrase(q_lower, gen):
                    matched_meds.add(gen)
                    excluded = _is_negated_phrase(q_lower, gen)
                    is_index = bool(
                        not excluded
                        and (
                            re.search(rf"\b(start(?:ed|ing)?|first)\s+{re.escape(gen)}\b", q_lower)
                            or intent.wants_before_after_comparison
                        )
                    )
                    role = "excluded" if excluded else ("index_medication" if is_index else "required")
                    medications.append(
                        MedicationCriterion(
                            generic_name=gen,
                            role=role,
                            date_rule="earliest_start_date" if is_index else "any_date",
                        )
                    )
                    extracted_concepts.append(
                        ConceptMappingMatch(
                            concept_type="medication",
                            matched_phrase=gen,
                            code_system="Normalized-Generic",
                            code=gen,
                            canonical_label=gen,
                            present_in_dataset=True,
                            notes=f"role={role}",
                        )
                    )

        # 6. Resolve laboratory observations (thresholds, missing observations, before/after comparison)
        has_index_med = any(m.role == "index_medication" for m in medications)
        after_med_temporal = bool(
            re.search(
                r"\b(after|following|subsequent\s+to)\s+(their\s+)?(first|initial|starting)?\s*\w*\s*(date|start|initiation|prescription|metformin|lisinopril|insulin|simvastatin)\b",
                q_lower,
            )
            or (has_index_med and re.search(r"\bafter\b", q_lower) and not intent.wants_before_after_comparison)
        )
        before_med_temporal = bool(
            re.search(r"\b(before|prior\s+to)\s+(?:their\s+)?(?:first\s+|starting\s+)?\w*\s*(?:date|start|metformin|lisinopril|insulin|simvastatin)\b", q_lower)
            and not intent.wants_before_after_comparison
        )
        after_cond_temporal = bool(re.search(r"\bafter\s+(diagnosis|diagnos(?:ed|is))\b", q_lower))

        matched_loinc: set[str] = set()
        for obs in CURATED_OBSERVATIONS:
            for alias in obs.aliases:
                if _contains_whole_phrase(q_lower, alias):
                    if obs.loinc_code not in matched_loinc:
                        matched_loinc.add(obs.loinc_code)

                        # Missing observation check ("without HbA1c", "missing BMI", "no creatinine")
                        is_missing_obs = _is_negated_phrase(q_lower, alias) or any(
                            _contains_whole_phrase(mp, alias) for mp in intent.missing_observation_phrases
                        )
                        if is_missing_obs:
                            labs.append(
                                LabCriterion(
                                    loinc_code=obs.loinc_code,
                                    label=obs.canonical_label,
                                    mode="missing_observation",
                                    unit=obs.canonical_unit,
                                    temporal_relation="any_date",
                                )
                            )
                            extracted_concepts.append(
                                ConceptMappingMatch(
                                    concept_type="observation",
                                    matched_phrase=alias,
                                    code_system="LOINC",
                                    code=obs.loinc_code,
                                    canonical_label=obs.canonical_label,
                                    unit=obs.canonical_unit,
                                    present_in_dataset=(obs.loinc_code in observed_loinc),
                                    notes="mode=missing_observation",
                                )
                            )
                            break

                        # Before vs after treatment comparison
                        if intent.wants_before_after_comparison:
                            labs.append(
                                LabCriterion(
                                    loinc_code=obs.loinc_code,
                                    label=obs.canonical_label,
                                    mode="before_after_comparison",
                                    unit=obs.canonical_unit,
                                    temporal_relation="before_and_after_index_medication",
                                )
                            )
                            extracted_concepts.append(
                                ConceptMappingMatch(
                                    concept_type="observation",
                                    matched_phrase=alias,
                                    code_system="LOINC",
                                    code=obs.loinc_code,
                                    canonical_label=obs.canonical_label,
                                    unit=obs.canonical_unit,
                                    present_in_dataset=(obs.loinc_code in observed_loinc),
                                    notes="mode=before_after_comparison",
                                )
                            )
                            break

                        op, threshold, raw_thresh_txt, conv_from = self._extract_lab_threshold(
                            cleaned_q, alias, obs.loinc_code
                        )
                        if op is not None and threshold is not None:
                            if before_med_temporal:
                                temporal = "before_index_medication"
                            elif after_med_temporal:
                                temporal = "after_index_medication"
                            elif after_cond_temporal:
                                temporal = "after_condition"
                            else:
                                temporal = "any_date"

                            labs.append(
                                LabCriterion(
                                    loinc_code=obs.loinc_code,
                                    label=obs.canonical_label,
                                    mode="threshold",
                                    operator=op,
                                    threshold_value=threshold,
                                    unit=obs.canonical_unit,
                                    original_threshold_text=raw_thresh_txt,
                                    converted_from_unit=conv_from,
                                    temporal_relation=temporal,
                                )
                            )
                            extracted_concepts.append(
                                ConceptMappingMatch(
                                    concept_type="observation",
                                    matched_phrase=alias,
                                    code_system="LOINC",
                                    code=obs.loinc_code,
                                    canonical_label=obs.canonical_label,
                                    unit=obs.canonical_unit,
                                    present_in_dataset=(obs.loinc_code in observed_loinc),
                                    notes=f"{op} {threshold} {obs.canonical_unit} ({temporal})",
                                )
                            )
                        else:
                            if not re.search(r"\b(average|mean|summary|distribution|tested|any)\b", q_lower):
                                return ResolvedClinicalConcepts(
                                    extracted_concepts=[
                                        ConceptMappingMatch(
                                            concept_type="observation",
                                            matched_phrase=alias,
                                            code_system="LOINC",
                                            code=obs.loinc_code,
                                            canonical_label=obs.canonical_label,
                                            unit=obs.canonical_unit,
                                            present_in_dataset=(obs.loinc_code in observed_loinc),
                                        )
                                    ],
                                    clarification_intent="MISSING_LAB_THRESHOLD",
                                    clarification_prompt=(
                                        f"What numeric threshold in {obs.canonical_unit} should be applied to {obs.canonical_label} (LOINC {obs.loinc_code})?"
                                    ),
                                    clarification_options=[
                                        f"{cleaned_q} above 5.7%" if obs.loinc_code == "4548-4" else f"{cleaned_q} above 140 {obs.canonical_unit}",
                                        f"{cleaned_q} >= 6.5%" if obs.loinc_code == "4548-4" else f"{cleaned_q} >= 130 {obs.canonical_unit}",
                                    ],
                                )
                    break

        return ResolvedClinicalConcepts(
            extracted_concepts=extracted_concepts,
            conditions=conditions,
            medications=medications,
            labs=labs,
        )

    def _extract_lab_threshold(
        self,
        question: str,
        alias: str,
        loinc_code: str,
    ) -> Tuple[Optional[str], Optional[float], Optional[str], Optional[str]]:
        op_map = {
            "above": ">",
            "over": ">",
            "greater than": ">",
            "more than": ">",
            "exceeding": ">",
            ">": ">",
            "at least": ">=",
            ">=": ">=",
            "below": "<",
            "under": "<",
            "less than": "<",
            "<": "<",
            "at most": "<=",
            "<=": "<=",
        }
        pattern = re.compile(
            r"(>=|<=|>|<|\babove\b|\bover\b|\bgreater\s+than\b|\bmore\s+than\b|\bexceeding\b|\bat\s+least\b|\bbelow\b|\bunder\b|\bless\s+than\b|\bat\s+most\b)\s*(-?\d+(?:\.\d+)?)\s*(%|percent|pct|mmol/mol|mg/dl|mm\[?hg\]?|kg/m2|/min)?",
            re.I,
        )
        matches = list(pattern.finditer(question))
        if not matches:
            # Handle follow-up updates like "Raise the HbA1c threshold to 6.5%" or "Lower threshold to 5.5%"
            update_m = re.search(
                r"\b(raise|increase|lower|decrease|set|change)\b[^.!?\n]*?\bto\s+(-?\d+(?:\.\d+)?)\s*(%|percent|pct|mmol/mol|mg/dl|mm\[?hg\]?|kg/m2|/min)?",
                question,
                re.I,
            )
            if not update_m:
                return None, None, None, None
            verb = update_m.group(1).lower()
            op = "<" if verb in {"lower", "decrease"} else (">" if verb in {"raise", "increase"} else ">=")
            val = float(update_m.group(2))
            unit_tok = (update_m.group(3) or "").strip().lower()
            if loinc_code == "4548-4" and unit_tok == "mmol/mol":
                norm = normalize_hba1c_observation(str(val), "mmol/mol")
                if norm.percentage_value is not None:
                    return op, norm.percentage_value, update_m.group(0).strip(), "mmol/mol"
            return op, val, update_m.group(0).strip(), None

        alias_pos = question.lower().find(alias.lower())
        chosen = matches[-1]
        if alias_pos >= 0:
            after_alias = [m for m in matches if m.start() >= alias_pos]
            if after_alias:
                chosen = after_alias[0]

        raw_op = re.sub(r"\s+", " ", chosen.group(1).lower().strip())
        op = op_map.get(raw_op)
        val = float(chosen.group(2))
        unit_tok = (chosen.group(3) or "").strip().lower()
        raw_txt = chosen.group(0).strip()

        if loinc_code == "4548-4" and unit_tok == "mmol/mol":
            norm = normalize_hba1c_observation(str(val), "mmol/mol")
            if norm.percentage_value is not None:
                return op, norm.percentage_value, raw_txt, "mmol/mol"

        return op, val, raw_txt, None
