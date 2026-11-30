import copy
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_driver():
    spec = importlib.util.spec_from_file_location("arithmetic_benchmark", ROOT / "bench/arithmetic_benchmark.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ArithmeticValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver = load_driver()

    def payload(self):
        # Deliberately synthetic unit-test schema fixture, never a measurement.
        return {"samples_ns": [1000000, 3000000], "result": "55", "capacity": 32,
                "verified_iterations": 3, "buffer_growths": 0, "clock": "test-clock"}

    def test_validates_and_summarizes_worker_samples(self):
        result = self.driver.validate_worker_result(self.payload(), "55", 32, 2, 1)
        self.assertEqual(result["samples_ns"], [1000000, 3000000])
        self.assertEqual(result["median_ms"], 2.0)
        self.assertEqual(result["min_ms"], 1.0)
        self.assertEqual(result["max_ms"], 3.0)
        self.assertEqual(result["buffer_growths"], 0)

    def test_rejects_incorrect_or_unverified_results(self):
        for key, value in (("result", "54"), ("capacity", 64), ("verified_iterations", 2),
                           ("buffer_growths", 1), ("clock", "")):
            with self.subTest(key=key):
                payload = self.payload()
                payload[key] = value
                with self.assertRaises(ValueError):
                    self.driver.validate_worker_result(payload, "55", 32, 2, 1)

    def test_rejects_invalid_raw_samples(self):
        for samples in ([1], [True, 3], [-1, 3], [1.5, 3], [math.nan, 3]):
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                payload = self.payload()
                payload["samples_ns"] = samples
                self.driver.validate_worker_result(payload, "55", 32, 2, 1)

    def test_independent_oracle_and_capacity(self):
        for n, expected in ((0, "0"), (1, "1"), (2, "1"), (10, "55"),
                            (100, "354224848179261915075")):
            digits, capacity = self.driver.make_input(n)
            self.assertEqual(digits, expected)
            self.assertGreaterEqual(capacity, 32)
            self.assertEqual(capacity & (capacity - 1), 0)
            self.assertGreater(capacity, len(digits))


class ArithmeticDriverIntegrationTests(unittest.TestCase):
    def run_driver(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "bench/arithmetic_benchmark.py"), *args],
                              cwd=ROOT, text=True, capture_output=True, timeout=120)

    def test_timer_excludes_process_startup_with_a_real_kernel(self):
        result = self.run_driver("--implementations", "c", "--indices", "1000",
                                 "--runs", "2", "--warmups", "1", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["benchmark_kind"], "arithmetic-only")
        self.assertEqual(report["timing_boundary"], "preloaded worker in-process clock")
        self.assertEqual(report["included"], ["iterative digit addition, carry propagation, and loop control"])
        self.assertTrue(report["excluded"])
        self.assertEqual(len(report["results"][0]["c"]["samples_ns"]), 2)

    def test_real_all_runtime_kernel_workers(self):
        result = self.run_driver("--indices", "0", "1000", "--runs", "2", "--warmups", "1", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["benchmark_kind"], "arithmetic-only")
        self.assertEqual(len(report["implementations"]), 11)
        self.assertEqual([row["n"] for row in report["results"]], [0, 1000])
        for row in report["results"]:
            for name in report["implementations"]:
                entry = row[name]
                self.assertEqual(len(entry["samples_ns"]), 2)
                self.assertEqual(entry["verified_iterations"], 3)
                self.assertEqual(entry["buffer_growths"], 0)
                self.assertGreaterEqual(entry["median_ms"], 0)
        self.assertIn("explicit buffer allocation", report["excluded"])

    def test_atomic_separate_output_and_no_accidental_overwrite(self):
        scratch = Path.home() / ".hermes/cache/scratch"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            target = Path(directory) / "arithmetic.json"
            result = self.run_driver("--implementations", "python", "--indices", "10",
                                     "--runs", "2", "--warmups", "0", "--output", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(target.read_text())
            self.assertEqual(report["implementations"], ["python"])
            self.assertEqual(report["results"][0]["digits"], 2)
            original = target.read_bytes()
            refused = self.run_driver("--implementations", "python", "--indices", "10",
                                      "--runs", "1", "--warmups", "0", "--output", str(target))
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(target.read_bytes(), original)

    def test_missing_selected_runtime_is_reported_before_worker_launch(self):
        result = self.run_driver("--implementations", "node", "--worker-dir", "/nonexistent/workers",
                                 "--indices", "10", "--node", "hermes-missing-node-for-test")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("node.js runtime not found", result.stderr.lower())
        self.assertEqual(result.stdout, "")

    def test_worker_failure_produces_no_result(self):
        result = self.run_driver("--implementations", "c", "--worker-dir", "/nonexistent/workers",
                                 "--indices", "10", "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_rejects_invalid_options(self):
        for args in (("--runs", "0"), ("--warmups", "-1"), ("--indices", "-1"),
                     ("--timeout", "nan"), ("--implementations", "python", "python")):
            with self.subTest(args=args):
                result = self.run_driver(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
