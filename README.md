# LabCheck

LabCheck is an open-source Python CLI tool for **reproducibility and metadata validation** of experimental laboratory CSV datasets.

It helps students, researchers, and laboratory assistants preserve experimental context alongside measurement data without altering the original raw measurements.

## Features

- **Inspect (`labcheck inspect`)**: Reads a CSV file and reports column names, inferred data types (`integer`, `float`, `boolean`, `string`, `empty`), missing value counts, and basic descriptive statistics (`min`, `max`, `mean`, `median`, `std`, or `unique_count`).
- **Validate (`labcheck validate`)**: Validates a CSV dataset against a YAML metadata file using `PyYAML` and `Pint`:
  - Verifies required `experiment`, `instrument`, and `columns` metadata fields.
  - Clearly distinguishes **missing metadata** (`missing_metadata`) from **invalid metadata** (`invalid_metadata`).
  - Confirms that columns declared in metadata exist in the CSV.
  - Validates physical units (e.g., `kPa`, `s`, `L/min`) and stated uncertainty expressions using `Pint`.
- **Report (`labcheck report`)**: Generates structured **JSON** (`<stem>_report.json`) and readable **Markdown** (`<stem>_report.md`) reproducibility reports containing:
  - The original CSV file's **SHA-256** cryptographic hash.
  - Column inspection and descriptive statistics.
  - Validation status and detailed explanations for every failed rule.
  - An explicit scientific validity disclaimer.

## Scientific Limitations & Guarantees

- **Read-only on raw data**: LabCheck never modifies, cleans, replaces, or deletes measurements in the original CSV.
- **No outlier judgment**: Statistical summaries are purely descriptive; LabCheck never interprets outliers as measurement errors.
- **No fabricated context**: LabCheck never invents calibration dates, instrument uncertainties, or missing metadata.
- **Not a scientific validity proof**: Passing validation only confirms structural, metadata, and unit consistency. It does **not** prove that an experiment or dataset is scientifically valid.

## Installation

Requires **Python 3.11+**.

```bash
git clone https://github.com/<your-username>/labcheck.git
cd labcheck
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

pip install -e ".[dev]"
```

## Usage

### 1. Inspect a CSV dataset

```bash
labcheck inspect examples/pipe_flow.csv
labcheck inspect examples/pipe_flow.csv --json
```

### 2. Validate CSV against YAML metadata

```bash
labcheck validate examples/pipe_flow.csv --metadata examples/pipe_flow_metadata.yaml
```

### 3. Generate JSON and Markdown reproducibility reports

```bash
labcheck report examples/pipe_flow.csv --metadata examples/pipe_flow_metadata.yaml --output-dir examples/
```

## Metadata Format

```yaml
experiment:
  name: "Pipe Flow Experiment"
  date: "2026-11-30"
  description: "Pressure drop measurements"

instrument:
  name: "Differential Pressure Sensor"
  calibration_date: "2026-10-01"
  stated_uncertainty: "0.5 kPa"

columns:
  pressure:
    unit: "kPa"
    description: "Measured pressure"
  time:
    unit: "s"
    description: "Elapsed time"
```

## Running Tests

```bash
pytest
```

## License

MIT License. See [LICENSE](LICENSE).
