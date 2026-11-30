"""CSV inspection and descriptive statistics without modifying source data."""

from __future__ import annotations

import csv
import math
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from labcheck.hashing import compute_sha256

_MISSING_TOKENS = {"", "na", "n/a", "nan", "null", "none"}


class CSVFormatError(Exception):
    """Raised when a CSV file is unreadable or structurally malformed."""


@dataclass(slots=True)
class ColumnSummary:
    """Summary metadata and descriptive statistics for a single CSV column."""

    name: str
    inferred_type: str
    total_rows: int
    non_null_count: int
    missing_count: int
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class InspectionResult:
    """Complete inspection report for an experimental CSV dataset."""

    file_path: str
    sha256: str
    row_count: int
    column_count: int
    columns: list[ColumnSummary]

    @property
    def column_names(self) -> list[str]:
        return [col.name for col in self.columns]

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "sha256": self.sha256,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "columns": [col.to_dict() for col in self.columns],
        }


def _is_missing(raw_value: str) -> bool:
    return raw_value.strip().lower() in _MISSING_TOKENS


def _is_int(value: str) -> bool:
    try:
        int(value)
        return True
    except ValueError:
        return False


def _is_finite_float(value: str) -> bool:
    try:
        parsed = float(value)
        return math.isfinite(parsed)
    except ValueError:
        return False


def _summarize_column(name: str, values: list[str], total_rows: int) -> ColumnSummary:
    non_empty = [v.strip() for v in values if not _is_missing(v)]
    non_null_count = len(non_empty)
    missing_count = total_rows - non_null_count

    if non_null_count == 0:
        return ColumnSummary(
            name=name,
            inferred_type="empty",
            total_rows=total_rows,
            non_null_count=0,
            missing_count=missing_count,
            stats={},
        )

    if all(_is_int(v) for v in non_empty):
        nums = [int(v) for v in non_empty]
        return ColumnSummary(
            name=name,
            inferred_type="integer",
            total_rows=total_rows,
            non_null_count=non_null_count,
            missing_count=missing_count,
            stats=_numeric_stats(nums),
        )

    if all(_is_finite_float(v) for v in non_empty):
        nums = [float(v) for v in non_empty]
        return ColumnSummary(
            name=name,
            inferred_type="float",
            total_rows=total_rows,
            non_null_count=non_null_count,
            missing_count=missing_count,
            stats=_numeric_stats(nums),
        )

    if all(v.lower() in {"true", "false"} for v in non_empty):
        return ColumnSummary(
            name=name,
            inferred_type="boolean",
            total_rows=total_rows,
            non_null_count=non_null_count,
            missing_count=missing_count,
            stats={"unique_count": len({v.lower() for v in non_empty})},
        )

    return ColumnSummary(
        name=name,
        inferred_type="string",
        total_rows=total_rows,
        non_null_count=non_null_count,
        missing_count=missing_count,
        stats={"unique_count": len(set(non_empty))},
    )


def _numeric_stats(values: list[int | float]) -> dict[str, float | None]:
    return {
        "min": float(min(values)),
        "max": float(max(values)),
        "mean": round(float(statistics.mean(values)), 6),
        "median": round(float(statistics.median(values)), 6),
        "std": round(float(statistics.stdev(values)), 6) if len(values) >= 2 else None,
    }


def inspect_csv(file_path: Path) -> InspectionResult:
    """Inspect a CSV file and return column types, missing counts, and statistics."""
    if not file_path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")
    if not file_path.is_file():
        raise CSVFormatError(f"Path is not a file: {file_path}")

    sha256 = compute_sha256(file_path)

    try:
        with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            try:
                header = next(reader)
            except StopIteration as exc:
                raise CSVFormatError("CSV file is empty and has no header row.") from exc

            if not header or any(col.strip() == "" for col in header):
                raise CSVFormatError("CSV header contains empty column names.")

            normalized_header = [col.strip() for col in header]
            if len(set(normalized_header)) != len(normalized_header):
                raise CSVFormatError("CSV header contains duplicate column names.")

            column_values: list[list[str]] = [[] for _ in normalized_header]
            row_count = 0

            for line_num, row in enumerate(reader, start=2):
                if len(row) != len(normalized_header):
                    raise CSVFormatError(
                        f"Malformed CSV at line {line_num}: expected {len(normalized_header)} "
                        f"columns, found {len(row)}."
                    )
                row_count += 1
                for idx, cell in enumerate(row):
                    column_values[idx].append(cell)
    except UnicodeDecodeError as exc:
        raise CSVFormatError(f"CSV file is not valid UTF-8 text: {exc}") from exc
    except csv.Error as exc:
        raise CSVFormatError(f"Malformed CSV syntax: {exc}") from exc

    columns = [
        _summarize_column(name, values, row_count)
        for name, values in zip(normalized_header, column_values, strict=True)
    ]

    return InspectionResult(
        file_path=str(file_path),
        sha256=sha256,
        row_count=row_count,
        column_count=len(normalized_header),
        columns=columns,
    )
