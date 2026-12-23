import unittest
import os
from src.extractor import MQTTDeviceRecord
from src.validator import (
    validate_single_device,
    split_devices,
    export_validation_csvs,
    load_valid_devices
)

class TestValidator(unittest.TestCase):
    def test_valid_device(self):
        dev = MQTTDeviceRecord(
            mqtt_topic="24E124445F512474",
            device_name="SG-NEA-GeylangSerai-UC300-WaterLeak",
            device_type="Water Leak Reader",
            remark="DI/DO",
            parameters=["gpio_in_1", "gpio_in_2"],
            source_rows=[344, 345],
            original_names=["name1", "name2"]
        )
        is_valid, errors = validate_single_device(dev)
        self.assertTrue(is_valid)
        self.assertEqual(errors, [])

    def test_invalid_topic_empty_or_bad_format(self):
        dev_empty = MQTTDeviceRecord(
            mqtt_topic="",
            device_name="Device 1",
            device_type="Type",
            remark="",
            parameters=["gpio_in_1"],
            source_rows=[1],
            original_names=["name"]
        )
        is_valid, errors = validate_single_device(dev_empty)
        self.assertFalse(is_valid)
        self.assertTrue(any("MQTT Topic is empty" in e for e in errors))

        dev_bad_hex = MQTTDeviceRecord(
            mqtt_topic="24E124445F51ZZZZ",  # contains non-hex Z
            device_name="Device 2",
            device_type="Type",
            remark="",
            parameters=["gpio_in_1"],
            source_rows=[2],
            original_names=["name"]
        )
        is_valid, errors = validate_single_device(dev_bad_hex)
        self.assertFalse(is_valid)
        self.assertTrue(any("16 hex characters" in e for e in errors))

    def test_invalid_empty_device_name(self):
        dev = MQTTDeviceRecord(
            mqtt_topic="24E124445F512474",
            device_name="   ",
            device_type="Type",
            remark="",
            parameters=["gpio_in_1"],
            source_rows=[1],
            original_names=["name"]
        )
        is_valid, errors = validate_single_device(dev)
        self.assertFalse(is_valid)
        self.assertTrue(any("Device Name is empty" in e for e in errors))

    def test_invalid_duplicate_parameters(self):
        dev = MQTTDeviceRecord(
            mqtt_topic="24E124445F512474",
            device_name="Device 1",
            device_type="Type",
            remark="",
            parameters=["gpio_in_1", "gpio_in_2", "gpio_in_1"],  # duplicate gpio_in_1
            source_rows=[1, 2, 3],
            original_names=["name1", "name2", "name3"]
        )
        is_valid, errors = validate_single_device(dev)
        self.assertFalse(is_valid)
        self.assertTrue(any("Duplicate parameter" in e for e in errors))

    def test_valid_device_without_parameters(self):
        dev = MQTTDeviceRecord(
            mqtt_topic="onepunggol01",
            device_name="Device 1",
            device_type="Type",
            remark="",
            parameters=[],
            source_rows=[1],
            original_names=["name"],
            is_legacy=False,
        )
        is_valid, errors = validate_single_device(dev)
        self.assertTrue(is_valid)
        self.assertEqual(errors, [])

    def test_split_devices(self):
        d_valid = MQTTDeviceRecord(
            mqtt_topic="24E124445F512474",
            device_name="Valid Device",
            device_type="Type",
            remark="",
            parameters=["gpio_in_1"],
            source_rows=[1],
            original_names=["n"]
        )
        d_invalid = MQTTDeviceRecord(
            mqtt_topic="",
            device_name="Invalid Device",
            device_type="Type",
            remark="",
            parameters=[],
            source_rows=[2],
            original_names=["n"]
        )
        valid, invalid = split_devices([d_valid, d_invalid])
        self.assertEqual(len(valid), 1)
        self.assertEqual(len(invalid), 1)
        self.assertEqual(valid[0].mqtt_topic, "24E124445F512474")
        self.assertEqual(invalid[0][0].device_name, "Invalid Device")

    def test_export_and_load_valid_devices(self):
        v_path = "test_devices_valid.csv"
        inv_path = "test_devices_invalid.csv"
        try:
            d1 = MQTTDeviceRecord(
                mqtt_topic="24E124445F512474",
                device_name="Device 1",
                device_type="Water Leak Reader",
                remark="DI/DO",
                parameters=["gpio_in_1", "gpio_in_2"],
                source_rows=[344, 345],
                original_names=["Device 1", "Device 1"]
            )
            d_bad = MQTTDeviceRecord(
                mqtt_topic="BAD_TOPIC",
                device_name="Device Bad",
                device_type="Type",
                remark="Remark",
                parameters=["p1"],
                source_rows=[350],
                original_names=["Bad"]
            )
            export_validation_csvs([d1], [(d_bad, ["Topic invalid"])], valid_path=v_path, invalid_path=inv_path)

            self.assertTrue(os.path.exists(v_path))
            self.assertTrue(os.path.exists(inv_path))

            loaded = load_valid_devices(valid_path=v_path)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].mqtt_topic, "24E124445F512474")
            self.assertEqual(loaded[0].device_name, "Device 1")
            self.assertEqual(loaded[0].parameters, ["gpio_in_1", "gpio_in_2"])
            self.assertEqual(loaded[0].device_type, "Water Leak Reader")
            self.assertEqual(loaded[0].remark, "DI/DO")
            self.assertEqual(loaded[0].source_rows, [344, 345])

            with open(inv_path, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertIn("BAD_TOPIC", content)
                self.assertIn("Topic invalid", content)
        finally:
            if os.path.exists(v_path):
                os.remove(v_path)
            if os.path.exists(inv_path):
                os.remove(inv_path)

if __name__ == "__main__":
    unittest.main()
