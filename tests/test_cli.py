import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from sb3topy import main


class CliTests(unittest.TestCase):
    def run_module(self, *args):
        root = Path(__file__).resolve().parents[1]
        python_path = str(root / "src")
        if os.environ.get("PYTHONPATH"):
            python_path += os.pathsep + os.environ["PYTHONPATH"]
        return subprocess.run(
            [sys.executable, "-m", "sb3topy", *args],
            cwd=root,
            env={**os.environ, "PYTHONPATH": python_path},
            check=False,
            capture_output=True,
            text=True,
        )

    def test_cli_returns_zero_after_success(self):
        with mock.patch("sb3topy.main.main", return_value=True):
            self.assertEqual(main.cli([]), 0)

    def test_cli_returns_nonzero_after_failure(self):
        with mock.patch("sb3topy.main.main", return_value=False):
            self.assertEqual(main.cli([]), 1)

    def test_module_entry_point_returns_nonzero_without_a_project(self):
        result = self.run_module()

        self.assertEqual(result.returncode, 1)
        self.assertIn("project url/path was not provided", result.stderr)

    def test_module_help_returns_zero(self):
        result = self.run_module("--help")

        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: sb3topy", result.stdout)


if __name__ == "__main__":
    unittest.main()
