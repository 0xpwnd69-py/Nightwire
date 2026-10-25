import unittest
from unittest.mock import patch, MagicMock
from NIGHTWIRE.adb import ADB, ADBError

class ADBTests(unittest.TestCase):
    def setUp(self):
        self.adb = ADB({"adb_path": "", "command_timeout_seconds": 1, "output_limit_chars": 200})

    @patch("NIGHTWIRE.adb.subprocess.run")
    @patch.object(ADB, "executable", return_value="C:/platform-tools/adb.exe")
    def test_run_uses_argument_array_and_no_shell(self, exe, run):
        run.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
        self.assertEqual(self.adb.run(["devices", "-l"]), "ok")
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["C:/platform-tools/adb.exe", "devices", "-l"])
        self.assertFalse(kwargs["shell"])

    @patch("NIGHTWIRE.adb.subprocess.run")
    @patch.object(ADB, "executable", return_value="adb.exe")
    def test_nonzero_exit_becomes_error(self, exe, run):
        run.return_value = MagicMock(returncode=1, stdout="", stderr="no devices")
        with self.assertRaisesRegex(ADBError, "no devices"):
            self.adb.run(["devices"])

    @patch("NIGHTWIRE.adb.subprocess.run", side_effect=__import__("subprocess").TimeoutExpired("adb", 1))
    @patch.object(ADB, "executable", return_value="adb.exe")
    def test_timeout_becomes_error(self, exe, run):
        with self.assertRaisesRegex(ADBError, "timed out"):
            self.adb.run(["devices"])

    @patch.object(ADB, "devices", return_value=[{"serial": "192.168.1.3:5555", "state": "offline", "details": ""}])
    def test_disconnected_device_is_reported(self, devices):
        with self.assertRaisesRegex(ADBError, "No authorized device"):
            self.adb.target()

if __name__ == "__main__":
    unittest.main()
