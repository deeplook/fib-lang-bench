# CPython version benchmark

Latest stable patch releases in the 3.9–3.15 series, verified on 2026-11-30,
using **the same source snapshots** for every interpreter. Each version runs
both the pure-Python decimal-digit CLI and a separately compiled extension
using **Cython 3.3.2**. This is a separate experiment from the historical
cross-language comparison in the [README](../README.md).

## Results

All entries are median **milliseconds**; lower is faster. Each entry has 5
measured fresh-process invocations following 1 unmeasured warmup. Compilation
is excluded. Startup, arithmetic, formatting, output and harness overhead are
included. [Raw samples and metadata](python-versions.json).

### Pure Python

| CPython | F(1,000), ms | F(10,000), ms | F(50,000), ms | Speedup vs 3.9.25 at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| 3.9.25 | 46.410 | 2153.993 | 52733.856 | 1.00x |
| 3.10.22 | 40.591 | 1681.402 | 41328.029 | 1.28x |
| 3.11.18 | 32.485 | 1209.130 | 29126.867 | 1.81x |
| 3.12.16 | 31.857 | 1172.234 | 29481.813 | 1.79x |
| 3.13.18 | 36.262 | 1462.678 | 36233.738 | 1.46x |
| 3.14.10 | 34.164 | 1229.252 | 30293.088 | 1.74x |
| 3.15.2 | 36.531 | 1343.128 | 33194.384 | 1.59x |

### Cython 3.3.2

| CPython | F(1,000), ms | F(10,000), ms | F(50,000), ms | Speedup vs 3.9.25 at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| 3.9.25 | 26.102 | 104.059 | 1941.621 | 1.00x |
| 3.10.22 | 24.463 | 112.467 | 1943.699 | 1.00x |
| 3.11.18 | 22.996 | 104.313 | 1974.609 | 0.98x |
| 3.12.16 | 24.501 | 102.756 | 1909.853 | 1.02x |
| 3.13.18 | 25.627 | 104.718 | 1925.007 | 1.01x |
| 3.14.10 | 25.343 | 107.370 | 1960.837 | 0.99x |
| 3.15.2 | 25.643 | 107.638 | 1941.099 | 1.00x |

## Observations

Pure Python is fastest at F(50,000) on **CPython 3.11.18**, with a median of
**29.127 s**, 44.8% less elapsed time than 3.9.25. CPython 3.15.2 takes 33.194
s, 37.1% less time than 3.9.25 but 14.0% more than 3.11.18. The 3.11 and 3.12
sample ranges overlap, so their small median difference deserves less weight
than the larger gaps to 3.9 or 3.15.

Cython is fastest at F(50,000) on **CPython 3.12.16**, with a median of
**1.910 s**, 1.6% less elapsed time than 3.9.25. CPython 3.15.2 takes 1.941 s,
effectively unchanged from 3.9.25 (0.03% lower). The spread between the
fastest and slowest Cython medians is only 3.4%.

These are descriptive medians and sample ranges from one machine, not formal
statistical significance tests or universal Python-version rankings. Compare
each implementation with itself across versions. Interpreter build options and
CPython-specific Cython compilation can also affect timings; the JSON records
interpreter configuration, compiler details and extension hashes. No optional
JIT or free-threaded interpreter is enabled in this run.

### F(50,000) sample ranges

| CPython | Implementation | Min, ms | Median, ms | Max, ms |
| --- | --- | ---: | ---: | ---: |
| 3.9.25 | Pure Python | 52290.599 | 52733.856 | 54022.746 |
| 3.9.25 | Cython | 1926.419 | 1941.621 | 1954.251 |
| 3.10.22 | Pure Python | 40992.721 | 41328.029 | 41801.650 |
| 3.10.22 | Cython | 1912.007 | 1943.699 | 1971.042 |
| 3.11.18 | Pure Python | 28848.698 | 29126.867 | 29308.426 |
| 3.11.18 | Cython | 1938.007 | 1974.609 | 1982.763 |
| 3.12.16 | Pure Python | 29083.556 | 29481.813 | 30583.231 |
| 3.12.16 | Cython | 1904.631 | 1909.853 | 1919.602 |
| 3.13.18 | Pure Python | 36046.388 | 36233.738 | 36757.625 |
| 3.13.18 | Cython | 1910.217 | 1925.007 | 1955.798 |
| 3.14.10 | Pure Python | 30159.034 | 30293.088 | 30577.634 |
| 3.14.10 | Cython | 1947.469 | 1960.837 | 1969.491 |
| 3.15.2 | Pure Python | 32384.015 | 33194.384 | 33247.391 |
| 3.15.2 | Cython | 1932.668 | 1941.099 | 1954.212 |

## Method and reproducibility

- **Machine:** Apple M4; `arm64`; `macOS-27.0.1-arm64-arm-64bit-Mach-O`.
- **Timing started (UTC):** `2026-11-30T13:27:10.020334+00:00`.
- **Completed (UTC):** `2026-11-30T13:59:36.640665+00:00`.
- **Interpreters:** uv-managed native release builds, GIL enabled, JIT off.
- **Build tools:** Cython 3.3.2 and setuptools 82.0.1 for every interpreter.
- **Extension settings:** `-O3`, bounds checks enabled, wraparound disabled.
- **Workloads:** F(1,000), F(10,000), F(50,000); 209, 2,090 and 10,450 digits.
- **Correctness:** every command checked against an independent native-bigint
  oracle before warmups, including exact decimal output and final newline.
- **Ordering:** seeded shuffled invocation order for each warmup and trial;
  seed `20261130`, with measured invocation orders retained in the JSON.
- **Isolation:** each interpreter has its own environment, copied source files
  and ABI-specific Cython extension in `build/python-versions/`.
- **Source identity:** all four input files have matching hashes across all
  seven environments: `fib.py`, `fib_cython.py`, `_fib_cython.pyx`, and
  `setup_cython.py`. The root project environment is separate.

Run from the checkout after `make setup`:

```sh
.venv/bin/python bench/python_versions_benchmark.py \
  --output benchmarks/python-versions-new.json
```

The default version list is pinned to this experiment. `--versions` and
`--cython-version` allow a later experiment to select newer releases. Other
options include `--indices`, `--runs`, `--warmups`, `--seed` and `--timeout`.
Existing final results are never overwritten. During timing, samples are
checkpointed to a `.partial.json` file; a final report is written only after
every invocation succeeds. Partial samples are not a finished run.

Version selection was checked against the [official Python release
archive](https://www.python.org/ftp/python/) and [Cython on
PyPI](https://pypi.org/project/Cython/). Older archived cross-language results
remain unchanged.