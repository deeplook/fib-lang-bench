import subprocess
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class UvProjectSetupTests(unittest.TestCase):
    def test_make_setup_uses_locked_build_group_in_uv_project(self):
        result = subprocess.run(
            ["make", "-n", "setup"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("uv sync --project . --locked --group build", result.stdout)
        self.assertNotIn("requirements-build.txt", result.stdout)

    def test_make_release_keeps_optional_packages(self):
        result = subprocess.run(
            ["make", "-n", "release"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        syncs = [line for line in result.stdout.splitlines() if "uv sync" in line]
        self.assertTrue(syncs, result.stdout)
        for line in syncs:
            self.assertIn("--locked --inexact --group build --group test", line)

    def test_charts_use_pinned_docs_group_and_keep_optional_packages(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())
        self.assertEqual(project["dependency-groups"]["docs"], ["matplotlib==3.11.2"])
        result = subprocess.run(
            ["make", "-n", "charts"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--locked --inexact --group build --group test --group docs", result.stdout)
        self.assertIn("tools/render_benchmark_chart.py", result.stdout)

    def test_project_dependencies_are_build_only_and_remain_pinned(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())
        self.assertEqual(project["project"]["dependencies"], [])
        self.assertEqual(project["dependency-groups"]["build"],
                         ["Cython==3.3.2", "setuptools==82.0.1"])
        self.assertFalse(project["tool"]["uv"]["package"])

    def test_pytest_is_test_only_and_discovery_is_scoped(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())
        self.assertEqual(project["dependency-groups"]["test"], ["pytest==9.2.0"])
        self.assertEqual(project["tool"]["pytest"]["ini_options"]["testpaths"], ["tests"])

    def test_make_forwards_test_selection_and_report_path(self):
        result = subprocess.run(
            ["make", "-n", "test", "TEST_ARGS=-k numba", "TEST_REPORT=build/custom-report.xml"],
            cwd=ROOT, text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("-m pytest", result.stdout)
        self.assertIn('--junitxml="build/custom-report.xml" -k numba', result.stdout)
        self.assertNotIn("-m unittest", result.stdout)


if __name__ == "__main__":
    unittest.main()
