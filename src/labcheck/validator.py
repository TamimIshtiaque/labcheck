"""YAML metadata validation against CSV structure and Pint units."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pint
import yaml

from labcheck.inspector import InspectionResult, inspect_csv

_UREG = pint.UnitRegistry()

REQUIRED_EXPERIMENT_FIELDS = ("name", "date", "description")
REQUIRED_INSTRUMENT_FIELDS = ("name", "calibration_date", "stated_uncertainty")
REQUIRED_COLUMN_FIELDS = ("unit", "description")


@dataclass(slots=True)
class ValidationIssue:
    """Single validation failure explaining what rule failed and why."""

    category: str  # "missing_metadata" or "invalid_metadata"
    field: str
    rule: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(slots=True)
class ValidationResult:
    """Result of validating a CSV dataset against its YAML metadata."""

    valid: bool
    csv_path: str
    metadata_path: str
    issues: list[ValidationIssue] = field(default_factory=list)
    validated_columns: list[str] = field(default_factory=list)
    metadata: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "csv_path": self.csv_path,
            "metadata_path": self.metadata_path,
            "issue_count": len(self.issues),
            "issues": [issue.to_dict() for issue in self.issues],
            "validated_columns": self.validated_columns,
        }


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _validate_iso_date(value: Any, field_name: str, issues: list[ValidationIssue]) -> None:
    if isinstance(value, (date, datetime)):
        return
    if not isinstance(value, str):
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=field_name,
                rule="valid_iso_date",
                message=f"Expected an ISO date string (YYYY-MM-DD), got {type(value).__name__}.",
            )
        )
        return
    try:
        date.fromisoformat(value.strip())
    except ValueError:
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=field_name,
                rule="valid_iso_date",
                message=f"Date '{value}' is not a valid ISO 8601 date (YYYY-MM-DD).",
            )
        )


def _validate_unit(unit_str: Any, field_name: str, issues: list[ValidationIssue]) -> None:
    if not isinstance(unit_str, str):
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=field_name,
                rule="valid_pint_unit",
                message=f"Unit must be a string, got {type(unit_str).__name__}.",
            )
        )
        return
    try:
        _UREG.Unit(unit_str.strip())
    except (pint.errors.PintError, ValueError, TypeError) as exc:
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=field_name,
                rule="valid_pint_unit",
                message=f"Invalid unit '{unit_str}': {exc}",
            )
        )


def _validate_uncertainty(value: Any, field_name: str, issues: list[ValidationIssue]) -> None:
    if isinstance(value, (int, float)):
        return
    if not isinstance(value, str):
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=field_name,
                rule="valid_uncertainty_format",
                message=f"Stated uncertainty must be a string or number, got {type(value).__name__}.",
            )
        )
        return
    try:
        _UREG.Quantity(value.strip())
    except (pint.errors.PintError, ValueError, TypeError) as exc:
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=field_name,
                rule="valid_uncertainty_format",
                message=f"Invalid uncertainty expression '{value}': {exc}",
            )
        )


def _check_required_section(
    metadata: dict[str, Any],
    section: str,
    required_fields: tuple[str, ...],
    issues: list[ValidationIssue],
) -> dict[str, Any] | None:
    if section not in metadata or metadata[section] is None:
        issues.append(
            ValidationIssue(
                category="missing_metadata",
                field=section,
                rule="required_section",
                message=f"Required metadata section '{section}' is missing.",
            )
        )
        return None

    section_data = metadata[section]
    if not isinstance(section_data, dict):
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field=section,
                rule="section_type",
                message=f"Metadata section '{section}' must be a YAML mapping.",
            )
        )
        return None

    for key in required_fields:
        full_field = f"{section}.{key}"
        if key not in section_data or _is_empty(section_data[key]):
            issues.append(
                ValidationIssue(
                    category="missing_metadata",
                    field=full_field,
                    rule="required_field",
                    message=f"Required metadata field '{full_field}' is missing or empty.",
                )
            )
    return section_data


def validate_dataset(
    csv_path: Path,
    metadata_path: Path,
    inspection: InspectionResult | None = None,
) -> ValidationResult:
    """Validate a CSV dataset against a YAML metadata file."""
    if not metadata_path.exists():
        raise FileNotFoundError(f"Metadata file not found: {metadata_path}")

    inspection_result = inspection or inspect_csv(csv_path)
    issues: list[ValidationIssue] = []

    try:
        raw_text = metadata_path.read_text(encoding="utf-8")
        loaded = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field="metadata_file",
                rule="valid_yaml",
                message=f"Malformed YAML syntax: {exc}",
            )
        )
        return ValidationResult(
            valid=False,
            csv_path=str(csv_path),
            metadata_path=str(metadata_path),
            issues=issues,
        )

    if loaded is None:
        issues.append(
            ValidationIssue(
                category="missing_metadata",
                field="metadata_file",
                rule="non_empty_yaml",
                message="Metadata YAML file is empty.",
            )
        )
        return ValidationResult(
            valid=False,
            csv_path=str(csv_path),
            metadata_path=str(metadata_path),
            issues=issues,
        )

    if not isinstance(loaded, dict):
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field="metadata_file",
                rule="yaml_mapping_root",
                message="Metadata YAML root must be a mapping (key-value pairs).",
            )
        )
        return ValidationResult(
            valid=False,
            csv_path=str(csv_path),
            metadata_path=str(metadata_path),
            issues=issues,
        )

    exp = _check_required_section(loaded, "experiment", REQUIRED_EXPERIMENT_FIELDS, issues)
    if exp and not _is_empty(exp.get("date")):
        _validate_iso_date(exp["date"], "experiment.date", issues)

    inst = _check_required_section(loaded, "instrument", REQUIRED_INSTRUMENT_FIELDS, issues)
    if inst:
        if not _is_empty(inst.get("calibration_date")):
            _validate_iso_date(inst["calibration_date"], "instrument.calibration_date", issues)
        if not _is_empty(inst.get("stated_uncertainty")):
            _validate_uncertainty(
                inst["stated_uncertainty"], "instrument.stated_uncertainty", issues
            )

    validated_columns: list[str] = []
    if "columns" not in loaded or loaded["columns"] is None:
        issues.append(
            ValidationIssue(
                category="missing_metadata",
                field="columns",
                rule="required_section",
                message="Required metadata section 'columns' is missing.",
            )
        )
    elif not isinstance(loaded["columns"], dict) or len(loaded["columns"]) == 0:
        issues.append(
            ValidationIssue(
                category="invalid_metadata",
                field="columns",
                rule="non_empty_mapping",
                message="Metadata 'columns' must be a non-empty mapping of column definitions.",
            )
        )
    else:
        csv_columns = set(inspection_result.column_names)
        for col_name, col_meta in loaded["columns"].items():
            col_field = f"columns.{col_name}"
            if col_name not in csv_columns:
                issues.append(
                    ValidationIssue(
                        category="invalid_metadata",
                        field=col_field,
                        rule="column_exists_in_csv",
                        message=(
                            f"Metadata declares column '{col_name}', which does not exist in CSV "
                            f"columns {inspection_result.column_names}."
                        ),
                    )
                )
            else:
                validated_columns.append(col_name)

            if not isinstance(col_meta, dict):
                issues.append(
                    ValidationIssue(
                        category="invalid_metadata",
                        field=col_field,
                        rule="column_mapping",
                        message=f"Column definition '{col_field}' must be a mapping.",
                    )
                )
                continue

            for req_key in REQUIRED_COLUMN_FIELDS:
                sub_field = f"{col_field}.{req_key}"
                if req_key not in col_meta or _is_empty(col_meta[req_key]):
                    issues.append(
                        ValidationIssue(
                            category="missing_metadata",
                            field=sub_field,
                            rule="required_field",
                            message=f"Required column metadata '{sub_field}' is missing or empty.",
                        )
                    )
            if not _is_empty(col_meta.get("unit")):
                _validate_unit(col_meta["unit"], f"{col_field}.unit", issues)

    return ValidationResult(
        valid=len(issues) == 0,
        csv_path=str(csv_path),
        metadata_path=str(metadata_path),
        issues=issues,
        validated_columns=validated_columns,
        metadata=loaded,
    )
