"""Reusable clinical normalization utilities for dates, medications, and HbA1c labs."""

from dataclasses import dataclass
from datetime import date, datetime
import re
from typing import Dict, Optional


# Verified RxNorm -> lowercase generic active ingredient mapping,
# verified directly against the 164 (CODE, DESCRIPTION) pairs observed in medications.csv.
VERIFIED_RXNORM_TO_GENERIC: Dict[str, str] = {
    "314076": "lisinopril",
    "314077": "lisinopril",
    "106892": "insulin human isophane / regular insulin human",
    "310798": "hydrochlorothiazide",
    "308136": "amlodipine",
    "197361": "amlodipine",
    "860975": "metformin",
    "205923": "epoetin alfa",
    "314231": "simvastatin",
    "312961": "simvastatin",
    "705129": "nitroglycerin",
    "855332": "warfarin",
    "197604": "digoxin",
    "897718": "verapamil",
    "309362": "clopidogrel",
    "2123111": "albuterol",
    "895994": "fluticasone propionate",
    "896209": "fluticasone propionate / salmeterol",
    "1736854": "cisplatin",
    "583214": "paclitaxel",
    "313782": "acetaminophen",
    "313820": "acetaminophen",
    "313988": "furosemide",
    "1719286": "furosemide",
    "1734340": "etoposide",
    "849574": "naproxen",
    "198014": "naproxen",
    "200033": "carvedilol",
    "562251": "amoxicillin / clavulanate",
    "308192": "amoxicillin",
    "308182": "amoxicillin",
    "310965": "ibuprofen",
    "198405": "ibuprofen",
    "979492": "losartan",
    "1804799": "alteplase",
    "1043400": "acetaminophen / dextromethorphan / doxylamine",
    "1362805": "calcium carbonate / cholecalciferol / vitamin k",
    "904419": "alendronic acid",
    "752899": "leuprolide",
    "1860480": "docetaxel",
    "1049221": "acetaminophen / oxycodone",
    "1049635": "acetaminophen / oxycodone",
    "856987": "acetaminophen / hydrocodone",
    "857005": "acetaminophen / hydrocodone",
    "856980": "acetaminophen / hydrocodone",
    "1860154": "oxycodone",
    "834102": "penicillin v",
    "834061": "penicillin v",
    "105078": "penicillin g",
    "1656354": "sacubitril / valsartan",
    "861467": "meperidine",
    "310436": "galantamine",
    "2001499": "vitamin b12",
    "310325": "ferrous sulfate",
    "757594": "norethindrone",
    "748962": "norethindrone",
    "831533": "norethindrone",
    "833036": "captopril",
    "243670": "aspirin",
    "1736776": "oxaliplatin",
    "1803932": "leucovorin",
    "1000126": "medroxyprogesterone",
    "389221": "etonogestrel",
    "978950": "dienogest / estradiol",
    "198031": "nicotine",
    "748856": "drospirenone / ethinyl estradiol",
    "259255": "atorvastatin",
    "748879": "ethinyl estradiol / levonorgestrel",
    "749762": "ethinyl estradiol / levonorgestrel",
    "751905": "ethinyl estradiol / norgestimate",
    "749785": "ethinyl estradiol / norgestimate",
    "807283": "levonorgestrel",
    "1605257": "levonorgestrel",
    "1856546": "levonorgestrel",
    "1366343": "levonorgestrel",
    "1100184": "donepezil",
    "997223": "donepezil",
    "1094107": "phenazopyridine",
    "311989": "nitrofurantoin",
    "311995": "nitrofurantoin",
    "106258": "hydrocortisone",
    "1870230": "epinephrine",
    "1660014": "epinephrine",
    "235389": "mestranol / norethynodrel",
    "1367439": "ethinyl estradiol / etonogestrel",
    "865098": "insulin lispro",
    "1049630": "diphenhydramine",
    "1732186": "epirubicin",
    "1599803": "donepezil / memantine",
    "996740": "memantine",
    "834357": "amiodarone",
    "308971": "carbamazepine",
    "197591": "diazepam",
    "309845": "diazepam",
    "897122": "liraglutide",
    "204892": "clonazepam",
    "312938": "sertraline",
    "966222": "levothyroxine",
    "1734919": "cyclophosphamide",
    "313185": "tacrine",
    "197319": "allopurinol",
    "1534809": "ethinyl estradiol / norelgestromin",
    "477045": "chlorpheniramine",
    "1363309": "chlorpheniramine",
    "309097": "cefuroxime",
    "1790099": "doxorubicin",
    "483438": "pregabalin",
    "749882": "mestranol / norethindrone",
    "310385": "fluoxetine",
    "665078": "loratadine",
    "311372": "loratadine",
    "198240": "tamoxifen",
    "596926": "duloxetine",
    "997488": "fexofenadine",
    "997501": "fexofenadine",
    "197378": "astemizole",
    "833135": "milnacipran",
    "1740467": "ondansetron",
    "241834": "cyclosporine",
    "197541": "colchicine",
    "312617": "prednisone",
    "312615": "prednisone",
    "1946840": "abemaciclib",
    "1732136": "morphine",
    "1659263": "heparin",
    "1659149": "piperacillin / tazobactam",
    "313002": "sodium chloride",
    "1808217": "propofol",
    "1234995": "rocuronium",
    "311700": "midazolam",
    "2119714": "hyaluronidase / trastuzumab",
    "1114085": "zoledronic acid",
    "542347": "isoflurane",
    "141918": "terfenadine",
    "1359133": "ethinyl estradiol / norethindrone",
    "105585": "methotrexate",
    "1650142": "doxycycline",
    "1652673": "doxycycline",
    "727762": "fulvestrant",
    "1729584": "remifentanil",
    "309043": "cefaclor",
    "309045": "cefaclor",
    "1873983": "ribociclib",
    "789980": "ampicillin",
    "1601380": "palbociclib",
    "200064": "letrozole",
    "1014678": "cetirizine",
    "1014676": "cetirizine",
    "310261": "exemestane",
    "562366": "desflurane",
    "1809104": "sufentanil",
    "608139": "atomoxetine",
    "1091392": "methylphenidate",
    "1723208": "alfentanil",
    "1665227": "ciprofloxacin",
    "1373463": "canagliflozin",
    "1940648": "neratinib",
    "205532": "dornase alfa",
    "198767": "pancreatin",
    "1735006": "fentanyl",
    "1190795": "atropine",
}

_DOSE_SUFFIX_RE = re.compile(
    r"\b(\d+(\.\d+)?\s*(mg|mcg|ug|g|ml|l|hr|hours|unit|units|unt|iu|meq|%|actuat)|"
    r"oral|tablet|capsule|extended|release|injectable|solution|suspension|"
    r"chewable|delayed|prefilled|syringe|pen|injector|cartridge|metered|dose|"
    r"inhaler|hydrochloride|sodium|potassium|tartrate|succinate|fumarate|maleate|"
    r"mesylate|acetate|calcium|besylate|hcl|24 hr|12 hr|pack|kit)\b",
    re.IGNORECASE,
)

HBA1C_LOINC_CODE = "4548-4"
MIN_CLINICAL_YEAR = 1900


@dataclass(frozen=True)
class DateNormalizationResult:
    """Normalized calendar date or rejection reason."""

    normalized_date: Optional[date]
    rejected_reason: Optional[str]


@dataclass(frozen=True)
class MedicationNormalizationResult:
    """Normalized medication generic name and provenance."""

    generic_name: str
    status: str  # verified_rxnorm | description_normalized | unmapped_raw


@dataclass(frozen=True)
class HbA1cNormalizationResult:
    """Normalized HbA1c percentage value or quarantine reason."""

    percentage_value: Optional[float]
    normalized_unit: Optional[str]
    status: str  # direct_percent | converted_ifcc_mmol_mol | rejected
    rejected_reason: Optional[str]


def normalize_clinical_date(
    raw_value: Optional[str],
    *,
    allow_empty: bool = False,
    reference_today: Optional[date] = None,
) -> DateNormalizationResult:
    """Normalize a date or ISO timestamp string to a calendar date.

    Preserves calendar-date semantics as written without timezone shifting.
    Rejects unparseable strings and impossible dates (< 1900 or > reference_today).
    """
    if raw_value is None or not str(raw_value).strip():
        if allow_empty:
            return DateNormalizationResult(normalized_date=None, rejected_reason=None)
        return DateNormalizationResult(normalized_date=None, rejected_reason="MISSING_DATE")

    text = str(raw_value).strip()
    today = reference_today or date.today()

    parsed: Optional[date] = None
    iso_prefix_match = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$", text)
    if iso_prefix_match:
        try:
            year, month, day = (
                int(iso_prefix_match.group(1)),
                int(iso_prefix_match.group(2)),
                int(iso_prefix_match.group(3)),
            )
            parsed = date(year, month, day)
        except ValueError:
            return DateNormalizationResult(normalized_date=None, rejected_reason="IMPOSSIBLE_DATE")
    else:
        for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%d-%m-%Y"):
            try:
                parsed = datetime.strptime(text, fmt).date()
                break
            except ValueError:
                continue

    if parsed is None:
        return DateNormalizationResult(normalized_date=None, rejected_reason="INVALID_DATE_FORMAT")

    if parsed.year < MIN_CLINICAL_YEAR or parsed > today:
        return DateNormalizationResult(normalized_date=None, rejected_reason="IMPOSSIBLE_DATE")

    return DateNormalizationResult(normalized_date=parsed, rejected_reason=None)


def normalize_medication_name(
    rxnorm_code: Optional[str],
    description: Optional[str],
) -> MedicationNormalizationResult:
    """Normalize a medication record to a generic name using verified RxNorm mappings first."""
    code_clean = (rxnorm_code or "").strip()
    if code_clean and code_clean in VERIFIED_RXNORM_TO_GENERIC:
        return MedicationNormalizationResult(
            generic_name=VERIFIED_RXNORM_TO_GENERIC[code_clean],
            status="verified_rxnorm",
        )

    desc_clean = (description or "").strip()
    if not desc_clean:
        return MedicationNormalizationResult(
            generic_name="unknown_medication",
            status="unmapped_raw",
        )

    without_brand = re.sub(r"\[[^\]]+\]", " ", desc_clean)
    cleaned = _DOSE_SUFFIX_RE.sub(" ", without_brand)
    cleaned = re.sub(r"[^a-zA-Z\s/-]", " ", cleaned)
    tokens = [tok.lower() for tok in cleaned.split() if len(tok) > 1]

    if tokens:
        candidate = " ".join(tokens[:2])
        return MedicationNormalizationResult(
            generic_name=candidate,
            status="description_normalized",
        )

    return MedicationNormalizationResult(
        generic_name=desc_clean.lower(),
        status="unmapped_raw",
    )


def normalize_hba1c_observation(
    raw_value: Optional[str],
    raw_unit: Optional[str],
) -> HbA1cNormalizationResult:
    """Normalize HbA1c (LOINC 4548-4) values into NGSP percentage (%).

    Supported units:
    - '%', 'percent', 'pct' -> direct value
    - 'mmol/mol' (IFCC) -> NGSP (%) = 0.09148 * mmol/mol + 2.152
    Unsupported units and out-of-range values are rejected for quarantine.
    """
    if raw_value is None or not str(raw_value).strip():
        return HbA1cNormalizationResult(
            percentage_value=None,
            normalized_unit=None,
            status="rejected",
            rejected_reason="MISSING_HBA1C_VALUE",
        )

    try:
        numeric = float(str(raw_value).strip())
    except ValueError:
        return HbA1cNormalizationResult(
            percentage_value=None,
            normalized_unit=None,
            status="rejected",
            rejected_reason="NON_NUMERIC_HBA1C_VALUE",
        )

    unit_norm = (raw_unit or "").strip().lower()
    if unit_norm in {"%", "percent", "pct"}:
        pct = round(numeric, 2)
        status = "direct_percent"
    elif unit_norm in {"mmol/mol", "mmol / mol"}:
        pct = round(0.09148 * numeric + 2.152, 2)
        status = "converted_ifcc_mmol_mol"
    else:
        return HbA1cNormalizationResult(
            percentage_value=None,
            normalized_unit=None,
            status="rejected",
            rejected_reason="UNSUPPORTED_HBA1C_UNIT",
        )

    if not (2.0 <= pct <= 25.0):
        return HbA1cNormalizationResult(
            percentage_value=None,
            normalized_unit=None,
            status="rejected",
            rejected_reason="IMPLAUSIBLE_HBA1C_VALUE",
        )

    return HbA1cNormalizationResult(
        percentage_value=pct,
        normalized_unit="%",
        status=status,
        rejected_reason=None,
    )
