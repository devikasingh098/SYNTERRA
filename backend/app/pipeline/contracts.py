"""Schema contracts and directory preflight validation for clinical CSV ingestion."""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class CsvDatasetContract:
    """Expected contract for an input clinical CSV dataset."""

    dataset_name: str
    filename: str
    required_columns: Tuple[str, ...]
    description: str


SYNTHETIC_DATASET_CONTRACTS: Tuple[CsvDatasetContract, ...] = (
    CsvDatasetContract(
        dataset_name="patients",
        filename="patients.csv",
        required_columns=("Id", "BIRTHDATE", "GENDER"),
        description="Core demographic roster; raw identifiers are pseudonymized before persistence.",
    ),
    CsvDatasetContract(
        dataset_name="conditions",
        filename="conditions.csv",
        required_columns=("START", "PATIENT", "CODE", "DESCRIPTION"),
        description="Clinical diagnoses linked via referentially verified patient keys.",
    ),
    CsvDatasetContract(
        dataset_name="medications",
        filename="medications.csv",
        required_columns=("START", "PATIENT", "CODE", "DESCRIPTION"),
        description="Medication administrations normalized for substance and temporal validity.",
    ),
    CsvDatasetContract(
        dataset_name="observations",
        filename="observations.csv",
        required_columns=("DATE", "PATIENT", "CODE", "DESCRIPTION", "VALUE", "UNITS"),
        description="High-volume laboratory and vital measurements standardized via DuckDB.",
    ),
)


class InputDirectoryValidationError(ValueError):
    """Raised when a user-supplied input data directory fails preflight checks."""


def validate_input_directory(input_dir: str) -> Dict[str, Path]:
    """Validate an arbitrary input data folder for the four required CSV files.

    Does not assume any hardcoded dataset path. Raises InputDirectoryValidationError
    if the directory does not exist, is not a directory, or lacks required files.
    """
    if not input_dir or not input_dir.strip():
        raise InputDirectoryValidationError("Input directory path cannot be empty.")

    base_path = Path(input_dir).expanduser().resolve()
    if not base_path.exists():
        raise InputDirectoryValidationError(f"Input directory does not exist: {base_path}")
    if not base_path.is_dir():
        raise InputDirectoryValidationError(f"Input path is not a directory: {base_path}")

    resolved_files: Dict[str, Path] = {}
    missing_files: List[str] = []

    for contract in SYNTHETIC_DATASET_CONTRACTS:
        candidate = (base_path / contract.filename).resolve()
        if candidate.parent != base_path:
            raise InputDirectoryValidationError(
                f"Invalid file resolution outside input directory for {contract.filename}"
            )
        if not candidate.is_file():
            missing_files.append(contract.filename)
        else:
            resolved_files[contract.dataset_name] = candidate

    if missing_files:
        raise InputDirectoryValidationError(
            "Missing required clinical CSV files: " + ", ".join(missing_files)
        )

    return resolved_files
