import time
import unittest
from unittest.mock import MagicMock, patch

from NIGHTWIRE.app import create_app
from NIGHTWIRE.core.adb_manager import ADBManager
from NIGHTWIRE.database.database import init_database
from NIGHTWIRE.services.qr_pairing import (
    QRPairingService,
    build_qr_matrix,
    generate_pairing_credentials,
    render_qr_data_uri,
    render_qr_svg,
)


class QrEncoderTests(unittest.TestCase):
    def test_generate_pairing_credentials_format(self):
        service_name, password, payload = generate_pairing_credentials()
        self.assertTrue(service_name.startswith("studio-"))
        self.assertGreaterEqual(len(password), 12)
        self.assertEqual(payload, f"WIFI:T:ADB;S:{service_name};P:{password};;")

    def test_build_qr_matrix_dimensions_and_finders(self):
        _, _, payload = generate_pairing_credentials()
        matrix = build_qr_matrix(payload)
        size = len(matrix)
        # Payload is ~43 bytes -> Version 4 (33x33) or Version 5 (37x37)
        self.assertIn(size, (29, 33, 37))
        self.assertTrue(all(len(row) == size for row in matrix))
        # Top-left finder corners are dark
        self.assertTrue(matrix[0][0])
        self.assertTrue(matrix[0][6])
        self.assertTrue(matrix[6][0])
        self.assertTrue(matrix[6][6])
        self.assertTrue(matrix[3][3])
        # Top-right & bottom-left finder centers are dark
        self.assertTrue(matrix[3][size - 4])
        self.assertTrue(matrix[size - 4][3])

    def test_render_qr_svg_and_data_uri(self):
        svg = render_qr_svg("WIFI:T:ADB;S:studio-abc1234567;P:SecretPass123456;;")
        self.assertTrue(svg.startswith("<svg "))
        self.assertIn('fill="#ffffff"', svg)
        self.assertIn('fill="#000000"', svg)
        uri = render_qr_data_uri("WIFI:T:ADB;S:studio-abc1234567;P:SecretPass123456;;")
        self.assertTrue(uri.startswith("data:image/svg+xml;base64,"))

    def test_oversized_payload_raises(self):
        with self.assertRaises(ValueError):
            build_qr_matrix("A" * 120)


class AdbMdnsAndPairQrTests(unittest.TestCase):
    def setUp(self):
        self.adb = ADBManager({"adb_path": "C:\\platform-tools\\adb.exe"})

    def test_mdns_services_parsing(self):
        sample = (
            "List of discovered mdns services\n"
            "studio-abcdefghij\t_adb-tls-pairing._tcp\t192.168.1.50:37123\n"
            "adb-R58N123-xyz\t_adb-tls-connect._tcp\t192.168.1.50:41235\n"
            "studio-v6test\t_adb-tls-pairing._tcp\t[fe80::1]:38999\n"
            "malformed_line\n"
        )
        with patch.object(self.adb, "run_raw", return_value=(0, sample, "")):
            services = self.adb.mdns_services()
        self.assertEqual(len(services), 3)
        self.assertEqual(services[0]["name"], "studio-abcdefghij")
        self.assertEqual(services[0]["type"], "_adb-tls-pairing._tcp")
        self.assertEqual(services[0]["host"], "192.168.1.50")
        self.assertEqual(services[0]["port"], 37123)
        self.assertEqual(services[2]["host"], "fe80::1")
        self.assertEqual(services[2]["port"], 38999)

    def test_pair_qr_accepts_alphanumeric_password(self):
        with patch.object(self.adb, "run", return_value="Successfully paired") as mock_run:
            out = self.adb.pair_qr("192.168.1.50", 37123, "AbCdEf123456")
            self.assertEqual(out, "Successfully paired")
            mock_run.assert_called_once_with(
                ["pair", "192.168.1.50:37123"],
                timeout=30,
                input_text="AbCdEf123456\n",
            )

    def test_pair_qr_rejects_invalid_password(self):
        with self.assertRaises(ValueError):
            self.adb.pair_qr("192.168.1.50", 37123, "")
        with self.assertRaises(ValueError):
            self.adb.pair_qr("192.168.1.50", 37123, "bad pass with spaces")


class QrPairingServiceTests(unittest.TestCase):
    def test_auto_pair_and_connect_flow(self):
        mock_adb = MagicMock()
        mock_dev = MagicMock()

        svc = QRPairingService(mock_adb, mock_dev, ttl_seconds=10)
        svc.POLL_INTERVAL_SECONDS = 0.05
        svc.CONNECT_WAIT_SECONDS = 1.0

        call_count = {"n": 0}
        captured = {}

        def fake_mdns():
            call_count["n"] += 1
            if call_count["n"] == 1:
                return []
            if call_count["n"] == 2:
                return [{
                    "name": captured["service_name"],
                    "type": "_adb-tls-pairing._tcp",
                    "host": "192.168.1.77",
                    "port": 39111,
                }]
            return [{
                "name": captured["service_name"],
                "type": "_adb-tls-connect._tcp",
                "host": "192.168.1.77",
                "port": 42222,
            }]

        mock_adb.mdns_services.side_effect = fake_mdns
        mock_adb.pair_qr.return_value = "Successfully paired to 192.168.1.77:39111"
        mock_adb.connect.return_value = "connected to 192.168.1.77:42222"

        started = svc.start_session()
        captured["service_name"] = started["service_name"]
        self.assertEqual(started["state"], "waiting")
        self.assertNotIn("password", started)

        deadline = time.time() + 3.0
        status = started
        while time.time() < deadline and status["state"] not in ("connected", "failed"):
            time.sleep(0.05)
            status = svc.get_status(started["session_id"])

        self.assertEqual(status["state"], "connected")
        self.assertEqual(status["paired_host"], "192.168.1.77")
        self.assertEqual(status["paired_port"], 39111)
        self.assertEqual(status["connect_port"], 42222)
        mock_adb.pair_qr.assert_called_once()
        mock_adb.connect.assert_called_once_with("192.168.1.77", 42222)
        mock_dev.refresh_devices.assert_called()

    def test_cancel_session(self):
        mock_adb = MagicMock()
        mock_adb.mdns_services.return_value = []
        mock_dev = MagicMock()
        svc = QRPairingService(mock_adb, mock_dev, ttl_seconds=30)
        started = svc.start_session()
        self.assertEqual(started["state"], "waiting")
        cancelled = svc.cancel_session(started["session_id"])
        self.assertEqual(cancelled["state"], "cancelled")
        self.assertNotIn("password", cancelled)


class QrPairingApiTests(unittest.TestCase):
    def setUp(self):
        init_database()
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_index_contains_qr_option(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Pair with QR Code", res.data)
        self.assertIn(b"Pair with Code", res.data)

    def test_qr_endpoints_lifecycle(self):
        adb_mgr = self.app.extensions["adb_manager"]
        with patch.object(adb_mgr, "mdns_services", return_value=[]):
            start_res = self.client.post("/api/pair/qr/start", json={})
            self.assertEqual(start_res.status_code, 200)
            start_data = start_res.get_json()
            self.assertTrue(start_data["ok"])
            session = start_data["session"]
            sid = session["session_id"]
            self.assertEqual(session["state"], "waiting")
            self.assertTrue(session["svg_data_uri"].startswith("data:image/svg+xml;base64,"))
            self.assertNotIn("password", session)

            status_res = self.client.get(f"/api/pair/qr/status?session_id={sid}")
            self.assertEqual(status_res.status_code, 200)
            self.assertEqual(status_res.get_json()["session"]["state"], "waiting")

            cancel_res = self.client.post("/api/pair/qr/cancel", json={"session_id": sid})
            self.assertEqual(cancel_res.status_code, 200)
            self.assertEqual(cancel_res.get_json()["session"]["state"], "cancelled")


if __name__ == "__main__":
    unittest.main()
