# Facilitybot Automatic Sensor Importer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a robust, lightweight Python automation tool using Playwright to extract 51 yellow-highlighted IoT sensors from `sensors_data.xlsx` and automatically import them into Facilitybot (`https://app.facilitybot.co/integrations/mqtt_integrations?tab=sensors`).

**Architecture:** A 2-module Python system following the Ponytail minimal code principle: `extractor.py` uses pure Python standard library (`zipfile`, `xml.etree.ElementTree`) to parse Excel styles and rows with zero external dependencies; `importer.py` uses Playwright to reuse an authenticated session (`auth_state.json`) and fill the "New Sensor" modal sequentially with strict error handling and audit logging.

**Tech Stack:** Python 3.12 (standard library `zipfile`, `xml.etree.ElementTree`, `csv`, `unittest`), `playwright` (sync API).

**Spec:** `docs/superpowers/specs/2026-11-08-facilitybot-sensor-importer-design.md`

## Global Constraints

- **Strict Whitespace Rule:** All extracted fields (`name`, `mqtt_topic`, `parameter_name`) must be stripped of any leading/trailing whitespace; no whitespace may be inserted into topics or parameters.
- **Empty Fields Policy:** `Device ID`, `Decoder`, `Sensor Labels`, and `Location Tags` must remain unselected or completely empty on the Facilitybot form.
- **Target Scope:** Exactly the 51 yellow rows (Rows 344–394) from sheet `05Nov26  ` in `sensors_data.xlsx`.
- **Zero Third-Party Dependency for Excel:** Use Python standard library for Excel parsing to maintain zero external footprint beyond Playwright.
- **Audit Logging:** Every import attempt must append a row to `import_results.csv`.

## Review Focus

1. **Delimiter Missing / Malformed Raw String:** In `device_id (UPDATED)`, if a row lacks `|`, parser must raise a clear `ValueError` or fallback gracefully rather than corrupting topic or parameter.
2. **Modal Input Selector Drift:** If Facilitybot has multiple inputs or reordered inputs, selectors must anchor explicitly to field labels or placeholders (e.g. `label:has-text("Sensor Name") + input` or `input[placeholder*="Sensor Name"]`) rather than generic input indices.
3. **Existing Duplicate Sensor Alert:** If Facilitybot shows an error toast or duplicate sensor message, the tool must detect it, close the modal, log `ALREADY_EXISTS`, and continue without crashing.
4. **Network Timeout / Modal Hang:** If modal submission takes longer than 10 seconds, timeout safely, capture a screenshot to `logs/`, log `FAILED`, and proceed to next sensor.
5. **Resume Support:** If the script is stopped and rerun, sensors already marked `SUCCESS` in `import_results.csv` must be skipped.

---

### Task 1: Excel Yellow Sensor Extractor (`src/extractor.py`)

**Files:**
- Create: `src/__init__.py`
- Create: `src/extractor.py`
- Create: `tests/__init__.py`
- Create: `tests/test_extractor.py`

**Interfaces:**
- Produces:
  ```python
  @dataclass
  class SensorRecord:
      row_index: int
      name: str
      raw_device_str: str
      mqtt_topic: str
      parameter_name: str
      device_type: str
      remark: str

  def extract_yellow_sensors(xlsx_path: str, sheet_name: str = "05Nov26  ") -> list[SensorRecord]: ...
  ```

- [ ] **Step 1: Write the failing test in `tests/test_extractor.py`**

```python
import unittest
import os
from src.extractor import extract_yellow_sensors, SensorRecord

class TestExtractor(unittest.TestCase):
    def test_extract_51_yellow_sensors(self):
        xlsx_path = "sensors_data.xlsx"
        self.assertTrue(os.path.exists(xlsx_path), f"{xlsx_path} must exist")
        sensors = extract_yellow_sensors(xlsx_path)
        
        # Verify count
        self.assertEqual(len(sensors), 51)
        
        # Verify first row (Row 344)
        first = sensors[0]
        self.assertEqual(first.row_index, 344)
        self.assertEqual(first.name, "SG-NEA-GeylangSerai-UC300-WaterLeak-Z4")
        self.assertEqual(first.mqtt_topic, "24E124445F512474")
        self.assertEqual(first.parameter_name, "gpio_in_1")
        self.assertEqual(first.device_type, "Water Leak Reader")
        self.assertEqual(first.remark, "DI/DO")
        
        # Verify Modbus row (Row 350)
        modbus_sensor = next(s for s in sensors if s.row_index == 350)
        self.assertEqual(modbus_sensor.mqtt_topic, "24E124445F512445")
        self.assertEqual(modbus_sensor.parameter_name, "c_1")
        
        # Verify Fire Panel row (Row 394)
        last = sensors[-1]
        self.assertEqual(last.row_index, 394)
        self.assertEqual(last.name, "SG-NEA-East Coast Lagoon-UC300-FirePanel-FaultAlarm")
        self.assertEqual(last.mqtt_topic, "24E124445F512470")
        self.assertEqual(last.parameter_name, "gpio_in_2")
        
        # Verify strict whitespace rule for all records
        for s in sensors:
            self.assertEqual(s.name, s.name.strip())
            self.assertEqual(s.mqtt_topic, s.mqtt_topic.strip())
            self.assertEqual(s.parameter_name, s.parameter_name.strip())
            self.assertNotIn(" ", s.mqtt_topic)
            self.assertNotIn(" ", s.parameter_name)

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_extractor.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src'`

- [ ] **Step 3: Implement `src/extractor.py` using standard library `zipfile` & `xml.etree.ElementTree`**

Implement:
1. `_get_shared_strings(zip_ref) -> list[str]`
2. `_get_yellow_xf_ids(zip_ref) -> set[int]` (identifying yellow fill ids `#FFFF00`, `#FFFFCC`, `#FFEB9C`, `#FFF2CC` from `xl/styles.xml`)
3. `_parse_device_string(raw: str) -> tuple[str, str]` (splits on `|`, validates exactly 2 parts, strips whitespace)
4. `extract_yellow_sensors(xlsx_path: str, sheet_name: str = "05Nov26  ") -> list[SensorRecord]`

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_extractor.py -v`
Expected: `Ran 1 test in ... OK`

---

### Task 2: Data CLI Interface & Preview (`main.py`)

**Files:**
- Create: `main.py`
- Modify: `tests/test_extractor.py` (add preview CLI test)

**Interfaces:**
- Consumes: `extract_yellow_sensors` from `src.extractor`
- Produces: CLI commands:
  - `python main.py --preview`
  - `python main.py --login`
  - `python main.py --dry-run`
  - `python main.py --run`

- [ ] **Step 1: Write test for CLI argument parsing and preview output**

Add to `tests/test_extractor.py`:
```python
    def test_preview_output_format(self):
        import subprocess
        result = subprocess.run(["python", "main.py", "--preview"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Total yellow sensors found: 51", result.stdout)
        self.assertIn("SG-NEA-GeylangSerai-UC300-WaterLeak-Z4", result.stdout)
        self.assertIn("24E124445F512474", result.stdout)
        self.assertIn("gpio_in_1", result.stdout)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_extractor.py -v`
Expected: FAIL with `FileNotFoundError` or non-zero exit code because `main.py` does not exist yet.

- [ ] **Step 3: Implement `main.py` with argument parsing and `--preview`**

Implement `main.py` using `argparse`:
- If `--preview`: calls `extract_yellow_sensors("sensors_data.xlsx")`, prints formatted summary table with columns `[# | Row | Name | MQTT Topic | Parameter | Type | Remark]`.
- Prints total count verification.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_extractor.py -v`
Expected: `Ran 2 tests in ... OK`

---

### Task 3: Playwright Environment & Interactive Session Capture (`src/importer.py`)

**Files:**
- Create: `src/importer.py`
- Modify: `main.py` (hook `--login`)

**Interfaces:**
- Consumes: `playwright.sync_api`
- Produces:
  ```python
  def ensure_login(auth_file: str = "auth_state.json", url: str = "https://app.facilitybot.co/integrations/mqtt_integrations?tab=sensors") -> None: ...
  ```

- [ ] **Step 1: Install Playwright and Chromium browser**

Run unsandboxed: `pip install playwright`
Run: `playwright install chromium`
Verify: `python -c "import playwright; print('Playwright ready')"`

- [ ] **Step 2: Implement `ensure_login` in `src/importer.py`**

Logic:
1. Check if `auth_file` exists and contains valid cookies.
2. If missing or invalid, launch Chromium with `headless=False`.
3. Navigate to `https://app.facilitybot.co/integrations/mqtt_integrations?tab=sensors`.
4. Instruct user via terminal: *"Please log in on the browser. The script will automatically detect when you reach the Integrations page and save the session."*
5. Wait for URL to match `integrations/mqtt_integrations` or for page selector indicating authenticated state (e.g., `#sensors-tab` or page title).
6. Save context state via `context.storage_state(path=auth_file)`.
7. Print confirmation: *"Session successfully saved to auth_state.json"*.

- [ ] **Step 3: Hook `--login` flag in `main.py`**

Connect `main.py --login` to `ensure_login("auth_state.json")`.

- [ ] **Step 4: Manual smoke test of session capture**

Run: `python main.py --login` (verifying browser window launches).

---

### Task 4: Form Automation Routine & Dry-Run (`src/importer.py`)

**Files:**
- Modify: `src/importer.py`
- Modify: `main.py` (hook `--dry-run` and `--run`)

**Interfaces:**
- Consumes: `SensorRecord` from `src.extractor`
- Produces:
  ```python
  def import_sensor(page, record: SensorRecord, is_dry_run: bool = False) -> tuple[str, str]: ...
  def run_importer(records: list[SensorRecord], is_dry_run: bool = False) -> None: ...
  ```

- [ ] **Step 1: Write helper function for results audit logging in `src/importer.py`**

Implement `_log_result(record: SensorRecord, status: str, message: str, log_file: str = "import_results.csv") -> None`:
- Appends CSV row: `timestamp, row_index, name, mqtt_topic, parameter_name, status, message`.
- Creates header if file does not exist.
- Implements `get_completed_sensor_names(log_file: str = "import_results.csv") -> set[str]` to support resuming without re-importing already successful sensors.

- [ ] **Step 2: Implement modal filling and submission in `import_sensor`**

Form filling sequence:
1. Click `button:has-text("New Sensor")` (or button with icon `+ New Sensor`).
2. Wait for modal header `h2:has-text("New Sensor")` or `.modal:has-text("New Sensor")` (timeout 5s).
3. Find input `Sensor Name`: `input[placeholder*="Sensor Name"]` -> clear, `fill(record.name)`.
4. Find input `MQTT Topic`: `input[placeholder*="MQTT Topic"]` or input under `label:has-text("MQTT Topic")` -> clear, `fill(record.mqtt_topic)`.
5. Ensure `Device ID` input remains completely empty.
6. Ensure `Decoder` dropdown remains unselected.
7. Find input `Parameter Name`: `input[placeholder*="Parameter Name"]` or input in section `Parameter 1` -> clear, `fill(record.parameter_name)`.
8. Ensure `Trigger Type` is `No Trigger`.
9. If `is_dry_run`:
   - Pause 5 seconds for visual review or print verification message, click `Cancel` / close modal, return `("DRY_RUN", "Form filled successfully")`.
10. If not `is_dry_run`:
    - Click `button:has-text("Submit")`.
    - Wait for modal to disappear or toast notification (timeout 10s).
    - If success: return `("SUCCESS", "Sensor created successfully")`.
    - If error toast or alert appears: capture screenshot to `logs/`, return `("FAILED", error_text)`.

- [ ] **Step 3: Hook `--dry-run` and `--run` in `main.py`**

- Connect `--dry-run`: runs `import_sensor` on the 1st sensor with `is_dry_run=True`.
- Connect `--run`: iterates all 51 sensors, skipping already completed names, calling `import_sensor` with delay 1s between items.

- [ ] **Step 4: Execute `--dry-run` to visually confirm form interaction**

Run: `python main.py --dry-run`
Verify: Browser opens, navigates to sensors tab, clicks "New Sensor", fills all 4 fields correctly without touching Device ID or Decoder, verifies field values, and cleanly exits.

---

### Task 5: End-to-End Batch Import & Audit Verification

**Files:**
- Execute: `main.py --run`
- Verify: `import_results.csv`

- [ ] **Step 1: Execute full batch import**

Run: `python main.py --run`
Expected:
- Sequentially processes all 51 sensors.
- Displays terminal progress: `[1/51] SG-NEA-GeylangSerai-UC300-WaterLeak-Z4 ... SUCCESS`.
- Writes all outcomes to `import_results.csv`.

- [ ] **Step 2: Verify `import_results.csv` audit log**

Verify:
- 51 rows recorded.
- No failures or duplicates.
- All sensors visible on Facilitybot MQTT Integrations table.
