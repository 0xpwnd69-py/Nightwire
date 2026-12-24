import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from NIGHTWIRE.app import create_app
from NIGHTWIRE.database.database import init_database
from NIGHTWIRE.services.terminal_service import TerminalService
from NIGHTWIRE.services.camera_service import CameraService

class TerminalAndCameraTests(unittest.TestCase):
    def setUp(self):
        init_database()
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_terminal_exec_empty_command(self):
        res = self.client.post("/api/terminal/exec", json={"command": "", "cwd": "/sdcard"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["cwd"], "/sdcard")

    def test_terminal_service_cd_handling(self):
        mock_adb = MagicMock()
        mock_adb.shell.return_value = "/sdcard/Download"
        service = TerminalService(mock_adb)

        res = service.execute_command(
            serial="192.168.1.50:5555",
            command="cd Download",
            cwd="/sdcard"
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["cwd"], "/sdcard/Download")

    def test_terminal_service_normal_command(self):
        mock_adb = MagicMock()
        mock_adb.executable.return_value = "adb.exe"
        mock_adb.run_raw.return_value = (0, "Linux localhost 5.10.0\n", "")
        service = TerminalService(mock_adb)

        res = service.execute_command(
            serial="192.168.1.50:5555",
            command="uname -a",
            cwd="/sdcard"
        )
        self.assertTrue(res["ok"])
        self.assertIn("Linux", res["stdout"])
        self.assertEqual(res["returncode"], 0)

    @patch.object(CameraService, "take_camera_photo")
    def test_camera_snap_endpoint(self, mock_snap):
        mock_snap.return_value = {
            "id": "c-123",
            "filename": "camera_photo_20261025.jpg",
            "filepath": "captures/camera_photo_20261025.jpg",
            "filesize": 102400,
            "method": "android_shutter",
            "view_url": "/api/captures/view/camera_photo_20261025.jpg",
            "download_url": "/api/download?path=captures/camera_photo_20261025.jpg",
            "timestamp": "20261025_140000"
        }

        # Mock resolve_target so no physical device is required
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/snap", json={"camera_id": "0", "method": "auto"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertIn("camera_photo", data["result"]["filename"])

    @patch.object(CameraService, "toggle_torch")
    def test_camera_torch_endpoint(self, mock_torch):
        mock_torch.return_value = {"ok": True, "state": "on", "details": "Torch activated"}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/torch", json={"state": "on"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["result"]["state"], "on")

    @patch.object(CameraService, "vibrate")
    def test_camera_vibrate_endpoint(self, mock_vib):
        mock_vib.return_value = {"ok": True, "duration_ms": 600, "message": "Vibrated"}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/vibrate", json={"duration_ms": 600})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    @patch.object(CameraService, "tts_speak")
    def test_camera_tts_endpoint(self, mock_tts):
        mock_tts.return_value = {"ok": True, "method": "termux_tts", "message": "Spoke: Alert"}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/tts", json={"text": "Alert"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    @patch.object(CameraService, "set_cctv_mode")
    def test_cctv_mode_endpoint(self, mock_cctv):
        mock_cctv.return_value = {"ok": True, "enabled": True, "message": "Sentinel active"}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/cctv-mode", json={"enabled": True})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    @patch.object(CameraService, "wake_screen")
    def test_screen_wake_endpoint(self, mock_wake):
        mock_wake.return_value = {"ok": True, "message": "Woken"}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/screen", json={"action": "wake"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    @patch.object(CameraService, "flip_lens")
    def test_camera_flip_lens_endpoint(self, mock_flip):
        mock_flip.return_value = {"ok": True, "message": "Switched to Front Camera (ID 1)."}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/flip-lens", json={"lens": "front"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    def test_remote_screen_frame_endpoint(self):
        remote_svc = self.app.extensions["remote_control_service"]
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
        remote_svc.get_live_frame = MagicMock(return_value=fake_png)
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.get("/api/remote/screen/frame")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, "image/png")
        self.assertEqual(res.data, fake_png)

    def test_remote_screen_size_endpoint(self):
        remote_svc = self.app.extensions["remote_control_service"]
        remote_svc.get_screen_size = MagicMock(return_value=(1080, 2400))
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.get("/api/remote/screen/size")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["width"], 1080)
        self.assertEqual(data["height"], 2400)

    def test_remote_input_tap_endpoint(self):
        remote_svc = self.app.extensions["remote_control_service"]
        remote_svc.tap = MagicMock(return_value={"ok": True, "x": 500, "y": 800})
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/remote/input/tap", json={"x": 500, "y": 800})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    def test_remote_input_swipe_endpoint(self):
        remote_svc = self.app.extensions["remote_control_service"]
        remote_svc.swipe = MagicMock(return_value={"ok": True, "x1": 100, "y1": 500, "x2": 100, "y2": 100, "duration_ms": 300})
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/remote/input/swipe", json={"x1": 100, "y1": 500, "x2": 100, "y2": 100, "duration_ms": 300})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    def test_remote_input_keyevent_endpoint(self):
        remote_svc = self.app.extensions["remote_control_service"]
        remote_svc.keyevent = MagicMock(return_value={"ok": True, "keycode": 4})
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/remote/input/keyevent", json={"keycode": 4})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    def test_remote_input_text_endpoint(self):
        remote_svc = self.app.extensions["remote_control_service"]
        remote_svc.send_text = MagicMock(return_value={"ok": True, "text": "Hello"})
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/remote/input/text", json={"text": "Hello"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    @patch.object(CameraService, "open_camera")
    def test_camera_open_endpoint(self, mock_open):
        mock_open.return_value = {"ok": True, "message": "Camera launched successfully."}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/open", json={"lens": "1"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    def test_camera_service_coords_and_ensure_lens(self):
        mock_adb = MagicMock()
        mock_adb.shell.return_value = "Physical size: 720x1608\n"
        service = CameraService(mock_adb, Path("captures"))
        cx, cy = service._get_switch_coords("192.168.1.50:5555")
        self.assertTrue(cx > 0)
        self.assertTrue(cy > 0)

        # Ensure lens switching calls input tap when lens needs change
        service._current_lens["192.168.1.50:5555"] = "rear"
        result_lens = service._ensure_camera_lens("192.168.1.50:5555", target="front")
        self.assertEqual(result_lens, "front")
        mock_adb.shell.assert_called()

    @patch.object(CameraService, "play_alert_sound")
    def test_camera_sound_alert_endpoint(self, mock_snd):
        mock_snd.return_value = {"ok": True, "sound": "alarm", "message": "Playing alarm"}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/sound-alert", json={"sound": "alarm"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

    @patch.object(CameraService, "stop_audio")
    def test_camera_stop_audio_endpoint(self, mock_stop):
        mock_stop.return_value = {"ok": True, "message": "Speaker audio silenced."}
        dev_mgr = self.app.extensions["device_manager"]
        dev_mgr.resolve_target = MagicMock(return_value="192.168.1.50:5555")

        res = self.client.post("/api/camera/stop-audio")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["ok"])

if __name__ == "__main__":
    unittest.main()

