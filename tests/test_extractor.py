import unittest
import os
import tempfile
import zipfile
from src.extractor import extract_sensors, extract_yellow_sensors, extract_grouped_devices, SensorRecord, MQTTDeviceRecord


def _build_minimal_xlsx(path: str, rows_xml: str) -> None:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    wb = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{rows_xml}</sheetData>'
        '</worksheet>'
    )
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', content_types)
        z.writestr('_rels/.rels', rels)
        z.writestr('xl/workbook.xml', wb)
        z.writestr('xl/_rels/workbook.xml.rels', wb_rels)
        z.writestr('xl/worksheets/sheet1.xml', sheet)


class TestExtractor(unittest.TestCase):
    def test_named_columns_preserve_sensor_names_and_topics(self):
        rows = (
            '<row r="2">'
            '<c r="D2" t="str"><v>Feedback URL / Sensor MQTT Topic</v></c>'
            '<c r="E2" t="str"><v>Device Name</v></c>'
            '</row>'
            '<row r="3">'
            '<c r="D3" t="str"><v>onepunggol01</v></c>'
            '<c r="E3" t="str"><v>One Punggol - Sensor 1</v></c>'
            '</row>'
            '<row r="4">'
            '<c r="D4" t="str"><v>onepunggol01</v></c>'
            '<c r="E4" t="str"><v>One Punggol - Sensor 2</v></c>'
            '</row>'
            '<row r="5"><c r="F5" t="str"><v>Unrelated data</v></c></row>'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "devices.xlsx")
            _build_minimal_xlsx(path, rows)
            devices = extract_grouped_devices(path)

        self.assertEqual([d.device_name for d in devices], [
            "One Punggol - Sensor 1", "One Punggol - Sensor 2",
        ])
        self.assertEqual([d.mqtt_topic for d in devices], ["onepunggol01", "onepunggol01"])
        self.assertEqual([d.parameters for d in devices], [[], []])
        self.assertEqual([d.source_rows for d in devices], [[3], [4]])

    def test_extract_nea_firepanel(self):
        xlsx_path = "NEA_FirePanel-1.xlsx"
        self.assertTrue(os.path.exists(xlsx_path), f"{xlsx_path} must exist")
        sensors = extract_sensors(xlsx_path)
        self.assertEqual(len(sensors), 40)
        self.assertEqual(sensors[0].name, "SG-NEA-AdamRoadFC-UC300-FirePanel-FireAlarm")
        self.assertEqual(sensors[0].mqtt_topic, "24E12444506EA8ED")
        self.assertEqual(sensors[0].parameter_name, "gpio_in_1")

        devices = extract_grouped_devices(xlsx_path)
        self.assertEqual(len(devices), 20)
        self.assertEqual(devices[0].device_name, "SG-NEA-AdamRoadFC-UC300-FirePanel")
        self.assertEqual(devices[0].mqtt_topic, "24E12444506EA8ED")
        self.assertEqual(devices[0].parameters, ["gpio_in_1", "gpio_in_2"])

    def test_extract_legacy_bc_columns(self):
        rows = (
            '<row r="1">'
            '<c r="B1" t="inlineStr"><is><t>SG-NEA-Test-UC300-WaterLeak-Z1</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>24E124445F512474|gpio_in_1</t></is></c>'
            '<c r="E1" t="inlineStr"><is><t>Water Leak</t></is></c>'
            '<c r="F1" t="inlineStr"><is><t>DI/DO</t></is></c>'
            '</row>'
        )
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tf:
            tmp_path = tf.name
        try:
            _build_minimal_xlsx(tmp_path, rows)
            sensors = extract_yellow_sensors(tmp_path)
            self.assertEqual(len(sensors), 1)
            self.assertEqual(sensors[0].name, "SG-NEA-Test-UC300-WaterLeak-Z1")
            self.assertEqual(sensors[0].mqtt_topic, "24E124445F512474")
            self.assertEqual(sensors[0].parameter_name, "gpio_in_1")
            self.assertEqual(sensors[0].device_type, "Water Leak")
            self.assertEqual(sensors[0].remark, "DI/DO")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_extract_51_sensors_when_present(self):
        xlsx_path = "sensors_data.xlsx"
        if not os.path.exists(xlsx_path):
            self.skipTest("sensors_data.xlsx not present in workspace")
        sensors = extract_sensors(xlsx_path)
        self.assertEqual(len(sensors), 51)
        devices = extract_grouped_devices(xlsx_path)
        self.assertEqual(len(devices), 17)

if __name__ == "__main__":
    unittest.main()
