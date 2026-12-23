import re
import csv
import os
from src.extractor import MQTTDeviceRecord

HEX16_REGEX = re.compile(r'^[0-9A-Fa-f]{16}$')

def validate_single_device(device: MQTTDeviceRecord) -> tuple[bool, list[str]]:
    errors: list[str] = []

    # 1. Topic validation
    topic = (device.mqtt_topic or "").strip()
    if not topic:
        errors.append("MQTT Topic is empty or whitespace.")
    elif device.is_legacy and not HEX16_REGEX.fullmatch(topic):
        errors.append(f"MQTT Topic '{topic}' must be 16 hex characters (0-9, A-F).")

    # 2. Device Name validation
    name = (device.device_name or "").strip()
    if not name:
        errors.append("Device Name is empty or whitespace.")

    # 3. Parameters validation
    if device.parameters:
        cleaned_params = [p.strip() for p in device.parameters if p and p.strip()]
        if len(cleaned_params) != len(device.parameters):
            errors.append("One or more parameters are empty or contain only whitespace.")
        
        seen = set()
        duplicates = []
        for p in cleaned_params:
            if p in seen and p not in duplicates:
                duplicates.append(p)
            seen.add(p)
        if duplicates:
            errors.append(f"Duplicate parameter names found in device: {', '.join(duplicates)}.")

    # 4. Source rows validation
    if not device.source_rows:
        errors.append("Device must map back to at least one source row.")

    return (len(errors) == 0, errors)

def split_devices(devices: list[MQTTDeviceRecord]) -> tuple[list[MQTTDeviceRecord], list[tuple[MQTTDeviceRecord, list[str]]]]:
    valid_devices: list[MQTTDeviceRecord] = []
    invalid_devices: list[tuple[MQTTDeviceRecord, list[str]]] = []

    for dev in devices:
        is_valid, errors = validate_single_device(dev)
        if is_valid:
            valid_devices.append(dev)
        else:
            invalid_devices.append((dev, errors))

    return valid_devices, invalid_devices

def export_validation_csvs(
    valid_devices: list[MQTTDeviceRecord],
    invalid_devices: list[tuple[MQTTDeviceRecord, list[str]]],
    valid_path: str = "devices_valid.csv",
    invalid_path: str = "devices_invalid.csv"
) -> None:
    # 1. Write valid devices
    with open(valid_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["device_name", "mqtt_topic", "parameters", "device_type", "remark", "source_rows"])
        for dev in valid_devices:
            writer.writerow([
                dev.device_name,
                dev.mqtt_topic,
                "|".join(dev.parameters),
                dev.device_type,
                dev.remark,
                "|".join(str(r) for r in dev.source_rows)
            ])

    # 2. Write invalid devices
    with open(invalid_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["device_name", "mqtt_topic", "parameters", "errors"])
        for dev, errs in invalid_devices:
            writer.writerow([
                dev.device_name,
                dev.mqtt_topic,
                "|".join(dev.parameters) if dev.parameters else "",
                "; ".join(errs)
            ])

def load_valid_devices(valid_path: str = "devices_valid.csv") -> list[MQTTDeviceRecord]:
    if not os.path.exists(valid_path):
        return []
    devices: list[MQTTDeviceRecord] = []
    with open(valid_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            params = [p.strip() for p in (row.get("parameters") or "").split("|") if p.strip()]
            raw_rows = [r.strip() for r in (row.get("source_rows") or "").split("|") if r.strip()]
            source_rows = [int(r) for r in raw_rows if r.isdigit()]
            devices.append(MQTTDeviceRecord(
                mqtt_topic=row.get("mqtt_topic", "").strip(),
                device_name=row.get("device_name", "").strip(),
                device_type=row.get("device_type", "").strip(),
                remark=row.get("remark", "").strip(),
                parameters=params,
                source_rows=source_rows,
                original_names=[row.get("device_name", "").strip()]
            ))
    return devices
