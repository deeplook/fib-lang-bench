# Arithmetic-only benchmark contract

This benchmark complements, not replaces, the end-to-end CLI benchmark. Every
worker, for the eleven default implementations and the optional ones, must run
the same decimal-digit arithmetic as its CLI, not a native-bigint substitution
or a separate faster shadow loop. Public CLI arguments, exact diagnostics and
results stay compatible. The driver is `bench/arithmetic_benchmark.py`
(`make arithmetic-benchmark`).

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

## Workers

Compiled workers are built by `make arithmetic-workers` into `bin/arithmetic/`
(ignored by Git); the Fortran worker only when gfortran is installed.
Interpreted workers run from this directory. "Shared" means the worker calls
the CLI's own kernel; "mirrors" means a worker-local copy of the CLI loop.

| Entry | Worker | Kernel | Clock |
| --- | --- | --- | --- |
| asm | `c_worker.c` + `asm_worker.s` / `asm_worker_x86_64.s` | C harness around an assembly add routine | `clock_gettime(CLOCK_MONOTONIC)` |
| c | `c_worker.c` | worker-local C kernel | `clock_gettime(CLOCK_MONOTONIC)` |
| objc | `objc_worker.m` | includes `c_worker.c`: times the C kernel | `clock_gettime(CLOCK_MONOTONIC)` |
| rust | `rust_worker.rs` | worker-local | `std::time::Instant` |
| go | `go_worker.go` | mirrors `src/go/fib.go` | `time.Now` (monotonic) |
| swift | `swift_worker.swift` | mirrors `src/swift/fib.swift` | `DispatchTime` |
| java | `java_worker.java` | mirrors `src/java/Fib.java` | `System.nanoTime` |
| node | `js_worker.js` (`node_worker.js` is an alias used by tests) | shared with `src/js/fib.js` | `process.hrtime.bigint` |
| wasm | `wasm_worker.js` | the module's kernel, one call per iteration | `process.hrtime.bigint` |
| python, pypy | `python_worker.py` | shared with `src/python/fib.py` | `time.perf_counter_ns` |
| cython | `cython_worker.py` | shared with the Cython extension | `time.perf_counter_ns` |
| numba | `numba_worker.py` | shared production kernel | `time.perf_counter_ns` |
| fortran | `fortran_worker.f90` | shared `fib_digits` module | `system_clock` (int64 counts) |
| lua, luajit | `lua_worker.lua` | shared with `src/lua/fib.lua` | `os.clock` (process CPU time) |
| ruby, ruby-yjit, ruby-zjit | `ruby_worker.rb` | shared with `src/ruby/fib.rb` | `Process.clock_gettime(CLOCK_MONOTONIC)` |

The Lua worker is the one exception to a monotonic wall clock: standard Lua
has no sub-second wall clock, so it reports `os.clock`, which tracks wall time
for this single-threaded, CPU-bound loop.

## Adding a worker

- Read the five arguments, validate them, and fail as described above.
- Prefer calling the CLI's own kernel. If a worker needs its own copy, match
  the CLI's code shape exactly: buffer layout, loop shape and how each digit
  step is written. Compilers react strongly to these details, in opposite
  directions: an array of buffers indexed by a rotating position made the
  Swift and Go workers up to 1.8x slower than their CLIs, but is the shape
  HotSpot compiles about 2x faster for Java.
- JIT runtimes compile code that runs repeatedly. Make sure the timed kernel
  is something the JIT will compile during warmup (see the Ruby notes in the
  CHANGELOG).
- Add tests that run the real worker process, including wrong-oracle and
  insufficient-capacity rejection, and register the entry in
  `bench/arithmetic_benchmark.py`.
- Temporary files belong in the system temp directory
  (`tempfile.TemporaryDirectory`); results are published only through the
  driver's `--output`, which never overwrites an existing record.
