import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pathlib import Path as _Path

from tools.package_release import ROOT, check_asset_names, portable_text, verify_archive


class LocalReleaseTests(unittest.TestCase):
    def test_checksum_failure_prevents_running_packaged_programs(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            payload = work / "example"
            payload.mkdir()
            (payload / "fib").write_text("tampered executable")
            (payload / "SHA256SUMS").write_text("0" * 64 + "  fib\n")
            archive = work / "bundle.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                bundle.add(payload, arcname="example")
            with patch("tools.package_release.subprocess.run") as execute:
                with self.assertRaisesRegex(ValueError, "checksum mismatch: fib"):
                    verify_archive(archive, work, "example", Path("python"))
                execute.assert_not_called()

    def test_assets_must_carry_the_release_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            publishing = Path(temporary)
            (publishing / "fib-lang-bench-0.1.3-macos-arm64.tar.gz").write_text("")
            (publishing / "fib-lang-bench-0.1.3-source.tar.gz").write_text("")
            (publishing / "SHA256SUMS").write_text("")
            check_asset_names(publishing, "fib-lang-bench-0.1.3")
            (publishing / "fib_fortran-source.tar.gz").write_text("")
            with self.assertRaisesRegex(ValueError, "fib_fortran-source.tar.gz"):
                check_asset_names(publishing, "fib-lang-bench-0.1.3")

    def test_release_text_carries_no_machine_paths(self):
        home = str(_Path.home())
        text = f"cd {ROOT}/src && {ROOT}/.venv/bin/python x.py\nuv at {home}/.local/bin/uv\nroot {ROOT}"
        cleaned = portable_text(text)
        self.assertNotIn(home, cleaned)
        self.assertIn("cd src && .venv/bin/python x.py", cleaned)
        self.assertIn("~/.local/bin/uv", cleaned)
        self.assertTrue(cleaned.endswith("root ."))
