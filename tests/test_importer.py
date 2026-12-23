import unittest
import os
import csv
from src.extractor import MQTTDeviceRecord
from src.importer import _log_result, get_completed_device_topics, load_config, SKIPPED_TOPICS

class TestImporter(unittest.TestCase):
    def setUp(self):
        self.test_log = "test_import_results.csv"
        if os.path.exists(self.test_log):
            os.remove(self.test_log)

    def tearDown(self):
        if os.path.exists(self.test_log):
            os.remove(self.test_log)

    def test_log_result_and_resume_tracking(self):
        dev1 = MQTTDeviceRecord(
            mqtt_topic="24E124445F512395",
            device_name="SG-NEA-MarketStreet-UC300-WaterLeak-L2",
            device_type="Water Leak Reader",
            remark="DI/DO",
            parameters=["gpio_in_1", "gpio_in_2", "gpio_in_3", "gpio_in_4"],
            source_rows=[351, 352, 353, 354],
            original_names=["name1", "name2", "name3", "name4"]
        )
        dev2 = MQTTDeviceRecord(
            mqtt_topic="24E124445F512448",
            device_name="SG-NEA-Berseh-UC300-WaterLeak",
            device_type="Water Leak Reader",
            remark="Modbus",
            parameters=["c_1", "c_2"],
            source_rows=[381, 382],
            original_names=["nameA", "nameB"]
        )

        _log_result(dev1, "SUCCESS", "Created with 4 params", log_file=self.test_log)
        _log_result(dev2, "FAILED", "Timeout error", log_file=self.test_log)

        completed = get_completed_device_topics(log_file=self.test_log)
        self.assertIn("24E124445F512395", completed)
        self.assertNotIn("24E124445F512448", completed)

    def test_skipped_topics_is_empty(self):
        self.assertEqual(len(SKIPPED_TOPICS), 0)

    def test_load_config_defaults(self):
        config = load_config()
        self.assertIn("facilitybot_url", config)
        self.assertIn("auth_state_file", config)
        self.assertIn("browser_channel", config)
        self.assertIn("delay_seconds", config)
        self.assertIn("app.facilitybot.co", config["facilitybot_url"])
        self.assertEqual(config["excel_path"], "NEA_FirePanel-1.xlsx")

if __name__ == "__main__":
    unittest.main()
