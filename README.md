# fib-lang-bench

The same arbitrary-precision Fibonacci algorithm in eleven implementations
(hand-written assembly, C, Rust, Go, Swift, Objective-C, Java, JavaScript,
WebAssembly, Python and Cython), with shared correctness tests and
end-to-end benchmarks. Optional PyPy and Numba variants extend the Python
comparison.

<p>
  <a href="docs/images/benchmark-landscape.svg"><img src="docs/images/benchmark-landscape.svg" width="49%" alt="Fibonacci across thirteen implementations, including PyPy and Numba: median CLI times at F(50,000), logarithmic scale."></a>
  <a href="docs/images/python-versions-landscape.svg"><img src="docs/images/python-versions-landscape.svg" width="49%" alt="Fibonacci across seven CPython versions plus PyPy and Numba, with Cython comparisons at F(50,000)."></a>
</p>

Median CLI times at F(50,000) on an Apple M4. Click a chart to enlarge it.

Every entry uses the same iterative algorithm and stores numbers the same
way: one byte per decimal digit, in three rotating buffers that start at 32
digits and double as needed. No bigint libraries are involved, so each
language does the same digit-by-digit additions and carries, and the
differences come from compilers and runtimes. The
[methodology](docs/METHODOLOGY.md) explains why.

## Quick start

macOS with the Xcode Command Line Tools, Rust, Go, Node.js, a JDK, Python 3.15
and `uv` (details in [BUILDING.md](docs/BUILDING.md#requirements)). From the
repository root:

```sh
make setup
rustup target add wasm32-unknown-unknown
make
./bin/fib 10        # prints 55
make test
make benchmark      # several minutes, mostly the pure-Python loop
```

## Implementations

| Implementation | Source | Run |
| --- | --- | --- |
| Assembly (ARM64 + x86-64, universal binary) | [`src/asm/`](src/asm/) | `./bin/fib 10` |
| C (Clang `-O3`) | [`src/c/fib.c`](src/c/fib.c) | `./bin/fib_c 10` |
| Rust (safe, `rustc -O`) | [`src/rust/fib.rs`](src/rust/fib.rs) | `./bin/fib_rust 10` |
| Go | [`src/go/fib.go`](src/go/fib.go) | `./bin/fib_go 10` |
| Swift (`-O`) | [`src/swift/fib.swift`](src/swift/fib.swift) | `./bin/fib_swift 10` |
| Objective-C (Foundation, ARC) | [`src/objc/fib_objc.m`](src/objc/fib_objc.m) | `./bin/fib_objc 10` |
| Java | [`src/java/Fib.java`](src/java/Fib.java) | `java -cp bin Fib 10` |
| JavaScript (Node.js) | [`src/js/fib.js`](src/js/fib.js) | `node src/js/fib.js 10` |
| WebAssembly (Rust, hosted by Node.js) | [`src/wasm/`](src/wasm/) | `node src/wasm/fib_wasm.js 10` |
| Python | [`src/python/fib.py`](src/python/fib.py) | `.venv/bin/python src/python/fib.py 10` |
| Cython | [`src/python/_fib_cython.pyx`](src/python/_fib_cython.pyx) | `.venv/bin/python src/python/fib_cython.py 10` |
| PyPy (optional) | `src/python/fib.py`, unchanged | `uv run --no-project --python pypy@3.11 python src/python/fib.py 10` |
| Numba (optional) | [`src/python/fib_numba.py`](src/python/fib_numba.py) | `.venv/bin/python src/python/fib_numba.py 10` |

Input rules, limits and error handling: [USAGE.md](docs/USAGE.md).

## Results

End-to-end CLI wall time, one session, Python 3.15.2, Apple M4, macOS 27.0.1.
Median of 11 fresh-process runs after 1 warmup, in milliseconds; lower is
faster. Raw samples, ranges, toolchain versions and hashes are in
[`all-implementations-2026-12-01-u32.json`](benchmarks/all-implementations-2026-12-01-u32.json).

| Implementation | F(1,000) | F(10,000) | F(50,000) | vs ASM at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| Assembly (ARM64) | 5.343 | 25.007 | 522.773 | 1.00x |
| C | 4.195 | 25.565 | 539.168 | 1.03x |
| Rust | 4.373 | 25.658 | 544.834 | 1.04x |
| Objective-C | 6.769 | 30.984 | 548.335 | 1.05x |
| Go | 5.316 | 27.825 | 560.174 | 1.07x |
| Swift | 4.478 | 31.864 | 644.706 | 1.23x |
| WebAssembly (Rust / Node.js) | 165.125 | 219.433 | 1495.243 | 2.86x |
| Cython | 28.271 | 104.705 | 1950.558 | 3.73x |
| Java | 74.507 | 146.765 | 2142.460 | 4.10x |
| JavaScript (Node.js) | 161.442 | 271.571 | 2382.684 | 4.56x |
| Python | 36.787 | 1348.661 | 33104.604 | 63.33x |

F(1,000) has 209 digits, F(10,000) 2,090 and F(50,000) 10,450. At F(1,000)
the times are mostly process startup.

More results:

- [CPython 3.9 to 3.15](benchmarks/PYTHON-VERSIONS.md), identical source,
  with Cython.
- [CPython, PyPy, Cython and Numba](benchmarks/PYTHON-RUNTIMES.md), including
  warmed and cached timings.
- [Earlier runs](CHANGELOG.md#historical-benchmark-records), kept unchanged.

## Findings

**Hand-written assembly is a reference, not a ceiling.** It is 3% faster than
C at F(50,000) (522.8 ms vs 539.2 ms), and 4% in the [warmed-kernel benchmark](#warmed-kernel-benchmark).
Clang's output for the C loop is nearly as good as the hand-written loop.

**The compiled languages finish within 7% of assembly, except Swift.** C, Rust,
Objective-C and Go all land between 1.03x and 1.07x of assembly.

**The type of the digit sum mattered more than bounds checks.** Objective-C
used to beat safe Rust (1.05x vs 1.28x) and Swift (1.53x). Removing Rust's
bounds checks with `unsafe` made no difference: the checks are branches that
are always predicted correctly and sit outside the critical path. The cause
was that Rust, Go and Swift added digits in 8-bit types, which makes the
compiler mask the sum with `and #0xff`. That puts a fifth dependent
instruction into the four-instruction carry chain every digit waits on, and
5/4 matches the ~1.25x gap. Computing the sum in 32 bits, as C does, brought
Rust to 1.04x and Go to 1.07x. Swift's remaining 1.23x is its overflow and
bounds checks; compiled with `-Ounchecked` it matches C. In the
[warmed-kernel benchmark](#warmed-kernel-benchmark), the 32-bit Rust kernel now
takes the same time as C's (538.1 vs 538.2 ms), down from 654.8 ms with 8-bit
sums. Details in the
[CHANGELOG](CHANGELOG.md#32-bit-digit-sums-in-rust-go-swift-and-wasm).

**For Java and Wasm, startup costs more than the arithmetic.** In the CLI
table Java is 3.97x slower than C and Wasm 2.74x slower than native Rust. Once
warmed, Java's kernel is only 1.23x C and Wasm's is 1.14x native Rust: about
70% of Java's CLI time is JVM startup and JIT warmup, and nearly 60% of
Wasm's is Node startup and module compilation. JavaScript is the exception:
its warmed V8 kernel is as slow as its CLI (4.43x C), so its cost is in the
loop itself.

**Cython is 17x faster than pure Python on 3.15.** At F(50,000) Cython takes
1.95 s and pure Python 33.1 s. An earlier README showed Cython 22% slower on
3.15 than on 3.9.6; that was not a CPython regression. The same Cython source
runs at 1.94 s on every CPython from 3.9 to 3.15. The old number came from a
different `.pyx` file and a different interpreter build. Pure Python itself is
1.59x faster on 3.15 than on 3.9 (and fastest on 3.11 and 3.12).

**PyPy runs the unchanged Python 9.4x faster than CPython 3.15** (3.54 s vs
33.2 s warmed), but still about 1.8–1.9x slower than Cython or Numba.

## Warmed-kernel benchmark

The CLI table includes process startup, JIT warmup, formatting and output.
A second benchmark times only the arithmetic: each language has a worker in
[`bench/arithmetic/`](bench/arithmetic/) that preallocates its buffers, warms
up in the same process, and times the `n` additions alone. The contract is in
[`PROTOCOL.md`](bench/arithmetic/PROTOCOL.md).

```sh
make arithmetic-benchmark BENCH_ARGS='--runs 11 --warmups 1'
```

Medians at F(50,000) from
[`arithmetic-only-2026-12-01.json`](benchmarks/arithmetic-only-2026-12-01.json)
(Python 3.15.2, 32-bit digit sums, 11 runs after 1 warmup), next to the CLI
times above:

| Implementation | Warmed kernel, ms | CLI, ms | Kernel share of CLI time |
| --- | ---: | ---: | ---: |
| Assembly | 516.1 | 522.8 | 99% |
| Rust | 538.1 | 544.8 | 99% |
| C | 538.2 | 539.2 | 100% |
| Objective-C ¹ | 540.4 | 548.3 | 99% |
| Go ³ | 593.1 | 560.2 | — |
| WebAssembly (Rust / Node.js) | 615.0 | 1495.2 | 41% |
| Java | 660.9 | 2142.5 | 31% |
| Swift ² | 997.7 | 644.7 | — |
| Cython | 1903.2 | 1950.6 | 98% |
| JavaScript (Node.js) | 2383.4 | 2382.7 | 100% |
| Python | 32920.9 | 33104.6 | 99% |

¹ The Objective-C worker runs the C kernel.
² ³ The Swift and Go workers use their own kernels and run slower than their
CLIs, so these rows do not measure the CLI kernels (see [Caveats](#caveats)).

What this shows for Java, Wasm and JavaScript is summarized under
[Findings](#findings).

## Caveats

- **One machine, one workload.** All numbers come from one Apple M4. The
  workload is decimal-digit addition, which is not how production bigint
  libraries work. It says little about other kinds of programs.
- **CLI times are end to end.** They include process startup, runtime and JIT
  warmup inside each process, allocation, formatting and output. Small inputs
  mostly measure startup. JIT state does not carry over between runs.
- **Warmed-kernel workers are not all the CLI code.** Python, JavaScript and
  Cython share their kernel with the CLI; others use benchmark-specific
  kernels, and the Objective-C worker runs the C kernel. The Swift and Go
  workers are slower than their own CLIs (997.7 vs 644.7 ms and 593.1 vs
  560.2 ms), so those two rows do not measure the CLI kernels. The Swift
  worker indexes an array of arrays (`buffers[ai][i]`); whether that causes
  its slowdown has not been tested.
- **Same algorithm, different runtime work.** Managed languages keep their
  bounds checks, overflow checks, buffer initialization and GC; that is part
  of what is measured.
- **Only the ARM64 assembly slice has been measured.** The x86-64 slice has
  not been benchmarked.
- **Descriptive, not statistical.** Medians and ranges are reported; there are
  no significance tests. Compare rows only within one saved record.

## Documentation

- [docs/METHODOLOGY.md](docs/METHODOLOGY.md): what is comparable, what each
  benchmark times, how to reproduce the records
- [docs/BUILDING.md](docs/BUILDING.md): requirements, Make targets, flags,
  toolchain checks, tests
- [docs/USAGE.md](docs/USAGE.md): input rules, limits, exit codes and errors
- [docs/RELEASING.md](docs/RELEASING.md): local release bundles
- [CHANGELOG.md](CHANGELOG.md): changes and historical results
- [bench/arithmetic/PROTOCOL.md](bench/arithmetic/PROTOCOL.md): warmed-kernel
  worker contract

## Related projects

- [drujensen/fib](https://github.com/drujensen/fib): recursive Fibonacci
  across many languages, which mostly measures function calls and compiler
  optimization.
- [GlebOlsen/benchLANG](https://github.com/GlebOlsen/benchLANG): a broader
  multi-language suite with Nix-pinned toolchains and runtime, memory,
  binary-size and compile-time measurements.
- [cemrehancavdar/faster-python-bench](https://github.com/cemrehancavdar/faster-python-bench):
  Python versions, PyPy, Cython and Numba across numerical and JSON workloads.
