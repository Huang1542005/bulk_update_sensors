import argparse
import sys
from src.extractor import extract_grouped_devices
from src.importer import SKIPPED_TOPICS, load_config
from src.validator import split_devices, export_validation_csvs, load_valid_devices

def print_preview(xlsx_path: str | None = None) -> None:
    xlsx_path = xlsx_path or load_config()["excel_path"]
    devices = extract_grouped_devices(xlsx_path)
    total_params = sum(len(d.parameters) for d in devices)
    
    print(f"\n{'='*115}")
    print(f"Extracted devices from Excel ({xlsx_path}): {len(devices)} devices ({total_params} parameters)")
    print(f"{'='*115}")
    header = f"{'#':<3} | {'Status':<12} | {'Sensor Name':<45} | {'MQTT Topic':<18} | {'Params':<6} | {'Parameter List'}"
    print(header)
    print(f"{'-'*115}")
    
    active_count = 0
    skipped_count = 0
    for idx, d in enumerate(devices, start=1):
        is_skipped = d.mqtt_topic in SKIPPED_TOPICS
        status_tag = "SKIPPED" if is_skipped else "READY"
        if is_skipped:
            skipped_count += 1
        else:
            active_count += 1
        params_str = ", ".join(d.parameters)
        print(f"{idx:<3} | {status_tag:<12} | {d.device_name:<45} | {d.mqtt_topic:<18} | {len(d.parameters):<6} | {params_str}")
    
    print(f"{'='*115}")
    print(f"Total: {len(devices)} devices | Skipped (existing): {skipped_count} | Ready to import: {active_count} devices\n")

def run_validation(xlsx_path: str | None = None, valid_path: str = "devices_valid.csv", invalid_path: str = "devices_invalid.csv") -> tuple[list, list]:
    xlsx_path = xlsx_path or load_config()["excel_path"]
    devices = extract_grouped_devices(xlsx_path)
    valid_devices, invalid_devices = split_devices(devices)
    export_validation_csvs(valid_devices, invalid_devices, valid_path=valid_path, invalid_path=invalid_path)

    print(f"\n{'='*95}")
    print(f"DATA VALIDATION REPORT: Total {len(devices)} devices from Excel")
    print(f"{'='*95}")
    print(f"  ✅ VALID Devices (Pass):    {len(valid_devices):<3} -> Saved to: {valid_path}")
    print(f"  ❌ INVALID Devices (Fail):  {len(invalid_devices):<3} -> Saved to: {invalid_path}")

    if invalid_devices:
        print(f"\n{'-'*95}")
        print("Details of invalid devices:")
        for idx, (dev, errs) in enumerate(invalid_devices, start=1):
            print(f"  {idx}. [{dev.device_name or 'N/A'}] Topic: '{dev.mqtt_topic}' -> Errors: {'; '.join(errs)}")
    print(f"{'='*95}\n")

    return valid_devices, invalid_devices

def main():
    parser = argparse.ArgumentParser(description="Facilitybot Automatic Sensor Importer")
    parser.add_argument("--update-h2s", action="store_true", help="Audit all sensors on Facilitybot and add parameter 'h2s' if missing")
    parser.add_argument("--param", default="h2s", help="Parameter name to check and add (default: 'h2s')")
    parser.add_argument("--filter-label", default="Ammonia", help="Sensor label to filter before auditing (default: 'Ammonia', pass '' to skip filter)")
    parser.add_argument("--preview", action="store_true", help="Preview grouped devices and parameters from Excel")
    parser.add_argument("--validate", action="store_true", help="Validate extracted devices and export devices_valid.csv / devices_invalid.csv")
    parser.add_argument("--login", action="store_true", help="Open browser to log in and capture session")
    parser.add_argument("--dry-run", action="store_true", help="Fill the first ready device on live form without clicking Submit")
    parser.add_argument("--run", action="store_true", help="Execute automated batch import for all ready devices")
    parser.add_argument("--file", default=load_config()["excel_path"], help="Path to sensors Excel file")
    
    args = parser.parse_args()

    if args.update_h2s:
        from src.updater import run_h2s_audit_and_update
        is_dry = not args.run
        if is_dry:
            print("[INFO] Running in DRY-RUN mode (safe preview, no changes saved). Pass '--run' to apply changes.")
        run_h2s_audit_and_update(
            is_dry_run=is_dry,
            target_param=args.param,
            filter_label=args.filter_label.strip() if args.filter_label else None
        )
    elif args.preview:
        print_preview(args.file)
    elif args.validate:
        run_validation(args.file)
    elif args.login:
        from src.importer import ensure_login
        ensure_login()
    elif args.dry_run:
        from src.importer import run_importer
        valid_devs, _ = run_validation(args.file)
        if not valid_devs:
            print("[ERROR] No valid devices available for dry-run.")
            return
        run_importer(valid_devs, is_dry_run=True)
    elif args.run:
        from src.importer import run_importer
        valid_devs, invalid_devs = run_validation(args.file)
        if not valid_devs:
            print("[ERROR] No valid devices available to import. Please check 'devices_invalid.csv'.")
            return

        print("="*80)
        print(" PRE-RUN VALIDATION SUMMARY:")
        print(f"  - Valid devices (ready to import): devices_valid.csv ({len(valid_devs)} devices)")
        print(f"  - Invalid devices:                 devices_invalid.csv ({len(invalid_devs)} devices)")
        print(" You can inspect/edit 'devices_valid.csv' before confirming.")
        print("="*80)

        try:
            confirm = input("\n[WAITING] Type y and press Enter to start the import, or n to cancel: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            confirm = "n"

        if confirm in ("y", "yes"):
            confirmed_devices = load_valid_devices("devices_valid.csv")
            print(f"\n[EXECUTE] Importing {len(confirmed_devices)} devices from 'devices_valid.csv'...")
            run_importer(confirmed_devices, is_dry_run=False)
        else:
            print("\n[STOP] Process aborted. You can review the CSV files and re-run when ready.\n")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
