import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from python_versions_benchmark import atomic_json, oracle

ROOT = Path(__file__).resolve().parents[1]


class PythonVersionBenchmarkTests(unittest.TestCase):
    def test_independent_oracle_has_exact_cli_format(self):
        self.assertEqual(oracle(0), b"0\n")
        self.assertEqual(oracle(1), b"1\n")
        self.assertEqual(oracle(100), b"354224848179261915075\n")

    def test_existing_results_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "results.json"
            atomic_json(output, {"sentinel": "preserve"})
            result = subprocess.run(
                [sys.executable, str(ROOT / "bench/python_versions_benchmark.py"),
                 "--output", str(output)],
                cwd=ROOT, text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("output already exists", result.stderr)
            self.assertEqual(json.loads(output.read_text()), {"sentinel": "preserve"})

    def test_duplicate_versions_fail_before_environment_setup(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "bench/python_versions_benchmark.py"),
             "--versions", "3.15.2", "3.15.2"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicates", result.stderr)
