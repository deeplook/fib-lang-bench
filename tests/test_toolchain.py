from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ToolchainPreflightTests(unittest.TestCase):
    def test_missing_build_compiler_fails_in_preflight_before_build(self):
        result = subprocess.run(
            ["make", "-j8", "-B", "all", "RUSTC=hermes-missing-rustc-for-test"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RUSTC", result.stderr)
        self.assertIn("hermes-missing-rustc-for-test", result.stderr)
        self.assertIn("not found", result.stderr.lower())
        self.assertNotIn("error: no such file or directory", result.stderr.lower())
        self.assertNotIn("clang ", result.stdout)

    def test_missing_universal_binary_tool_fails_before_architecture_builds(self):
        result = subprocess.run(
            ["make", "-j8", "-B", "fib", "LIPO=hermes-missing-lipo-for-test"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("LIPO", result.stderr)
        self.assertIn("hermes-missing-lipo-for-test", result.stderr)
        self.assertNotIn("clang -arch", result.stdout)

    def test_individual_build_profile_only_checks_its_tool(self):
        result = subprocess.run(
            ["make", "check-toolchain-c", "RUSTC=hermes-missing-rustc-for-test"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_successful_preflights_keep_stdout_clean_for_json(self):
        # `make -s benchmark BENCH_ARGS=--json > file` must produce valid JSON.
        result = subprocess.run(
            ["make", "-s", "check-runtime-toolchain", "check-build-toolchain", "check-asm-host"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("preflight passed", result.stderr)

    def test_missing_runtime_is_checked_only_for_runtime_profile(self):
        build = subprocess.run(
            ["make", "check-build-toolchain", "NODE=hermes-missing-node-for-test"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(build.returncode, 0, build.stderr)
        runtime = subprocess.run(
            ["make", "check-runtime-toolchain", "NODE=hermes-missing-node-for-test"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertNotEqual(runtime.returncode, 0)
        self.assertIn("NODE", runtime.stderr)
        self.assertIn("hermes-missing-node-for-test", runtime.stderr)


if __name__ == "__main__":
    unittest.main()
