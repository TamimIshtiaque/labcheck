# LabCheck Reproducibility Report

- **Generated (UTC):** `2026-11-30T12:09:17.543579+00:00`
- **Tool:** `labcheck 0.1.0`

> **Important Scientific Notice:** Passing LabCheck validation confirms only structural, metadata, and unit consistency. It does NOT verify scientific validity, measurement accuracy, instrument calibration correctness, or experimental methodology.

## 1. Dataset Integrity & Overview

- **CSV File:** `d:\Focus\labcheck\examples\pipe_flow.csv`
- **SHA-256:** `439d01cde38b6a06e9d10c35240c86befc831d88ec85a2516e4a644cc5af48a4`
- **Rows:** 10
- **Columns:** 3

## 2. Experiment & Instrument Context

### Experiment
- **Name:** Pipe Flow Experiment
- **Date:** 2026-11-30
- **Description:** Pressure drop measurements

### Instrument
- **Name:** Differential Pressure Sensor
- **Calibration Date:** 2026-10-01
- **Stated Uncertainty:** 0.5 kPa

## 3. Column Inspection & Descriptive Statistics

| Column | Type | Non-Null | Missing | Min | Max | Mean | Median | Std Dev | Unique |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `time` | float | 10 | 0 | 0.0 | 9.0 | 4.5 | 4.5 | 3.02765 | - |
| `pressure` | float | 9 | 1 | 87.0 | 101.3 | 94.388889 | 94.9 | 5.023556 | - |
| `flow_rate` | float | 10 | 0 | 0.0 | 1.32 | 1.16 | 1.285 | 0.408085 | - |

## 4. Metadata Validation

**Status:** PASSED (structural, required-field, and unit checks passed)

Validated columns: `pressure`, `time`, `flow_rate`
