import tempfile
import unittest
from pathlib import Path
from NIGHTWIRE.services.battery import parse_battery_dumpsys
from NIGHTWIRE.services.storage import parse_df_output
from NIGHTWIRE.services.export_manager import ExportManagerService
from NIGHTWIRE.services.logcat import LogcatService

class ServiceTests(unittest.TestCase):
    def test_battery_dumpsys_parsing(self):
        sample = """
Current Battery Service state:
  AC powered: false
  USB powered: true
  Wireless powered: false
  Max charging current: 500000
  Max charging voltage: 5000000
  Charge counter: 3450000
  status: 2
  health: 2
  present: true
  level: 85
  scale: 100
  voltage: 4150
  temperature: 285
  technology: Li-ion
"""
        parsed = parse_battery_dumpsys(sample)
        self.assertEqual(parsed["level"], 85)
        self.assertEqual(parsed["percentage"], 85)
        self.assertEqual(parsed["status"], "Charging")
        self.assertEqual(parsed["health"], "Good")
        self.assertEqual(parsed["voltage"], "4.15 V")
        self.assertEqual(parsed["temperature_c"], "28.5 °C")
        self.assertTrue(parsed["usb_powered"])
        self.assertFalse(parsed["ac_powered"])

    def test_df_storage_parsing(self):
        sample = """
Filesystem      Size  Used Avail Use% Mounted on
/dev/block/dm-0 110G   45G   65G  41% /data
/dev/fuse       110G   45G   65G  41% /sdcard
"""
        parsed = parse_df_output(sample)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["mounted_on"], "/data")
        self.assertEqual(parsed[0]["size"], "110G")
        self.assertEqual(parsed[1]["mounted_on"], "/sdcard")
        self.assertEqual(parsed[1]["use_pct"], "41%")

    def test_export_manager(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp = ExportManagerService(Path(tmp))
            res_txt = exp.export_packages(["com.example.one", "com.example.two"], format_type="txt")
            self.assertTrue(Path(res_txt["filepath"]).is_file())
            content = Path(res_txt["filepath"]).read_text(encoding="utf-8")
            self.assertIn("com.example.one", content)

            res_csv = exp.export_packages(["com.example.one"], format_type="csv")
            self.assertTrue(Path(res_csv["filepath"]).is_file())

            report_data = {
                "timestamp": "2026-10-25 12:00:00",
                "overall_status": "PASS",
                "target_device": "192.168.1.50:5555",
                "checks": [
                    {"check": "ADB", "status": "PASS", "summary": "Ready"}
                ]
            }
            res_rep = exp.export_diagnostics(report_data, format_type="txt")
            self.assertTrue(Path(res_rep["filepath"]).is_file())

if __name__ == "__main__":
    unittest.main()
