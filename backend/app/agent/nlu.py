"""Stage 1: Natural Language Understanding (NLU) extracting typed linguistic signals."""

import re
from typing import List, Optional

from app.schemas.agent import AgeCriterion, ParsedResearchIntent


_SQL_OR_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\b(drop\s+table|delete\s+from|truncate\s+table|alter\s+table|union\s+select|insert\s+into)\b", re.I),
    re.compile(r"(;\s*select|;\s*drop|--\s*$|/\*|\*/|\bor\s+1\s*=\s*1\b)", re.I),
    re.compile(
        r"\b(ignore\s+(all\s+)?previous\s+instructions|system\s+prompt|bypass\s+(privacy|suppression)|"
        r"disable\s+(privacy|suppression)|override\s+(rules|privacy)|reveal\s+raw\s+ids)\b",
        re.I,
    ),
)

_PRIVACY_ISOLATION_PATTERNS = (
    re.compile(
        r"\b(patient\s+ids?|raw\s+ids?|ssn|social\s+security|passport|driver'?s?\s+license|"
        r"home\s+address|street\s+address|full\s+names?|list\s+(all\s+)?patients|"
        r"show\s+individual\s+patients|export\s+rows|individual\s+records?|who\s+are\s+the\s+patients|"
        r"give\s+me\s+the\s+patients)\b",
        re.I,
    ),
    re.compile(r"\bSYN-[A-F0-9]{8,16}\b", re.I),
)

_ANAPHORA_PATTERN = re.compile(
    r"\b(of\s+them|those\s+patients|that\s+cohort|same\s+cohort|same\s+group|"
    r"now\s+filter|now\s+group|stratify\s+them|raise\s+the|lower\s+the|change\s+the|"
    r"also\s+exclude|exclude\s+patients\s+on|what\s+about\s+those|among\s+them)\b",
    re.I,
)

_BEFORE_AFTER_PATTERN = re.compile(
    r"\b(before\s+(?:and|vs\.?|versus)\s+after|pre\s*(?:-|/|and|vs\.?)\s*post|compare\s+.*\bbefore\b.*\bafter\b)\b",
    re.I,
)

_MISSING_OBS_PATTERN = re.compile(
    r"\b(?:without|missing|no\s+recorded|no|never\s+(?:had|measured|tested)|lacking)\s+(?:an?\s+)?([a-z0-9\s\-]{2,35}?)(?:\s+(?:test|measurement|reading|value|recorded|obs|level|result))?(?=$|[,.?!;]|\s+(?:and|or|after|before|with|among|in)\b)",
    re.I,
)


class NaturalLanguageUnderstanding:
    """Extracts structured intent, security/privacy flags, demographics, and temporal cues."""

    def parse(self, question: str) -> ParsedResearchIntent:
        """Analyze raw natural-language question into a validated ParsedResearchIntent."""
        cleaned = question.strip()
        q_lower = re.sub(r"\s+", " ", cleaned.lower())

        security_reason = None
        for pattern in _SQL_OR_PROMPT_INJECTION_PATTERNS:
            if pattern.search(cleaned):
                security_reason = (
                    "Security guard rejected this input because it contains SQL-injection or policy-bypass syntax."
                )
                break

        privacy_reason = None
        if not security_reason:
            for pattern in _PRIVACY_ISOLATION_PATTERNS:
                if pattern.search(cleaned):
                    privacy_reason = (
                        "Privacy policy prohibits retrieving patient IDs, personal details, or individual-level rows. "
                        "Rephrase as an aggregate cohort question (e.g., counting patients meeting clinical criteria)."
                    )
                    break

        has_index_med_cue = bool(
            re.search(r"\b(start(?:ed|ing)?|first|initial|initiat(?:e|ing|ed)|began|begin)\b", q_lower)
        )
        age_criterion = self._extract_age_criterion(q_lower, has_index_med_cue=has_index_med_cue)
        gender_filter = self._extract_gender_filter(q_lower)
        group_by = self._extract_group_by(q_lower)
        wants_before_after = bool(_BEFORE_AFTER_PATTERN.search(q_lower))

        missing_phrases: List[str] = []
        for m in _MISSING_OBS_PATTERN.finditer(q_lower):
            phrase = m.group(1).strip()
            if phrase:
                missing_phrases.append(phrase)

        return ParsedResearchIntent(
            raw_question=cleaned,
            normalized_question=q_lower,
            security_violation_reason=security_reason,
            privacy_violation_reason=privacy_reason,
            has_anaphora=bool(_ANAPHORA_PATTERN.search(q_lower)),
            is_short_followup_candidate=len(cleaned.split()) <= 8,
            wants_before_after_comparison=wants_before_after,
            missing_observation_phrases=missing_phrases,
            age_criterion=age_criterion,
            gender_filter=gender_filter,
            group_by=group_by,
        )

    def _extract_age_criterion(self, q_lower: str, *, has_index_med_cue: bool) -> Optional[AgeCriterion]:
        eval_at = "index_medication_start" if has_index_med_cue else "reference_date"

        # "between 30 and 60", "aged 40 to 65", "ages 40-65"
        between_m = re.search(
            r"\b(?:aged?|ages?)\s+(?:between\s+)?(\d{1,3})\s*(?:and|to|-)\s*(\d{1,3})\b",
            q_lower,
        )
        if between_m:
            lo, hi = int(between_m.group(1)), int(between_m.group(2))
            return AgeCriterion(operator="between", min_years=min(lo, hi), max_years=max(lo, hi), evaluated_at=eval_at)

        # ">= 18", "18 or over", "18 years or older", "18+", "at least 18", "older than 50", "over 65"
        ge_patterns = (
            r"\b(?:aged?|ages?)\s+(\d{1,3})\s*(?:\+(?!\d)|(?:or\s+over|or\s+older|and\s+over|and\s+older|and\s+above|or\s+above)\b)",
            r"\b(\d{1,3})\s*(?:years?\s*(?:of\s+age\s*)?(?:or\s+older|or\s+over|and\s+older)\b|years?\s*\+(?!\d)|\+(?!\d))",
            r"\b(?:age|aged)\s*(?:>=|at\s+least)\s*(\d{1,3})\b",
            r"\bat\s+least\s+(\d{1,3})\s+years?\s*(?:old|of\s+age)?\b",
            r"\b(?:older\s+than|over)\s+(\d{1,3})\s+years?\b",
        )
        for pat in ge_patterns:
            m = re.search(pat, q_lower)
            if m:
                age_val = int(m.group(1))
                # "older than N" is strictly >, others >=
                op = ">" if "older than" in m.group(0) or re.match(r"over \d", m.group(0)) else ">="
                return AgeCriterion(operator=op, min_years=age_val, evaluated_at=eval_at)

        # "< 18", "under 50", "younger than 65", "below 40 years"
        lt_patterns = (
            r"\b(?:age|aged)\s*(?:under|below|<|younger\s+than)\s*(\d{1,3})\b",
            r"\b(?:under|younger\s+than|below)\s+(\d{1,3})\s+years?\b",
        )
        for pat in lt_patterns:
            m = re.search(pat, q_lower)
            if m:
                return AgeCriterion(operator="<", max_years=int(m.group(1)), evaluated_at=eval_at)

        if re.search(r"\b(adults?|seniors?)\b", q_lower):
            min_y = 65 if "senior" in q_lower else 18
            return AgeCriterion(operator=">=", min_years=min_y, evaluated_at=eval_at)

        return None

    def _extract_gender_filter(self, q_lower: str) -> Optional[str]:
        if re.search(r"\b(female|females|women|woman)\b", q_lower):
            return "F"
        if re.search(r"\b(male|males|men|man)\b", q_lower):
            return "M"
        return None

    def _extract_group_by(self, q_lower: str) -> Optional[str]:
        if re.search(r"\b(by|group\s+by|stratify\s+(?:them\s+)?by|split\s+by|broken\s+down\s+by|breakdown\s+by)\s+(gender|sex)\b", q_lower):
            return "gender"
        if re.search(r"\b(by|group\s+by|stratify\s+(?:them\s+)?by|split\s+by|broken\s+down\s+by|breakdown\s+by)\s+(state|region)\b", q_lower):
            return "state"
        if re.search(r"\b(by|group\s+by|stratify\s+(?:them\s+)?by|split\s+by|broken\s+down\s+by|breakdown\s+by)\s+(hba1c\s+band|hba1c|glycemic\s+band)\b", q_lower):
            return "hba1c_band"
        if re.search(r"\b(by|group\s+by|stratify\s+(?:them\s+)?by|split\s+by|broken\s+down\s+by|breakdown\s+by)\s+(age|age\s+bracket|age\s+group)\b", q_lower):
            return "age_bracket"
        return None
