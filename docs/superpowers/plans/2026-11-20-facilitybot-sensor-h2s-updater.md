# Facilitybot Sensor Parameter (H2S) Updater Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an automated Playwright tool to scan all 51 sensors in Facilitybot across 6 pages, check for parameter `h2s`, and add/save it if missing.

**Architecture:** A standalone module `src/updater.py` leveraging Playwright for UI interaction, integrated into `main.py` via CLI flags `--update-h2s` (`--dry-run` and `--run`). Results logged to `audit_h2s_results.csv`.

**Tech Stack:** Python 3.12, Playwright (sync API), unittest.

**Spec:** `docs/superpowers/specs/2026-11-20-facilitybot-sensor-h2s-updater-design.md`

## Global Constraints

- Must reuse `_launch_browser` and `load_config` from `src/importer.py`.
- Parameter check must be case-insensitive (`h2s.lower()`).
- In edit drawer, the save button is `button:has-text('Save')`.
- Dry-run mode must never click `Save` (must click `Cancel`).
- Output log file: `audit_h2s_results.csv`.

## Review Focus

- Handling sensors where `h2s` already exists without duplicate additions.
- Drawer opening and closing reliability without leaving lingering modals.
- Table pagination across 6 pages (51 sensors).
- Error handling on unexpected network lag or modal timeouts.

---

### Task 1: Core Logic & Log Helper (`src/updater.py` + tests)

**Files:**
- Create: `src/updater.py`
- Create: `tests/test_updater.py`

- [x] Write failing unit tests for `is_h2s_present(parameters)` and `_log_audit_result()`.
- [x] Implement `is_h2s_present` and `_log_audit_result` in `src/updater.py`.
- [x] Run unit tests and confirm pass.

### Task 2: Playwright Drawer Inspection & Update Logic (`src/updater.py`)

**Files:**
- Modify: `src/updater.py`
- Modify: `tests/test_updater.py`

- [x] Implement `process_sensor_drawer(page, sensor_name: str, is_dry_run: bool = False, target_param: str = "h2s")`.
- [x] Implement `run_h2s_audit_and_update(is_dry_run: bool = False, max_pages: int = 10)`.
- [x] Add unit tests mocking or verifying pure helper flows.

### Task 3: CLI Integration in `main.py` & Verification

**Files:**
- Modify: `main.py`
- Modify: `README.md`

- [x] Add `--update-h2s` flag and integrate with `--dry-run` and `--run`.
- [x] Run full unit test suite to verify no regressions (`python -m unittest discover tests -v`).
- [x] Update `README.md` with usage instructions.
