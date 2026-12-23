# Technical Specification: Data Validation & Two-File CSV Review Layer

- **Date:** 2026-11-10
- **Status:** Proposed / Pending Approval
- **Author:** Antigravity AI & Human Partner

---

## 1. Objective & Context

Add an explicit data validation and review layer (human-in-the-loop) between Excel data extraction and browser automation (Playwright).
Instead of passing extracted devices directly into Playwright, the pipeline validates every device, splits the data into two CSV files (`devices_valid.csv` and `devices_invalid.csv`), prompts the user for verification, and only executes Playwright using the verified valid devices.

---

## 2. Validation Rules

Each `MQTTDeviceRecord` extracted from Excel is validated against the following rules:

1. **MQTT Topic Validation**:
   - Must not be empty or whitespace.
   - Must contain only valid hexadecimal characters (0-9, A-F, a-f).
   - Standard length: exactly 16 hex characters (e.g., `24E124445F512474`).
2. **Device Name Validation**:
   - Must not be empty or whitespace.
3. **Parameters Validation**:
   - Must contain at least 1 parameter.
   - Parameter names must not be empty or contain invalid whitespace.
   - No duplicate parameters within the same device (e.g., cannot have `gpio_in_1` twice).
4. **Source Row Traceability**:
   - Must trace back to at least one source row index in Excel.

---

## 3. Two-File CSV Separation

### 3.1 `devices_valid.csv` ("Valid / Pass")
Contains all devices passing all validation rules.
- **Columns**: `device_name`, `mqtt_topic`, `parameters` (pipe-delimited, e.g., `gpio_in_1|gpio_in_2`), `device_type`, `remark`, `source_rows` (pipe-delimited).
- **Purpose**: Acts as the single source of truth for Playwright execution. Users may review or manually edit this file before confirming import.

### 3.2 `devices_invalid.csv` ("Invalid / Fail")
Contains any device failing one or more validation rules.
- **Columns**: `device_name`, `mqtt_topic`, `parameters`, `errors` (semicolon-separated list of failure reasons).
- **Purpose**: Immediate diagnostic report for the user to see what failed and why.

---

## 4. Execution Flow (Interactive Validation & Confirmation)

```mermaid
flowchart TD
    A["sensors_data.xlsx"] --> B["extract_grouped_devices()"]
    B --> C["validate_devices()"]
    C --> D["Write devices_valid.csv"]
    C --> E["Write devices_invalid.csv"]
    D --> F["Console Summary Report<br>(Valid count vs Invalid count)"]
    E --> F
    F --> G{"User Prompt:<br>'Proceed with automated import via Playwright? (y/n)'"}
    G -- "No (n)" --> H["Exit gracefully, user reviews CSVs"]
    G -- "Yes (y)" --> I["load_valid_devices('devices_valid.csv')"]
    I --> J["Playwright Import Execution<br>(Only valid devices)"]
    J --> K["import_results.csv"]
```

1. User runs `python main.py --run`.
2. Pipeline extracts grouped devices from Excel.
3. Pipeline validates all devices, writes `devices_valid.csv` and `devices_invalid.csv`.
4. Console displays a summary table:
   - Total extracted devices.
   - Valid devices count.
   - Invalid devices count (with detailed reasons if any).
5. User is prompted:
   `"Created 'devices_valid.csv' and 'devices_invalid.csv'. Have you inspected them and want to proceed with Playwright? (y/n): "`
6. If user enters `y` or `Y`:
   - Playwright loads devices directly from `devices_valid.csv` and starts automation.
7. If user enters anything else (`n`, `N`, or exits):
   - Script stops safely, allowing user to inspect or edit `devices_valid.csv`.
8. Also support standalone `python main.py --validate` flag to generate the CSVs without prompting to run Playwright.

---

## 5. Module Structure

- **`src/validator.py`**:
  - `validate_single_device(device: MQTTDeviceRecord) -> tuple[bool, list[str]]`
  - `split_devices(devices: list[MQTTDeviceRecord]) -> tuple[list[MQTTDeviceRecord], list[tuple[MQTTDeviceRecord, list[str]]]]`
  - `export_validation_csvs(valid_devices, invalid_devices, valid_path="devices_valid.csv", invalid_path="devices_invalid.csv") -> None`
  - `load_valid_devices(valid_path="devices_valid.csv") -> list[MQTTDeviceRecord]`
- **`main.py`**:
  - Integrate validation step into `--run` and add `--validate` CLI option.
- **`tests/test_validator.py`**:
  - Unit tests for validation rules, CSV export, and CSV loading.
