import os
import csv
import time
import datetime
from pathlib import Path
from src.importer import load_config, _launch_browser

def is_h2s_present(parameters: list[str], target: str = "h2s") -> bool:
    target_clean = target.strip().lower()
    return any(p.strip().lower() == target_clean for p in parameters)

def _log_audit_result(
    sensor_name: str,
    topic: str,
    existing_params: list[str],
    status: str,
    message: str,
    log_file: str = "audit_h2s_results.csv"
) -> None:
    file_exists = os.path.exists(log_file)
    now = datetime.datetime.now().isoformat()
    with open(log_file, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Timestamp", "Sensor Name", "MQTT Topic", "Existing Params", "Status", "Message"])
        writer.writerow([
            now,
            sensor_name,
            topic,
            "|".join(existing_params),
            status,
            message
        ])

def _close_drawer(page) -> None:
    cancel_btn = page.locator("button:has-text('Cancel')").first
    if cancel_btn.is_visible():
        cancel_btn.click()
    else:
        close_icon = page.locator("button[aria-label='Close'], .ant-drawer-close, .close, i.fa-times").first
        if close_icon.is_visible():
            close_icon.click()
    page.wait_for_timeout(300)

def apply_sensor_label_filter(page, label: str = "Ammonia") -> bool:
    print(f"\n[FILTER] Clicking funnel icon to the left of 'Topic' to filter by label '{label}'...")
    try:
        # 1. Locate the funnel directly to the left of 'Topic' header
        topic_th = page.locator("//th[contains(., 'Topic')]").first
        topic_th.wait_for(state="visible", timeout=15000)

        filter_th = page.locator("//th[contains(., 'Topic')]/preceding-sibling::th[1]").first
        funnel = filter_th.locator("svg, i, [role='button'], .ant-table-filter-trigger, span").first

        if funnel.is_visible():
            funnel.click()
        else:
            filter_th.click()
        print("[FILTER] Clicked funnel icon to the left of 'Topic'.")

        # 2. Wait for popup 'Manage Sensor Labels' to be visible
        popup = page.locator("div:has-text('Manage Sensor Labels')").first
        if not popup.is_visible():
            popup = page.locator(".ant-table-filter-dropdown, div[role='tooltip'], div[class*='popover'], div[class*='dropdown']").first
        popup.wait_for(state="visible", timeout=7000)
        print("[FILTER] 'Manage Sensor Labels' popup opened.")

        page.wait_for_timeout(400)

        # 3. Find and click 'Ammonia' inside the popup
        # Use get_by_text which handles case-insensitivity and strips whitespace
        ammonia_elem = popup.get_by_text(label, exact=False).first
        if not ammonia_elem.is_visible():
            ammonia_elem = popup.locator("text=/am+onia/i").first
        ammonia_elem.wait_for(state="visible", timeout=6000)

        # Check if there is a checkbox right next to it in the same row/container
        ammonia_row = popup.locator("div, li, label").filter(has_text=label).last
        cb = ammonia_row.locator("input[type='checkbox']").first

        if cb.count() > 0 and cb.is_visible():
            try:
                cb.check()
                print(f"[FILTER] Checked '{label}' checkbox via cb.check().")
            except Exception:
                cb.click()
                print(f"[FILTER] Clicked '{label}' checkbox via cb.click().")
        else:
            # Click directly on the Ammonia text/badge
            ammonia_elem.click()
            print(f"[FILTER] Clicked '{label}' text/badge.")

        page.wait_for_timeout(400)

        # 4. Click the 'OK' button in the popup
        ok_btn = popup.locator("button:has-text('OK'), [role='button']:has-text('OK')").first
        if not ok_btn.is_visible():
            ok_btn = page.locator("button:has-text('OK')").first
        ok_btn.wait_for(state="visible", timeout=5000)
        ok_btn.click()
        print("[FILTER] Clicked 'OK' button successfully. Waiting for table to reload...")

        page.wait_for_timeout(1000)
        page.wait_for_load_state("networkidle", timeout=15000)
        print("[FILTER] Filter applied successfully! Filtered sensors loaded.")
        return True
    except Exception as e:
        import traceback
        print(f"\n[FILTER ERROR] Failed to apply filter: {e}")
        traceback.print_exc()
        Path("logs").mkdir(exist_ok=True)
        page.screenshot(path="logs/filter_error.png")
        return False

def process_sensor_drawer(
    page,
    sensor_name: str,
    is_dry_run: bool = False,
    target_param: str = "h2s"
) -> tuple[str, str, list[str]]:
    save_btn = page.locator("button:has-text('Save')").last
    cancel_btn = page.locator("button:has-text('Cancel')").last

    # Wait for Edit drawer to open (Save or Cancel button visible)
    drawer_opened = False
    for btn in [save_btn, cancel_btn]:
        try:
            btn.wait_for(state="visible", timeout=5000)
            drawer_opened = True
            break
        except Exception:
            continue

    if not drawer_opened:
        Path("logs").mkdir(exist_ok=True)
        screenshot_path = f"logs/drawer_fail_{sensor_name[:20].replace(' ', '_')}.png"
        page.screenshot(path=screenshot_path)
        print(f"     [DEBUG] Screenshot saved to: {screenshot_path}")
        _close_drawer(page)
        return "FAILED", f"Edit drawer did not open within timeout. (Screenshot: {screenshot_path})", []

    # Scope to the drawer panel on the right
    drawer = page.locator(".ant-drawer-body, .ant-drawer-content, aside").last
    if not drawer.is_visible():
        drawer = page

    def get_param_name_inputs():
        """Return Parameter Name text inputs inside the drawer."""
        labels = drawer.locator("xpath=.//label[contains(., 'Parameter Name')]").all()
        inputs = []
        for lbl in labels:
            try:
                inp = lbl.locator("xpath=./following::input[1]")
                if inp.count() > 0:
                    inputs.append(inp.first)
            except Exception:
                pass
        if inputs:
            return inputs
        # Fallback if label structure differs
        return [
            i for i in drawer.locator("input[type='text'], input:not([type])").all()
            if i.is_visible()
        ]

    param_name_inputs = get_param_name_inputs()
    existing_params = []
    for inp in param_name_inputs:
        try:
            val = inp.input_value().strip()
            if val:
                existing_params.append(val)
        except Exception:
            pass

    print(f"      Found existing params: {existing_params}")

    # 1. Check if target_param already present
    if is_h2s_present(existing_params, target=target_param):
        _close_drawer(page)
        return "SKIPPED", f"Already has parameter '{target_param}'.", existing_params

    # 2. Click Add Parameter
    add_param_btn = drawer.locator("button:has-text('Add Parameter')").last
    if not add_param_btn.is_visible():
        add_param_btn = page.locator("button:has-text('Add Parameter')").last
    if not add_param_btn.is_visible():
        _close_drawer(page)
        return "FAILED", "Could not find '+ Add Parameter' button.", existing_params

    add_param_btn.click()
    page.wait_for_timeout(800)

    # Scroll drawer to bottom to ensure newly created parameter is in view
    try:
        drawer.locator(".ant-drawer-body").evaluate("el => el.scrollTop = el.scrollHeight")
    except Exception:
        pass
    page.wait_for_timeout(400)

    # 3. Sequence: Rename newly created parameter (default 'Score2') to target_param (h2s)
    target_input = None

    # Priority A: Look for input with value 'Score2' or starting with 'Score' in Parameter Name inputs
    updated_param_inputs = get_param_name_inputs()
    for inp in reversed(updated_param_inputs):
        try:
            val = inp.input_value().strip()
            if val.lower() == "score2" or val.lower().startswith("score"):
                target_input = inp
                break
        except Exception:
            pass

    # Priority B: Check any input in drawer with value 'Score2'
    if target_input is None:
        for inp in reversed(drawer.locator("input").all()):
            try:
                val = inp.input_value().strip()
                if val.lower() == "score2":
                    target_input = inp
                    break
            except Exception:
                pass

    # Priority C: Last parameter input or first empty parameter input
    if target_input is None:
        for inp in reversed(updated_param_inputs):
            try:
                if not inp.input_value().strip():
                    target_input = inp
                    break
            except Exception:
                pass
        if target_input is None and updated_param_inputs:
            target_input = updated_param_inputs[-1]

    if target_input is None:
        _close_drawer(page)
        return "FAILED", "Could not find new parameter input (Score2) to rename.", existing_params

    # Clear 'Score2' and rename to target_param (h2s)
    target_input.scroll_into_view_if_needed()
    target_input.click()
    target_input.press("Control+A")
    target_input.press("Backspace")
    target_input.fill(target_param)
    target_input.press("Tab")
    page.wait_for_timeout(300)

    renamed_val = target_input.input_value().strip()
    print(f"      Renamed new parameter to '{renamed_val}' (target: '{target_param}'). Existing was: {existing_params}")

    # 4. Dry-run vs Live Save
    if is_dry_run:
        print(f"      [DRY RUN] Pausing 3s for visual check...")
        time.sleep(3.0)
        _close_drawer(page)
        return "DRY_RUN", f"Renamed parameter to '{target_param}', cancelled save (dry run).", existing_params

    # Live run: Click Save
    save_btn.click()
    try:
        save_btn.wait_for(state="hidden", timeout=10000)
    except Exception:
        pass
    page.wait_for_timeout(500)

    return "ADDED", f"Successfully added parameter '{target_param}'.", existing_params + [target_param]

def run_h2s_audit_and_update(
    is_dry_run: bool = False,
    target_param: str = "h2s",
    filter_label: str | None = "amonia",
    log_file: str = "audit_h2s_results.csv"
) -> None:
    from playwright.sync_api import sync_playwright
    cfg = load_config()
    auth_file = cfg["auth_state_file"]
    channel = cfg.get("browser_channel", "chrome")

    if not os.path.exists(auth_file):
        print(f"[ERROR] Session file '{auth_file}' not found. Please run 'python main.py --login' first.")
        return

    print(f"\n{'='*80}")
    print(f" FACILITYBOT SENSOR AUDITOR & UPDATER: Target parameter = '{target_param}'")
    if filter_label:
        print(f" Filter Label:    '{filter_label}' (will filter before auditing)")
    print(f" Mode:            {'DRY RUN (preview only, no changes saved)' if is_dry_run else 'LIVE RUN (changes will be saved)'}")
    print(f"{'='*80}\n")

    with sync_playwright() as p:
        browser = _launch_browser(p, headless=False, channel=channel)
        context = browser.new_context(
            storage_state=auth_file,
            viewport={"width": 1920, "height": 1080}
        )
        page = context.new_page()

        print(f"[CONNECT] Navigating to {cfg['facilitybot_url']}...")
        page.goto(cfg["facilitybot_url"], timeout=30000)
        page.wait_for_load_state("networkidle", timeout=15000)

        # 1. Apply Sensor Label filter if requested
        if filter_label:
            success = apply_sensor_label_filter(page, label=filter_label)
            if not success:
                print(f"\n[ABORT] Filter for '{filter_label}' could not be applied. Aborting to protect un-filtered sensors.")
                print("A screenshot was saved to: logs/filter_error.png")
                browser.close()
                return

        current_page_num = 1
        total_processed = 0

        while True:
            # Wait for table rows to be present
            page.locator("table tbody tr").first.wait_for(state="visible", timeout=10000)
            rows = page.locator("table tbody tr").all()
            row_count = len(rows)

            print(f"\n--- [PAGE {current_page_num}] Found {row_count} sensors ---")

            for idx in range(row_count):
                total_processed += 1
                # Re-fetch row to prevent stale element reference
                current_rows = page.locator("table tbody tr").all()
                if idx >= len(current_rows):
                    break
                row = current_rows[idx]

                # Extract sensor name & topic text
                cells = row.locator("td").all()
                sensor_name = cells[1].inner_text().strip().split("\n")[0] if len(cells) > 1 else f"Sensor_{idx+1}"
                
                # Extract topic: check cell containing 'fcb_topic' or cell index 3
                topic_cell = row.locator("td:has-text('fcb_topic')").first
                if topic_cell.is_visible():
                    topic = topic_cell.inner_text().strip()
                elif len(cells) > 3:
                    topic = cells[3].inner_text().strip()
                elif len(cells) > 2:
                    topic = cells[2].inner_text().strip()
                else:
                    topic = "N/A"

                prefix = f"[#{total_processed} | P{current_page_num}-{idx+1}] {sensor_name}"
                print(f"  -> Processing: {prefix} ({topic})...")

                # Scroll action cell into view and hover to display toolbar
                action_cell = row.locator("td").last
                try:
                    action_cell.scroll_into_view_if_needed()
                    action_cell.hover()
                except Exception:
                    row.hover()
                page.wait_for_timeout(500)

                # Locate the Pencil/Edit icon inside this row
                # Facilitybot uses Ant Design: pencil is .anticon-edit inside a span/button
                edit_btn = None

                # Priority 1: anticon-edit class (most specific)
                anticon = row.locator(".anticon-edit").first
                if anticon.count() > 0 and anticon.is_visible():
                    edit_btn = anticon

                # Priority 2: title or aria-label attribute
                if edit_btn is None:
                    for sel in ["[title='Edit']", "[aria-label='Edit']", "[title='edit']", "[aria-label='edit']"]:
                        cand = row.locator(sel).first
                        if cand.count() > 0 and cand.is_visible():
                            edit_btn = cand
                            break

                # Priority 3: 2nd clickable icon in action cell (Eye=0, Pencil=1)
                if edit_btn is None:
                    icons = action_cell.locator("span[role='img'], button, a").all()
                    visible_icons = [ic for ic in icons if ic.is_visible()]
                    if len(visible_icons) >= 2:
                        edit_btn = visible_icons[1]
                    elif visible_icons:
                        edit_btn = visible_icons[0]

                if edit_btn and edit_btn.is_visible():
                    print("     [CLICK] Clicking pencil icon (Edit) on this sensor row...")
                    edit_btn.click(force=True)
                else:
                    print("     [WARN] Edit button not found, falling back to cell click...")
                    cells[1].click()

                page.wait_for_timeout(500)

                status, msg, params = process_sensor_drawer(page, sensor_name, is_dry_run=is_dry_run, target_param=target_param)
                _log_audit_result(sensor_name, topic, params, status, msg, log_file=log_file)

                if status == "SKIPPED":
                    print(f"     ✅ {prefix} -> SKIPPED (Already has '{target_param}')")
                elif status == "ADDED":
                    print(f"     🎉 {prefix} -> ADDED '{target_param}' & Saved successfully!")
                elif status == "DRY_RUN":
                    print(f"     🔍 {prefix} -> DRY_RUN: {msg}")
                else:
                    print(f"     ❌ {prefix} -> FAILED: {msg}")

                if is_dry_run and total_processed >= 2:
                    print("\n[DRY RUN COMPLETE] Successfully verified 2 sensors in dry-run mode. Stopping preview.")
                    browser.close()
                    print(f"Audit log written to: {log_file}\n")
                    return

                page.wait_for_timeout(cfg.get("delay_seconds", 1.0) * 1000)

            # Check for next page
            next_btn = page.locator("button:has-text('Next'), a:has-text('Next'), li:has-text('Next')").first
            is_disabled = False
            if next_btn.is_visible():
                classes = next_btn.get_attribute("class") or ""
                aria_disabled = next_btn.get_attribute("aria-disabled") or ""
                disabled_attr = next_btn.get_attribute("disabled")
                if "disabled" in classes or aria_disabled == "true" or disabled_attr is not None:
                    is_disabled = True
            else:
                is_disabled = True

            if is_disabled:
                print(f"\n[INFO] Reached last page ({current_page_num}). All sensors processed.")
                break

            print(f"\n[PAGINATION] Clicking Next to move to page {current_page_num + 1}...")
            next_btn.click()
            page.wait_for_timeout(1500)
            current_page_num += 1

        browser.close()

    print(f"\n{'='*80}")
    print(f" [ALL DONE] Total {total_processed} sensors inspected. Detailed results in: {log_file}")
    print(f"{'='*80}\n")
