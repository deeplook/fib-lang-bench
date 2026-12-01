# Methodology

How the implementations are kept comparable, what each benchmark times, and
what the saved records contain. For results see the [README](../README.md);
for build and test commands see [BUILDING.md](BUILDING.md).

## Why this workload

The project looks at how languages, runtimes and compilers run a small
arithmetic kernel that is easy to inspect. The algorithm is fixed and every
value is stored as one byte per decimal digit, so the cost of loops, carry
propagation, buffer access, bounds checks and memory management shows up
directly. Hand-written assembly gives a low-level reference. Shared CLI
contracts and independent integer oracles check that every entry is correct.

### Why not bigint libraries

Bigint support differs a lot between languages. Python has built-in
arbitrary-precision integers, Java and Go ship bigint types in their standard
libraries, and assembly and standard C have none. With external bigint
libraries, the libraries' own arithmetic would dominate the comparison;
assembly calling a library would mostly measure that library. Explicit digit
buffers give every entry the same arithmetic work, including languages
without native bigints. An idiomatic-bigint benchmark would be a useful
separate comparison of language and library choices.

### Why iterative Fibonacci

Each iterative step advances the result. Naive recursive Fibonacci
recomputes earlier terms over and over, which mostly measures function calls,
branching, stack handling and compiler transformations. That is a different
workload (see [drujensen/fib](https://github.com/drujensen/fib)). For index
`n` the iterative algorithm does `n` additions on operands that grow with
`n`: Θ(n²) digit work and Θ(n) digit storage.

Decimal digits favor portability and comparability over raw speed. Fast
doubling with an optimized bigint library is the right way to compute one
large Fibonacci number quickly; it is not what this project measures.

## The algorithm

`F(0) = 0`, `F(1) = 1`, `F(k + 2) = F(k + 1) + F(k)`. Each implementation
starts with `A = 0`, `B = 1` and repeats `n` times:

```text
C = A + B
A = B
B = C
```

After `k` iterations `A = F(k)` and `B = F(k + 1)`, so `A` is the result
after `n` iterations.

### Representation

Each value is a growable array of base-10 digits, one byte per digit, least
significant digit first. An addition walks the digits from low to high, adds
the matching digits and the carry, stores the result digit and forwards the
carry. Three buffers hold `A`, `B` and `C`; their roles rotate after every
step instead of copying. Buffers start at 32 digits and double when a sum
needs more room. Formatting reverses the digit order to print ordinary
decimal text.

### What every implementation shares

- The algorithm above, three rotating little-endian base-10 buffers, 32-byte
  initial capacity and doubling growth.
- One digit per byte in storage, with each digit sum and carry computed in at
  least 32 bits (as C's `unsigned` does). See the
  [32-bit change](../CHANGELOG.md#32-bit-digit-sums-in-rust-go-swift-and-wasm)
  for why this matters.
- A uint64 index parsed from exactly one decimal argument. JavaScript uses
  `BigInt` only for this index, never for Fibonacci values.
- No external bigint libraries.

Per-language buffer types:

| Implementation | Digit buffer |
| --- | --- |
| Assembly, C | `malloc`ed byte buffers, freed by hand |
| Rust | `Vec<u8>` with fallible reservation, safe indexing |
| Go | `[]byte` |
| Swift | `[UInt8]` (runtime overflow and bounds checks, copy-on-write) |
| Objective-C | `NSMutableData` buffers (ARC), native byte loops |
| Python | `bytearray` |
| JavaScript | `Uint8Array` |
| Java | `byte[]` |
| Cython | typed C loops over `bytearray` memoryviews, `boundscheck=True` |
| Wasm | Rust compiled to `wasm32-unknown-unknown`; buffers in linear memory |
| Numba | NumPy `uint8` arrays, CPU nopython mode, bounds checks on |
| Lua, LuaJIT | Lua tables (1-based), one Lua number per digit; no byte arrays in standard Lua |
| Fortran | `integer(int8)` allocatable arrays, rotated with `move_alloc`; no bounds checks (default) |
| Ruby | binary `String`s, `getbyte`/`setbyte`, one byte per digit |

Matching the algorithm does not make the runtime work identical. ASM and C
manage memory by hand; managed languages initialize buffers, keep their
safety checks, and have their own allocation and GC behavior. Those costs are
part of what is measured.

## Comparability contract

Every implementation is tuned only within these rules. They separate how code
is *written* (allowed to differ, because compilers react to it) from what
work it *does* (must be the same).

**Fixed for every implementation:**

1. The iterative algorithm above: `n` additions, A, B = B, A + B.
2. One decimal digit per buffer element, least significant first. Lua is the
   documented exception: it has no byte array, so digits sit in tables.
3. Three buffers whose roles rotate after each addition; none is copied.
4. A 32-digit initial capacity and doubling growth.
5. Per digit: load the A digit if the index is below A's length, load the B
   digit if it is below B's length, add both and the carry, compare with 10,
   store the digit. Both length checks stay, even though B ≥ A always holds.
6. The language's default safety stays on: bounds checks, overflow traps and
   similar runtime checks are not switched off by code (`unsafe`,
   `get_unchecked`) or by flags (`-Ounchecked`, `-fno-bounds-check`,
   `-XX:-UseRangeCheck`).
7. Normal optimizing builds only (`-O3`, `-O`, default JVM/V8/interpreter
   settings); no profile-guided builds, no hand-written SIMD.

**Allowed, because it changes how the code is written, not the work done:**

- integer types of temporaries, as long as digits stay one per element (the
  32-bit digit sum);
- how the same comparisons and selections are written (`if` vs conditional
  expressions);
- function boundaries and inlining hints (Swift's `@inline(never)`);
- whether the buffers are held in separate variables or in an array indexed
  by a rotating position (Java);
- binding buffers and lengths to local variables instead of looking them up
  on an object per digit (Python);
- loop shapes a JIT needs in order to compile the loop at all (Ruby).

**Not allowed (would be a separate, labelled entry):** removing a length check
by exploiting B ≥ A (a "split loop"), larger digits (base 10⁹ limbs),
preallocating the final size, SIMD intrinsics, switching off default checks,
or a different algorithm such as fast doubling.

**Reporting rule.** Every tuning step is recorded in the
[CHANGELOG](../CHANGELOG.md) with the time before and after, from a measurement
of the untuned code, and summarized in [TUNING.md](TUNING.md). The README's
results table marks tuned entries and shows their first-version times.

**How this contract came about.** It was written on 2026-12-01, after several
tuning steps had already been made, and partly together with them: the clause
allowing buffers in an array indexed by a rotating position was added in the
same change that adopted that shape for Java. The earlier steps (32-bit sums,
Swift's non-inlined loop, Ruby's loop shape) were checked against it
afterwards. Changes to the contract itself are recorded in the CHANGELOG. Tuning has gone further for some languages (Rust, Go,
Swift, Java, Python, Ruby, Fortran) than for others, so part of the
remaining spread reflects how closely each implementation was examined.

## End-to-end CLI benchmark

Driver: [`bench/benchmark.py`](../bench/benchmark.py), run by
`make benchmark`.

- Indices `1000`, `10000`, `50000` by default; 1 unmeasured warmup and 11
  measured runs per implementation and index.
- Every command's output is checked byte for byte against the first selected
  implementation before timing. Correctness tests separately compare against
  Python-integer oracles.
- Invocation order rotates; run counts that are multiples of the number of
  selected implementations balance positions.
- Timed output goes to `/dev/null`. The record keeps medians, min/max and raw
  samples.
- **Each run is a fresh process.** JVM/V8 startup and any JIT warmup inside
  that process are included; warmup processes do not pass JIT state to later
  runs.
- **Excluded:** compiling sources, `go run`, Java source-file launch, Cython
  builds, compiling `fib_wasm.rs`.
- **Included:** process startup, allocation, arithmetic, formatting, output
  and harness overhead. For Wasm this includes starting Node and loading,
  compiling and instantiating the prebuilt module.

These are end-to-end CLI wall times, not isolated kernel speed.

Options (`.venv/bin/python bench/benchmark.py --help`):

- `--implementations` takes any non-repeated subset of the eleven names; only
  the selected programs need to be built.
- `--asm`, `--c`, `--rust`, `--go`, `--swift`, `--objc`, `--node`, `--java`
  select executables or launchers; `--python` selects the interpreter;
  `--wasm-module` selects the module.
- `--timeout` (default 120 s per invocation), `--json` for a full record.

With `--json`, the record holds raw samples, medians/min/max, commands,
artifact hashes (including Cython extension/source and the exact Wasm module),
runtime versions and settings, and pairwise ratios. Ratios divide the first
named median by the second (`asm_over_c`); above 1 means the second was
faster. Build flags are recorded when run through `make`, and are `null` for
direct script runs.

Reproduce the current record (about ten minutes on an Apple M4):

```sh
make -s benchmark BENCH_ARGS='--runs 11 --warmups 1 --json' > benchmarks/all-implementations-new.json
```

Quicker subsets that skip the slow pure-Python loop:

```sh
make benchmark BENCH_ARGS='--indices 1000 10000 --runs 11 --warmups 1'
make benchmark BENCH_ARGS='--implementations asm c rust swift objc --runs 5 --warmups 1'
make benchmark BENCH_ARGS='--implementations asm c rust node wasm --runs 5 --warmups 1'
```

## Warmed-kernel benchmark

Driver: [`bench/arithmetic_benchmark.py`](../bench/arithmetic_benchmark.py),
run by `make arithmetic-benchmark`. The full contract is in
[`bench/arithmetic/PROTOCOL.md`](../bench/arithmetic/PROTOCOL.md).

Each language has a long-lived worker in `bench/arithmetic/` that
preallocates three buffers big enough for the result, then warms up and
measures the kernel inside one process (one instance for Wasm). The timer
covers only the `n` additions: digit loads and stores, carries, length
changes and buffer rotation. Startup, allocation, buffer resets, result
conversion, validation and output are outside the timer. Language overhead
that is part of the kernel (bounds checks, ARC, boxing, GC, JIT) stays in.
Each iteration is validated against an oracle after the clock stops.

Not every worker shares its kernel with the CLI. Python, JavaScript and
Cython call the same digit-state code as their CLIs; several others use
benchmark-specific kernels. The assembly worker is a C harness around an
assembly add routine, and the Objective-C worker includes the C worker, so
its timed arithmetic is the C kernel.

```sh
make arithmetic-benchmark BENCH_ARGS='--runs 11 --warmups 1 --output benchmarks/arithmetic-only-new.json'
```

## Python version comparison

Driver: [`bench/python_versions_benchmark.py`](../bench/python_versions_benchmark.py).
Results: [`benchmarks/PYTHON-VERSIONS.md`](../benchmarks/PYTHON-VERSIONS.md).

Identical source snapshots run on the latest stable patch release of each
CPython from 3.9 to 3.15 (as of 2026-11-30), each with a separately compiled
Cython 3.3.2 extension. Interpreters are isolated, native, GIL-enabled and
managed by uv. Each command is checked against a Python-integer reference
before its warmups; execution order is shuffled with a recorded seed.
Environment setup and Cython compilation are outside timing.

Defaults: indices `1000`, `10000`, `50000`, 5 measured runs and 1 warmup.
Environments and extension builds are kept in `build/python-versions/`. The
driver checkpoints to a `.partial.json`, publishes the final JSON only after
every command succeeds, and refuses to overwrite an existing result. The full
run takes about half an hour.

```sh
.venv/bin/python bench/python_versions_benchmark.py \
  --output benchmarks/python-versions-new.json
```

## Python runtime variants

Driver: [`bench/python_runtime_benchmark.py`](../bench/python_runtime_benchmark.py).
Results: [`benchmarks/PYTHON-RUNTIMES.md`](../benchmarks/PYTHON-RUNTIMES.md).
Setup: `make setup-accelerators` (see [BUILDING.md](BUILDING.md#optional-pypy-and-numba)).

- **PyPy** runs the unchanged `src/python/fib.py`.
- **Numba** (`src/python/fib_numba.py`) uses the same algorithm with
  JIT-compiled CPU loops over NumPy `uint8` buffers, nopython mode, bounds
  checks on, no parallel or GPU execution.

Numba has three timing modes that measure different things:

| Mode | What is timed |
| --- | --- |
| Fresh CLI | Imports, JIT compilation, execution. Disk cache off (the default). |
| Disk-cached CLI | Imports, cache loading, execution (`FIB_NUMBA_CACHE=1`). |
| Warmed kernel | Execution only; the exact signature is compiled before timing. |

PyPy is likewise warmed inside its worker process. Defaults: indices `1000`,
`10000`, `50000`, 5 measured samples, 1 CLI warmup and 3 worker warmups.

```sh
make cython
.venv/bin/python bench/python_runtime_benchmark.py \
  --output benchmarks/python-runtimes-new.json
```

## Fortran

Optional entry built with gfortran from [`src/fortran/`](../src/fortran/). The
kernel lives in the `fib_digits` module, shared by the CLI, the warmed-kernel
worker and the contract tests.

- **Same representation as C:** one `integer(int8)` per digit, sum and carry
  in `integer(int32)`. The digit loop is its own subroutine with
  explicit-shape arrays, so the compiler knows the buffers do not alias.
- **uint64 index as two 32-bit halves**, as in the Lua CLI; standard Fortran
  has no unsigned integers.
- **Output through libc `write(2)`.** gfortran's `write`/`flush` with
  `iostat=` report success when stdout is read-only, which would break the
  shared output-failure contract.
- **Warmed-kernel clock:** `system_clock` with `int64` counts (10⁹ counts/s
  on macOS).

```sh
make setup-fortran   # checks for gfortran; on macOS: brew install gcc
make benchmark BENCH_ARGS='--implementations asm c rust fortran --runs 11 --warmups 1'
make arithmetic-benchmark BENCH_ARGS='--implementations asm c rust fortran --runs 11 --warmups 1'
```

## Ruby: interpreter, YJIT and ZJIT

Three optional entries run one file, [`src/ruby/fib.rb`](../src/ruby/fib.rb),
with CRuby 3.1 or newer: `ruby` (interpreter), `ruby-yjit` (`--yjit`) and
`ruby-zjit` (`--zjit`). Per the documentation shipped with Ruby 4.0, YJIT
"lazily compiles code using a Basic Block Versioning (BBV) architecture", and
ZJIT is "a method-based just-in-time (JIT) compiler" that "uses profile
information from the interpreter to guide optimization", described there as a
prototype.

- **Digits:** binary `String`s with `getbyte`/`setbyte`, one byte per digit.
  An `Array` was about 10% faster in the interpreter and under YJIT, but would
  store one Ruby object per digit.
- **Loop shape matters for the JITs.** Both compile code only after it has
  run several times. The digit loop is therefore in a block executed once per
  addition (`count.times do … end`); as a plain `while` loop inside a method
  called once, neither JIT compiled it. A separate digit method was slower
  under both JITs, especially ZJIT.
- **Index:** Ruby's `Integer` is used only for the uint64 index, as
  JavaScript uses `BigInt`.
- **Startup:** the entries run with RubyGems loaded, Ruby's default (as
  CPython imports `site`). That costs about 40 ms, roughly half of a
  F(1,000) run, and nothing measurable at F(50,000).
- **Warmed-kernel clock:** `Process.clock_gettime(CLOCK_MONOTONIC,
  :nanosecond)`. With the JITs, compilation happens during warmup.

```sh
make setup-ruby   # needs Ruby 3.1+; on macOS: brew install ruby
make benchmark BENCH_ARGS='--implementations c python pypy lua luajit ruby ruby-yjit ruby-zjit --runs 11 --warmups 1'
make arithmetic-benchmark BENCH_ARGS='--implementations c python pypy lua luajit ruby ruby-yjit ruby-zjit --runs 11 --warmups 1'
```

## Lua and LuaJIT

Optional entries, like PyPy and Numba: `lua` and `luajit` run the same
[`src/lua/fib.lua`](../src/lua/fib.lua), which uses only Lua 5.1 syntax.

- **Digits live in tables, not bytes.** Standard Lua has no byte array.
  LuaJIT's FFI `uint8_t[]` would make the two entries different programs, so
  both use plain tables, one Lua number per digit slot. Everything else is
  the shared algorithm.
- **uint64 index as two 32-bit halves.** LuaJIT numbers are doubles, exact
  only up to 2^53, so the parser keeps the index as a high and low 32-bit
  half (every intermediate stays below 2^36) and the CLI runs the additions
  in up to 2^32-step chunks. The digit loop itself is unaffected.
- **Warmed-kernel clock.** [`bench/arithmetic/lua_worker.lua`](../bench/arithmetic/lua_worker.lua)
  calls the CLI's own kernel and times it with `os.clock`, the only
  sub-second clock in standard Lua. It measures process CPU time, which
  tracks wall time for this single-threaded, CPU-bound loop. Both runtimes
  use the same clock.

```sh
make setup-lua    # checks for lua and luajit; on macOS: brew install lua luajit
make benchmark BENCH_ARGS='--implementations c python pypy lua luajit --runs 11 --warmups 1'
make arithmetic-benchmark BENCH_ARGS='--implementations c python pypy lua luajit --runs 11 --warmups 1'
```

## Saved records

`benchmarks/*.json` records are never edited after they are written. Each
keeps raw samples, run counts, interpreter paths, versions and artifact
hashes. Compare rows only within one record; mixing rows from different
records is not a fresh result. The [CHANGELOG](../CHANGELOG.md#historical-benchmark-records)
lists every record.

Charts in `docs/images/` are rendered from the saved records with
`make charts` ([`tools/render_benchmark_chart.py`](../tools/render_benchmark_chart.py)).
