import unittest

from tools.asm_targets import assembly_source_for, detect_target, require_supported_host


class AssemblyTargetTests(unittest.TestCase):
    def test_detects_six_supported_os_and_architecture_pairs(self):
        cases = {
            ("Darwin", "arm64"): "macos-arm64",
            ("Darwin", "x86_64"): "macos-x86_64",
            ("Linux", "aarch64"): "linux-arm64",
            ("Linux", "x86_64"): "linux-x86_64",
            ("Windows", "ARM64"): "windows-arm64",
            ("Windows", "AMD64"): "windows-x86_64",
        }
        for args, expected in cases.items():
            with self.subTest(args=args):
                self.assertEqual(detect_target(*args), expected)

    def test_assembly_backend_registry_names_current_macos_sources(self):
        self.assertEqual(assembly_source_for("macos-arm64"), "src/asm/fib_arm64.s")
        self.assertEqual(assembly_source_for("macos-x86_64"), "src/asm/fib_x86_64.s")
        with self.assertRaisesRegex(RuntimeError, "no hand-written assembly backend"):
            assembly_source_for("linux-x86_64")

    def test_current_assembly_host_guard_accepts_only_supported_macos_hosts(self):
        for arch in ("arm64", "x86_64"):
            with self.subTest(arch=arch):
                self.assertEqual(require_supported_host("Darwin", arch), f"macos-{arch}")
        with self.assertRaisesRegex(RuntimeError, "no hand-written assembly backend"):
            require_supported_host("Linux", "x86_64")
        with self.assertRaisesRegex(RuntimeError, "unsupported CPU"):
            require_supported_host("Darwin", "i386")


if __name__ == "__main__":
    unittest.main()
