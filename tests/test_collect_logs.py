import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "collect_logs.py"
spec = importlib.util.spec_from_file_location("collect_logs", SCRIPT)
collect_logs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collect_logs)


class AnonymizeTests(unittest.TestCase):
    def test_replaces_ipv4_stably(self):
        text = "PS5 192.0.2.10 host 192.0.2.20 then PS5 again 192.0.2.10"
        cleaned = collect_logs.anonymize_text(text)
        self.assertNotIn("192.0.2.10", cleaned)
        self.assertNotIn("192.0.2.20", cleaned)
        self.assertEqual(cleaned.count("<IP-1>"), 2)
        self.assertIn("<IP-2>", cleaned)

    def test_replaces_mac_and_ipv6(self):
        text = "mac 02:00:5e:00:53:01 ll fe80::200:5eff:fe00:5301 global 2001:db8::1"
        cleaned = collect_logs.anonymize_text(text)
        self.assertNotIn("02:00:5e:00:53:01", cleaned)
        self.assertNotIn("fe80::200:5eff:fe00:5301", cleaned)
        self.assertNotIn("2001:db8::1", cleaned)
        self.assertIn("<MAC-1>", cleaned)

    def test_redacts_secrets_keeps_versions(self):
        text = "Authorization: Bearer abcdef123456 password=hunter2 firmware 13.00"
        cleaned = collect_logs.anonymize_text(text)
        self.assertNotIn("abcdef123456", cleaned)
        self.assertNotIn("hunter2", cleaned)
        self.assertIn("<redacted-secret>", cleaned)
        self.assertIn("13.00", cleaned)

    def test_dotenv_parser(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / ".env"
            p.write_text('# comment\nIFACE="eth0"\nTARGET_IP=192.0.2.10\n', encoding="utf-8")
            self.assertEqual(collect_logs.load_dotenv(p),
                             {"IFACE": "eth0", "TARGET_IP": "192.0.2.10"})


if __name__ == "__main__":
    unittest.main()
