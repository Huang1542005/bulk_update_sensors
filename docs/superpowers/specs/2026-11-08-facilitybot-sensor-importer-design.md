# Technical Specification: Facilitybot Automatic Sensor Importer via Playwright

- **Date:** 2026-11-08
- **Status:** Approved / Ready for Implementation
- **Author:** Antigravity AI & Human Partner

---

## 1. Objective & Target Data Scope

### 1.1 Goal
Automate the creation of 51 new IoT sensors from an Excel spreadsheet (`sensors_data.xlsx`, sheet `05Nov26  `, rows highlighted in yellow) into Facilitybot MQTT Integrations (`https://app.facilitybot.co/integrations/mqtt_integrations?tab=sensors`) using Python and Playwright.

### 1.2 Data Source & Extraction Scope
- **File:** `sensors_data.xlsx`
- **Sheet:** `05Nov26  `
- **Filtered Rows:** Exactly 51 rows (Rows 344 to 394) with yellow cell fill (`#FFFF00` / `#FFFFFF00` / `#FFFFEB9C` / `#FFFFFFCC`).
- **Input Raw Format in Column C (`device_id (UPDATED)`):**
  - Contains `<MQTT_TOPIC>|<PARAMETER_NAME>` (e.g., `24E124445F512474|gpio_in_1` or `24E124445F512445|c_1`).
  - **MQTT Topic:** Extracted from the left side of `|` (e.g., `24E124445F512474`).
  - **Parameter Name:** Extracted from the right side of `|` (e.g., `gpio_in_1` or `c_1`).
  - **Strict Whitespace Policy:** Strip all leading/trailing whitespace. Never insert spaces.

---

## 2. Form Field Mapping on Facilitybot "New Sensor" Modal

| Field on Facilitybot Modal | Input Value | Action / Rule |
| :--- | :--- | :--- |
| **Sensor Name** (*) | `record.name.strip()` | Clear and type exact name from Column B (e.g. `SG-NEA-GeylangSerai-UC300-WaterLeak-Z4`) |
| **Sensor Labels (Optional)** | *(None)* | Leave untouched |
| **MQTT Topic** | `record.mqtt_topic` | Clear existing default topic, type exact `mqtt_topic` (e.g. `24E124445F512474`) |
| **Device ID** | *(None)* | **Leave completely empty** (do not fill) |
| **Decoder** | *(None)* | **Leave unselected / untouched** (confirmed: no decoder selection needed) |
| **Location Tags (Optional)** | *(None)* | Leave untouched |
| **Parameter 1 Name** | `record.parameter_name` | Clear and type exact `parameter_name` (e.g. `gpio_in_1` or `c_1`) |
| **Trigger Type** | `No Trigger` | Keep default |
| **Submit** | *(Button)* | Click orange `Submit` button to save sensor |

---

## 3. Technology Stack & Architectural Decisions (Ponytail Minimal Philosophy)

1. **Python 3.12 (Standard Library + Playwright)**:
   - **Excel Extractor (`extractor.py`):** Uses standard library `zipfile` and `xml.etree.ElementTree` to read `xl/styles.xml` and `xl/worksheets/sheet1.xml`. Zero external dependencies needed for Excel extraction.
   - **Browser Automation (`importer.py`):** Playwright Python (sync API) for clean, reliable browser interaction.
   - **Authentication Management (`auth_state.json`):** Interactive one-time login in headful browser. Re-uses saved session cookies for all automated runs.
   - **Audit Log (`import_results.csv`):** Standard library `csv` to record status (`timestamp, name, mqtt_topic, parameter_name, status, message`).

---

## 4. Module & Flow Specifications

### 4.1 `extractor.py`
Data record representation:
```python
@dataclass
class SensorRecord:
    row_index: int
    name: str              # e.g., "SG-NEA-GeylangSerai-UC300-WaterLeak-Z4"
    raw_device_str: str    # e.g., "24E124445F512474|gpio_in_1"
    mqtt_topic: str        # e.g., "24E124445F512474"
    parameter_name: str    # e.g., "gpio_in_1"
    device_type: str       # e.g., "Water Leak Reader"
    remark: str            # e.g., "DI/DO"
```
Functions:
- `get_yellow_fill_indices(styles_xml_root) -> set[int]`
- `extract_yellow_sensors(xlsx_path, sheet_name="05Nov26  ") -> list[SensorRecord]`

### 4.2 `importer.py`
Functions:
- `ensure_login(playwright, url) -> None`: Checks `auth_state.json`. If missing or invalid, launches headful Chromium, waits for user to sign in, saves `auth_state.json`.
- `import_single_sensor(page, record: SensorRecord) -> bool`:
  1. Click "+ New Sensor" / "Add Sensor".
  2. Wait for modal title "New Sensor" to be visible.
  3. Locate `Sensor Name` input -> fill `record.name`.
  4. Locate `MQTT Topic` input -> clear and fill `record.mqtt_topic`.
  5. Ensure `Device ID` input remains empty.
  6. Ensure `Decoder` remains unselected.
  7. Locate `Parameter 1 Name` input (under "Parameter 1") -> clear and fill `record.parameter_name`.
  8. Click `Submit` button.
  9. Wait for modal to close (or toast notification).
  10. Return True on success, catch timeout/error and return False with error details.
- `run_batch_import(records: list[SensorRecord], delay_sec: float = 1.0) -> None`:
  - Iterates over records, skips records already marked `SUCCESS` in `import_results.csv`.

### 4.3 `main.py` CLI
- `python main.py --preview`: Prints table of all 51 yellow sensors with their extracted fields.
- `python main.py --login`: Opens browser to log in and capture session.
- `python main.py --dry-run`: Opens browser, fills the first sensor modal, pauses for manual review without clicking Submit.
- `python main.py --run`: Executes batch import for all 51 sensors.

---

## 5. Verification & TDD Plan
1. **Unit Test (`tests/test_extractor.py`):**
   - Verify `sensors_data.xlsx` yields exactly 51 sensors.
   - Verify Row 344: `name='SG-NEA-GeylangSerai-UC300-WaterLeak-Z4'`, `mqtt_topic='24E124445F512474'`, `parameter_name='gpio_in_1'`.
   - Verify Row 350 (Modbus): `mqtt_topic='24E124445F512445'`, `parameter_name='c_1'`.
   - Verify Row 394 (Fire Panel): `mqtt_topic='24E124445F512470'`, `parameter_name='gpio_in_2'`.
   - Verify no leading/trailing spaces exist in any field.
2. **End-to-End Verification:**
   - Execute `--preview` to inspect output.
   - Execute `--login` to authenticate.
   - Execute `--dry-run` to visually verify form field filling in Playwright.
