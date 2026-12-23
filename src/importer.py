import os
import csv
import time
import datetime
from pathlib import Path
from src.extractor import MQTTDeviceRecord

SKIPPED_TOPICS: set[str] = set()
ADD_SENSOR_SELECTOR = "button:has-text('New Sensor'), button:has-text('Add Sensor')"
FORM_CLICK_TIMEOUT_MS = 12000
SAVE_ERROR_SELECTOR = (
    ":is(.toast-error, .alert-danger, [role='alert'], .text-danger, "
    ".ant-message-error, .ant-notification-notice-error):visible"
)

DEFAULT_CONFIG = {
    "facilitybot_url": "https://app.facilitybot.co/integrations/mqtt_integrations?tab=sensors",
    "excel_path": "NEA_FirePanel-1.xlsx",
    "sheet_name": "Sheet1",
    "auth_state_file": "auth_state.json",
    "delay_seconds": 0.0,
    "headless": False,
    "browser_channel": "chrome"
}

def load_config(env_path: str = ".env") -> dict:
    config = DEFAULT_CONFIG.copy()
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k == "FACILITYBOT_URL":
                    config["facilitybot_url"] = v
                elif k == "EXCEL_PATH":
                    config["excel_path"] = v
                elif k == "SHEET_NAME":
                    config["sheet_name"] = v
                elif k == "AUTH_STATE_FILE":
                    config["auth_state_file"] = v
                elif k == "DELAY_BETWEEN_SENSORS_SEC":
                    try:
                        config["delay_seconds"] = float(v)
                    except ValueError:
                        pass
                elif k == "HEADLESS":
                    config["headless"] = (v.lower() == "true")
                elif k == "BROWSER_CHANNEL":
                    config["browser_channel"] = v if v else None
    return config

def get_completed_device_topics(log_file: str = "import_results.csv") -> set[str]:
    if not os.path.exists(log_file):
        return set()
    completed = set()
    with open(log_file, "r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for row in reader:
            if len(row) >= 6 and row[5].strip().upper() in ("SUCCESS", "ALREADY_EXISTS"):
                completed.add(row[2].strip())
    return completed

def _log_result(device: MQTTDeviceRecord, status: str, message: str, log_file: str = "import_results.csv") -> None:
    file_exists = os.path.exists(log_file)
    now = datetime.datetime.now().isoformat()
    with open(log_file, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Timestamp", "Device Name", "MQTT Topic", "Total Params", "Parameters", "Status", "Message"])
        writer.writerow([
            now,
            device.device_name,
            device.mqtt_topic,
            len(device.parameters),
            "|".join(device.parameters),
            status,
            message
        ])

def _launch_browser(p, headless: bool, channel: str | None = "chrome"):
    args = ["--disable-blink-features=AutomationControlled"]
    if channel:
        try:
            return p.chromium.launch(headless=headless, channel=channel, args=args)
        except Exception:
            pass
    return p.chromium.launch(headless=headless, args=args)

def ensure_login(auth_file: str = "auth_state.json", url: str = None) -> None:
    from playwright.sync_api import sync_playwright
    cfg = load_config()
    target_url = url or cfg["facilitybot_url"]
    channel = cfg.get("browser_channel", "chrome")

    print(f"\n[LOGIN] Opening browser ({channel or 'chromium'}) to log in to Facilitybot...")
    with sync_playwright() as p:
        browser = _launch_browser(p, headless=False, channel=channel)
        context = browser.new_context()
        page = context.new_page()
        page.goto(target_url)

        print("\n" + "="*70)
        print(" PLEASE LOG IN TO FACILITYBOT IN THE BROWSER WINDOW THAT JUST OPENED.")
        print(" Once logged in and viewing the Integrations page,")
        print(" return to this terminal and press ENTER to save the session.")
        print("="*70 + "\n")

        try:
            input("Press ENTER once you have successfully logged in to Facilitybot...")
        except (EOFError, KeyboardInterrupt):
            pass

        context.storage_state(path=auth_file)
        print(f"[SUCCESS] Session successfully saved to: {auth_file}\n")
        browser.close()

def _find_input_by_label(page, label_text: str):
    loc = page.locator(f"//label[contains(., '{label_text}')]/following::input[1]")
    if loc.count() > 0 and loc.first.is_visible():
        return loc.first
    loc2 = page.locator(f"div:has(> label:has-text('{label_text}')) input")
    if loc2.count() > 0 and loc2.first.is_visible():
        return loc2.first
    return None

def _close_sensor_form(page, name_input) -> None:
    cancel_btn = page.locator("button:has-text('Cancel')").first
    if cancel_btn.is_visible():
        cancel_btn.click(timeout=FORM_CLICK_TIMEOUT_MS)
    name_input.wait_for(state="hidden", timeout=5000)

def import_single_device(page, device: MQTTDeviceRecord, is_dry_run: bool = False) -> tuple[str, str]:
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    # 1. Click button to open modal
    add_btn = page.locator(ADD_SENSOR_SELECTOR).first
    if not add_btn.is_visible():
        return "FAILED", "Could not find 'New Sensor' button on page."
    add_btn.click(timeout=FORM_CLICK_TIMEOUT_MS)

    # 2. Wait for modal input (name_input) to appear
    name_input = page.get_by_placeholder("Enter Sensor Name")
    try:
        name_input.wait_for(state="visible", timeout=7000)
    except Exception as e:
        name_input = _find_input_by_label(page, "Sensor Name")
        if not name_input or not name_input.is_visible():
            return "FAILED", f"'New Sensor' modal did not appear: {e}"

    # 3. Fill Sensor Name
    name_input.fill(device.device_name)

    # 4. Fill MQTT Topic
    mqtt_input = _find_input_by_label(page, "MQTT Topic")
    if not mqtt_input:
        mqtt_input = page.locator("input[placeholder*='Topic'], input[placeholder*='topic']").first
    if not mqtt_input or not mqtt_input.is_visible():
        return "FAILED", "Could not find 'MQTT Topic' input field."
    mqtt_input.fill(device.mqtt_topic)

    if device.parameters:
        param_inputs = page.locator("//label[contains(., 'Parameter Name')]/following::input[1]")
        if not param_inputs.count():
            param_inputs = page.locator("input[placeholder*='Parameter Name']")
        if not param_inputs.count():
            return "FAILED", "Could not find first 'Parameter Name' input field."
        param_inputs.first.fill(device.parameters[0])

        add_param_btn = page.locator("button:has-text('Add Parameter')").first
        for idx, parameter in enumerate(device.parameters[1:], start=1):
            try:
                add_param_btn.click(timeout=3000)
                param_inputs.nth(idx).fill(parameter, timeout=3000)
            except PlaywrightTimeoutError:
                _close_sensor_form(page, name_input)
                return "FAILED", f"Could not fill parameter {idx + 1}."

    # 8. Dry run check or Submit
    if is_dry_run:
        print(f"\n[DRY RUN] Form filled successfully for device: {device.device_name}")
        print(f"  - Sensor Name: '{device.device_name}'")
        print(f"  - MQTT Topic:  '{device.mqtt_topic}'")
        print(f"  - Device ID:   (Left empty)")
        print(f"  - Decoder:     (None)")
        print(f"  - Parameters ({len(device.parameters)}): {device.parameters}")
        print("  - Automatically closing modal after 3 seconds...")
        time.sleep(3.0)
        _close_sensor_form(page, name_input)
        return "DRY_RUN", f"Form filled accurately ({len(device.parameters)} params, dry-run mode)."

    # Let alerts from the previous save clear before submitting again.
    error_loc = page.locator(SAVE_ERROR_SELECTOR).first
    if error_loc.is_visible():
        error_loc.wait_for(state="hidden", timeout=FORM_CLICK_TIMEOUT_MS)

    submit_btn = page.locator("button[type='submit'], button:has-text('Submit')").first
    submit_btn.click(timeout=FORM_CLICK_TIMEOUT_MS)

    # 10. Wait for modal to dismiss or error alert to appear
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if not name_input.is_visible():
            return "SUCCESS", f"Successfully created device with {len(device.parameters)} parameters."

        if error_loc.is_visible() and submit_btn.is_enabled():
            error_msg = error_loc.text_content().strip()
            if "already been used" in error_msg.lower():
                _close_sensor_form(page, name_input)
                return "ALREADY_EXISTS", f"Topic already exists in system: {error_msg}"
            Path("logs").mkdir(exist_ok=True)
            screenshot_path = f"logs/error_{device.device_name[:30]}.png"
            page.screenshot(path=screenshot_path, timeout=5000)
            _close_sensor_form(page, name_input)
            return "FAILED", f"{error_msg} (Screenshot: {screenshot_path})"

        page.wait_for_timeout(100)

    Path("logs").mkdir(exist_ok=True)
    screenshot_path = f"logs/error_{device.device_name[:30]}.png"
    page.screenshot(path=screenshot_path, timeout=5000)
    _close_sensor_form(page, name_input)
    return "FAILED", f"Timeout waiting to save sensor (>12s). (Screenshot: {screenshot_path})"

def run_importer(devices: list[MQTTDeviceRecord], is_dry_run: bool = False, log_file: str = "import_results.csv") -> None:
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
    cfg = load_config()
    auth_file = cfg["auth_state_file"]

    if not os.path.exists(auth_file):
        print(f"[NOTE] Session file '{auth_file}' not found.")
        ensure_login(auth_file, cfg["facilitybot_url"])

    completed_topics = get_completed_device_topics(log_file)
    
    # Filter out skipped topics and already completed topics
    valid_devices = [d for d in devices if d.mqtt_topic not in SKIPPED_TOPICS]
    skipped_count = len(devices) - len(valid_devices)
    pending = [d for d in valid_devices if d.mqtt_topic not in completed_topics]

    print(f"\n[FACILITYBOT IMPORTER] Total: {len(devices)} devices ({sum(len(d.parameters) for d in devices)} params)")
    print(f"  - Skipped (already existing): {skipped_count} devices")
    print(f"  - Previously completed:       {len(valid_devices) - len(pending)} devices in this batch")
    print(f"  - Pending import:             {len(pending)} devices ({sum(len(d.parameters) for d in pending)} params)")

    if not pending:
        print("[COMPLETED] All valid devices have already been successfully imported!")
        return

    target_devices = pending[:1] if is_dry_run else pending
    headless_mode = cfg["headless"] if not is_dry_run else False
    channel = cfg.get("browser_channel", "chrome")

    with sync_playwright() as p:
        print(f"\n[BROWSER] Opening {channel or 'Chromium'}...", flush=True)
        browser = _launch_browser(p, headless=headless_mode, channel=channel)
        context = browser.new_context(storage_state=auth_file)
        page = context.new_page()
        page.set_default_timeout(5000)

        print(f"[CONNECT] Navigating to {cfg['facilitybot_url']}...", flush=True)
        try:
            page.goto(cfg["facilitybot_url"], wait_until="domcontentloaded", timeout=30000)
        except PlaywrightTimeoutError:
            print("[ERROR] Facilitybot did not load within 30 seconds.")
            browser.close()
            return
        if page.url.startswith("https://signin.facilitybot.co/"):
            print("[ERROR] Facilitybot requires sign-in. Run 'python main.py --login' to renew the session.")
            browser.close()
            return

        print("[CONNECT] Waiting for the New Sensor button...", flush=True)
        try:
            page.locator(ADD_SENSOR_SELECTOR).first.wait_for(state="visible", timeout=15000)
        except PlaywrightTimeoutError:
            print("[ERROR] Could not find 'New Sensor' on the Facilitybot integrations page.")
            browser.close()
            return

        for i, dev in enumerate(target_devices, start=1):
            prefix = f"[{i}/{len(target_devices)}]"
            print(f"{prefix} Processing {dev.device_name} ({dev.mqtt_topic})...", flush=True)
            try:
                status, msg = import_single_device(page, dev, is_dry_run=is_dry_run)
            except PlaywrightTimeoutError as error:
                msg = str(error).strip()
                Path("logs").mkdir(exist_ok=True)
                screenshot_path = Path("logs") / f"import_timeout_{datetime.datetime.now():%Y%m%d_%H%M%S_%f}.png"
                try:
                    page.screenshot(path=screenshot_path, timeout=3000)
                except PlaywrightTimeoutError:
                    pass
                else:
                    msg += f"\nScreenshot: {screenshot_path}"
                _log_result(dev, "FAILED", msg, log_file=log_file)
                print(f"{prefix} ❌ Browser action timed out. Batch stopped.\n{msg}", flush=True)
                break
            _log_result(dev, status, msg, log_file=log_file)
            if status in ("SUCCESS", "ALREADY_EXISTS"):
                print(f"{prefix} ✅ {dev.device_name} ({dev.mqtt_topic}) [{len(dev.parameters)} params] -> {status}")
            elif status == "DRY_RUN":
                print(f"{prefix} 🔍 {dev.device_name} ({dev.mqtt_topic}) [{len(dev.parameters)} params] -> {status}: {msg}")
            else:
                print(f"{prefix} ❌ {dev.device_name} ({dev.mqtt_topic}) -> {status}: {msg}")

            if cfg["delay_seconds"] > 0 and not is_dry_run and i < len(target_devices):
                time.sleep(cfg["delay_seconds"])

        browser.close()
    print(f"\n[DONE] Detailed results written to file: {log_file}")
