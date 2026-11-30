"""Command-line interface for LabCheck."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from labcheck import SCIENTIFIC_DISCLAIMER, __version__
from labcheck.inspector import CSVFormatError, inspect_csv
from labcheck.reporter import generate_reports
from labcheck.validator import validate_dataset


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="labcheck",
        description="Reproducibility and metadata validation CLI for experimental CSV datasets.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_cmd = subparsers.add_parser(
        "inspect", help="Inspect CSV columns, data types, missing values, and basic statistics."
    )
    inspect_cmd.add_argument("csv_path", type=Path, help="Path to the experimental CSV file.")
    inspect_cmd.add_argument("--json", action="store_true", help="Output inspection result as JSON.")

    validate_cmd = subparsers.add_parser(
        "validate", help="Validate a CSV dataset against an experiment YAML metadata file."
    )
    validate_cmd.add_argument("csv_path", type=Path, help="Path to the experimental CSV file.")
    validate_cmd.add_argument(
        "-m", "--metadata", type=Path, required=True, help="Path to the YAML metadata file."
    )
    validate_cmd.add_argument(
        "--json", action="store_true", help="Output validation result as JSON."
    )

    report_cmd = subparsers.add_parser(
        "report", help="Generate JSON and Markdown reproducibility reports."
    )
    report_cmd.add_argument("csv_path", type=Path, help="Path to the experimental CSV file.")
    report_cmd.add_argument(
        "-m", "--metadata", type=Path, default=None, help="Optional YAML metadata file."
    )
    report_cmd.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=None,
        help="Directory where JSON and Markdown reports will be written (defaults to CSV folder).",
    )

    return parser


def _cmd_inspect(csv_path: Path, as_json: bool) -> int:
    result = inspect_csv(csv_path)
    if as_json:
        print(json.dumps(result.to_dict(), indent=2))
        return 0

    print(f"File:    {result.file_path}")
    print(f"SHA-256: {result.sha256}")
    print(f"Rows:    {result.row_count} | Columns: {result.column_count}")
    print("-" * 72)
    for col in result.columns:
        stats_str = ", ".join(f"{k}={v}" for k, v in col.stats.items() if v is not None)
        print(
            f"{col.name} ({col.inferred_type}) | non_null={col.non_null_count}, "
            f"missing={col.missing_count}" + (f" | {stats_str}" if stats_str else "")
        )
    return 0


def _cmd_validate(csv_path: Path, metadata_path: Path, as_json: bool) -> int:
    result = validate_dataset(csv_path, metadata_path)
    if as_json:
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.valid else 1

    if result.valid:
        print("Validation PASSED.")
        print(f"Note: {SCIENTIFIC_DISCLAIMER}")
        return 0

    print(f"Validation FAILED with {len(result.issues)} issue(s):")
    for idx, issue in enumerate(result.issues, start=1):
        print(f"  {idx}. [{issue.category}] {issue.field} ({issue.rule}): {issue.message}")
    return 1


def _cmd_report(csv_path: Path, metadata_path: Path | None, output_dir: Path | None) -> int:
    json_path, md_path, payload = generate_reports(csv_path, metadata_path, output_dir)
    print(f"JSON report written to:     {json_path}")
    print(f"Markdown report written to: {md_path}")
    print(f"Original CSV SHA-256:       {payload['dataset']['sha256']}")
    print(f"Note: {SCIENTIFIC_DISCLAIMER}")
    validation = payload.get("validation")
    if validation is not None and not validation["valid"]:
        print(f"Validation status: FAILED ({validation['issue_count']} issue(s) recorded in report).")
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "inspect":
            return _cmd_inspect(args.csv_path, args.json)
        if args.command == "validate":
            return _cmd_validate(args.csv_path, args.metadata, args.json)
        if args.command == "report":
            return _cmd_report(args.csv_path, args.metadata, args.output_dir)
    except (FileNotFoundError, CSVFormatError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
