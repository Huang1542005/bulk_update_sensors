import unittest
import os
import csv
from src.updater import is_h2s_present, _log_audit_result

class TestUpdater(unittest.TestCase):
    def setUp(self):
        self.test_log = "test_audit_h2s.csv"
        if os.path.exists(self.test_log):
            os.remove(self.test_log)

    def tearDown(self):
        if os.path.exists(self.test_log):
            os.remove(self.test_log)

    def test_is_h2s_present(self):
        self.assertTrue(is_h2s_present(["Score", "h2s"]))
        self.assertTrue(is_h2s_present(["H2S"]))
        self.assertTrue(is_h2s_present(["  h2s  ", "gpio_in_1"]))
        self.assertFalse(is_h2s_present(["Score", "gpio_in_1"]))
        self.assertFalse(is_h2s_present([]))

    def test_log_audit_result(self):
        _log_audit_result(
            sensor_name="hdb_hub sensor 2",
            topic="fcb_topic/2CD3AD0AB5A0",
            existing_params=["Score"],
            status="ADDED",
            message="Successfully added parameter 'h2s'",
            log_file=self.test_log
        )
        self.assertTrue(os.path.exists(self.test_log))
        with open(self.test_log, "r", encoding="utf-8") as f:
            reader = list(csv.reader(f))
            self.assertEqual(len(reader), 2)  # Header + 1 data row
            self.assertEqual(reader[1][1], "hdb_hub sensor 2")
            self.assertEqual(reader[1][4], "ADDED")

if __name__ == "__main__":
    unittest.main()
