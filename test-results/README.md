# Saved test results

`make-test.log` contains the combined build and test output from `make test`.
`make-test.json` records the command, UTC start/end timestamps, interpreter,
platform, exit code and file hashes captured before the run. The hash manifest
excludes generated artifacts and this results directory.

These files document one local run; they do not replace running the tests on
another machine. Platform-specific and implementation-specific skips are
reported in the log. Benchmark measurements and their raw samples live in
[`../benchmarks/`](../benchmarks/).

`local-release-0.1.0-tests.log` records the fresh full suite run for the local
0.1.0 release. `local-release-0.1.0-verification.json` records the archive
checksum, staged source tree and checks of all eleven extracted programs.
The binary archives themselves stay in the ignored `dist/` directory.

`python-accelerators-tests.log` records the full suite with PyPy and Numba
installed. Its companion JSON summarizes the result and records the measured
runtime versions and kernel source hashes. Raw performance measurements are
in [`../benchmarks/python-runtimes.json`](../benchmarks/python-runtimes.json).

To repeat the standard test run:

```sh
make setup
make test
```

Current runs use pytest. `make test` writes JUnit XML to the ignored
`build/test-results/pytest.xml` by default; `TEST_REPORT` selects another
location. The logs above retain their original unittest-era output.
The pytest migration record includes [`pytest.log`](pytest.log),
[`pytest.xml`](pytest.xml) and [`pytest-migration.json`](pytest-migration.json).
The JSON distinguishes collected cases from XML suite counters, which also
include unittest subtests with pytest 9.2. Individual runtime/input cases now have separate test IDs, so test
counts increase without implying additional algorithm coverage. The existing
boundary, failure-adapter and language-specific checks are preserved.

Local release bundles include their fresh `TESTS.xml` alongside `TESTS.log`.
