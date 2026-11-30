# fib-lang-bench

Eleven base command-line implementations of arbitrary-precision iterative
Fibonacci, with shared correctness tests and end-to-end benchmarks. Optional
PyPy and Numba variants extend the Python comparisons.

<p>
  <a href="docs/images/benchmark-landscape.svg"><img src="docs/images/benchmark-landscape.svg" width="49%" alt="Fibonacci across thirteen implementations, including PyPy and Numba: median CLI times at F(50,000), logarithmic scale."></a>
  <a href="docs/images/python-versions-landscape.svg"><img src="docs/images/python-versions-landscape.svg" width="49%" alt="Fibonacci across seven CPython versions plus PyPy and Numba, with Cython comparisons at F(50,000)."></a>
</p>

Median CLI times at F(50,000). Click either illustration to enlarge. See the
[cross-language results](#measured-benchmark-results), the [Python version
comparison](benchmarks/PYTHON-VERSIONS.md), and the [runtime
comparison](benchmarks/PYTHON-RUNTIMES.md) for details.

Sources live in `src/<language>/`; `make` writes compiled programs to `bin/`:

- `src/asm/fib_arm64.s` + `src/asm/fib_x86_64.s` → **`bin/fib`**: hand-written
  ARM64 and x86-64 macOS assembly, combined into a universal Mach-O executable.
  macOS selects the matching slice when it launches the program.
- `src/c/fib.c` → **`bin/fib_c`**: C, Clang `-O3`.
- `src/rust/fib.rs` → **`bin/fib_rust`**: safe Rust, `rustc -O`.
- `src/go/fib.go` → **`bin/fib_go`**: Go, normal optimized `go build`.
- **`src/python/fib.py`**: pure-Python explicit digit arithmetic.
- **`src/js/fib.js`**: JavaScript for Node.js, explicit digit arithmetic.
- `src/java/Fib.java` → **`bin/Fib.class`**: Java bytecode, run in the JVM.
- `src/swift/fib.swift` → **`bin/fib_swift`**: optimized CPU Swift with decimal-digit arrays.
- `src/objc/fib_objc.m` → **`bin/fib_objc`**: optimized CPU Objective-C with Foundation buffers.
- **`src/python/fib_cython.py`** + `_fib_cython.pyx`: Python CLI calling compiled
  Cython; the extension is built next to its source.
- `src/wasm/fib_wasm.rs` → **`bin/fib.wasm`**, hosted by **`src/wasm/fib_wasm.js`** in Node.js.

Benchmark drivers live in `bench/` (with the warmed-kernel workers in
`bench/arithmetic/`), saved results in `benchmarks/`, tests in `tests/` and
helper scripts in `tools/`.

PyPy runs the unchanged `fib.py`; `fib_numba.py` uses the same decimal-digit
algorithm with JIT-compiled CPU loops over NumPy `uint8` buffers. See [Python
runtime variants](#python-runtime-variants) for setup and timing modes.

## Motivation

This project examines how languages, runtimes and compilers execute a small,
inspectable arithmetic kernel. Fixing the algorithm and using one byte per
decimal digit makes the costs of loops, carry propagation, buffer access,
bounds checks and memory management visible. Handwritten assembly provides a
low-level reference; shared CLI contracts and independent integer oracles
check correctness across implementations.

Bigint support also differs across languages: Python has built-in
arbitrary-precision integers, Java and Go provide standard-library bigint
types, while assembly and standard C have no built-in bigint type. Using
external bigint libraries would make their arithmetic implementations a major
part of the comparison; assembly calling a library would largely measure that library.
Explicit digit buffers give every entry comparable arithmetic work, including
languages without native bigint support. An idiomatic bigint benchmark would
be a complementary comparison of language and library choices.

Iterative Fibonacci suits this goal because each step advances the result.
Naive recursive Fibonacci repeatedly recomputes earlier terms, emphasizing
function calls, branching, stack handling and compiler transformations.
That is a useful separate workload, while iteration lets us study arithmetic
on growing values. For index `n`, our algorithm performs `n` additions; the
operands grow with `n`, giving Θ(n²) digit work and Θ(n) digit storage.

The decimal representation favors portability and comparability over the
efficiency of production bigint libraries. Fast doubling with optimized
bigints suits computing an isolated large Fibonacci value quickly and can
itself be recursive or iterative. Our results characterize explicit digit
processing on the measured hardware; broader language-performance conclusions
need additional workloads. Separate CLI, warmed-kernel and JIT/cache timings
help distinguish startup costs from sustained arithmetic performance. The
[related projects](#references) below explore complementary benchmark goals.

## What is comparable?

All eleven versions use the same iterative algorithm and representation: three
rotating little-endian base-10 digit buffers, 32-byte initial capacity,
doubling growth. Python's explicit version uses `bytearray`; JavaScript uses
`Uint8Array`; Java uses `byte[]`; Cython uses typed C loops/memoryviews over
bytearrays with bounds checks enabled. Digits are stored one per byte, but
each digit sum and carry is computed in at least 32 bits in every
implementation, as C's `unsigned` does (see [Effect of the 32-bit digit
sum](#effect-of-the-32-bit-digit-sum)). JavaScript uses `BigInt` only for the
uint64 **index**, not the Fibonacci values. No external bigint libraries are
used.

Swift uses `[UInt8]` buffers; Objective-C uses Foundation-managed
decimal-digit buffers with native byte arithmetic. Both run on the CPU, not
Metal/GPU. The Python-native-bigint CLI has been removed. Python integers
remain only as an independent correctness oracle in tests, not a benchmark
implementation.

Matched algorithms still have different runtime operations: ASM/C manage
memory manually; managed versions initialize buffers, retain checks, and have
runtime allocation/GC behavior. The original ASM/C/Rust sources remain
unchanged.

### Iterative formula and arbitrary-precision representation

The Fibonacci sequence is defined by `F(0) = 0`, `F(1) = 1`, and
`F(k + 2) = F(k + 1) + F(k)`. To compute `F(n)`, each implementation starts
with `A = 0` and `B = 1`, then repeats `n` times:

```text
C = A + B
A = B
B = C
```

After `k` iterations the invariant is `A = F(k)`, `B = F(k + 1)`; therefore
`A` is the requested result after `n` iterations. The implementations do not
recursively recompute earlier terms.

The result values are not held in a machine integer or a fixed-width bigint.
Each value is a growable array of base-10 digits: one byte per decimal digit,
least-significant digit first. For each addition, the kernel walks the digits
from right to left in the written number (low to high in the array), adds the
corresponding digits and carry, stores the result digit, and forwards any
carry to the next position. Three buffers hold `A`, `B`, and `C`; their roles
rotate after every step instead of copying the whole result. Buffers start at
32 digits and grow geometrically when a sum needs more space. Formatting
reverses the stored digit order to print ordinary decimal text. Thus there is
no fixed result digit limit, though practical results remain bounded by
available memory, address-space limits, and computation time. The input index
itself is still limited to uint64 as described under [Limits and
errors](#limits-and-errors).

## Requirements

- macOS on ARM64 or Intel x86-64 for the assembly implementation
- Xcode Command Line Tools (`clang`, `swiftc`, assembler/linker, `make`, Python headers)
- `lipo` to combine the two assembly executables into the universal `fib`
- macOS Foundation framework for Objective-C
- Rust (`rustc`) with `wasm32-unknown-unknown`, and Go (`go`); no Cargo/Go module setup
- Node.js (tested with v26.13.1)
- JDK (`java`, `javac`; tested with Temurin 21)
- Python 3.15 and `uv` for project-local Cython build setup

Python build dependencies are declared in the `build` group and pytest in
the `test` group in `pyproject.toml`, resolved in the checked-in `uv.lock`.
Setup syncs both groups. Cython and setuptools are build tools; pytest is a
test-only dependency. The normal Python CLI needs no external packages.
Optional Numba dependencies are in the separate `accelerators` group.
Matplotlib for the charts is in the `docs` group; `make charts` installs it
and regenerates `docs/images/` from the saved benchmark records. After
changing a group, run `uv lock`; `make setup` enforces the committed lock.

## Getting started

From the repository root on macOS, this sequence provisions the local build
environment, builds every implementation, runs the assembly CLI, and executes
the test suite:

```sh
make setup
rustup target add wasm32-unknown-unknown
make
./bin/fib 10
make test
```

`./bin/fib 10` prints `55`. See [Use](#use) for commands to run the other
implementations.

`make setup` creates or updates `.venv` with Python 3.15 and syncs the locked
build tools. `make` builds both assembly slices and combines them into
universal `bin/fib`, plus all native executables (including Swift and
Objective-C), `bin/Fib.class`, `bin/fib.wasm`, and the `_fib_cython` extension
in `src/python/`. The remaining scripts require no compilation. Individual
targets (each writes to `bin/`):

```sh
make fib fib_c fib_rust fib_go fib_swift fib_objc
make fib-arm64 fib-x86_64  # build either assembly slice separately
make Fib.class
make cython
make fib.wasm
```

Defaults: `CFLAGS=-O3 -std=c11 -Wall -Wextra -Werror`,
`RUSTFLAGS=--edition=2021 -O -D warnings`, `GOFLAGS=-trimpath`,
`JAVACFLAGS=-Xlint:all -Werror`; Swift uses
`-parse-as-library -O -warnings-as-errors`; Objective-C uses
`-O3 -fobjc-arc -std=gnu11 -Wall -Wextra -Werror` and links Foundation. Cython
uses `-O3` with enabled bounds checking. Java/Node use normal JVM/V8 defaults.
Override compiler/interpreter variables on the make command line if needed
(`CC`, `CFLAGS`, `LDFLAGS`, `RUSTC`, `RUSTFLAGS`, `WASM_RUSTFLAGS`, `SWIFTC`,
`SWIFTFLAGS`, `OBJCFLAGS`, `OBJCLDFLAGS`, `GO`, `GOFLAGS`, `JAVA`, `JAVAC`,
`JAVACFLAGS`, `NODE`, `PYTHON`). `BOOTSTRAP_PYTHON` selects the interpreter
for initial environment creation.

Make defaults to `.venv/bin/python` for tests, benchmarks, and Cython builds.
Always build and run the extension with ABI-compatible Python. Run
`make clean` before changing compiler flags; make does not track command-line
flag changes.

Before a full build, `make` checks that the configured assembler/compiler,
Rust, Go, Swift, Java compiler, and project Python executables exist.
Individual build targets check only the tools they need. `make setup` checks
its bootstrap Python and `uv`; `make test` and both benchmark targets also
check for the Java and Node.js runtimes. A missing tool is reported with its
Make variable and executable name before compilation starts. Set a Make
variable to an executable path when it is installed outside `PATH`. The direct
benchmark scripts also check the selected runtimes and worker executables
before starting; unselected implementations do not require their tools.

### Assembly targets

`tools/asm_targets.py` normalizes OS/CPU names (for example, `Darwin` +
`arm64` becomes `macos-arm64`) and maps registered targets to their assembly
source. Currently the registry contains only `macos-arm64`
(`src/asm/fib_arm64.s`) and `macos-x86_64` (`src/asm/fib_x86_64.s`). `make fib`
assembles and links both slices, then combines them with `lipo`; launching
`./bin/fib` lets macOS choose the native
slice. On Apple Silicon, the x86-64 slice can also run under Rosetta when it
is available. Other OS/CPU pairs are identified but fail with a clear “no
hand-written assembly backend registered” message until their source and build
rule are added. The existing ARM64 benchmark results are historical
measurements from the ARM64 slice; they are not measurements of the x86-64
implementation.

## Use

Exactly one non-negative decimal index is required:

```sh
./bin/fib 10
./bin/fib_c 10
./bin/fib_rust 10
./bin/fib_go 10
.venv/bin/python src/python/fib.py 10
node src/js/fib.js 10
java -cp bin Fib 10
./bin/fib_swift 10
./bin/fib_objc 10
.venv/bin/python src/python/fib_cython.py 10
node src/wasm/fib_wasm.js 10
```

Each prints `55` plus a newline. `F(0) = 0`, `F(1) = 1`. Leading zeroes are
accepted; signs, whitespace, fractions, and non-ASCII digits are rejected.

Results are not restricted to machine integer widths:

```sh
java -cp bin Fib 100
./bin/fib_swift 100
./bin/fib_objc 100
.venv/bin/python src/python/fib_cython.py 100
# Each prints: 354224848179261915075
```

Save and compare large results:

```sh
./bin/fib 50000 > fibonacci-asm.txt
node src/js/fib.js 50000 > fibonacci-node.txt
./bin/fib_swift 50000 > fibonacci-swift.txt
./bin/fib_objc 50000 > fibonacci-objc.txt
cmp fibonacci-asm.txt fibonacci-node.txt
cmp fibonacci-asm.txt fibonacci-swift.txt
cmp fibonacci-asm.txt fibonacci-objc.txt
```

`cmp` is silent and returns 0 when files match.

### Limits and errors

Results have no fixed digit cap, subject to memory/address-space limits. The
**index** must fit in uint64 (`0` through `18446744073709551615`). Java stores
this index as an unsigned long bit-pattern. This is a parsing range, not a
promise that enormous indices are practical. Work increases with each index
step and growing value. Ctrl-C stops a long run.

For scale, `F(2**64 - 1)` would contain about **3.86 quintillion decimal
digits**, requiring **3.86 exabytes of text** just to print. Our three
decimal-digit buffers, rounded up by capacity doubling, would theoretically
require about **13.84 exabytes** before runtime overhead and address-space
limits. Extrapolating the recorded ARM64 assembly time for F(50,000) with
quadratic scaling gives roughly **2.3 × 10²¹ years**. This is an illustration
of scale, not a measured runtime or a claim that allocation would succeed.

Computing only the last 100 digits would be a practical alternative: fast
doubling modulo `10**100` needs about 64 doubling steps for this index. The
current CLIs compute the full result with the iterative algorithm; they do not
implement this modular alternative.

Normal success returns 0. Invalid arguments, index overflow, and detected
output failures print matching diagnostics on standard error and return 1,
including the shared `Usage: fib ...` line. Partial/interrupted writes are
handled through each runtime's I/O contract. Java uses a throwing output
stream rather than `System.out`'s error-suppressing `PrintStream` behavior.

Memory exhaustion differs: ASM/C and Rust's fallible digit-buffer reservations
have explicit failure paths; Python/Cython handle recoverable allocation
errors; Node handles recoverable typed-array size errors. Swift/Objective-C
allocation exhaustion is runtime-managed and is not claimed universally
recoverable. JVM, Go, V8, Python, Swift, Foundation, or OS-level exhaustion
can still terminate a process rather than return a shared diagnostic.
Unrecoverable OOM is not artificially fault-injected or claimed covered.

## Test

```sh
make test
```

This builds every implementation and the warmed-kernel workers in
`bin/arithmetic/` first, then runs pytest, with discovery restricted to `tests/`.
The shared CLI contracts are parametrized by runtime and input, with named
cases for base values, growth, random indices, malformed input and overflow.
Session fixtures build each CLI test program once and isolate its temporary
files, fault adapters and Numba cache. The remaining `unittest.TestCase`
modules run through pytest without conversion. Language-specific contract
suites remain in their original languages.

The default JUnit XML report is `build/test-results/pytest.xml` (ignored).
Use `TEST_REPORT` to select another location and `TEST_ARGS` for pytest flags:

```sh
make test TEST_ARGS='-k leading_zeroes'
make test TEST_REPORT=build/custom-report.xml
```

After the initial build, pytest can also run selected tests directly:

```sh
.venv/bin/python -m pytest tests/test_fib_cli.py -k 'pypy and unicode'
.venv/bin/python -m pytest -m fault
.venv/bin/python -m pytest --lf
.venv/bin/python -m pytest --durations=20
```

Markers `cli`, `fault` and `native` select the shared CLI contracts, ASM/C
libc fault adapters and language-specific contract suites respectively.
Performance measurements continue to use the separate benchmark drivers;
pytest durations describe the tests and their setup, not Fibonacci throughput.

Expected results come from independent Python-integer reference values. The
contracts cover all eleven base programs and the optional PyPy and Numba
variants when installed, including carries, growth and unwritable output.

ASM/C also use libc fault adapters for allocation failure/cleanup and
interrupted or short writes. These cases are parametrized only for ASM/C;
other runtimes use language-specific tests and appropriate writer seams.
`/dev/full` is skipped for all implementations on macOS; other output-failure
tests run.

Language-specific tests cover Rust, Go, Swift, Objective-C, Java, Node,
Python, Cython, Numba and Wasm internals. Wasm also has Node host/module tests for actual bytecode
execution and memory growth. Go tests copy `src/go/fib.go` and the contract
test into a scratch package, since Go test files must share the package
directory. Benchmark tests reject
mismatches in each newly added implementation, failed commands, malformed
options, and invalid sample reports.

## Benchmark

```sh
make benchmark
```

Defaults: indices `1000`, `10000`, `50000`; one warmup and eleven measured
runs per implementation/index. **The full benchmark takes several minutes**,
mostly because the explicit Python digit loop takes about 33 seconds at index
50000 with Python 3.15.2 on the measured Apple M4. For a quicker balanced
comparison:

```sh
make benchmark BENCH_ARGS='--indices 1000 10000 --runs 11 --warmups 1'
```

The harness checks byte-identical results, warms up each command, rotates
order, sends timed output to `/dev/null`, and reports medians. Multiples of
the selected implementation count balance positions (eleven for the default
full set). Each invocation is a fresh process: JVM/V8 startup and JIT warmup
*within that process* are included; warmup processes do not retain JIT state
for later trials. Compilation, `go run`, Java source-file launch, and Cython
builds are excluded from timed samples. Wasm source compilation is also
excluded, but Node startup and loading, compilation and instantiation of the
prebuilt Wasm module are included.

These are **end-to-end CLI wall times**, including startup, allocation,
arithmetic, formatting, output, and harness overhead—not isolated kernel speed
or universal language rankings. All current benchmark entries use explicit
decimal-digit buffers; no Python-native-bigint entry is included.

Save raw samples, medians/min/max, commands, hashes, runtime
versions/settings, Cython extension/source hashes, and pairwise timing ratios:

```sh
make -s benchmark BENCH_ARGS='--runs 11 --warmups 1 --json' > benchmark-results.json
```

Build chatter goes to stderr so JSON stdout stays parseable. Ratios divide the
first named median by the second (`asm_over_c`, etc.); above 1 means the
second was faster. To use already-built artifacts:

```sh
.venv/bin/python bench/benchmark.py --indices 1000 10000 --runs 11
.venv/bin/python bench/benchmark.py --help
```

`--asm`, `--c`, `--rust`, `--go`, `--swift`, `--objc`, `--node`, and `--java`
select executable or launcher paths. `--python` selects the Python interpreter
(venv paths are preserved); script-selection options and `--java-class-dir`
are listed in help. The Java launcher hash/version is recorded; the launcher
can be a system shim. Timeout defaults to 120 seconds per invocation
(`--timeout` changes it). Make-supplied build flags are unknown (`null`) for
direct script invocations.

Saved baselines are preserved in `benchmarks/`: `baseline.json` (ASM/C),
`three-way.json` (+Rust), `five-way.json` (+Go/Python), `six-way.json`
(+Node), and `nine-way.json` (historical Java/Python-bigint/Cython
comparison). Historical artifacts are retained unchanged even when a runnable
implementation is removed. `cpu-comparison.json` records a focused
ASM/C/Rust/Swift/Objective-C/JavaScript/Wasm run. `python-3.15.json` contains
a focused Python/Cython rerun on 3.15.2. `all-implementations-2026-12-01-u32.json`
is the current single-session run of all eleven entries used in the tables
below; `all-implementations-2026-12-01.json` is the same run before Rust, Go,
Swift and Wasm switched to a 32-bit digit sum. Refer to each
artifact's actual run counts, interpreter paths, versions, and hashes rather
than combining rows from different runs into one fresh result.

<!-- benchmark-results:start -->
## Measured benchmark results

All rows come from one full run with Python 3.15.2.

- **Start (UTC):** `2026-11-30T23:40:34.949810+00:00`.
- **Machine:** Apple M4; `arm64`; `macOS-27.0.1-arm64-arm-64bit-Mach-O`.
- **Method:** End-to-end subprocess wall time; stdout to /dev/null; rotating order.
- **Trials:** 11 measured runs and 1 unmeasured warmup per implementation/index;
  rotating invocation order. Outputs were checked byte-for-byte before timing.
- **Workload:** CPU-only iterative Fibonacci with decimal-digit buffers for every row.
- **Results:** 209 digits at index 1,000; 2,090 at 10,000; 10,450 at 50,000.
- **Record:** [all-implementations-2026-12-01-u32.json](benchmarks/all-implementations-2026-12-01-u32.json)
  includes raw samples, ranges, versions and artifact hashes. Earlier records
  remain in `benchmarks/` unchanged.

### Median elapsed time

All times are **milliseconds**; lower is faster. The last column divides the
index-50,000 median by assembly's median (assembly = 1.00x).

| Implementation | F(1,000), ms | F(10,000), ms | F(50,000), ms | Time / ASM at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| Assembly (ARM64) | 5.343 | 25.007 | 522.773 | 1.00x |
| C | 4.195 | 25.565 | 539.168 | 1.03x |
| Rust (native) | 4.373 | 25.658 | 544.834 | 1.04x |
| Go | 5.316 | 27.825 | 560.174 | 1.07x |
| Swift | 4.478 | 31.864 | 644.706 | 1.23x |
| Objective-C | 6.769 | 30.984 | 548.335 | 1.05x |
| Python (decimal digits) | 36.787 | 1348.661 | 33104.604 | 63.33x |
| JavaScript (Node.js) | 161.442 | 271.571 | 2382.684 | 4.56x |
| Java | 74.507 | 146.765 | 2142.460 | 4.10x |
| Cython | 28.271 | 104.705 | 1950.558 | 3.73x |
| WebAssembly (Rust / Node.js) | 165.125 | 219.433 | 1495.243 | 2.86x |

### Effect of the 32-bit digit sum

Rust, Go, Swift and the Rust-built Wasm module originally added digits in 8-bit
types (`u8`, `byte`, `UInt8`), while assembly, C and Objective-C used 32-bit
registers or `unsigned`. Wrapping an 8-bit sum adds a mask to the carry that
every digit depends on, so each digit waits one extra instruction. Widening
only the sum and carry to 32 bits (digits are still stored one per byte, and
all bounds and overflow checks remain) changed F(50,000) medians as follows.
The 8-bit run is kept as
[all-implementations-2026-12-01.json](benchmarks/all-implementations-2026-12-01.json);
unchanged implementations moved by at most 1.0%.

| Implementation | 8-bit sum, ms | 32-bit sum, ms | Change | Time / ASM, 8-bit → 32-bit |
| --- | ---: | ---: | ---: | ---: |
| Rust (native) | 671.129 | 544.834 | -18.8% | 1.28x → 1.04x |
| Go | 679.985 | 560.174 | -17.6% | 1.30x → 1.07x |
| Swift | 797.346 | 644.706 | -19.1% | 1.53x → 1.23x |
| WebAssembly (Rust / Node.js) | 1600.471 | 1495.243 | -6.6% | 3.06x → 2.86x |

Removing Rust's bounds checks with `unsafe` code made no measurable difference;
the checks are always-correct branches outside the carry chain. Swift's
remaining gap comes from its runtime overflow and bounds checks, which the
CLI keeps.

<details>
<summary>Minimum, median and maximum for every measured entry</summary>

#### F(1,000) — 209 digits

| Implementation | Min, ms | Median, ms | Max, ms |
| --- | ---: | ---: | ---: |
| Assembly (ARM64) | 4.696 | 5.343 | 5.749 |
| C | 3.996 | 4.195 | 5.440 |
| Rust (native) | 4.151 | 4.373 | 4.860 |
| Go | 5.079 | 5.316 | 5.523 |
| Swift | 4.266 | 4.478 | 5.702 |
| Objective-C | 6.561 | 6.769 | 8.838 |
| Python (decimal digits) | 36.057 | 36.787 | 37.492 |
| JavaScript (Node.js) | 159.373 | 161.442 | 171.583 |
| Java | 69.144 | 74.507 | 103.012 |
| Cython | 26.512 | 28.271 | 33.919 |
| WebAssembly (Rust / Node.js) | 162.453 | 165.125 | 175.657 |

#### F(10,000) — 2,090 digits

| Implementation | Min, ms | Median, ms | Max, ms |
| --- | ---: | ---: | ---: |
| Assembly (ARM64) | 24.558 | 25.007 | 27.328 |
| C | 24.815 | 25.565 | 32.176 |
| Rust (native) | 24.948 | 25.658 | 28.158 |
| Go | 26.835 | 27.825 | 45.944 |
| Swift | 29.407 | 31.864 | 36.403 |
| Objective-C | 28.416 | 30.984 | 40.016 |
| Python (decimal digits) | 1292.645 | 1348.661 | 1401.687 |
| JavaScript (Node.js) | 253.231 | 271.571 | 370.487 |
| Java | 144.082 | 146.765 | 166.975 |
| Cython | 103.466 | 104.705 | 108.085 |
| WebAssembly (Rust / Node.js) | 213.330 | 219.433 | 240.327 |

#### F(50,000) — 10,450 digits

| Implementation | Min, ms | Median, ms | Max, ms |
| --- | ---: | ---: | ---: |
| Assembly (ARM64) | 520.314 | 522.773 | 534.321 |
| C | 536.216 | 539.168 | 546.625 |
| Rust (native) | 538.368 | 544.834 | 555.027 |
| Go | 550.413 | 560.174 | 571.356 |
| Swift | 642.049 | 644.706 | 700.424 |
| Objective-C | 536.960 | 548.335 | 552.050 |
| Python (decimal digits) | 32834.454 | 33104.604 | 33389.571 |
| JavaScript (Node.js) | 2355.422 | 2382.684 | 2414.560 |
| Java | 1863.449 | 2142.460 | 2207.880 |
| Cython | 1939.420 | 1950.558 | 1972.180 |
| WebAssembly (Rust / Node.js) | 1450.289 | 1495.243 | 1561.812 |

</details>

### Recorded toolchains and settings

| Implementation | Compiler / runtime | Settings |
| --- | --- | --- |
| Assembly (ARM64) | `Apple clang version 21.0.0 (clang-2100.3.34.2)` | `Hand-written ARM64 assembly; native executable` |
| C | `Apple clang version 21.0.0 (clang-2100.3.34.2)` | `-O3 -std=c11 -Wall -Wextra -Werror` |
| Rust (native) | `rustc 1.97.0 (2d8144b78 2026-07-07)` | `--edition=2021 -O -D warnings` |
| Go | `go version go1.27.4 darwin/arm64` | `-trimpath` |
| Swift | `Apple Swift version 6.4 (swiftlang-6.4.0.34.1 clang-2100.3.34.1)` | `-parse-as-library -O -warnings-as-errors` |
| Objective-C | `Apple clang version 21.0.0 (clang-2100.3.34.2)` | `-O3 -fobjc-arc -std=gnu11 -Wall -Wextra -Werror; -framework Foundation` |
| Python (decimal digits) | `Python 3.15.2` | `Explicit per-digit Python loops; no native bigint result arithmetic` |
| JavaScript (Node.js) | `Node.js v26.13.1` | `Default V8 settings; Uint8Array digit buffers` |
| Java | `openjdk 21.0.12.1 2026-08-18 LTS` | `-Xlint:all -Werror` |
| Cython | `Cython 3.3.2; Python 3.15.2` | `-O3; boundscheck=True; wraparound=False` |
| WebAssembly (Rust / Node.js) | `rustc 1.97.0 (2d8144b78 2026-07-07); Node.js v26.13.1` | `--edition=2021 --target wasm32-unknown-unknown --crate-type cdylib -O -D warnings -C panic=abort` |

These are fresh-process **end-to-end CLI** measurements, not isolated
arithmetic-kernel or steady-state JIT timings. Compilation of source files is
excluded; interpreter/JVM startup, in-process JIT work, formatting and writing
are included. Wasm also includes Node startup and loading, compiling and
instantiating the prebuilt module. Warmup processes do not preserve JIT state
for measured processes. Small-input timings are especially sensitive to
startup overhead and system noise. No GPU is used.

Reproduce the full run (about ten minutes on the measured Apple M4):

```sh
make -s benchmark BENCH_ARGS='--runs 11 --warmups 1 --json' > benchmarks/all-implementations-new.json
```

### Python 3.15 versus the previous 3.9.6 results

Medians below compare the focused Python 3.15.2 rerun
([python-3.15.json](benchmarks/python-3.15.json)) with the archived 3.9.6 full
run ([all-implementations.json](benchmarks/all-implementations.json)). The
single full run above agrees with the focused rerun to within 0.2% at
F(50,000).

| Implementation | Index | Python 3.9.6, ms | Python 3.15.2, ms | Change |
| --- | ---: | ---: | ---: | ---: |
| Python (decimal digits) | 1,000 | 54.897 | 36.937 | -32.7% |
| Cython | 1,000 | 40.098 | 26.995 | -32.7% |
| Python (decimal digits) | 10,000 | 1839.706 | 1347.559 | -26.8% |
| Cython | 10,000 | 98.428 | 110.410 | +12.2% |
| Python (decimal digits) | 50,000 | 44545.185 | 33149.938 | -25.6% |
| Cython | 50,000 | 1593.781 | 1945.029 | +22.0% |

Pure Python's medians are 25.6–32.7% lower across the three inputs. At
F(50,000), elapsed time falls from 44.55 s to 33.15 s; Cython instead rises
from 1.594 s to 1.945 s (+22.0%). At that input, neither implementation's old
and new sample ranges overlap, so the observed changes are large relative to
the variation within these runs. Cython's smaller-input ranges overlap.

Negative changes mean less elapsed time. These are descriptive differences,
not a controlled estimate of the interpreter upgrade: the runs occurred in
different sessions, and `fib.py` and `_fib_cython.pyx` have different source
hashes from the old record. Startup costs are included, especially affecting
small inputs. The original 3.9.6 measurements remain in the archived record.
For identical-source measurements across Python versions, see the separate
[Python version comparison](#python-version-comparison) below.

Reproduce the focused rerun after `make setup` and `make cython`:

```sh
BENCH_CYTHON_VERSION=3.3.2 .venv/bin/python bench/benchmark.py \
  --implementations python cython --indices 1000 10000 50000 \
  --runs 11 --warmups 1 --json > benchmarks/python-3.15.json
```

<!-- benchmark-results:end -->

## Python version comparison

A separate [Python/Cython comparison](benchmarks/PYTHON-VERSIONS.md) runs
identical source snapshots on the latest stable patch releases of CPython 3.9
through 3.15 available on 2026-11-30, with Cython 3.3.2 for each version. It
uses isolated, native, GIL-enabled uv-managed interpreters and separately
compiled extensions. These results are independent of the cross-language
tables above; raw samples are saved in
[python-versions.json](benchmarks/python-versions.json).

Reproduce the comparison after `make setup`:

```sh
.venv/bin/python bench/python_versions_benchmark.py \
  --output benchmarks/python-versions-new.json
```

Defaults are indices `1000`, `10000`, `50000`, five measured runs and one
warmup per entry. Each command is also checked against an independent
Python-integer reference before warmups. Execution order is shuffled with a
recorded seed. Environment setup and Cython compilation are outside timing;
fresh-process startup, arithmetic, formatting and output are included. The
full run takes roughly half an hour on the measured Apple M4.

The driver keeps environments and extension builds in `build/python-versions/`
and refuses to overwrite an existing final result file. During a run it
checkpoints samples to a `.partial.json` file, then publishes the final JSON
only after every command completes successfully. Use `--help` to change the
version list, Cython version, indices, run count or output path. Defaults are
pinned for reproducibility; they do not automatically track future releases.

## Python runtime variants

Install the optional accelerators without changing the normal build setup:

```sh
make setup-accelerators
```

This installs pinned Numba 0.68.1 and NumPy 2.5.5 alongside the Cython build
tools, and installs PyPy for Python 3.11 through `uv`. The measured PyPy
release is 8.0.1, implementing Python 3.11.17. These are execution variants;
the original eleven-entry benchmark remains the default.

```sh
uv run --no-project --python pypy@3.11 python src/python/fib.py 100
.venv/bin/python src/python/fib_numba.py 100
.venv/bin/python bench/benchmark.py --implementations pypy numba --indices 1000 10000
.venv/bin/python bench/arithmetic_benchmark.py --implementations pypy numba \
  --indices 1000 10000 --runs 5 --warmups 3
```

Both variants use the same iterative additions, one byte per decimal digit,
32-digit initial capacity and doubling growth for the public CLI. Numba
compiles the loop in CPU nopython mode with bounds checks enabled; it uses
neither native-bigint Fibonacci arithmetic nor parallel/GPU execution. The
arithmetic worker reuses the production kernel with preallocated buffers.

The Numba CLI disables disk caching by default, so fresh-process measurements
include compilation. `FIB_NUMBA_CACHE=1` opts into its disk cache. Cached CLI
timings still include imports, cache loading and execution. The arithmetic
worker compiles its exact signature before timing, then warms and measures
inside one process; compilation, explicit allocation, reset, formatting and
validation are outside its timed region. PyPy also warms in the same worker
process. A warmup in a different process does not preserve its JIT state.

Run the focused comparison of CPython, PyPy, Cython and Numba:

```sh
make cython
.venv/bin/python bench/python_runtime_benchmark.py \
  --output benchmarks/python-runtimes-new.json
```

It records cold Numba CLI, disk-cached Numba CLI, and warmed kernel timings
separately, with a cache-loading probe, source hashes and runtime versions.
Defaults are F(1,000), F(10,000), F(50,000), five measured samples, one CLI
warmup and three persistent-worker warmups. Every result is checked against an
independent Python-integer oracle. Existing result files are preserved.

The saved [runtime comparison](benchmarks/PYTHON-RUNTIMES.md) includes all
three input sizes, sample ranges and methodology; the [raw
record](benchmarks/python-runtimes.json) contains individual samples.

![Python, PyPy, Cython and Numba: fresh CLI and warmed kernel median times.](docs/images/python-runtimes-landscape.svg)

At F(50,000), PyPy's warmed median is 3.541 s versus CPython 3.15.2's 33.227
s, about 9.38x faster for this workload. Cython and Numba are close at 1.904 s
and 1.947 s. Numba's fresh CLI median is 4.046 s with compilation or 2.482 s
with a primed disk cache; these are separate timing modes.

`make test` exercises additional PyPy contracts when the interpreter is
available and Numba contracts when its optional dependencies are installed;
otherwise those suites are explicitly skipped. `make setup` selects only the
normal build group; run `make setup-accelerators` again to restore the
optional packages after using it.

## Swift and Objective-C

```sh
make fib_swift fib_objc
./bin/fib_swift 100
./bin/fib_objc 100
```

These are CPU implementations with the same iterative decimal-buffer
arithmetic, uint64 input parsing, newline-terminated results and output-error
diagnostics as the other versions. Safe Swift arrays have runtime
checks/copy-on-write behavior; Objective-C uses ARC-managed Foundation storage
and native byte loops. These runtime differences are measured rather than
hidden behind native bigint calls. Fatal runtime allocation exhaustion is not
advertised as a recoverable CLI error.

For a focused CPU comparison without rerunning the slow Python digit loop:

```sh
make benchmark BENCH_ARGS='--implementations asm c rust swift objc --runs 5 --warmups 1'
```

## WebAssembly

```sh
make fib.wasm
node src/wasm/fib_wasm.js 100
```

Rust compiles the same explicit decimal-digit algorithm to the freestanding
`wasm32-unknown-unknown` target, with `-O`, warnings denied and
abort-on-panic. No Emscripten, WASI or wasm-bindgen dependency is required.
This is a compilation- target comparison against native Rust, not a new
arithmetic algorithm.

The module owns its digit buffers and result in Wasm linear memory. Node only
parses the uint64 index, loads/instantiates the module, reads the result and
writes it to stdout; it does not perform the Fibonacci additions. The host
reads memory after computation, avoiding stale views when Wasm memory grows.
Result storage is owned by the module and is replaced by the next computation.
Wasm32 address-space limits apply in addition to normal memory/time limits.

Missing/invalid module and execution traps produce separate diagnostics rather
than falsely reporting every trap as allocation failure. `FIB_WASM_MODULE` can
select a module path for the host; the benchmark exposes `--wasm-module` and
records both the wrapper and the exact module hashes, Rust source and host
runtime. Wasm compilation settings are controlled by `WASM_RUSTFLAGS`.

For a focused, balanced comparison without rerunning the slow pure-Python
loop:

```sh
make benchmark BENCH_ARGS='--implementations asm c rust node wasm --runs 5 --warmups 1'
```

`--implementations` accepts any non-repeated subset of the eleven names shown
in `--help`. Only selected programs are verified/timed; missing artifacts for
unselected programs do not block direct script invocation. The first selected
program is the output-equality reference; correctness tests independently use
Python-integer oracles. Existing nine-way results remain separate and are not
silently reused as fresh timings.

## Local release bundles

Build release assets locally with all toolchains installed:

```sh
make release
```

This syncs the locked build and test packages without removing optional ones
(installed Numba/NumPy stay, so their contracts are tested too), rebuilds
every implementation, runs `make test`, and creates versioned
assets under `dist/fib-lang-bench-0.1.0/` using the version in
`pyproject.toml`:

- A macOS archive for the build machine's architecture, containing all eleven
  implementations in the repository layout: compiled programs, Java class and
  Wasm module in `bin/`, scripts and the Cython extension in `src/`.
- A source archive made from the `HEAD` commit, including benchmark records
  and saved test results. Commit all source changes before running the command;
  the packager refuses uncommitted or untracked files.
- `SHA256SUMS` and `VERIFICATION.json` for the release assets.

The packager extracts the binary archive into a separate directory, checks its
file hashes, and verifies all eleven programs against an independent Fibonacci
reference at six indices. It also checks rejection of negative input. Assets
are published to the local output directory only after these checks pass.
Existing release directories are never overwritten.

The binary archive includes `RUNNING.md`, exact runtime/build information in
`RELEASE.json`, fresh `BUILD.log` and `TESTS.log` files, and a `TESTS.xml`
JUnit report. Only the assembly `fib` executable is universal ARM64/x86-64; other native binaries match the
build host. Python/Cython still need CPython 3.15, Java needs a Java 21+
runtime, and JavaScript/Wasm need Node.js. Compilers are not needed to run the
prebuilt programs. The bundle does not include interpreter installations or
perform Developer ID signing or notarization.

For a different version or output directory:

```sh
make release RELEASE_ARGS='--version 0.1.1 --output-dir dist'
```

Release archives stay ignored by Git and can later be uploaded as GitHub
Release assets. Building them locally does not create a commit, tag or remote
release, and does not require GitHub CI.

## Clean

```sh
make clean
```

Removes `bin/` (all compiled programs and arithmetic workers) and the
generated Cython C file and extension in `src/python/`. Preserves
sources, `.venv`, build cache, tests, docs, and saved measurements.
`.gitignore` excludes generated build artifacts and the local env.

## References

- [drujensen/fib](https://github.com/drujensen/fib): Fibonacci benchmarks
  across many languages using the naive recursive algorithm, emphasizing
  runtime calls and compiler optimization.
- [GlebOlsen/benchLANG](https://github.com/GlebOlsen/benchLANG): a broader
  multi-language suite covering Fibonacci and other workloads, with
  Nix-pinned toolchains and runtime, memory, binary-size and compile-time
  measurements.
- [cemrehancavdar/faster-python-bench](https://github.com/cemrehancavdar/faster-python-bench):
  comparisons of Python versions, runtimes and compilation approaches,
  including PyPy, Cython and Numba, across numerical and JSON workloads.
