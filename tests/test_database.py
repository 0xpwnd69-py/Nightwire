import tempfile
import unittest
from pathlib import Path
from NIGHTWIRE.database.database import init_database, get_db_connection
from NIGHTWIRE.database.repositories import (
    ActionRepository, DeviceProfileRepository, TaskRepository,
    PresetRepository, CaptureRepository, SettingsRepository
)

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_nightwire.db"
        init_database(self.db_path)
        # Patch default connection target
        import NIGHTWIRE.database.repositories as repos
        self._orig_get_conn = repos.get_db_connection
        repos.get_db_connection = lambda: get_db_connection(self.db_path)

    def tearDown(self):
        import NIGHTWIRE.database.repositories as repos
        repos.get_db_connection = self._orig_get_conn
        self.temp_dir.cleanup()

    def test_action_lifecycle(self):
        action_id = ActionRepository.create_action(
            action_name="Test Action",
            target_device="192.168.1.50:5555",
            command_preview="echo test"
        )
        self.assertTrue(action_id)
        
        act = ActionRepository.get_action(action_id)
        self.assertEqual(act["action_name"], "Test Action")
        self.assertEqual(act["status"], "RUNNING")
        
        ActionRepository.update_action(
            action_id=action_id,
            status="SUCCEEDED",
            result="Output success",
            stdout="Output success"
        )
        updated = ActionRepository.get_action(action_id)
        self.assertEqual(updated["status"], "SUCCEEDED")
        self.assertEqual(updated["result"], "Output success")

        actions = ActionRepository.list_actions(limit=10)
        self.assertEqual(len(actions), 1)

        stats = ActionRepository.get_stats()
        self.assertEqual(stats["total"], 1)
        self.assertEqual(stats["succeeded"], 1)

        deleted = ActionRepository.clear_history()
        self.assertEqual(deleted, 1)
        self.assertEqual(len(ActionRepository.list_actions()), 0)

    def test_device_profile_upsert(self):
        DeviceProfileRepository.upsert_profile(
            serial="192.168.1.10:5555",
            nickname="Test Phone",
            model="Pixel 8",
            ip="192.168.1.10",
            port=5555
        )
        prof = DeviceProfileRepository.get_profile("192.168.1.10:5555")
        self.assertIsNotNone(prof)
        self.assertEqual(prof["nickname"], "Test Phone")
        self.assertEqual(prof["model"], "Pixel 8")

        DeviceProfileRepository.update_nickname("192.168.1.10:5555", "Renamed Phone")
        updated = DeviceProfileRepository.get_profile("192.168.1.10:5555")
        self.assertEqual(updated["nickname"], "Renamed Phone")

    def test_task_definitions_and_runs(self):
        defs = TaskRepository.list_definitions()
        self.assertGreaterEqual(len(defs), 1)

        tid = TaskRepository.create_definition(
            name="Custom Workflow",
            description="Testing workflow",
            category="custom",
            workflow_json='[{"name":"Battery","command":"battery"}]'
        )
        self.assertTrue(tid)
        t = TaskRepository.get_definition(tid)
        self.assertEqual(t["name"], "Custom Workflow")

        run_id = TaskRepository.start_run(tid, "Custom Workflow", "192.168.1.10:5555")
        self.assertTrue(run_id)
        TaskRepository.complete_run(run_id, "SUCCEEDED", "Completed step")
        runs = TaskRepository.list_runs()
        self.assertTrue(any(r["id"] == run_id for r in runs))

        TaskRepository.delete_definition(tid)
        self.assertIsNone(TaskRepository.get_definition(tid))

    def test_presets_repository(self):
        presets = PresetRepository.list_presets()
        self.assertGreaterEqual(len(presets), 1)
        
        pid = PresetRepository.create_preset("Custom Preset", "Desc", "Custom", ["ls", "/sdcard"])
        self.assertTrue(pid)
        p = PresetRepository.get_preset(pid)
        self.assertEqual(p["name"], "Custom Preset")
        self.assertEqual(p["is_readonly"], 0)

        deleted = PresetRepository.delete_preset(pid)
        self.assertTrue(deleted)

    def test_captures_repository(self):
        cid = CaptureRepository.add_capture(
            capture_type="screenshot",
            filename="screen_test.png",
            filepath="/tmp/screen_test.png",
            filesize=1024
        )
        self.assertTrue(cid)
        caps = CaptureRepository.list_captures()
        self.assertEqual(len(caps), 1)

        filepath = CaptureRepository.delete_capture(cid)
        self.assertEqual(filepath, "/tmp/screen_test.png")
        self.assertEqual(len(CaptureRepository.list_captures()), 0)

    def test_settings_repository(self):
        SettingsRepository.set("command_timeout_seconds", "30")
        val = SettingsRepository.get("command_timeout_seconds")
        self.assertEqual(val, "30")
        all_s = SettingsRepository.get_all()
        self.assertEqual(all_s.get("command_timeout_seconds"), "30")

if __name__ == "__main__":
    unittest.main()
