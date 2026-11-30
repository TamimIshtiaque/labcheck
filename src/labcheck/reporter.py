"""Reproducibility report generation in JSON and Markdown formats."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from labcheck import SCIENTIFIC_DISCLAIMER, __version__
from labcheck.inspector import InspectionResult, inspect_csv
from labcheck.validator import ValidationResult, validate_dataset


def build_report_payload(
    inspection: InspectionResult,
    validation: ValidationResult | None = None,
) -> dict[str, Any]:
    """Assemble the full reproducibility report dictionary."""
    return {
        "tool": {"name": "labcheck", "version": __version__},
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scientific_disclaimer": SCIENTIFIC_DISCLAIMER,
        "dataset": inspection.to_dict(),
        "validation": validation.to_dict() if validation is not None else None,
        "metadata_context": validation.metadata if validation is not None else None,
    }


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render a human-readable Markdown reproducibility report from a payload."""
    dataset = payload["dataset"]
    validation = payload.get("validation")
    metadata = payload.get("metadata_context") or {}

    lines: list[str] = [
        "# LabCheck Reproducibility Report",
        "",
        f"- **Generated (UTC):** `{payload['generated_at_utc']}`",
        f"- **Tool:** `{payload['tool']['name']} {payload['tool']['version']}`",
        "",
        "> **Important Scientific Notice:** " + payload["scientific_disclaimer"],
        "",
        "## 1. Dataset Integrity & Overview",
        "",
        f"- **CSV File:** `{dataset['file_path']}`",
        f"- **SHA-256:** `{dataset['sha256']}`",
        f"- **Rows:** {dataset['row_count']}",
        f"- **Columns:** {dataset['column_count']}",
        "",
    ]

    if metadata:
        exp = metadata.get("experiment") or {}
        inst = metadata.get("instrument") or {}
        lines.extend(
            [
                "## 2. Experiment & Instrument Context",
                "",
                "### Experiment",
                f"- **Name:** {exp.get('name', 'N/A')}",
                f"- **Date:** {exp.get('date', 'N/A')}",
                f"- **Description:** {exp.get('description', 'N/A')}",
                "",
                "### Instrument",
                f"- **Name:** {inst.get('name', 'N/A')}",
                f"- **Calibration Date:** {inst.get('calibration_date', 'N/A')}",
                f"- **Stated Uncertainty:** {inst.get('stated_uncertainty', 'N/A')}",
                "",
            ]
        )

    lines.extend(
        [
            "## 3. Column Inspection & Descriptive Statistics",
            "",
            "| Column | Type | Non-Null | Missing | Min | Max | Mean | Median | Std Dev | Unique |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for col in dataset["columns"]:
        stats = col.get("stats") or {}

        def _fmt(key: str) -> str:
            val = stats.get(key)
            return "-" if val is None else str(val)

        lines.append(
            f"| `{col['name']}` | {col['inferred_type']} | {col['non_null_count']} | "
            f"{col['missing_count']} | {_fmt('min')} | {_fmt('max')} | "
            f"{_fmt('mean')} | {_fmt('median')} | "
            f"{_fmt('std')} | {_fmt('unique_count')} |"
        )

    lines.extend(["", "## 4. Metadata Validation", ""])
    if validation is None:
        lines.append("No metadata file was provided for validation.")
    elif validation["valid"]:
        lines.append("**Status:** PASSED (structural, required-field, and unit checks passed)")
        lines.append("")
        lines.append(
            f"Validated columns: {', '.join(f'`{c}`' for c in validation['validated_columns'])}"
        )
    else:
        lines.append(f"**Status:** FAILED ({validation['issue_count']} issue(s) found)")
        lines.append("")
        for idx, issue in enumerate(validation["issues"], start=1):
            lines.append(
                f"{idx}. **[{issue['category']}]** `{issue['field']}` "
                f"(rule: `{issue['rule']}`): {issue['message']}"
            )

    lines.append("")
    return "\n".join(lines)


def generate_reports(
    csv_path: Path,
    metadata_path: Path | None = None,
    output_dir: Path | None = None,
) -> tuple[Path, Path, dict[str, Any]]:
    """Inspect, optionally validate, and write JSON and Markdown reports."""
    inspection = inspect_csv(csv_path)
    validation = (
        validate_dataset(csv_path, metadata_path, inspection=inspection)
        if metadata_path is not None
        else None
    )
    payload = build_report_payload(inspection, validation)

    target_dir = output_dir or csv_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = csv_path.stem

    json_path = target_dir / f"{stem}_report.json"
    md_path = target_dir / f"{stem}_report.md"

    json_path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown_report(payload), encoding="utf-8")

    return json_path, md_path, payload
