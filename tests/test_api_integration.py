import json
import unittest
from unittest.mock import patch
from NIGHTWIRE.app import create_app
from NIGHTWIRE.database.database import init_database

class ApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        init_database()
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_index_page_serves_html(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"NIGHTWIRE", res.data)
        self.assertIn(b"OMEGA", res.data)

    def test_status_endpoint(self):
        res = self.client.get("/api/status")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("ok", data)
        self.assertIn("devices", data)
        self.assertIn("laptop_ip", data)
        self.assertIn("actions", data)

    def test_system_health_endpoint(self):
        res = self.client.get("/api/system/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertIn("python_version", data)
        self.assertIn("os_platform", data)
        self.assertIn("database_size_bytes", data)

    def test_events_endpoint(self):
        res = self.client.get("/api/events?since_id=0")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertIsInstance(data["events"], list)

    def test_tcp_probe_validation(self):
        # Public IP should be rejected by validation
        res = self.client.post("/api/tcp-check", json={"host": "8.8.8.8", "port": 80})
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data["ok"])
        self.assertIn("private LAN", data["error"])

    def test_reboot_requires_confirmation(self):
        res = self.client.post("/api/reboot", json={"confirm": False})
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertIn("confirmation", data["error"].lower())

    def test_install_requires_confirmation(self):
        res = self.client.post("/api/install", json={"path": "C:/test.apk", "confirm": False})
        self.assertEqual(res.status_code, 400)

    def test_uninstall_requires_confirmation(self):
        res = self.client.post("/api/uninstall", json={"package": "com.test.app", "confirm": False})
        self.assertEqual(res.status_code, 400)

    def test_safe_command_allowlist_enforcement(self):
        res = self.client.post("/api/safe-command", json={"command": "unauthorized_rm_rf"})
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertIn("not in the safe", data["error"])

    def test_console_presets_list(self):
        res = self.client.get("/api/console/presets")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(len(data["presets"]), 1)

    def test_automation_tasks_list(self):
        res = self.client.get("/api/automation/tasks")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(len(data["tasks"]), 1)

    def test_history_list_endpoint(self):
        res = self.client.get("/api/history/list")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertIn("actions", data)
        self.assertIn("stats", data)

    def test_export_endpoint(self):
        res = self.client.post("/api/export", json={"type": "actions", "format": "json"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertIn("download_url", data["export"])

if __name__ == "__main__":
    unittest.main()
