# fib-lang-bench

The same arbitrary-precision Fibonacci algorithm in eleven implementations
(hand-written assembly, C, Rust, Go, Swift, Objective-C, Java, JavaScript,
WebAssembly, Python and Cython), with shared correctness tests and
end-to-end benchmarks. Optional Fortran, PyPy, Numba, Lua, LuaJIT and Ruby
(interpreter, YJIT, ZJIT) entries add a GCC-compiled language and more
interpreters and JITs.

<p>
  <a href="docs/images/benchmark-landscape.svg"><img src="docs/images/benchmark-landscape.svg" width="49%" alt="Fibonacci across nineteen implementations, including Fortran, PyPy, Numba, Lua, LuaJIT and Ruby with YJIT and ZJIT, with compiler and runtime versions: median CLI times at F(50,000), logarithmic scale."></a>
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
| Fortran (optional, gfortran) | [`src/fortran/`](src/fortran/) | `./bin/fib_fortran 10` |
| Ruby, Ruby + YJIT, Ruby + ZJIT (optional) | [`src/ruby/fib.rb`](src/ruby/fib.rb) | `ruby src/ruby/fib.rb 10` (add `--yjit` or `--zjit`) |
| Lua (optional) | [`src/lua/fib.lua`](src/lua/fib.lua) | `lua src/lua/fib.lua 10` |
| LuaJIT (optional) | `src/lua/fib.lua`, unchanged | `luajit src/lua/fib.lua 10` |

Input rules, limits and error handling: [USAGE.md](docs/USAGE.md).

## Results

End-to-end CLI wall time, one session, Python 3.15.2, Apple M4, macOS 27.0.1.
Median of 11 fresh-process runs after 1 warmup, in milliseconds; lower is
faster. Raw samples, ranges, toolchain versions and hashes are in
[`all-implementations-2026-12-01-swift.json`](benchmarks/all-implementations-2026-12-01-swift.json).

| Implementation | F(1,000) | F(10,000) | F(50,000) | vs ASM at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| Assembly (ARM64) | 4.959 | 25.153 | 522.134 | 1.00x |
| C | 4.099 | 25.513 | 538.884 | 1.03x |
| Rust | 4.391 | 25.838 | 541.193 | 1.04x |
| Objective-C | 6.494 | 29.438 | 548.246 | 1.05x |
| Swift | 4.360 | 27.204 | 550.621 | 1.05x |
| Go | 5.299 | 28.134 | 561.681 | 1.08x |
| WebAssembly (Rust / Node.js) | 165.160 | 217.985 | 1497.998 | 2.87x |
| Cython | 26.511 | 103.358 | 1945.227 | 3.73x |
| Java | 72.474 | 155.301 | 2114.139 | 4.05x |
| JavaScript (Node.js) | 161.696 | 249.409 | 2363.854 | 4.53x |
| Python | 36.100 | 1314.280 | 33092.674 | 63.38x |

F(1,000) has 209 digits, F(10,000) 2,090 and F(50,000) 10,450. At F(1,000)
the times are mostly process startup.

### Fortran

Optional entry, built when gfortran is installed, measured in its own session
next to assembly, C and Rust ([`fortran.json`](benchmarks/fortran.json),
[`fortran-arithmetic.json`](benchmarks/fortran-arithmetic.json)). It stores
one byte per digit like C and is the only entry compiled by GCC (gfortran
16.2.0) rather than LLVM or Go's compiler. Milliseconds, medians of 11 runs:

| Implementation | CLI F(1,000) | CLI F(50,000) | Warmed kernel F(50,000) | CLI vs ASM at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| Assembly | 4.552 | 521.457 | 515.900 | 1.00x |
| Rust | 4.892 | 537.466 | 537.576 | 1.03x |
| C | 4.484 | 537.778 | 538.369 | 1.03x |
| Fortran | 5.152 | 552.922 | 546.001 | 1.06x |

### Lua and LuaJIT

Optional entries, measured in their own session next to C, CPython and PyPy
([`lua.json`](benchmarks/lua.json),
[`lua-arithmetic.json`](benchmarks/lua-arithmetic.json)). Both runtimes run the
same `src/lua/fib.lua`, with digits in Lua tables rather than byte arrays.
Milliseconds, medians of 11 runs:

| Implementation | CLI F(1,000) | CLI F(50,000) | Warmed kernel F(50,000) | CLI vs C at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| C | 4.061 | 539.427 | 538.437 | 1.00x |
| LuaJIT 2.1 | 6.121 | 2318.838 | 2430.127 | 4.30x |
| PyPy 8.0.1 | 43.655 | 3661.415 | 3506.167 | 6.79x |
| Lua 5.5.1 | 10.213 | 10466.994 | 10497.209 | 19.40x |
| CPython 3.15.2 | 37.023 | 32932.577 | 33269.840 | 61.05x |

The Lua worker times with `os.clock` (process CPU time), the only sub-second
clock in standard Lua.

### Ruby: interpreter, YJIT and ZJIT

Optional entries: one `src/ruby/fib.rb` run by Ruby 4.0.10 as the
interpreter, with YJIT and with ZJIT, measured in one session with C and the
other interpreter/JIT pairs ([`ruby.json`](benchmarks/ruby.json),
[`ruby-arithmetic.json`](benchmarks/ruby-arithmetic.json)). Digits are one byte
each in binary strings. Milliseconds, medians of 11 runs:

| Implementation | CLI F(1,000) | CLI F(50,000) | Warmed kernel F(50,000) | CLI vs C at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| C | 5.168 | 539.902 | 538.336 | 1.00x |
| LuaJIT 2.1 | 6.546 | 2321.793 | 2326.655 | 4.30x |
| PyPy 8.0.1 | 44.366 | 3675.716 | 3531.786 | 6.81x |
| Ruby 4.0.10 + YJIT | 66.774 | 8744.057 | 8493.126 | 16.20x |
| Lua 5.5.1 | 10.262 | 10502.526 | 10456.671 | 19.45x |
| Ruby 4.0.10 + ZJIT | 63.919 | 11431.919 | 11375.521 | 21.17x |
| CPython 3.15.2 | 38.709 | 33264.128 | 32887.918 | 61.61x |
| Ruby 4.0.10 | 74.083 | 43346.251 | 43320.204 | 80.29x |

At F(1,000) about 40 ms of each Ruby run is loading RubyGems, which Ruby does
by default.

More results:

- [CPython 3.9 to 3.15](benchmarks/PYTHON-VERSIONS.md), identical source,
  with Cython.
- [CPython, PyPy, Cython and Numba](benchmarks/PYTHON-RUNTIMES.md), including
  warmed and cached timings.
- [Earlier runs](CHANGELOG.md#historical-benchmark-records), kept unchanged.

## Findings

**Hand-written assembly is a reference, not a ceiling.** It is 3% faster than
C at F(50,000) (522.1 ms vs 538.9 ms), and 4% in the [warmed-kernel benchmark](#warmed-kernel-benchmark).
Clang's output for the C loop is nearly as good as the hand-written loop.

**All compiled languages finish within 8% of assembly.** C, Rust,
Objective-C, Swift and Go land between 1.03x and 1.08x, with Rust and Swift
keeping all their bounds and overflow checks.

**The type of the digit sum mattered more than bounds checks.** Objective-C
used to beat safe Rust (1.05x vs 1.28x) and Swift (1.53x). Removing Rust's
bounds checks with `unsafe` made no difference: the checks are branches that
are always predicted correctly and sit outside the critical path. The cause
was that Rust, Go and Swift added digits in 8-bit types, which makes the
compiler mask the sum with `and #0xff`. That puts a fifth dependent
instruction into the four-instruction carry chain every digit waits on, and
5/4 matches the ~1.25x gap. Computing the sum in 32 bits, as C does, brought
Rust and Go within 8% of assembly. In the
[warmed-kernel benchmark](#warmed-kernel-benchmark), the 32-bit Rust kernel now
takes the same time as C's (537.5 vs 539.2 ms), down from 654.8 ms with 8-bit
sums. Details in the
[CHANGELOG](CHANGELOG.md#32-bit-digit-sums-in-rust-go-swift-and-wasm).

**GCC pays for 8-bit sums too, and more.** Built with gfortran, an experimental
8-bit-sum variant of the Fortran kernel ran 1.42x slower than the 32-bit
production kernel: GCC sign-extends (`sxtb`) after each 8-bit add, six steps
in the carry chain instead of four, where LLVM added one mask. The same GCC
version compiles the C file 3% faster than Clang (524 vs 539 ms), level with
the hand-written assembly. It emits the digit loop twice, one copy per order of
the two operand lengths, so each copy checks only one length per digit. Details
in the [CHANGELOG](CHANGELOG.md#optional-fortran-entry).

**Swift hit the same problem a second time, through inlining.** After the
32-bit change Swift still took 1.23x, while its warmed kernel ran at 1.04x C.
The checks were not the cause: they compile to the same instructions in both.
When the digit loop is inlined into `fibonacci()`, LLVM keeps the carry as a
1-bit boolean and re-masks it (`and #0x1`) on every digit, again a fifth step
in the carry chain. Moving the loop into an `@inline(never)` function removes
the mask and brought the CLI from 644.7 to 550.6 ms (1.05x), checks still on.
Details in the [CHANGELOG](CHANGELOG.md#swift-cli-digit-loop-in-a-non-inlined-function).

**For Java and Wasm, startup costs more than the arithmetic.** In the CLI
table Java takes 3.92x as long as C and Wasm 2.77x as long as native Rust.
Once warmed, Java's kernel is only 1.23x C and Wasm's is 1.14x native Rust: about
70% of Java's CLI time is JVM startup and JIT warmup, and nearly 60% of
Wasm's is Node startup and module compilation. JavaScript is the exception:
its warmed V8 kernel is as slow as its CLI (4.41x C), so its cost is in the
loop itself.

**Cython is 17x faster than pure Python on 3.15.** At F(50,000) Cython takes
1.95 s and pure Python 33.1 s. An earlier README showed Cython 22% slower on
3.15 than on 3.9.6; that was not a CPython regression. The same Cython source
runs at 1.94 s on every CPython from 3.9 to 3.15. The old number came from a
different `.pyx` file and a different interpreter build. Pure Python itself is
1.59x faster on 3.15 than on 3.9 (and fastest on 3.11 and 3.12).

**Plain Lua is 3.1x faster than CPython; LuaJIT is 1.6x faster than PyPy.**
Both Lua runtimes run one source file. PUC Lua 5.5 takes 10.5 s at F(50,000),
against CPython's 32.9 s. LuaJIT gains another 4.5x over plain Lua, a smaller
step than PyPy's 9.0x over CPython because the Lua interpreter starts out
faster, and lands at 2.32 s: 4.3x C, close to Node.js and Java. It also
starts quickly: 6.1 ms at F(1,000) against PyPy's 43.7 ms.

**Three interpreter/JIT pairs, three different gains.** In one session at
F(50,000), PyPy runs the unchanged Python 9.0x faster than CPython, YJIT
makes Ruby 5.0x faster than its interpreter, and LuaJIT is 4.5x faster than
plain Lua. Plain Ruby is the slowest entry (1.30x CPython's time); with YJIT
it lands between PyPy and plain Lua. The fastest JIT, LuaJIT, has the
smallest gain over its interpreter because plain Lua starts out 3.2x faster
than CPython.

**Ruby's established JIT beats its new one.** YJIT compiles small blocks
lazily; ZJIT, newer and described by Ruby's own docs as a prototype,
compiles whole methods. On this loop ZJIT is 3.8x faster than the
interpreter but still 31% slower than YJIT (34% once warmed). Both only
compile code that runs repeatedly: with the digit loop as a plain `while`
inside a method called once, neither compiled it at all, and moving the loop
into its own method made ZJIT 1.6x slower. Details in the
[CHANGELOG](CHANGELOG.md#optional-ruby-entries-interpreter-yjit-zjit).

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
[`arithmetic-only-2026-12-01-v2.json`](benchmarks/arithmetic-only-2026-12-01-v2.json)
(Python 3.15.2, 32-bit digit sums, 11 runs after 1 warmup), next to the CLI
times above:

| Implementation | Warmed kernel, ms | CLI, ms | Kernel share of CLI time |
| --- | ---: | ---: | ---: |
| Assembly | 516.0 | 522.1 | 99% |
| Rust | 537.5 | 541.2 | 99% |
| Objective-C ¹ | 538.8 | 548.2 | 98% |
| C | 539.2 | 538.9 | 100% |
| Go | 549.2 | 561.7 | 98% |
| Swift | 561.5 | 550.6 | 102% ² |
| WebAssembly (Rust / Node.js) | 615.3 | 1498.0 | 41% |
| Java | 661.2 | 2114.1 | 31% |
| Cython | 1902.5 | 1945.2 | 98% |
| JavaScript (Node.js) | 2380.1 | 2363.9 | 101% ² |
| Python | 33064.8 | 33092.7 | 100% |

¹ The Objective-C worker runs the C kernel.
² Above 100%: the worker ran slightly slower than the CLI. They are separate
programs and runs, so differences of a few percent are noise.

What this shows is summarized under [Findings](#findings).

## Caveats

- **One machine, one workload.** All numbers come from one Apple M4. The
  workload is decimal-digit addition, which is not how production bigint
  libraries work. It says little about other kinds of programs.
- **CLI times are end to end.** They include process startup, runtime and JIT
  warmup inside each process, allocation, formatting and output. Small inputs
  mostly measure startup. JIT state does not carry over between runs.
- **Warmed-kernel workers are not all the CLI code.** Python, JavaScript and
  Cython share their kernel with the CLI. The others use benchmark-specific
  kernels (the Swift and Go ones mirror their CLI loops), and the
  Objective-C worker runs the C kernel.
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
