import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory(prefix="fib-lang-bench-")
        cls.addClassCleanup(cls.temp_dir.cleanup)
        cls.asm = Path(cls.temp_dir.name) / "fib"
        cls.c = Path(cls.temp_dir.name) / "fib_c"
        cls.rust = Path(cls.temp_dir.name) / "fib_rust"
        subprocess.run(
            ["rustc", "--edition=2021", "-O", str(ROOT / "src/rust/fib.rs"), "-o", str(cls.rust)],
            check=True,
        )
        cls.swift = Path(cls.temp_dir.name) / "fib_swift"
        cls.objc = Path(cls.temp_dir.name) / "fib_objc"
        subprocess.run(
            ["swiftc", "-parse-as-library", "-O", "-warnings-as-errors", str(ROOT / "src/swift/fib.swift"),
             "-o", str(cls.swift)], check=True,
        )
        subprocess.run(
            ["clang", "-O3", "-fobjc-arc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
             "-framework", "Foundation", str(ROOT / "src/objc/fib_objc.m"), "-o", str(cls.objc)], check=True,
        )
        cls.go = Path(cls.temp_dir.name) / "fib_go"
        subprocess.run(
            ["go", "build", "-o", str(cls.go), str(ROOT / "src/go/fib.go")], check=True,
        )
        subprocess.run(
            ["javac", "-Xlint:all", "-Werror", "-d", cls.temp_dir.name, str(ROOT / "src/java/Fib.java")],
            check=True,
        )
        for source, binary in (("src/asm/fib_arm64.s", cls.asm), ("src/c/fib.c", cls.c)):
            subprocess.run(
                ["clang", "-arch", "arm64", "-O3", "-o", str(binary), str(ROOT / source)],
                check=True,
            )

    def run_benchmark(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "bench/benchmark.py"), "--asm", str(self.asm),
             "--c", str(self.c), "--rust", str(self.rust), "--go", str(self.go),
             "--swift", str(self.swift), "--objc", str(self.objc),
             "--python", sys.executable, "--python-script", str(ROOT / "src/python/fib.py"),
             "--node-script", str(ROOT / "src/js/fib.js"),
             "--java-class-dir", self.temp_dir.name, *args],
            text=True, capture_output=True, timeout=30,
        )

    def test_runs_real_binaries_and_emits_machine_readable_samples(self):
        result = self.run_benchmark("--indices", "0", "100", "--runs", "2",
                                    "--warmups", "0", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual([row["n"] for row in report["results"]], [0, 100])
        self.assertEqual([row["digits"] for row in report["results"]], [1, 21])
        for row in report["results"]:
            for implementation in ("asm", "c", "rust", "go", "swift", "objc", "python", "node", "java", "cython", "wasm"):
                samples = row[implementation]["samples_ms"]
                self.assertEqual(len(samples), 2)
                self.assertTrue(all(sample > 0 for sample in samples))
                self.assertEqual(row[implementation]["median_ms"], sum(samples) / 2)
            self.assertGreater(row["asm_over_c"], 0)
        self.assertEqual(len(report["binaries"]["asm"]["sha256"]), 64)
        self.assertNotIn("python_bigint", report["binaries"])
        self.assertEqual(len(report["binaries"]), 11)
        self.assertEqual(report["binaries"]["cython"]["representation"], "decimal-digit-buffers")
        self.assertEqual(len(report["binaries"]["cython"]["extension"]["sha256"]), 64)
        self.assertIn("java_version", report["build"])
        self.assertEqual(len(report["binaries"]["wasm"]["module"]["sha256"]), 64)
        self.assertEqual(report["binaries"]["wasm"]["representation"], "decimal-digit-buffers")

    def test_rejects_invalid_counts_and_indices(self):
        for args in (("--runs", "0"), ("--warmups", "-1"),
                     ("--indices", "-1"), ("--indices", "18446744073709551616"),
                     ("--timeout", "nan"), ("--timeout", "0"),
                     ("--implementations", "node", "node"), ("--implementations", "unknown")):
            with self.subTest(args=args):
                result = self.run_benchmark(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("error:", result.stderr)

    def test_refuses_mismatched_results_before_benchmarking(self):
        for option in ("--c", "--rust", "--go", "--swift", "--objc"):
            with self.subTest(option=option):
                result = self.run_benchmark(option, "/usr/bin/true", "--indices", "10",
                                            "--runs", "1", "--json")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("mismatch", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_refuses_mismatched_python_output(self):
        script = Path(self.temp_dir.name) / "incorrect_python.py"
        script.write_text("print('0')\n")
        result = self.run_benchmark("--python-script", str(script), "--indices", "10",
                                    "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch for python", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_refuses_mismatched_node_output(self):
        script = Path(self.temp_dir.name) / "incorrect_node.js"
        script.write_text("console.log(0);\n")
        result = self.run_benchmark("--node-script", str(script), "--indices", "10",
                                    "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch for node", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_refuses_mismatched_cython_output(self):
        script = Path(self.temp_dir.name) / "incorrect_variant.py"
        script.write_text("print(0)\n")
        result = self.run_benchmark("--cython-script", str(script), "--indices", "10",
                                    "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch for cython", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_refuses_mismatched_java_output(self):
        directory = Path(self.temp_dir.name) / "incorrect_java"
        directory.mkdir(exist_ok=True)
        source = directory / "Fib.java"
        source.write_text("public class Fib { public static void main(String[] args) { System.out.println(0); } }\n")
        subprocess.run(["javac", "-d", str(directory), str(source)], check=True)
        result = self.run_benchmark("--java-class-dir", str(directory), "--indices", "10",
                                    "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch for java", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_selected_runtime_is_reported_before_process_launch(self):
        result = self.run_benchmark("--implementations", "node", "--node", "/missing/node",
                                    "--indices", "10", "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("node.js interpreter", result.stderr.lower())
        self.assertEqual(result.stdout, "")

    def test_selected_implementations_do_not_require_unselected_artifacts(self):
        result = self.run_benchmark("--implementations", "node", "wasm", "--asm", "/nonexistent/fib",
                                    "--indices", "10", "--runs", "2", "--warmups", "0", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(list(report["binaries"]), ["node", "wasm"])
        self.assertEqual(len(report["results"][0]["wasm"]["samples_ms"]), 2)
        self.assertGreater(report["results"][0]["node_over_wasm"], 0)

    def test_refuses_mismatched_wasm_output(self):
        script = Path(self.temp_dir.name) / "incorrect_wasm.js"
        script.write_text("console.log(0);\n")
        result = self.run_benchmark("--wasm-script", str(script), "--indices", "10",
                                    "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch for wasm", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_failed_wasm_module_is_not_reported_as_a_timing(self):
        module = Path(self.temp_dir.name) / "invalid.wasm"
        module.write_bytes(b"not a WebAssembly module")
        result = self.run_benchmark("--wasm-module", str(module), "--implementations", "node", "wasm",
                                    "--indices", "10", "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("error:", result.stderr)

    def test_native_subset_ignores_missing_interpreters(self):
        result = self.run_benchmark("--implementations", "asm", "c", "--python", "/missing/python",
                                    "--node", "/missing/node", "--java", "/missing/java",
                                    "--indices", "0", "100", "--runs", "2", "--warmups", "0", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(list(report["binaries"]), ["asm", "c"])
        self.assertIsNone(report["build"]["node_version"])

    def test_optional_lua_entries_record_interpreter_and_version(self):
        for runtime in ("lua", "luajit"):
            with self.subTest(runtime=runtime):
                if shutil.which(runtime) is None:
                    self.skipTest(f"optional {runtime} interpreter is not installed")
                result = self.run_benchmark("--implementations", "c", runtime, "--indices", "10", "100",
                                            "--runs", "2", "--warmups", "0", "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(list(report["binaries"]), ["c", runtime])
                self.assertEqual(report["binaries"][runtime]["representation"], "decimal-digit-tables")
                self.assertIn("interpreter", report["binaries"][runtime])
                self.assertIn("Lua", report["build"][f"{runtime}_version"])

    def test_optional_fortran_entry_records_compiler(self):
        binary = ROOT / "bin/fib_fortran"
        if not binary.exists() or shutil.which("gfortran") is None:
            self.skipTest("optional Fortran entry is not built")
        result = subprocess.run(
            [sys.executable, str(ROOT / "bench/benchmark.py"), "--c", str(self.c),
             "--fortran", str(binary), "--implementations", "c", "fortran",
             "--indices", "10", "100", "--runs", "2", "--warmups", "0", "--json"],
            text=True, capture_output=True, timeout=30,
            env={**os.environ, "BENCH_FC": "gfortran", "BENCH_FFLAGS": "-O3"})
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(list(report["binaries"]), ["c", "fortran"])
        self.assertIn("GNU Fortran", report["toolchain_versions"]["gfortran"])
        self.assertEqual(report["build"]["fflags"], "-O3")

    def test_missing_fortran_binary_is_reported(self):
        result = self.run_benchmark("--implementations", "fortran", "--fortran", "/missing/fib_fortran",
                                    "--indices", "10", "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fortran", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_optional_ruby_modes_record_version_and_jit_flags(self):
        for mode, flags in (("ruby", []), ("ruby-yjit", ["--yjit"]), ("ruby-zjit", ["--zjit"])):
            with self.subTest(mode=mode):
                result = self.run_benchmark("--implementations", "c", mode, "--indices", "10", "100",
                                            "--runs", "2", "--warmups", "0", "--json")
                if "must be 3.1 or newer" in result.stderr:
                    self.skipTest(f"optional {mode} is not available")
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(list(report["binaries"]), ["c", mode])
                self.assertEqual(report["binaries"][mode]["jit_flags"], flags)
                self.assertIn("ruby", report["build"]["ruby_version"])

    def test_ruby_older_than_3_1_is_refused(self):
        old = Path("/usr/bin/ruby")
        if not old.exists() or subprocess.run([str(old), "-e", "exit(RUBY_VERSION < '3' ? 0 : 1)"]).returncode:
            self.skipTest("no pre-3.0 system Ruby to test with")
        result = self.run_benchmark("--implementations", "ruby", "--ruby", str(old),
                                    "--indices", "10", "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must be 3.1 or newer", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_lua_interpreter_is_reported_before_process_launch(self):
        result = self.run_benchmark("--implementations", "lua", "--lua", "/missing/lua",
                                    "--indices", "10", "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("lua interpreter", result.stderr.lower())
        self.assertEqual(result.stdout, "")

    def test_portable_rewrites_repository_and_home_paths(self):
        sys.path.insert(0, str(ROOT / "bench"))
        from benchmark import portable
        report = {"a": [str(ROOT / "bin/fib_c"), "/opt/homebrew/bin/node"],
                  "b": {"c": str(Path.home() / ".local/bin/pypy3.11")}, "n": 3, "root": str(ROOT)}
        self.assertEqual(portable(report), {"a": ["bin/fib_c", "/opt/homebrew/bin/node"],
                                            "b": {"c": "~/.local/bin/pypy3.11"}, "n": 3, "root": "."})

    def test_json_report_has_no_home_paths(self):
        result = self.run_benchmark("--implementations", "c", "python", "--indices", "10",
                                    "--runs", "1", "--warmups", "0", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(str(Path.home()), result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["binaries"]["python"]["path"], "src/python/fib.py")

    def test_removed_bigint_variant_is_unavailable(self):
        self.assertFalse((ROOT / "fib_bigint.py").exists())
        self.assertFalse((ROOT / "tests/test_bigint_contract.py").exists())
        result = self.run_benchmark("--implementations", "python_bigint", "--indices", "0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid choice", result.stderr)

    def test_failed_program_is_not_reported_as_a_timing(self):
        result = self.run_benchmark("--c", "/usr/bin/false", "--indices", "10",
                                    "--runs", "1", "--json")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("error:", result.stderr)


if __name__ == "__main__":
    unittest.main()
