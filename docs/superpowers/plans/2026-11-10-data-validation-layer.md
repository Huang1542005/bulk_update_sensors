# Data Validation & Two-File CSV Review Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a data validation layer that validates extracted devices from Excel, exports valid and invalid devices into `devices_valid.csv` and `devices_invalid.csv`, prompts the user for review in `main.py --run`, and loads only verified valid devices into Playwright.

**Architecture:** A new pure-Python validator module `src/validator.py` handles validation rules, CSV serialization/deserialization, and splitting. `main.py` coordinates between extraction, validation, interactive user confirmation, and browser automation.

**Tech Stack:** Python 3.12, standard library `csv`, `re`, `unittest`, Playwright (existing).

**Spec:** [docs/superpowers/specs/2026-11-10-data-validation-layer-design.md](file:///d:/dh%20fpt/automatic_input_sensors/docs/superpowers/specs/2026-11-10-data-validation-layer-design.md)

## Global Constraints

- Zero external dependencies for validator (use standard library `csv`, `re`, `pathlib`).
- Strictly adhere to Ponytail minimal implementation: no unneeded abstractions or wrappers.
- `devices_valid.csv` must be readable and writable as a standard CSV with pipe-delimited parameters (`gpio_in_1|gpio_in_2`).
- Backward compatibility: `--preview`, `--login`, `--dry-run` continue working as before.

## Review Focus

- Empty or whitespace-only MQTT topic -> caught as invalid with message "MQTT Topic is empty".
- Non-hexadecimal or wrong-length MQTT topic -> caught as invalid with message "MQTT Topic must be 16 hex characters".
- Duplicate parameter names inside the same device -> caught as invalid with message "Duplicate parameter names: ...".
- Empty parameter list or parameter containing only whitespace -> caught as invalid with message "Parameters list is empty or invalid".
- User inputs 'n' or enters EOF on confirmation prompt -> gracefully aborts without launching Playwright.

---

### Task 1: Validation Rules & Device Splitting in `src/validator.py`

**Files:**
- Create: `src/validator.py`
- Test: `tests/test_validator.py`

**Interfaces:**
- Consumes: `MQTTDeviceRecord` from `src/extractor.py`
- Produces:
  - `validate_single_device(device: MQTTDeviceRecord) -> tuple[bool, list[str]]`
  - `split_devices(devices: list[MQTTDeviceRecord]) -> tuple[list[MQTTDeviceRecord], list[tuple[MQTTDeviceRecord, list[str]]]]`

- [ ] **Step 1: Write failing tests for validation rules**

Create `tests/test_validator.py` testing:
- Valid device passes validation.
- Invalid topic (too short, non-hex, empty) fails.
- Empty device name fails.
- Duplicate parameters (`['gpio_in_1', 'gpio_in_1']`) fails.
- `split_devices` correctly groups into valid and invalid lists.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_validator.py`
Expected: FAIL (module `src.validator` does not exist).

- [ ] **Step 3: Implement `validate_single_device` and `split_devices` in `src/validator.py`**

Implement regex check `^[0-9A-Fa-f]{16}$` for topic, name check, duplicate detection via `set()` comparison, and `split_devices` loop.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_validator.py`
Expected: PASS.

---

### Task 2: CSV Export and Import in `src/validator.py`

**Files:**
- Modify: `src/validator.py`
- Modify: `tests/test_validator.py`

**Interfaces:**
- Produces:
  - `export_validation_csvs(valid_devices: list[MQTTDeviceRecord], invalid_devices: list[tuple[MQTTDeviceRecord, list[str]]], valid_path: str = "devices_valid.csv", invalid_path: str = "devices_invalid.csv") -> None`
  - `load_valid_devices(valid_path: str = "devices_valid.csv") -> list[MQTTDeviceRecord]`

- [ ] **Step 1: Write failing tests for CSV export and round-trip load**

Add tests in `tests/test_validator.py`:
- `test_export_and_load_valid_devices`: exports 2 devices, loads them back, asserts equal fields and parameters.
- `test_export_invalid_devices`: exports invalid device with errors, asserts CSV contains error column.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_validator.py`
Expected: FAIL (`export_validation_csvs` not defined).

- [ ] **Step 3: Implement `export_validation_csvs` and `load_valid_devices` in `src/validator.py`**

Use standard `csv.writer` and `csv.DictReader` with pipe-joined parameters and source rows.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_validator.py`
Expected: PASS.

---

### Task 3: Integration into `main.py` CLI & Interactive Prompt

**Files:**
- Modify: `main.py`
- Test: `python -m unittest discover tests`

**Interfaces:**
- Consumes: `extract_grouped_devices`, `split_devices`, `export_validation_csvs`, `load_valid_devices`, `run_importer`

- [ ] **Step 1: Update `main.py` to add `--validate` flag and interactive validation in `--run`**

- In `main.py`:
  - Add argument `--validate`: runs extraction -> validation -> export CSVs -> prints formatted table -> exits.
  - In `args.run`:
    1. Extract grouped devices from Excel.
    2. Run `split_devices` and `export_validation_csvs`.
    3. Print validation summary.
    4. If no valid devices exist, inform user and exit.
    5. Prompt user:
       ```
       Validation results exported:
         - Valid:   devices_valid.csv (X devices)
         - Invalid: devices_invalid.csv (Y devices)
       You can inspect/edit devices_valid.csv.
       Proceed with automated import via Playwright? (y/n): 
       ```
    6. If input in `('y', 'Y', 'yes')`:
       - Load devices from `devices_valid.csv`.
       - Execute `run_importer(devices, is_dry_run=False)`.
    7. Otherwise:
       - Print `"[ABORT] Process aborted. Please inspect the CSV files before re-running."`

- [ ] **Step 2: Run unit tests to verify no regressions**

Run: `python -m unittest discover tests`
Expected: PASS.

- [ ] **Step 3: Verify with `python main.py --validate` and `python main.py --preview`**

Run: `python main.py --validate`
Verify that `devices_valid.csv` and `devices_invalid.csv` are properly generated and inspect their content.
