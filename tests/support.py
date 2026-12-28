import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "example.json"

    def run_cli(self, code, reason, *args, **env):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "retrieval_replay", *args],
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
            env={**os.environ, **env},
        )
        self.assertEqual((result.returncode, result.stderr), (code, ""), result)
        self.assertIn(reason, result.stdout)
        return result.stdout
