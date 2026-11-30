import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return f"{a}\n"


@unittest.skipUnless(sys.platform == "darwin", "universal Mach-O assembly is macOS-only")
class UniversalAssemblyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["make", "fib"], cwd=ROOT, check=True, timeout=180)

    def test_binary_contains_both_supported_macos_architectures(self):
        result = subprocess.run(
            ["lipo", "-archs", str(ROOT / "bin/fib")],
            text=True, capture_output=True, check=True,
        )
        self.assertEqual(set(result.stdout.split()), {"arm64", "x86_64"})

    def test_default_launch_uses_a_runnable_native_slice(self):
        result = subprocess.run(
            [str(ROOT / "bin/fib"), "1000"],
            text=True, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, fibonacci(1000))

    def test_each_executable_architecture_slice_returns_correct_fibonacci(self):
        tested = []
        for arch in ("arm64", "x86_64"):
            with self.subTest(arch=arch):
                can_run = subprocess.run(
                    ["arch", f"-{arch}", "/usr/bin/true"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                if can_run.returncode != 0:
                    continue
                result = subprocess.run(
                    ["arch", f"-{arch}", str(ROOT / "bin/fib"), "1000"],
                    text=True, capture_output=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, fibonacci(1000))
                tested.append(arch)
        self.assertTrue(tested, "no executable architecture slice could run on this host")
