import os
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = ROOT / "docker-entrypoint.sh"


STUB_PYTHON = textwrap.dedent(
    """\
    #!/bin/sh
    printf '%s\\n' "$*" >> "$RECORD_FILE"
    case "$*" in
      *webui.py*) exit 0 ;;
      *blu_autoload.py*--loop*) exit "${STUB_EXIT:-2}" ;;
      *) exit 0 ;;
    esac
    """
)


class EntrypointTests(unittest.TestCase):
    def run_entrypoint(self, extra_env, unset=()):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stub_dir = tmp_path / "bin"
            stub_dir.mkdir()
            stub = stub_dir / "python3"
            stub.write_text(STUB_PYTHON, encoding="utf-8")
            stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
            record = tmp_path / "record.txt"
            data_dir = tmp_path / "data"
            env = os.environ.copy()
            env["PATH"] = str(stub_dir) + os.pathsep + env.get("PATH", "")
            env["RECORD_FILE"] = str(record)
            env["APP_DIR"] = str(ROOT)
            env["DATA_DIR"] = str(data_dir)
            env.update(extra_env)
            for key in unset:
                env.pop(key, None)
            proc = subprocess.run(
                ["sh", str(ENTRYPOINT)],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            recorded = record.read_text(encoding="utf-8") if record.is_file() else ""
            return proc, recorded, data_dir.is_dir()

    def test_default_headless_loop_runs_blu_autoload_only(self):
        proc, recorded, data_created = self.run_entrypoint({"WEBUI_ENABLED": "0", "STUB_EXIT": "2"})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("blu_autoload.py --loop", recorded)
        self.assertNotIn("webui.py", recorded)
        self.assertFalse(data_created)
        self.assertIn("Configuration error (exit 2)", proc.stdout)

    def test_unset_webui_enabled_stays_headless(self):
        proc, recorded, data_created = self.run_entrypoint({"STUB_EXIT": "2"}, unset=("WEBUI_ENABLED",))
        self.assertIn("blu_autoload.py --loop", recorded)
        self.assertNotIn("webui.py", recorded)
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(data_created)

    def test_webui_enabled_starts_webui_and_creates_data_dir(self):
        for value in ("1", "true", "YES"):
            proc, recorded, data_created = self.run_entrypoint({"WEBUI_ENABLED": value})
            self.assertEqual(proc.returncode, 0, value + proc.stderr)
            self.assertIn("webui.py", recorded)
            self.assertNotIn("blu_autoload.py --loop", recorded)
            self.assertTrue(data_created, value)

    def test_headless_does_not_treat_other_values_as_enabled(self):
        proc, recorded, _ = self.run_entrypoint({"WEBUI_ENABLED": "false", "STUB_EXIT": "2"})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("blu_autoload.py --loop", recorded)
        self.assertNotIn("webui.py", recorded)


if __name__ == "__main__":
    unittest.main()
