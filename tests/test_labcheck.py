"""Automated tests for LabCheck."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from labcheck import SCIENTIFIC_DISCLAIMER
from labcheck.cli import main
from labcheck.hashing import compute_sha256
from labcheck.inspector import CSVFormatError, inspect_csv
from labcheck.reporter import generate_reports
from labcheck.validator import validate_dataset

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"
SAMPLE_CSV = EXAMPLES_DIR / "pipe_flow.csv"
SAMPLE_META = EXAMPLES_DIR / "pipe_flow_metadata.yaml"


def test_inspect_sample_csv() -> None:
    result = inspect_csv(SAMPLE_CSV)
    assert result.row_count == 10
    assert result.column_count == 3
    assert result.column_names == ["time", "pressure", "flow_rate"]
    assert len(result.sha256) == 64

    pressure = next(c for c in result.columns if c.name == "pressure")
    assert pressure.inferred_type == "float"
    assert pressure.non_null_count == 9
    assert pressure.missing_count == 1
    assert pressure.stats["min"] == pytest.approx(87.0)
    assert pressure.stats["max"] == pytest.approx(101.3)


def test_inspect_mixed_column_types(tmp_path: Path) -> None:
    csv_file = tmp_path / "mixed.csv"
    csv_file.write_text(
        "id,flag,label,blank\n1,true,alpha,\n2,false,beta,\n",
        encoding="utf-8",
    )
    result = inspect_csv(csv_file)
    types = {c.name: c.inferred_type for c in result.columns}
    assert types == {
        "id": "integer",
        "flag": "boolean",
        "label": "string",
        "blank": "empty",
    }


@pytest.mark.parametrize(
    "content",
    [
        "",
        "a,,c\n1,2,3\n",
        "a,a\n1,2\n",
        "a,b\n1,2\n3\n",
    ],
)
def test_inspect_malformed_csv(tmp_path: Path, content: str) -> None:
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text(content, encoding="utf-8")
    with pytest.raises(CSVFormatError):
        inspect_csv(bad_csv)


def test_inspect_invalid_utf8_csv(tmp_path: Path) -> None:
    bad_csv = tmp_path / "binary.csv"
    bad_csv.write_bytes(b"\xff\xfe\x00\x00invalid")
    with pytest.raises(CSVFormatError):
        inspect_csv(bad_csv)


def test_validate_sample_passes() -> None:
    result = validate_dataset(SAMPLE_CSV, SAMPLE_META)
    assert result.valid is True
    assert result.issues == []
    assert set(result.validated_columns) == {"pressure", "time", "flow_rate"}


def test_validate_missing_metadata_distinguished(tmp_path: Path) -> None:
    meta = tmp_path / "missing.yaml"
    meta.write_text(
        """
experiment:
  name: "Test"
  date: "2026-11-30"
instrument:
  name: "Sensor"
columns:
  pressure:
    description: "Pressure"
""",
        encoding="utf-8",
    )
    result = validate_dataset(SAMPLE_CSV, meta)
    assert result.valid is False
    categories = {issue.field: issue.category for issue in result.issues}
    assert categories["experiment.description"] == "missing_metadata"
    assert categories["instrument.calibration_date"] == "missing_metadata"
    assert categories["instrument.stated_uncertainty"] == "missing_metadata"
    assert categories["columns.pressure.unit"] == "missing_metadata"


def test_validate_empty_yaml_is_missing_metadata(tmp_path: Path) -> None:
    meta = tmp_path / "empty.yaml"
    meta.write_text("", encoding="utf-8")
    result = validate_dataset(SAMPLE_CSV, meta)
    assert result.valid is False
    assert result.issues[0].category == "missing_metadata"


def test_validate_missing_columns_and_invalid_units(tmp_path: Path) -> None:
    meta = tmp_path / "invalid.yaml"
    meta.write_text(
        """
experiment:
  name: "Test"
  date: "2026-99-99"
  description: "Invalid test"
instrument:
  name: "Sensor"
  calibration_date: "2026-10-01"
  stated_uncertainty: "0.5 totally_fake_unit"
columns:
  nonexistent_col:
    unit: "not_a_real_unit_xyz"
    description: "Missing column with bad unit"
""",
        encoding="utf-8",
    )
    result = validate_dataset(SAMPLE_CSV, meta)
    assert result.valid is False
    rules = {(issue.field, issue.rule, issue.category) for issue in result.issues}
    assert ("experiment.date", "valid_iso_date", "invalid_metadata") in rules
    assert ("instrument.stated_uncertainty", "valid_uncertainty_format", "invalid_metadata") in rules
    assert ("columns.nonexistent_col", "column_exists_in_csv", "invalid_metadata") in rules
    assert ("columns.nonexistent_col.unit", "valid_pint_unit", "invalid_metadata") in rules


def test_validate_malformed_yaml(tmp_path: Path) -> None:
    meta = tmp_path / "malformed.yaml"
    meta.write_text("experiment:\n  name: [unclosed\n", encoding="utf-8")
    result = validate_dataset(SAMPLE_CSV, meta)
    assert result.valid is False
    assert result.issues[0].category == "invalid_metadata"
    assert result.issues[0].rule == "valid_yaml"


def test_reports_preserve_csv_and_include_hash_and_disclaimer(tmp_path: Path) -> None:
    csv_copy = tmp_path / "exp.csv"
    original_bytes = SAMPLE_CSV.read_bytes()
    csv_copy.write_bytes(original_bytes)
    expected_hash = compute_sha256(csv_copy)

    json_path, md_path, payload = generate_reports(csv_copy, SAMPLE_META, tmp_path / "out")

    # Original CSV must remain byte-for-byte identical
    assert csv_copy.read_bytes() == original_bytes

    assert json_path.exists()
    assert md_path.exists()
    assert payload["dataset"]["sha256"] == expected_hash
    assert payload["scientific_disclaimer"] == SCIENTIFIC_DISCLAIMER

    loaded_json = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded_json["validation"]["valid"] is True
    assert loaded_json["dataset"]["sha256"] == expected_hash

    md_text = md_path.read_text(encoding="utf-8")
    assert expected_hash in md_text
    assert SCIENTIFIC_DISCLAIMER in md_text
    assert "PASSED" in md_text


def test_markdown_report_renders_dash_for_none_std(tmp_path: Path) -> None:
    csv_file = tmp_path / "single.csv"
    csv_file.write_text("x\n42.0\n", encoding="utf-8")
    _, md_path, _ = generate_reports(csv_file, output_dir=tmp_path)
    md_text = md_path.read_text(encoding="utf-8")
    assert "| `x` | float | 1 | 0 | 42.0 | 42.0 | 42.0 | 42.0 | - | - |" in md_text


def test_cli_commands(tmp_path: Path) -> None:
    assert main(["inspect", str(SAMPLE_CSV)]) == 0
    assert main(["validate", str(SAMPLE_CSV), "-m", str(SAMPLE_META)]) == 0
    assert main(["report", str(SAMPLE_CSV), "-m", str(SAMPLE_META), "-o", str(tmp_path)]) == 0

    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("", encoding="utf-8")
    assert main(["inspect", str(bad_csv)]) == 2
