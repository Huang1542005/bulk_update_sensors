import zipfile
import xml.etree.ElementTree as ET
import re
from dataclasses import dataclass
from collections import OrderedDict

NS = {'main': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}

@dataclass
class SensorRecord:
    row_index: int
    name: str
    raw_device_str: str
    mqtt_topic: str
    parameter_name: str
    device_type: str
    remark: str
    is_legacy: bool = True

@dataclass
class MQTTDeviceRecord:
    mqtt_topic: str
    device_name: str
    device_type: str
    remark: str
    parameters: list[str]
    source_rows: list[int]
    original_names: list[str]
    is_legacy: bool = True

def _get_shared_strings(z: zipfile.ZipFile) -> list[str]:
    if 'xl/sharedStrings.xml' not in z.namelist():
        return []
    root = ET.fromstring(z.read('xl/sharedStrings.xml'))
    strings = []
    for si in root.findall('main:si', NS):
        text_parts = [elem.text for elem in si.iter(f'{{{NS["main"]}}}t') if elem.text]
        strings.append(''.join(text_parts))
    return strings

def _extract_cell_value(c: ET.Element, shared_strings: list[str]) -> str:
    cell_type = c.attrib.get('t')
    if cell_type == 's':
        v = c.find('main:v', NS)
        if v is not None and v.text and v.text.isdigit():
            idx = int(v.text)
            if idx < len(shared_strings):
                return shared_strings[idx]
        return ''
    elif cell_type == 'inlineStr':
        t = c.find('main:is/main:t', NS)
        return t.text if t is not None and t.text else ''
    else:
        v = c.find('main:v', NS)
        return v.text if v is not None and v.text else ''

def _parse_device_string(raw: str) -> tuple[str, str]:
    cleaned = raw.strip()
    if '|' not in cleaned:
        raise ValueError(f"Malformed device string (missing '|'): '{raw}'")
    parts = cleaned.split('|', 1)
    return parts[0].strip(), parts[1].strip()

def _compute_device_name(names: list[str]) -> str:
    if len(names) == 1:
        return names[0].strip()
    # Find longest common prefix
    s1 = min(names)
    s2 = max(names)
    prefix_len = 0
    for i, c in enumerate(s1):
        if i < len(s2) and c == s2[i]:
            prefix_len += 1
        else:
            break
    common = s1[:prefix_len]
    # Strip incomplete suffixes like -Z, -L, -Fire, -Fault, -F, etc.
    common = re.sub(r'[-_\s]+(?:Z|L\d*|Fire|Fault|F)?$', '', common).strip()
    return common if len(common) >= 5 else names[0].strip()

def extract_sensors(xlsx_path: str, sheet_name: str | None = None) -> list[SensorRecord]:
    with zipfile.ZipFile(xlsx_path, 'r') as z:
        shared_strings = _get_shared_strings(z)
        target_path = 'xl/worksheets/sheet1.xml'

        if 'xl/workbook.xml' in z.namelist() and 'xl/_rels/workbook.xml.rels' in z.namelist():
            wb = ET.fromstring(z.read('xl/workbook.xml'))
            rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
            rel_map = {r.attrib['Id']: r.attrib['Target'] for r in rels}
            sheets = wb.findall('main:sheets/main:sheet', NS)
            
            matched = False
            if sheet_name:
                for s in sheets:
                    if s.attrib.get('name', '').strip() == sheet_name.strip():
                        r_id = s.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
                        if r_id in rel_map:
                            t = rel_map[r_id].lstrip('/')
                            target_path = t if t.startswith('xl/') else f'xl/{t}'
                            matched = True
                            break

            if not matched and sheets:
                first_r_id = sheets[0].attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
                if first_r_id in rel_map:
                    t = rel_map[first_r_id].lstrip('/')
                    target_path = t if t.startswith('xl/') else f'xl/{t}'

        sheet = ET.fromstring(z.read(target_path))
        rows = []
        for r in sheet.findall('main:sheetData/main:row', NS):
            r_num = int(r.attrib.get('r', 0))
            cells = {}
            for c in r.findall('main:c', NS):
                col = ''.join(ch for ch in c.attrib.get('r', '') if ch.isalpha())
                cells[col] = _extract_cell_value(c, shared_strings)
            rows.append((r_num, cells))

        topic_header = 'feedback url / sensor mqtt topic'
        for index, (_, cells) in enumerate(rows):
            headers = {' '.join(value.lower().split()): col for col, value in cells.items()}
            name_col = headers.get('device name') or headers.get('sensor name')
            topic_col = headers.get(topic_header)
            if name_col and topic_col:
                records = []
                for row_num, data in rows[index + 1:]:
                    name = data.get(name_col, '').strip()
                    topic = data.get(topic_col, '').strip()
                    if name or topic:
                        records.append(SensorRecord(
                            row_index=row_num,
                            name=name,
                            raw_device_str=topic,
                            mqtt_topic=topic,
                            parameter_name='',
                            device_type='',
                            remark='',
                            is_legacy=False,
                        ))
                return records

        records = []
        for r_num, cells in rows:
            a_val = cells.get('A', '').strip()
            b_val = cells.get('B', '').strip()
            c_val = cells.get('C', '').strip()
            if b_val and '|' in c_val:
                name_val, raw_val = b_val, c_val
            elif a_val and '|' in b_val:
                name_val, raw_val = a_val, b_val
            else:
                continue

            topic, param = _parse_device_string(raw_val)
            records.append(SensorRecord(
                row_index=r_num,
                name=name_val,
                raw_device_str=raw_val,
                mqtt_topic=topic,
                parameter_name=param,
                device_type=cells.get('E', '').strip(),
                remark=cells.get('F', '').strip()
            ))
        return records

# Alias for backward compatibility
extract_yellow_sensors = extract_sensors

def extract_grouped_devices(xlsx_path: str, sheet_name: str | None = None) -> list[MQTTDeviceRecord]:
    sensors = extract_sensors(xlsx_path, sheet_name=sheet_name)
    if sensors and not sensors[0].is_legacy:
        return [
            MQTTDeviceRecord(
                mqtt_topic=sensor.mqtt_topic,
                device_name=sensor.name,
                device_type=sensor.device_type,
                remark=sensor.remark,
                parameters=[],
                source_rows=[sensor.row_index],
                original_names=[sensor.name],
                is_legacy=False,
            )
            for sensor in sensors
        ]

    grouped = OrderedDict()
    for s in sensors:
        if s.mqtt_topic not in grouped:
            grouped[s.mqtt_topic] = []
        grouped[s.mqtt_topic].append(s)

    devices = []
    for topic, items in grouped.items():
        names = [x.name for x in items]
        params = [x.parameter_name for x in items]
        rows = [x.row_index for x in items]
        dev_name = _compute_device_name(names)
        devices.append(MQTTDeviceRecord(
            mqtt_topic=topic,
            device_name=dev_name,
            device_type=items[0].device_type,
            remark=items[0].remark,
            parameters=params,
            source_rows=rows,
            original_names=names
        ))
    return devices
