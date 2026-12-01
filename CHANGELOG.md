# Changelog

Notable changes to the implementations, benchmarks and repository. Saved
benchmark records in [`benchmarks/`](benchmarks/) are never edited; each entry
below names the record it produced.

## 0.2.0 (2026-12-01)

### Portable paths in records and releases

- Benchmark records no longer contain absolute paths: paths under the
  repository are saved relative to it and other home-directory paths start
  with `~`, so records do not carry the user name or checkout location. The
  release packager applies the same rule to `BUILD.log`, `TESTS.log`,
  `TESTS.xml`, `RELEASE.json` and `VERIFICATION.json`.
- Records saved before this change keep their absolute paths: saved records
  are never edited.

### README split

- The findings moved to [`docs/FINDINGS.md`](docs/FINDINGS.md), one heading
  per finding; the README keeps a linked one-line list.
- The Fortran, Lua/LuaJIT and Ruby result tables moved to
  [`benchmarks/OPTIONAL-ENTRIES.md`](benchmarks/OPTIONAL-ENTRIES.md), linked
  under "More results".

### README charts

- New lean teaser chart at the top of the README
  ([`docs/images/teaser.svg`](docs/images/teaser.svg)): the eleven default
  entries relative to assembly, sized for the README column. The two detailed
  charts were shown side by side at half width, where their text was about
  5 px tall; the 19-row chart now sits at full width in the Results section
  and the Python version chart under "More results". `make charts` renders
  the teaser; its alt text in the README lists the ratios and needs updating
  by hand after a rerun.
- The teaser also shows the plain Ruby interpreter (from its own session,
  noted in the caption), and uses two decimals for every ratio, like the full
  chart.
- The teaser's bars are drawn in units of the assembly time, with labelled
  gridlines at 1x, 2x, 5x, 10x, 20x, 50x and 100x, so the log scale is visible.
- "Hand-written assembly" is now "direct assembly source" in the teaser, the
  README, the docs, the assembly target registry's error message and its
  tests. ("No hand-written SIMD" in the contract became "no explicit SIMD".)

### Comparability contract

- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md#comparability-contract) now
  states what every implementation must keep identical (algorithm,
  representation, rotation, growth, per-digit work, default safety checks,
  normal optimizing builds), which source-level changes are allowed, which are
  not, and that every tuning step is recorded here with before/after times.
- New [`docs/TUNING.md`](docs/TUNING.md): every tuning step with its
  mechanism, effect and robustness, the ideas tried and rejected, and what was
  not tuned. The README's results table marks tuned entries (†) with their
  first-version times, and a short README section summarizes the tuning. The
  contract records that it was written after, and partly together with, the
  tuning it allows.

### JavaScript: branch-free carry

- `DigitFibonacci.step` in [`src/js/fib.js`](src/js/fib.js) binds the buffers
  and lengths to locals and computes the carry as a number,
  `carry = (value >= 10) | 0; total[i] = value - 10 * carry;`, the way C
  writes it, instead of `if (value >= 10) { value -= 10; carry = 1; } else
  carry = 0;`. Same work per digit. Probable mechanism: the `if`/`else` was a
  frequently mispredicted branch in V8's code.
- Variants at F(50,000), 11 interleaved runs: original 2350 ms, locals only
  2177 ms, locals with conditional expressions 2386 ms, locals with the
  arithmetic carry 724 ms.
- Full reruns:
  [`all-implementations-2026-12-01-js.json`](benchmarks/all-implementations-2026-12-01-js.json)
  and
  [`arithmetic-only-2026-12-01-js.json`](benchmarks/arithmetic-only-2026-12-01-js.json).
  JavaScript CLI 2359.5 → 738.9 ms; warmed kernel 2383.0 → 541.8 ms, level
  with C (539.5 ms). All other entries within 2.5%.
- Tried without gain, so not adopted: a bottom-tested assembly loop (+0.3%)
  and `restrict` helper functions for C and Objective-C (+0.1% each).
- Tuning comments in every tuned source and worker now point to
  [`docs/TUNING.md`](docs/TUNING.md); the Wasm module, Fortran kernel and the
  Rust and Java workers gained comments they lacked.
- [`docs/TUNING.md`](docs/TUNING.md) adds the Swift variants that were
  tried (a shift-based carry as fast as the adopted fix, a select that was
  slower, growth and rotation without effect), the C2 optimizations that were
  ruled out for Java, and a list of open questions.

### Java: C2 split-if, and Python locals

All within the contract. Full reruns:
[`all-implementations-2026-12-01-tuned.json`](benchmarks/all-implementations-2026-12-01-tuned.json)
and
[`arithmetic-only-2026-12-01-tuned.json`](benchmarks/arithmetic-only-2026-12-01-tuned.json).
F(50,000) medians:

| Implementation | Before, ms | After, ms | Change | Warmed kernel, before → after |
| --- | ---: | ---: | ---: | ---: |
| Java | 2114.139 | 1231.479 | -41.8% | 661.2 → 660.6 ms |
| Python | 33092.674 | 27547.427 | -16.8% | 33064.8 → 27260.3 ms |
| Cython | 1945.227 | 1637.970 | -15.8% | 1902.5 → 1594.9 ms |

All other entries moved by at most 1.6%.

- **Java.** The warmed-kernel worker ran a different shape from the CLI: the
  three buffers in one `byte[][]` rotated by index, and conditional
  expressions. Worker variants at F(50,000), warmed (C 538 ms):

  | Buffer layout | Digit code | Java |
  | --- | --- | ---: |
  | `byte[][]`, rotating indices (worker) | conditional expressions | 661 ms |
  | `byte[][]`, rotating indices | CLI's `if` statements | 1534 ms |
  | three `byte[]`, swapped | conditional expressions | 1568 ms |
  | three `byte[]`, swapped (old CLI) | CLI's `if` statements | 1515 ms |

  All variants reach C2. Forcing conditional moves changes nothing;
  `-XX:-SplitIfBlocks` slows the fast variant to 1604 ms, so C2's split-if
  optimization makes the difference. The CLI now uses the worker's shape. A
  bound in the buffer-growth loop, outside the digit loop, also matters:
  `k < buffers.length` gave 2237 ms, the literal `k < 3` 940 ms (7 runs
  each), so the literal stays, with a comment. The README's earlier claim that
  about 70% of Java's CLI time was startup and JIT warmup compared the CLI
  with faster worker code; it was wrong.
- **Python.** `DigitFibonacci.step` binds the buffers and lengths to locals
  instead of reading `self.*` per digit: CPython 1.348 → 1.081 s and PyPy
  0.199 → 0.185 s at F(10,000) (5 runs). An explicit branch or an arithmetic
  carry gained less.
- **Cython.** The same with typed local memoryviews, bounds checks still on:
  1945 → 1638 ms at F(50,000) (7 runs).
- **Tests.** `conftest.py` lifts Python's int-to-str digit limit for the whole
  session. The Cython contract test failed when run on its own, because its
  F(50,000) reference has more than 4,300 digits.

### Housekeeping

- MIT license ([`LICENSE`](LICENSE)), also declared in `pyproject.toml` and
  shipped in the release bundle.
- Removed `test-results/`: its logs dated from before the 0.1.0 restructure
  and described an older suite. Each release bundle carries its own fresh
  `TESTS.log`, `TESTS.xml` and `VERIFICATION.json`.

- Tests and the warmed-kernel driver use the system temp directory instead of
  `~/.hermes/cache/scratch`, a path left over from the tool that generated parts
  of the project; fake tool names in tests drop the `hermes-` prefix.
- [`bench/arithmetic/PROTOCOL.md`](bench/arithmetic/PROTOCOL.md) lists every
  worker with its kernel and clock and adds notes for new workers, replacing
  the ownership notes from the original multi-agent build.

## 0.1.4 (2026-12-01)

### Optional Ruby entries (interpreter, YJIT, ZJIT)

- New [`src/ruby/fib.rb`](src/ruby/fib.rb), run by Ruby 3.1+ in three modes:
  `ruby`, `ruby-yjit` (`--yjit`) and `ruby-zjit` (`--zjit`). Digits are
  one byte each in binary `String`s (`getbyte`/`setbyte`); Ruby's `Integer`
  is used only for the uint64 index.
- Optional everywhere: shared CLI contracts and a Ruby contract script in all
  three modes, both benchmark drivers, a warmed-kernel worker
  (`bench/arithmetic/ruby_worker.rb`) and the release bundle. Tests skip when
  Ruby is missing or older than 3.1 (macOS ships Ruby 2.6 as `/usr/bin/ruby`);
  `make setup-ruby` checks the version and whether ZJIT exists.
- Focused runs with C, CPython, PyPy, Lua and LuaJIT:
  [`ruby.json`](benchmarks/ruby.json) and
  [`ruby-arithmetic.json`](benchmarks/ruby-arithmetic.json). At F(50,000):
  Ruby 43.35 s, YJIT 8.74 s, ZJIT 11.43 s.
- Experiments (F(10,000), 5 runs, not saved records):

  | Loop shape | Interpreter | YJIT | ZJIT |
  | --- | ---: | ---: | ---: |
  | `while` inside `run`, called once | 1.707 s | 1.707 s | 1.711 s |
  | separate `add_digits` method per addition | 1.722 s | 0.434 s | 0.826 s |
  | `count.times do … end` block (production) | 1.782 s | 0.416 s | 0.521 s |

  Both JITs compile only code that runs repeatedly, so the first shape is
  never compiled. `--zjit-stats` shows the method and block shapes both fully
  compiled with no side exits; the method's extra ZJIT cost is unexplained.
  An `Array` instead of byte strings was ~10% faster in the interpreter and
  under YJIT, equal under ZJIT.

### Charts

- The landscape chart adds three Ruby rows, widens the time axis to 60 s and
  uses smaller row text when it has more than 16 rows.

## 0.1.3 (2026-12-01)

### Optional Fortran entry

- New [`src/fortran/`](src/fortran/): the `fib_digits` module
  (`fib_digits.f90`) and the CLI (`fib.f90`), standard Fortran 2018 built with
  gfortran. Digits are `integer(int8)`, one byte each; the sum is 32-bit. The
  uint64 index is kept as two 32-bit halves, as in the Lua CLI.
- Output goes through libc `write(2)` via `bind(C)`: gfortran's own `write`
  and `flush` returned success when stdout was read-only. Errors exit with
  `stop 1, quiet=.true.`.
- Homebrew gfortran needs `SDKROOT` (set by the Makefile) to link. The binary
  links libgfortran, libgcc and libquadmath statically and depends only on
  `libSystem`; the release packager checks this.
- Optional everywhere: `make` builds it when `FC` (default `gfortran`) exists;
  tests skip without it; `make setup-fortran` checks for it. New warmed-kernel
  worker `bench/arithmetic/fortran_worker.f90` (timed with `system_clock`,
  nanosecond counts) and Fortran contract tests.
- Focused runs: [`fortran.json`](benchmarks/fortran.json),
  [`fortran-arithmetic.json`](benchmarks/fortran-arithmetic.json). At
  F(50,000): Fortran 552.9 ms, C 537.8 ms, assembly 521.5 ms.
- Experiments (7 runs each, F(50,000), not saved records):

  | Variant | Median |
  | --- | ---: |
  | C, GCC 16.2 `-O3` | 524.1 ms |
  | C, Apple Clang 21 `-O3` | 539.0 ms |
  | Fortran, production | 553.0 ms |
  | Fortran, `-fcheck=bounds` | 552.4 ms |
  | Fortran, 8-bit sum | 786.3 ms |

  GCC sign-extends after each 8-bit add (`add, sxtb, add, sxtb, cmp, cset`),
  six steps in the carry chain against four. It also emits the C digit loop
  twice, once per order of the two operand lengths, leaving one length check
  per digit. Bounds checks cost nothing measurable.
- Tests: a runtime that skips can now be requested again by another test
  (`conftest.py` created its directory twice and failed).
- Release packager: a loop over optional binaries overwrote the release name,
  so a first 0.1.3 build named its source archive `fib_fortran-source.tar.gz`.
  The release name now has its own variable, and the packager refuses assets
  that do not start with it. That build was discarded and 0.1.3 rebuilt.

### Charts

- The landscape chart has a compiler/runtime column with versions read from
  the saved records, and a Fortran row.
- All three charts show the project URL in the lower right corner (a link in
  the SVG versions).

## 0.1.2 (2026-12-01)

### Optional Lua and LuaJIT entries

- New [`src/lua/fib.lua`](src/lua/fib.lua) runs unchanged on PUC Lua (5.1+)
  and LuaJIT. Digits live in Lua tables (standard Lua has no byte array); the
  uint64 index is kept as two 32-bit halves so LuaJIT's doubles stay exact.
- `lua` and `luajit` are optional entries in both benchmark drivers, the
  shared CLI contracts and the warmed-kernel worker
  (`bench/arithmetic/lua_worker.lua`, timed with `os.clock`). Tests skip when
  the interpreters are missing. `make setup-lua` checks for them; `LUA` and
  `LUAJIT` select them.
- Focused runs against C, CPython and PyPy:
  [`lua.json`](benchmarks/lua.json) and
  [`lua-arithmetic.json`](benchmarks/lua-arithmetic.json). At F(50,000): Lua
  5.5.1 10.47 s, LuaJIT 2.1 2.32 s, PyPy 3.66 s, CPython 32.93 s, C 0.54 s.
- The release bundle includes `src/lua/fib.lua`; release verification still
  covers the eleven default entries only.

### Charts

- The landscape chart adds Lua and LuaJIT and drops the dot at the end of
  each bar, which repeated the bar's own median.

## 0.1.1 (2026-12-01)

### Swift CLI: digit loop in a non-inlined function

After the 32-bit change the Swift CLI still took 1.23x assembly, and Phase 4
had attributed this to Swift's runtime checks. That was wrong: the bounds and
overflow checks compile to the same instructions in the slow CLI and the fast
warmed-kernel worker. When the digit loop is inlined into `fibonacci()`, LLVM
keeps the carry as a 1-bit boolean and re-masks it (`and w9, w9, #0x1`) on
every digit, making the carry chain five dependent instructions instead of
four. `-Ounchecked` only helped because it changes how LLVM shapes the loop.

The digit loop now lives in `addDigits`, marked `@inline(never)`; the
arithmetic and all checks are unchanged. Buffer growth, `swap` vs tuple
rotation and warmup made no difference in experiments. F(50,000): 644.7 →
550.6 ms (1.23x → 1.05x assembly); every other entry within ±1.3%. Record:
[`all-implementations-2026-12-01-swift.json`](benchmarks/all-implementations-2026-12-01-swift.json).

### Swift and Go warmed-kernel workers match their CLIs

The Swift and Go workers kept their three buffers in an array of arrays
(`buffers[ai][i]`, `x[ai][i]`) instead of three separate buffers rotated by
swapping, as the CLIs do. Both now run the same loop as their CLI. At
F(50,000) the Swift kernel dropped from 997.7 to 561.5 ms and Go from 593.1 to
549.2 ms; every other worker moved by less than 1%. The Go worker also no
longer sets B = 1 inside the timed region. Record:
[`arithmetic-only-2026-12-01-v2.json`](benchmarks/arithmetic-only-2026-12-01-v2.json).

### Warmed-kernel rerun

- Reran the warmed-kernel benchmark on Python 3.15.2 with 32-bit sums
  ([`arithmetic-only-2026-12-01.json`](benchmarks/arithmetic-only-2026-12-01.json)).
  The previous record used Python 3.9.6 and 8-bit sums. At F(50,000) the Rust
  kernel dropped from 654.8 to 538.1 ms, Go from 673.3 to 593.1 ms, Wasm from
  672.2 to 615.0 ms and pure Python from 66.7 s to 32.9 s.
- The new record leaves `runtime_versions` empty. The installed toolchains
  were checked afterwards and match the versions in
  `all-implementations-2026-12-01-u32.json`.

## 0.1.0 (2026-12-01)

### Documentation

- README slimmed down to pitch, charts, quick start, results, findings and
  caveats. Details moved to [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md),
  [`docs/BUILDING.md`](docs/BUILDING.md), [`docs/USAGE.md`](docs/USAGE.md),
  [`docs/RELEASING.md`](docs/RELEASING.md) and this changelog.


### 32-bit digit sums in Rust, Go, Swift and Wasm

Rust, Go, Swift and the Rust-built Wasm module used to add digits in 8-bit
types (`u8`, `byte`, `UInt8`), while assembly, C and Objective-C used 32-bit
registers or `unsigned`. Wrapping an 8-bit sum adds a mask (`and #0xff`) to the
loop-carried carry chain. All seven affected kernels (CLIs and warmed-kernel
workers) now compute the sum and carry in 32 bits. Digits are still stored one
per byte, and all bounds and overflow checks remain.

F(50,000) medians, same session, same machine:

| Implementation | 8-bit sum, ms | 32-bit sum, ms | Change | Time / ASM, 8-bit → 32-bit |
| --- | ---: | ---: | ---: | ---: |
| Rust (native) | 671.129 | 544.834 | -18.8% | 1.28x → 1.04x |
| Go | 679.985 | 560.174 | -17.6% | 1.30x → 1.07x |
| Swift | 797.346 | 644.706 | -19.1% | 1.53x → 1.23x |
| WebAssembly (Rust / Node.js) | 1600.471 | 1495.243 | -6.6% | 3.06x → 2.86x |

Unchanged implementations moved by at most 1.0%. Records:
[`all-implementations-2026-12-01.json`](benchmarks/all-implementations-2026-12-01.json)
(8-bit) and
[`all-implementations-2026-12-01-u32.json`](benchmarks/all-implementations-2026-12-01-u32.json)
(32-bit, current).

As a result, the statement in earlier READMEs that "the original ASM/C/Rust
sources remain unchanged" no longer holds for Rust.

### Single-session benchmark run

- All eleven entries rerun in one session on Python 3.15.2
  ([`all-implementations-2026-12-01.json`](benchmarks/all-implementations-2026-12-01.json)).
  The previous results table mixed a full 3.9.6 run with a focused 3.15 rerun
  of Python and Cython. At F(50,000) every entry landed within ±2.3% of the
  old mixed-run medians, and the ranking did not change.
- Landscape charts are rendered from the saved records by
  `tools/render_benchmark_chart.py` (`make charts`).
- Fixed: the toolchain preflight printed its "passed" lines to stdout, which
  corrupted `--json` benchmark output. They now go to stderr, with a
  regression test.

### Release

- `make release` packages the `HEAD` commit instead of the staged tree and
  records `git_commit` in the release metadata. It keeps optional packages
  (Numba/NumPy) installed so their contracts are tested too.

### Repository layout

- Sources moved to `src/<language>/`, benchmark drivers to `bench/` (warmed
  workers in `bench/arithmetic/`), build outputs to `bin/`.
- `make test` now also builds the warmed-kernel workers; two tests previously
  depended on a manual `make arithmetic-workers`.
- The Go contract test is still copied into a scratch package with
  `src/go/fib.go`, because Go test files must share the package directory.

## Before 0.1.0 (2026-11-30)

### Housekeeping

- Project named `fib-lang-bench` everywhere (previously `asm`, `fib-asm` and
  `fibo-lang-bench`).
- Removed the unused `fib.o` Makefile rule and a stale
  `_fib_cython.cpython-39-darwin.so`.

### Removed: Python native-bigint CLI

The CLI that used Python's built-in integers was removed. Python integers
remain only as the independent correctness oracle in tests. Its historical
timings stay in [`nine-way.json`](benchmarks/nine-way.json).

### Python 3.9.6 → 3.15.2

Medians from the focused 3.15.2 rerun
([`python-3.15.json`](benchmarks/python-3.15.json)) against the archived full
run on Apple's Python 3.9.6
([`all-implementations.json`](benchmarks/all-implementations.json)):

| Implementation | Index | Python 3.9.6, ms | Python 3.15.2, ms | Change |
| --- | ---: | ---: | ---: | ---: |
| Python (decimal digits) | 1,000 | 54.897 | 36.937 | -32.7% |
| Cython | 1,000 | 40.098 | 26.995 | -32.7% |
| Python (decimal digits) | 10,000 | 1839.706 | 1347.559 | -26.8% |
| Cython | 10,000 | 98.428 | 110.410 | +12.2% |
| Python (decimal digits) | 50,000 | 44545.185 | 33149.938 | -25.6% |
| Cython | 50,000 | 1593.781 | 1945.029 | +22.0% |

This is not a controlled comparison: the two runs used different sessions,
different interpreter builds, and different `fib.py` and `_fib_cython.pyx`
sources. The Cython "+22%" in particular is **not** a CPython regression:
identical Cython source is flat across CPython 3.9.25–3.15.2 (1.942 s vs
1.941 s at F(50,000), see
[`PYTHON-VERSIONS.md`](benchmarks/PYTHON-VERSIONS.md)). The old 1.594 s came
from an earlier `.pyx` (sha256 `f18aa8f8…`) that no longer exists, so its
speed difference cannot be traced further.

## Historical benchmark records

Kept unchanged in `benchmarks/`, oldest first (start times in UTC):

| Record | Started | Contents |
| --- | --- | --- |
| `baseline.json` | — | ASM and C |
| `three-way.json` | 2026-11-29 21:10 | + Rust |
| `five-way.json` | 2026-11-29 21:21 | + Go and Python |
| `six-way.json` | 2026-11-29 21:33 | + Node.js |
| `nine-way.json` | 2026-11-29 21:45 | + Java, Python native bigint, Cython |
| `cpu-comparison.json` | 2026-11-29 22:28 | ASM, C, Rust, Swift, Objective-C, JavaScript, Wasm |
| `all-implementations.json` | 2026-11-29 22:31 | All eleven, Python 3.9.6 |
| `arithmetic-only.json` | 2026-11-30 08:22 | Warmed-kernel workers, Python 3.9.6, 8-bit sums |
| `python-3.15.json` | 2026-11-30 13:03 | Python and Cython rerun on 3.15.2 |
| `python-versions.json` | 2026-11-30 13:26 | CPython 3.9–3.15, identical source |
| `python-runtimes.json` | 2026-11-30 15:03 | CPython, PyPy, Cython, Numba |
| `all-implementations-2026-12-01.json` | 2026-11-30 23:09 | All eleven, Python 3.15.2, 8-bit sums |
| `all-implementations-2026-12-01-u32.json` | 2026-11-30 23:40 | All eleven, Python 3.15.2, 32-bit sums |
| `arithmetic-only-2026-12-01.json` | 2026-12-01 07:15 | Warmed-kernel workers, Python 3.15.2, 32-bit sums, old Swift/Go workers |
| `arithmetic-only-2026-12-01-v2.json` | 2026-12-01 07:41 | Warmed-kernel workers, Python 3.15.2, 32-bit sums, fixed Swift/Go workers |
| `all-implementations-2026-12-01-swift.json` | 2026-12-01 08:01 | All eleven, Python 3.15.2, Swift digit loop not inlined |
| `lua.json` | 2026-12-01 08:21 | C, CPython, PyPy, Lua, LuaJIT |
| `lua-arithmetic.json` | 2026-12-01 08:32 | Warmed-kernel workers for the same five |
| `fortran.json` | 2026-12-01 09:19 | Assembly, C, Rust, Fortran |
| `fortran-arithmetic.json` | 2026-12-01 09:20 | Warmed-kernel workers for the same four |
| `ruby.json` | 2026-12-01 09:57 | C, CPython, PyPy, Lua, LuaJIT, Ruby, Ruby + YJIT, Ruby + ZJIT |
| `ruby-arithmetic.json` | 2026-12-01 10:23 | Warmed-kernel workers for the same eight |
| `all-implementations-2026-12-01-tuned.json` | 2026-12-01 11:45 | All eleven after the Java, Python and Cython changes |
| `arithmetic-only-2026-12-01-tuned.json` | 2026-12-01 11:54 | Warmed-kernel workers, same code |
| `all-implementations-2026-12-01-js.json` | 2026-12-01 12:38 | All eleven after the JavaScript change (current) |
| `arithmetic-only-2026-12-01-js.json` | 2026-12-01 12:46 | Warmed-kernel workers, same code (current) |
