"""Auditable clinical concept-mapping layer grounded in standardized DuckDB tables."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.database import DuckDBManager


ONTOLOGY_COVERAGE_DISCLAIMER = (
    "SYNTERRA maps a curated set of clinical synonyms plus codes verified directly in the ingested "
    "DuckDB tables (SNOMED conditions, normalized generic medications, LOINC observations). "
    "This is partial dataset-grounded coverage—not a complete UMLS/SNOMED/RxNorm/LOINC ontology."
)


@dataclass(frozen=True)
class ConditionConcept:
    snomed_code: str
    canonical_label: str
    aliases: Tuple[str, ...]


@dataclass(frozen=True)
class MedicationConcept:
    generic_name: str
    aliases: Tuple[str, ...]
    rxnorm_hint: str


@dataclass(frozen=True)
class ObservationConcept:
    loinc_code: str
    canonical_label: str
    canonical_unit: str
    aliases: Tuple[str, ...]


CURATED_CONDITIONS: Tuple[ConditionConcept, ...] = (
    ConditionConcept(
        snomed_code="44054006",
        canonical_label="Diabetes",
        aliases=("type 2 diabetes", "type ii diabetes", "t2d", "diabetes mellitus", "diabetes"),
    ),
    ConditionConcept(
        snomed_code="15777000",
        canonical_label="Prediabetes",
        aliases=("prediabetes", "pre-diabetes", "impaired glucose"),
    ),
    ConditionConcept(
        snomed_code="59621000",
        canonical_label="Hypertension",
        aliases=("hypertension", "high blood pressure", "htn"),
    ),
    ConditionConcept(
        snomed_code="55822004",
        canonical_label="Hyperlipidemia",
        aliases=("hyperlipidemia", "high cholesterol", "dyslipidemia"),
    ),
    ConditionConcept(
        snomed_code="162864005",
        canonical_label="Body mass index 30+ - obesity (finding)",
        aliases=("obesity", "bmi 30+", "obese"),
    ),
    ConditionConcept(
        snomed_code="53741008",
        canonical_label="Coronary Heart Disease",
        aliases=("coronary heart disease", "coronary artery disease", "chd", "cad"),
    ),
    ConditionConcept(
        snomed_code="49436004",
        canonical_label="Atrial Fibrillation",
        aliases=("atrial fibrillation", "afib", "a-fib"),
    ),
    ConditionConcept(
        snomed_code="230690007",
        canonical_label="Stroke",
        aliases=("stroke", "cerebrovascular accident"),
    ),
    ConditionConcept(
        snomed_code="271737000",
        canonical_label="Anemia (disorder)",
        aliases=("anemia",),
    ),
    ConditionConcept(
        snomed_code="64859006",
        canonical_label="Osteoporosis (disorder)",
        aliases=("osteoporosis",),
    ),
    ConditionConcept(
        snomed_code="26929004",
        canonical_label="Alzheimer's disease (disorder)",
        aliases=("alzheimer", "alzheimers", "alzheimer's disease"),
    ),
    ConditionConcept(
        snomed_code="237602007",
        canonical_label="Metabolic syndrome X (disorder)",
        aliases=("metabolic syndrome",),
    ),
    ConditionConcept(
        snomed_code="302870006",
        canonical_label="Hypertriglyceridemia (disorder)",
        aliases=("hypertriglyceridemia", "high triglycerides"),
    ),
    ConditionConcept(
        snomed_code="127013003",
        canonical_label="Diabetic renal disease (disorder)",
        aliases=("diabetic renal disease", "diabetic kidney disease", "diabetic nephropathy"),
    ),
)

CURATED_MEDICATIONS: Tuple[MedicationConcept, ...] = (
    MedicationConcept("metformin", ("metformin", "glucophage"), "860975"),
    MedicationConcept("lisinopril", ("lisinopril",), "314076"),
    MedicationConcept("amlodipine", ("amlodipine",), "308136 / 197361"),
    MedicationConcept("simvastatin", ("simvastatin",), "314231 / 312961"),
    MedicationConcept("atorvastatin", ("atorvastatin", "lipitor"), "259255"),
    MedicationConcept("hydrochlorothiazide", ("hydrochlorothiazide", "hctz"), "310798"),
    MedicationConcept("warfarin", ("warfarin", "coumadin"), "855332"),
    MedicationConcept("digoxin", ("digoxin",), "197604"),
    MedicationConcept("verapamil", ("verapamil",), "897718"),
    MedicationConcept("clopidogrel", ("clopidogrel", "plavix"), "309362"),
    MedicationConcept("furosemide", ("furosemide", "lasix"), "313988"),
    MedicationConcept("losartan", ("losartan",), "979492"),
    MedicationConcept("acetaminophen", ("acetaminophen", "tylenol", "paracetamol"), "313782"),
    MedicationConcept("ibuprofen", ("ibuprofen", "advil"), "310965"),
    MedicationConcept("naproxen", ("naproxen",), "849574"),
    MedicationConcept("insulin human isophane / regular insulin human", ("humulin", "isophane insulin"), "106892"),
    MedicationConcept("insulin lispro", ("insulin lispro", "humalog"), "865098"),
    MedicationConcept("insulin", ("insulin",), "106892 / 865098"),
    MedicationConcept("liraglutide", ("liraglutide",), "897122"),
    MedicationConcept("canagliflozin", ("canagliflozin",), "1373463"),
    MedicationConcept("aspirin", ("aspirin",), "243670"),
    MedicationConcept("carvedilol", ("carvedilol",), "200033"),
    MedicationConcept("albuterol", ("albuterol",), "2123111"),
)

CURATED_OBSERVATIONS: Tuple[ObservationConcept, ...] = (
    ObservationConcept(
        loinc_code="4548-4",
        canonical_label="Hemoglobin A1c/Hemoglobin.total in Blood",
        canonical_unit="%",
        aliases=("hba1c", "a1c", "hemoglobin a1c", "glycated hemoglobin"),
    ),
    ObservationConcept(
        loinc_code="8480-6",
        canonical_label="Systolic Blood Pressure",
        canonical_unit="mm[Hg]",
        aliases=("systolic blood pressure", "systolic bp", "sbp"),
    ),
    ObservationConcept(
        loinc_code="8462-4",
        canonical_label="Diastolic Blood Pressure",
        canonical_unit="mm[Hg]",
        aliases=("diastolic blood pressure", "diastolic bp", "dbp"),
    ),
    ObservationConcept(
        loinc_code="39156-5",
        canonical_label="Body Mass Index",
        canonical_unit="kg/m2",
        aliases=("bmi", "body mass index"),
    ),
    ObservationConcept(
        loinc_code="2339-0",
        canonical_label="Glucose",
        canonical_unit="mg/dL",
        aliases=("glucose", "blood glucose", "blood sugar"),
    ),
    ObservationConcept(
        loinc_code="38483-4",
        canonical_label="Creatinine",
        canonical_unit="mg/dL",
        aliases=("creatinine", "serum creatinine"),
    ),
    ObservationConcept(
        loinc_code="18262-6",
        canonical_label="Low Density Lipoprotein Cholesterol",
        canonical_unit="mg/dL",
        aliases=("ldl", "ldl cholesterol", "low density lipoprotein"),
    ),
    ObservationConcept(
        loinc_code="2085-9",
        canonical_label="High Density Lipoprotein Cholesterol",
        canonical_unit="mg/dL",
        aliases=("hdl", "hdl cholesterol", "high density lipoprotein"),
    ),
    ObservationConcept(
        loinc_code="2093-3",
        canonical_label="Total Cholesterol",
        canonical_unit="mg/dL",
        aliases=("total cholesterol", "cholesterol"),
    ),
    ObservationConcept(
        loinc_code="2571-8",
        canonical_label="Triglycerides",
        canonical_unit="mg/dL",
        aliases=("triglycerides",),
    ),
    ObservationConcept(
        loinc_code="8867-4",
        canonical_label="Heart rate",
        canonical_unit="/min",
        aliases=("heart rate", "pulse"),
    ),
)

AMBIGUOUS_MEDICATION_CLASSES: Dict[str, List[str]] = {
    "blood pressure medication": ["lisinopril", "amlodipine", "hydrochlorothiazide", "losartan", "verapamil", "furosemide", "carvedilol"],
    "blood pressure medicine": ["lisinopril", "amlodipine", "hydrochlorothiazide", "losartan", "verapamil", "furosemide", "carvedilol"],
    "antihypertensive": ["lisinopril", "amlodipine", "hydrochlorothiazide", "losartan", "verapamil", "furosemide", "carvedilol"],
    "diabetes medication": ["metformin", "insulin human isophane / regular insulin human", "insulin lispro", "liraglutide", "canagliflozin"],
    "diabetes drug": ["metformin", "insulin human isophane / regular insulin human", "insulin lispro", "liraglutide", "canagliflozin"],
    "cholesterol medication": ["simvastatin", "atorvastatin"],
    "statin": ["simvastatin", "atorvastatin"],
    "pain medication": ["acetaminophen", "ibuprofen", "naproxen"],
}

UNSUPPORTED_CLINICAL_TERMS: Tuple[str, ...] = (
    "mri",
    "ct scan",
    "x-ray",
    "xray",
    "radiology",
    "genomic",
    "brca",
    "rna",
    "biopsy",
    "pathology",
    "readmission",
    "mortality score",
    "insurance payer",
    "payer name",
    "hospital cost",
    "healthcare_expenses",
    "zip code",
    "zipcode",
    "address",
    "first name",
    "last name",
    "ssn",
    "passport",
    "driver",
)


class ClinicalConceptCatalog:
    """Provides auditable concept lookup grounded in DuckDB standardized tables."""

    def __init__(self, db_manager: DuckDBManager) -> None:
        self._db_manager = db_manager

    def get_observed_snomed_codes(self) -> Dict[str, str]:
        """Return {snomed_code: description} currently present in DuckDB."""
        rows = self._db_manager.fetch_all(
            "SELECT DISTINCT snomed_code, description FROM conditions_standardized"
        )
        return {str(r[0]): str(r[1]) for r in rows}

    def get_observed_generics(self) -> set[str]:
        """Return set of generic medication names currently present in DuckDB."""
        rows = self._db_manager.fetch_all(
            "SELECT DISTINCT LOWER(generic_name) FROM medications_standardized"
        )
        return {str(r[0]) for r in rows}

    def get_observed_loinc_map(self) -> Dict[str, Tuple[str, Optional[str]]]:
        """Return {loinc_code: (description, unit)} currently present in DuckDB."""
        rows = self._db_manager.fetch_all(
            """
            SELECT loinc_code, ANY_VALUE(description), ANY_VALUE(unit)
            FROM observations_standardized
            WHERE numeric_value IS NOT NULL
            GROUP BY loinc_code
            """
        )
        return {str(r[0]): (str(r[1] or r[0]), str(r[2]) if r[2] else None) for r in rows}

    def build_catalog_summary(self, min_cell_size: int = 10) -> Dict[str, Any]:
        """Return auditable concept catalog with suppressed dataset counts."""
        cond_rows = self._db_manager.fetch_all(
            """
            SELECT snomed_code, description, COUNT(DISTINCT patient_pseudonym) AS pts
            FROM conditions_standardized
            GROUP BY snomed_code, description
            ORDER BY pts DESC
            LIMIT 20
            """
        )
        med_rows = self._db_manager.fetch_all(
            """
            SELECT generic_name, COUNT(DISTINCT patient_pseudonym) AS pts
            FROM medications_standardized
            GROUP BY generic_name
            ORDER BY pts DESC
            LIMIT 20
            """
        )
        obs_rows = self._db_manager.fetch_all(
            """
            SELECT loinc_code, ANY_VALUE(description), ANY_VALUE(unit), COUNT(DISTINCT patient_pseudonym) AS pts
            FROM observations_standardized
            WHERE numeric_value IS NOT NULL
            GROUP BY loinc_code
            ORDER BY pts DESC
            LIMIT 20
            """
        )

        def _fmt_pts(raw: int) -> str:
            return f"<{min_cell_size} (suppressed)" if 0 < raw < min_cell_size else f"{raw:,}"

        return {
            "coverage_disclaimer": ONTOLOGY_COVERAGE_DISCLAIMER,
            "conditions": [
                {
                    "snomed_code": str(r[0]),
                    "description": str(r[1]),
                    "patient_count_display": _fmt_pts(int(r[2])),
                }
                for r in cond_rows
            ],
            "medications": [
                {
                    "generic_name": str(r[0]),
                    "patient_count_display": _fmt_pts(int(r[1])),
                }
                for r in med_rows
            ],
            "observations": [
                {
                    "loinc_code": str(r[0]),
                    "description": str(r[1] or r[0]),
                    "unit": str(r[2]) if r[2] else None,
                    "patient_count_display": _fmt_pts(int(r[3])),
                }
                for r in obs_rows
            ],
        }
