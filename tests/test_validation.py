import unittest
from NIGHTWIRE.validation import (
    valid_port, valid_pairing_code, valid_package,
    valid_shared_path, valid_private_ipv4, sanitize_filename
)

class ValidationTests(unittest.TestCase):
    def test_port_bounds(self):
        self.assertEqual(valid_port("5555"), 5555)
        for v in ("0", "65536", "abc", "-1", "70000"):
            with self.assertRaises(ValueError):
                valid_port(v)

    def test_pairing_code(self):
        self.assertEqual(valid_pairing_code("123456"), "123456")
        for v in ("12345", "1234567", "abcdef", "12 456"):
            with self.assertRaises(ValueError):
                valid_pairing_code(v)

    def test_package(self):
        self.assertEqual(valid_package("com.example.app"), "com.example.app")
        self.assertEqual(valid_package("org.nightwire.omega_lab.v2"), "org.nightwire.omega_lab.v2")
        for v in ("com", "foo; rm -rf /", "../bad", "12345", ""):
            with self.assertRaises(ValueError):
                valid_package(v)

    def test_shared_storage_traversal(self):
        self.assertEqual(valid_shared_path("/sdcard/Download/a.txt"), "/sdcard/Download/a.txt")
        self.assertEqual(valid_shared_path("/sdcard"), "/sdcard")
        self.assertEqual(valid_shared_path("/storage/emulated/0/DCIM"), "/storage/emulated/0/DCIM")
        for v in ("/data/data/com.app", "/sdcard/../data", "/sdcard/Download/../../secret", "/etc/passwd"):
            with self.assertRaises(ValueError):
                valid_shared_path(v)

    def test_private_ip_only(self):
        self.assertEqual(valid_private_ipv4("192.168.1.5"), "192.168.1.5")
        self.assertEqual(valid_private_ipv4("10.0.0.1"), "10.0.0.1")
        self.assertEqual(valid_private_ipv4("172.16.5.20"), "172.16.5.20")
        for v in ("8.8.8.8", "127.0.0.1", "::1", "169.254.1.2", "not-an-ip"):
            with self.assertRaises(ValueError):
                valid_private_ipv4(v)

    def test_sanitize_filename(self):
        self.assertEqual(sanitize_filename("valid_name.apk"), "valid_name.apk")
        self.assertEqual(sanitize_filename("bad:name?.txt"), "badname.txt")
        self.assertEqual(sanitize_filename("../secret/test.png"), "secrettest.png")

if __name__ == "__main__":
    unittest.main()
