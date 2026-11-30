import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.package_release import verify_archive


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
