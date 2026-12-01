# Python runtime and compiler comparison

CPU-only iterative Fibonacci with explicit decimal-digit buffers, on an Apple
M4. CPython and PyPy execute the same unchanged `fib.py`. Cython uses its
compiled digit kernel; Numba compiles matching additions and buffer rotation
over NumPy `uint8` arrays. Every digit still occupies one byte. CLI buffers
start at 32 digits and double in capacity. No implementation uses native
bigint Fibonacci values; independent native-bigint values validate outputs.

![Python runtime comparison](../docs/images/python-runtimes-landscape.svg)

## Timing modes

- **Fresh CLI:** new process per invocation, including imports, arithmetic,
  allocation, formatting and output. PyPy tracing occurs within that process.
- **Numba cold CLI:** disk caching disabled; includes first-call compilation.
- **Numba disk-cached CLI:** a dedicated cache is primed before timing;
  includes imports and compiled-cache loading. The raw report includes a
  diagnostic probe confirming that compiled code was loaded from disk.
- **Warmed kernel:** one persistent worker per runtime/index, preallocated
  buffers and three full warmups. Explicit allocation, reset, formatting and
  oracle validation occur outside timing. Numba compiles the exact signature
  before any timed iteration, with CPU nopython mode and bounds checks enabled.

All modes record five measured samples. CLI modes have one unmeasured warmup
per entry. CLI order is shuffled with recorded seed `20261130`. PyPy
implements Python 3.11.17, whereas the CPython baseline is 3.15.2; this
compares runtime/compiler configurations, not only interpreter versions.

## Results

All entries are medians in **milliseconds**; lower is faster. A dash means no
separate Numba-style disk-cache mode applies. Each warmed-kernel entry has
five samples from one worker process; the two Numba CLI modes share the same
warmed kernel measurement. [Raw samples and metadata](python-runtimes.json).

### F(1,000)

| Runtime / compiler | Fresh CLI, ms | Disk-cached CLI, ms | Warmed kernel, ms |
| --- | ---: | ---: | ---: |
| CPython 3.15.2 | 39.313 | — | 13.486 |
| PyPy 8.0.1 / Python 3.11.17 | 44.337 | — | 1.500 |
| Cython 3.3.2 | 27.894 | — | 0.735 |
| Numba 0.68.1 | 1817.060 | 369.564 | 0.744 |

### F(10,000)

| Runtime / compiler | Fresh CLI, ms | Disk-cached CLI, ms | Warmed kernel, ms |
| --- | ---: | ---: | ---: |
| CPython 3.15.2 | 1312.152 | — | 1317.297 |
| PyPy 8.0.1 / Python 3.11.17 | 195.972 | — | 140.235 |
| Cython 3.3.2 | 105.428 | — | 76.342 |
| Numba 0.68.1 | 1908.397 | 514.549 | 77.676 |

### F(50,000)

| Runtime / compiler | Fresh CLI, ms | Disk-cached CLI, ms | Warmed kernel, ms |
| --- | ---: | ---: | ---: |
| CPython 3.15.2 | 33203.831 | — | 33227.011 |
| PyPy 8.0.1 / Python 3.11.17 | 3655.156 | — | 3540.707 |
| Cython 3.3.2 | 1952.640 | — | 1903.550 |
| Numba 0.68.1 | 4046.229 | 2482.195 | 1947.092 |

## F(50,000) observations

PyPy 8.0.1 / Python 3.11.17 has a warmed median of 3.541 s, 9.38x the
throughput of the CPython 3.15.2 baseline on this workload.

Cython 3.3.2 has a warmed median of 1.904 s, 17.46x the throughput of the
CPython 3.15.2 baseline on this workload.

Numba 0.68.1 has a warmed median of 1.947 s, 17.06x the throughput of the
CPython 3.15.2 baseline on this workload.

Numba takes 4.046 s as a cold CLI, 2.482 s as a disk-cached CLI, and 1.947 s
for the warmed kernel. These measure different boundaries and should not be
compared as interchangeable numbers.

These are descriptive results from one machine and one workload. Runtime
builds, buffer APIs, JIT behaviour, bounds checks and startup all influence
performance. Sample ranges below show variation; no formal significance test
or universal language ranking is claimed.

### F(50,000) sample ranges

| Mode | Implementation | Min, ms | Median, ms | Max, ms |
| --- | --- | ---: | ---: | ---: |
| CLI | numba_cold | 3808.221 | 4046.229 | 4403.066 |
| CLI | numba_cached | 2331.408 | 2482.195 | 2797.458 |
| CLI | python | 32589.357 | 33203.831 | 33285.547 |
| CLI | cython | 1934.517 | 1952.640 | 1968.329 |
| CLI | pypy | 3567.598 | 3655.156 | 3690.683 |
| Warmed kernel | python | 33210.376 | 33227.011 | 33331.114 |
| Warmed kernel | pypy | 3531.966 | 3540.707 | 3556.473 |
| Warmed kernel | cython | 1901.321 | 1903.550 | 1904.686 |
| Warmed kernel | numba | 1940.792 | 1947.092 | 1950.555 |

## Reproduce

```sh
make setup-accelerators
make cython
.venv/bin/python bench/python_runtime_benchmark.py \
  --output benchmarks/python-runtimes-new.json
```

Setup pins Numba 0.68.1 and NumPy 2.5.5 in the optional group alongside the
existing Cython 3.3.2 build tool. PyPy 8.0.1 / Python 3.11.17 was selected for
this run. Use `--pypy` to select another interpreter explicitly. The driver
checks all sources again before finalizing the report and refuses to overwrite
an existing final result. Partial checkpoints are not complete results.

- **Started (UTC):** `2026-11-30T15:03:57.894455+00:00`.
- **Completed (UTC):** `2026-11-30T15:15:49.878445+00:00`.
- **Machine:** Apple M4; `macOS-27.0.1-arm64-arm-64bit-Mach-O`.
- **Tests:** a full-suite log with PyPy and Numba installed was kept in
  `test-results/` until that directory was removed (see the CHANGELOG); run
  `make test` after `make setup-accelerators` to reproduce it.
- **Source integrity:** source/interpreter/extension hashes are in the JSON,
  including the Cython extension actually selected by its arithmetic worker.
