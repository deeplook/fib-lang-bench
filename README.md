# fib-lang-bench

The same arbitrary-precision Fibonacci algorithm in eleven implementations
(direct assembly source, C, Rust, Go, Swift, Objective-C, Java, JavaScript,
WebAssembly, Python and Cython), with shared correctness tests and
end-to-end benchmarks. Optional Fortran, PyPy, Numba, Lua, LuaJIT and Ruby
(interpreter, YJIT, ZJIT) entries add a GCC-compiled language and more
interpreters and JITs.

<a href="#results"><img src="docs/images/teaser.svg" width="100%" alt="The same Fibonacci algorithm in 12 languages at F(50,000), time relative to direct assembly source: Assembly 1.00x, C 1.03x, Rust 1.04x, Objective-C 1.05x, Swift 1.07x, Go 1.08x, JavaScript 1.42x, Java 2.30x, WebAssembly 2.93x, Cython 3.14x, Python 52.91x, Ruby 83.04x (Ruby from a separate session)."></a>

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
| Fortran (optional, gfortran) | [`src/fortran/`](src/fortran/) | `./bin/fib_fortran 10` |
| Ruby, Ruby + YJIT, Ruby + ZJIT (optional) | [`src/ruby/fib.rb`](src/ruby/fib.rb) | `ruby src/ruby/fib.rb 10` (add `--yjit` or `--zjit`) |
| Lua (optional) | [`src/lua/fib.lua`](src/lua/fib.lua) | `lua src/lua/fib.lua 10` |
| LuaJIT (optional) | `src/lua/fib.lua`, unchanged | `luajit src/lua/fib.lua 10` |

Input rules, limits and error handling: [USAGE.md](docs/USAGE.md).

## Results

<a href="docs/images/benchmark-landscape.svg"><img src="docs/images/benchmark-landscape.svg" width="100%" alt="Fibonacci across nineteen implementations, including Fortran, PyPy, Numba, Lua, LuaJIT and Ruby with YJIT and ZJIT, with compiler and runtime versions: median CLI times at F(50,000), logarithmic scale."></a>

All nineteen entries, including the optional ones (from separate sessions),
with compiler and runtime versions. Click the chart to enlarge it. The table
below covers the eleven default entries from one session.

End-to-end CLI wall time, one session, Python 3.15.2, Apple M4, macOS 27.0.1.
Median of 11 fresh-process runs after 1 warmup, in milliseconds; lower is
faster. Raw samples, ranges, toolchain versions and hashes are in
[`all-implementations-2026-12-01-js.json`](benchmarks/all-implementations-2026-12-01-js.json).

| Implementation | F(1,000) | F(10,000) | F(50,000) | vs ASM at 50,000 | First version, F(50,000) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Assembly (ARM64) | 5.039 | 25.422 | 522.012 | 1.00x | 522.618 |
| C | 4.158 | 25.970 | 539.408 | 1.03x | 542.510 |
| Rust † | 4.609 | 26.307 | 541.891 | 1.04x | 671.129 |
| Objective-C | 6.406 | 29.099 | 549.407 | 1.05x | 547.629 |
| Swift † | 4.388 | 27.286 | 556.493 | 1.07x | 797.346 |
| Go † | 5.432 | 28.852 | 561.448 | 1.08x | 679.985 |
| JavaScript (Node.js) † | 160.267 | 193.394 | 738.929 | 1.42x | 2391.072 |
| Java † | 71.230 | 122.825 | 1201.873 | 2.30x | 2163.180 |
| WebAssembly (Rust / Node.js) † | 165.005 | 224.493 | 1530.191 | 2.93x | 1600.471 |
| Cython † | 26.790 | 92.947 | 1636.792 | 3.14x | 1943.855 |
| Python † | 34.044 | 1091.753 | 27621.481 | 52.91x | 33155.856 |

† Tuned after its first version, within the
[comparability contract](docs/METHODOLOGY.md#comparability-contract). The last
column is the first single-session run of all eleven
([`all-implementations-2026-12-01.json`](benchmarks/all-implementations-2026-12-01.json)),
before any tuning; the untuned rows moved by at most 0.6% between the two
runs.
What was changed, why, and what was left alone:
[how the entries were tuned](docs/TUNING.md).

Java's F(50,000) runs spread from 966 to 1366 ms; see the Java finding.

F(1,000) has 209 digits, F(10,000) 2,090 and F(50,000) 10,450. At F(1,000)
the times are mostly process startup.

More results:

- [Optional entries](benchmarks/OPTIONAL-ENTRIES.md): Fortran, Lua, LuaJIT and
  Ruby (interpreter, YJIT, ZJIT), each measured in its own session.
- [CPython 3.9 to 3.15](benchmarks/PYTHON-VERSIONS.md), identical source,
  with Cython.
- [CPython, PyPy, Cython and Numba](benchmarks/PYTHON-RUNTIMES.md), including
  warmed and cached timings.
- [Earlier runs](CHANGELOG.md#historical-benchmark-records), kept unchanged.

<a href="docs/images/python-versions-landscape.svg"><img src="docs/images/python-versions-landscape.svg" width="100%" alt="Fibonacci across seven CPython versions plus PyPy and Numba, with Cython comparisons at F(50,000)."></a>

The Python version comparison ran before the Python and Cython changes
described in the findings, with the earlier kernels.

## Findings

The short version; each item links to its evidence in
[docs/FINDINGS.md](docs/FINDINGS.md).

- [The direct assembly source is a reference, not a ceiling](docs/FINDINGS.md#the-direct-assembly-source-is-a-reference-not-a-ceiling)
- [All compiled languages finish within 8% of assembly](docs/FINDINGS.md#all-compiled-languages-finish-within-8-of-assembly)
- [The type of the digit sum mattered more than bounds checks](docs/FINDINGS.md#the-type-of-the-digit-sum-mattered-more-than-bounds-checks)
- [GCC pays for 8-bit sums too, and more](docs/FINDINGS.md#gcc-pays-for-8-bit-sums-too-and-more)
- [Swift hit the same problem a second time, through inlining](docs/FINDINGS.md#swift-hit-the-same-problem-a-second-time-through-inlining)
- [Java's speed hinges on how HotSpot compiles one loop, and on unrelated code](docs/FINDINGS.md#javas-speed-hinges-on-how-hotspot-compiles-one-loop-and-on-unrelated-code)
- [JavaScript was losing to one branch, not to V8](docs/FINDINGS.md#javascript-was-losing-to-one-branch-not-to-v8)
- [For Wasm, startup costs more than the arithmetic](docs/FINDINGS.md#for-wasm-startup-costs-more-than-the-arithmetic)
- [Small changes to how Python code is written still matter](docs/FINDINGS.md#small-changes-to-how-python-code-is-written-still-matter)
- [Cython is 17x faster than pure Python on 3.15](docs/FINDINGS.md#cython-is-17x-faster-than-pure-python-on-315)
- [Plain Lua is 3.1x faster than CPython; LuaJIT is 1.6x faster than PyPy](docs/FINDINGS.md#plain-lua-is-31x-faster-than-cpython-luajit-is-16x-faster-than-pypy)
- [Three interpreter/JIT pairs, three different gains](docs/FINDINGS.md#three-interpreterjit-pairs-three-different-gains)
- [Ruby's established JIT beats its new one](docs/FINDINGS.md#rubys-established-jit-beats-its-new-one)
- [PyPy runs the unchanged Python 9.4x faster than CPython 3.15](docs/FINDINGS.md#pypy-runs-the-unchanged-python-94x-faster-than-cpython-315)

## How the entries were tuned

Eight of the eleven default entries were changed after their first version,
each within the [comparability contract](docs/METHODOLOGY.md#comparability-contract):
same algorithm, same work per digit, default safety checks on. The changes
were in how the code is written: integer widths (Rust, Go, Swift, Wasm),
function boundaries (Swift), buffer layout and expression form (Java), local
variables (Python, Cython) and a branch-free carry (JavaScript). Most gains
have a clear mechanism, such as an extra instruction in the carry chain, an
attribute lookup per digit or a mispredicted branch. Java's depends on one
compiler heuristic and is fragile. Assembly, C and Objective-C were tried but
could not be improved this way, so they are unchanged, and some entries were
looked at more closely than others. [docs/TUNING.md](docs/TUNING.md) lists
every change with its reason, its effect and how robust it is, plus the
changes that were tried and rejected.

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
[`arithmetic-only-2026-12-01-js.json`](benchmarks/arithmetic-only-2026-12-01-js.json)
(Python 3.15.2, 11 runs after 1 warmup), next to the CLI times above:

| Implementation | Warmed kernel, ms | CLI, ms | Kernel share of CLI time |
| --- | ---: | ---: | ---: |
| Assembly | 515.9 | 522.0 | 99% |
| Rust | 537.7 | 541.9 | 99% |
| Objective-C ¹ | 538.1 | 549.4 | 98% |
| C | 539.5 | 539.4 | 100% |
| JavaScript (Node.js) | 541.8 | 738.9 | 73% |
| Go | 548.7 | 561.4 | 98% |
| Swift | 561.9 | 556.5 | 101% ² |
| WebAssembly (Rust / Node.js) | 616.4 | 1530.2 | 40% |
| Java | 660.9 | 1201.9 | 55% |
| Cython | 1594.1 | 1636.8 | 97% |
| Python | 27562.9 | 27621.5 | 100% |

¹ The Objective-C worker runs the C kernel.
² Above 100%: the worker ran slightly slower than the CLI. They are separate
programs and runs, so differences of a few percent are noise.

What this shows is summarized under [Findings](#findings) and explained in
[docs/FINDINGS.md](docs/FINDINGS.md).

## Caveats

- **One machine, one workload.** All numbers come from one Apple M4. The
  workload is decimal-digit addition, which is not how production bigint
  libraries work. It says little about other kinds of programs.
- **CLI times are end to end.** They include process startup, runtime and JIT
  warmup inside each process, allocation, formatting and output. Small inputs
  mostly measure startup. JIT state does not carry over between runs.
- **Warmed-kernel workers are not all the CLI code.** Python, JavaScript and
  Cython share their kernel with the CLI. The others use benchmark-specific
  kernels (the Swift, Go and Java ones mirror their CLI loops), and the
  Objective-C worker runs the C kernel.
- **Some records predate the Python and Java changes.** The Python version and
  runtime comparisons and the Lua, Fortran and Ruby sessions ran with the
  earlier Python kernel; the chart takes PyPy and Numba from those records.
- **Experiments are not records.** The GCC/LLVM comparisons in Findings come
  from separate experiment builds (7 runs each), not from the saved records.
- **Ruby startup includes RubyGems.** Ruby loads RubyGems by default, about
  40 ms per run; this dominates F(1,000) and is negligible at F(50,000).
- **Lua stores digits in tables.** Standard Lua has no byte array, so each
  digit is a Lua number in a table slot instead of a byte.
- **Same algorithm, different runtime work.** Managed languages keep their
  bounds checks, overflow checks, buffer initialization and GC; that is part
  of what is measured.
- **Only the ARM64 assembly slice has been measured.** The x86-64 slice has
  not been benchmarked.
- **Tuned within a contract.** Implementations may differ in how code is
  written but not in the work it does; see the
  [comparability contract](docs/METHODOLOGY.md#comparability-contract).
  Some languages have been examined more closely than others.
- **Descriptive, not statistical.** Medians and ranges are reported; there are
  no significance tests. Compare rows only within one saved record.

## Documentation

- [docs/METHODOLOGY.md](docs/METHODOLOGY.md): what is comparable, what each
  benchmark times, how to reproduce the records
- [docs/BUILDING.md](docs/BUILDING.md): requirements, Make targets, flags,
  toolchain checks, tests
- [docs/FINDINGS.md](docs/FINDINGS.md): what the measurements show, with the evidence
- [docs/TUNING.md](docs/TUNING.md): every tuning step, why it was made, and what was not tuned
- [docs/USAGE.md](docs/USAGE.md): input rules, limits, exit codes and errors
- [docs/RELEASING.md](docs/RELEASING.md): local release bundles
- [CHANGELOG.md](CHANGELOG.md): changes and historical results
- [bench/arithmetic/PROTOCOL.md](bench/arithmetic/PROTOCOL.md): warmed-kernel
  worker contract

## License

[MIT](LICENSE).

## Related projects

- [drujensen/fib](https://github.com/drujensen/fib): recursive Fibonacci
  across many languages, which mostly measures function calls and compiler
  optimization.
- [GlebOlsen/benchLANG](https://github.com/GlebOlsen/benchLANG): a broader
  multi-language suite with Nix-pinned toolchains and runtime, memory,
  binary-size and compile-time measurements.
- [cemrehancavdar/faster-python-bench](https://github.com/cemrehancavdar/faster-python-bench):
  Python versions, PyPy, Cython and Numba across numerical and JSON workloads.
