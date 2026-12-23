# Technical Specification: Facilitybot Sensor Parameter (H2S) Auditor & Updater

- **Date:** 2026-11-20
- **Status:** Approved
- **Author:** Antigravity AI & Human Partner

---

## 1. Objective & Scope

### 1.1 Goal
Automate the auditing and updating of all 51 sensors in Facilitybot MQTT Integrations (`FACILITYBOT_URL` from `.env`). The tool will:
1. Navigate across all paginated pages (10 sensors/page, total 51 sensors across 6 pages).
2. For each sensor, open its Edit drawer.
3. Check whether the parameter `h2s` (case-insensitive) already exists.
4. If `h2s` exists: skip (pass) and close drawer.
5. If `h2s` is missing: click `+ Add Parameter`, fill `h2s` in the new Parameter Name field (keeping Trigger Type as `No Trigger`), and save.
6. Record audit results to `audit_h2s_results.csv`.

---

## 2. UI Elements & Form Interaction Specification

Based on verified UI snapshots:
1. **Sensors Table**:
   - Table displaying columns: `Sensor Name`, `Topic`, `Location Tags`, `No. of Data Points`, `Last Data Received At`, `No. of Triggers`.
   - Each row has a sensor name link/button that opens the right-hand Edit Drawer.
   - Pagination: Showing 1-10 of 51 entries. Numbered page buttons (`1`, `2`, `3`, `4`, `5`, `6`) and `Next` / `Previous` buttons.
2. **Edit Drawer**:
   - Title: `<Sensor Name> > Edit`.
   - Existing parameters: `Parameter 1`, `Parameter 2`, etc., each having a `Parameter Name` input.
   - Action buttons:
     - `Cancel` (`button:has-text('Cancel')`)
     - `+ Add Parameter` (`button:has-text('Add Parameter')`)
     - `Save` (`button:has-text('Save')`) - Note: In Edit mode, the button is named `Save`, not `Submit`.
3. **Parameter Insertion**:
   - Text input: `Parameter Name`.
   - Value: `h2s`.
   - Trigger Type: Keep default `No Trigger`.

---

## 3. Operational Modes

1. **Dry-run (`--update-h2s --dry-run`)**:
   - Inspects live table.
   - Opens drawer, reads parameters.
   - If `h2s` is missing, clicks `+ Add Parameter`, fills `h2s`, pauses 3 seconds for visual verification, then clicks `Cancel` without saving.
   - Audits all sensors or stops after a sample, logging results as `DRY_RUN`.
2. **Live Run (`--update-h2s --run`)**:
   - Processes all 51 sensors across all 6 pages.
   - Clicks `Save` on any sensor missing `h2s`.
   - Logs status to `audit_h2s_results.csv`.

---

## 4. Architectural Rules (Ponytail Full Mode)

- Smallest complete implementation.
- Reuse `_launch_browser` and `load_config` from `src/importer.py`.
- Dedicated module `src/updater.py` with pure logic separable for unit testing.
