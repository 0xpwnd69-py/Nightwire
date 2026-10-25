import unittest
from nightwire.validation import (valid_port, valid_pairing_code, valid_package,
                                  valid_shared_path, valid_private_ipv4)

class ValidationTests(unittest.TestCase):
    def test_port_bounds(self):
        self.assertEqual(valid_port("5555"), 5555)
        for v in ("0", "65536", "abc"):
            with self.assertRaises(ValueError): valid_port(v)
    def test_pairing_code(self):
        self.assertEqual(valid_pairing_code("123456"), "123456")
        for v in ("12345", "1234567", "abcdef"):
            with self.assertRaises(ValueError): valid_pairing_code(v)
    def test_package(self):
        self.assertEqual(valid_package("com.example.app"), "com.example.app")
        for v in ("com", "foo; rm -rf /", "../bad"):
            with self.assertRaises(ValueError): valid_package(v)
    def test_shared_storage_traversal(self):
        self.assertEqual(valid_shared_path("/sdcard/Download/a.txt"), "/sdcard/Download/a.txt")
        for v in ("/data/data/com.app", "/sdcard/../data", "/sdcard/Download/../../secret"):
            with self.assertRaises(ValueError): valid_shared_path(v)
    def test_private_ip_only(self):
        self.assertEqual(valid_private_ipv4("192.168.1.5"), "192.168.1.5")
        for v in ("8.8.8.8", "127.0.0.1", "::1", "169.254.1.2"):
            with self.assertRaises(ValueError): valid_private_ipv4(v)

if __name__ == "__main__": unittest.main()
