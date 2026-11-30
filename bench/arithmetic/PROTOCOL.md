# Arithmetic-only benchmark contract

This benchmark complements, not replaces, the existing end-to-end CLI benchmark.
All eleven current implementations must use their real shared decimal-digit
arithmetic, not a native-bigint substitution or a separate faster shadow loop.
Public CLI arguments, exact diagnostics and results remain compatible.

## Timed region

1. Prepare three reusable little-endian base-10 digit buffers OUTSIDE timing.
   The driver supplies a capacity: a power of two, at least 32, larger than the
   independent oracle's F(n+1) digit length. Logical buffer growth must not occur
   in the measured region. Reset/zero all three buffers, set A=0/B=1 and lengths
   to one OUTSIDE each timed call.
2. Warm up and measure in the SAME worker process (and Wasm instance). The
   timer brackets the real arithmetic kernel: n iterative additions with digit
   loads/stores, carries, logical-length changes and buffer rotation. No result
   string conversion, validation, output, explicit digit-buffer allocation or
   growth may occur within this region.
3. Language overhead inherent in that kernel (bounds/exclusivity checks, ARC,
   boxing, GC/JIT work) remains included. Do not claim universal allocation-free
   execution: Python/JS can allocate runtime objects while executing loops.
4. Validate each warmup and measured iteration against the supplied independent
   decimal oracle AFTER stopping the clock. Conversion to ASCII is outside timing.
   Reset/reuse buffers for the next iteration, rather than reallocating them.
5. Wasm times one host->prepared-module kernel invocation. Module read/compile/
   instantiate, preallocation/reset and reading/copying results are excluded;
   the single cross-module call and host timer boundary remain included.
6. Preserve the dynamically growing, one-argument public CLI. Prefer factoring a
   shared digit state/kernel used by BOTH CLI and worker. Keep all existing
   native/unit and libc fault-adapter tests working. Do not disable native unit
   assertions under optimized builds.

## Worker interface

Each worker takes exactly these positional arguments:

```
WORKER INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE
```

- INDEX is the Fibonacci index (the default driver indices are 1000,10000,50000).
- CAPACITY is the preallocated logical byte capacity for EACH of the three buffers.
- MEASURED_RUNS is positive; WARMUPS is non-negative.
- ORACLE_FILE contains only the expected decimal digits, WITHOUT a newline.
- A wrong oracle, insufficient capacity, invalid parameters, or runtime failure
  must exit nonzero and must not produce a success report.

On success stdout contains one JSON object, and no extra logging:

```
{
  "samples_ns": [123, 456],
  "result": "55",
  "capacity": 32,
  "verified_iterations": 3,
  "buffer_growths": 0,
  "clock": "the monotonic clock API actually used"
}
```

The numbers above illustrate schema ONLY, never substitute them for measurements.
There is one real elapsed-nanosecond sample per measured iteration; warmups are
not included in samples. `verified_iterations` must equal runs+warmups. `result`
is the last actual result, not an echo of the oracle. `buffer_growths` must be
zero and reflect a real invariant/check. Zero ns at timer resolution is allowed;
do not invent minimum timing values. Diagnostics go to stderr, status nonzero.

## Source ownership and build integration

- Parent owns bench/arithmetic_benchmark.py, Makefile, README, shared Python CLI
  and benchmark test integration, bench/arithmetic/PROTOCOL.md, and .gitignore.
- ASM/C/Objective-C worker sources and any common native support belong to the
  native worker group. Report exact build commands and any required asm include
  paths/source dependencies; avoid changing shared Python test files yourself.
- Rust/Wasm group owns Rust kernel source(s), src/rust/fib.rs and src/wasm/fib_wasm.rs
  changes, bench/arithmetic/rust_worker.rs and bench/arithmetic/wasm_worker.js.
  Keep normal bin/fib.wasm
  standalone (no new host clock imports). Report added exports/build commands.
- Go/Java/Swift group owns those language source changes and their workers.
- Python/JS/Cython group owns those sources and their workers; use the existing
  project .venv for the Cython build, with bounds checks retained.
- Compiled worker executables/class files go under bin/arithmetic/ (ignored).
  Temporary probes and tests go under ~/.hermes/cache/scratch, not system temp.
- Do not change public CLI benchmark artifacts. New results will be staged in
  scratch and published separately as benchmarks/arithmetic-only.json.

Each group must use strict TDD, exercise actual compiled/interpreted worker
processes (including wrong-oracle rejection), run the relevant existing public
CLI/native contract tests, and report verifiable commands/results. No commits.
