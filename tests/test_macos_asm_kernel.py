import json
import platform
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == "darwin", "Mach-O assembly kernel is macOS-only")
class X8664AssemblyKernelTests(unittest.TestCase):
    def test_worker_uses_native_x86_64_add_kernel(self):
        run_prefix = []
        if platform.machine().lower() in {"arm64", "aarch64"}:
            probe = subprocess.run(
                ["arch", "-x86_64", "/usr/bin/true"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            if probe.returncode != 0:
                self.skipTest("x86-64 execution requires Rosetta on Apple Silicon")
            run_prefix = ["arch", "-x86_64"]
        scratch = Path.home() / ".hermes/cache/scratch"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as temp:
            binary = Path(temp) / "asm-x86_64"
            oracle = Path(temp) / "oracle"
            subprocess.run(
                ["clang", "-arch", "x86_64", "-O3", "-std=c11", "-Wall", "-Wextra",
                 "-Werror", "-DUSE_ASM_KERNEL", "-DUSE_X86_64_KERNEL", "-o", str(binary),
                 str(ROOT / "bench/arithmetic/c_worker.c"),
                 str(ROOT / "bench/arithmetic/asm_worker_x86_64.s")],
                check=True, capture_output=True, text=True,
            )
            a, b = 0, 1
            for _ in range(1000):
                a, b = b, a + b
            oracle.write_text(str(a))
            result = subprocess.run(
                [*run_prefix, str(binary), "1000", "256", "2", "1", str(oracle)],
                text=True, capture_output=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["result"], str(a))
            self.assertEqual(data["verified_iterations"], 3)
            self.assertEqual(len(data["samples_ns"]), 2)


if __name__ == "__main__":
    unittest.main()
