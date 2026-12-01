# How the entries were tuned

Every implementation started as a straightforward translation of the same
algorithm. Several were then changed after measuring them, always within the
[comparability contract](METHODOLOGY.md#comparability-contract): same
algorithm, same representation, same work per digit, default safety checks on,
normal optimizing builds. This page lists every such change, why it was made,
how robust it is, and what was deliberately left alone. The
[CHANGELOG](../CHANGELOG.md) has the full measurements.

All times are fresh-process CLI medians at F(50,000) on an Apple M4.

## Why tune at all

The first versions were not equally careful. Rust, Go and Swift added digits in
8-bit types while C used 32 bits, so their first numbers mostly measured that
choice, not the languages. Tuning removes accidents like this, so that the
remaining differences come from compilers and runtimes. The cost is that
results now also depend on how closely each entry was examined; that is why
this page exists.

## What was changed

| Entry | Change | Mechanism | Before → after | Robustness |
| --- | --- | --- | ---: | --- |
| Rust | digit sum and carry in `u32` instead of `u8` | an 8-bit sum makes LLVM mask it (`and #0xff`), a fifth step in the four-step carry chain | 671 → 545 ms | high: explained by instruction count, confirmed for GCC too |
| Go | `uint32` instead of `byte` | same as Rust | 680 → 560 ms | high |
| Swift | `UInt32` instead of `UInt8` | same as Rust | 797 → 645 ms | high |
| WebAssembly | `u32` in the Rust-built module | same as Rust; less effect behind Node's compiler | 1600 → 1495 ms | high |
| Swift | digit loop in an `@inline(never)` function | inlined into `fibonacci()`, LLVM keeps the carry as a boolean and re-masks it (`and #0x1`) on every digit | 645 → 551 ms | medium: depends on LLVM's inlining and the attribute |
| Java | buffers in one array rotated by index, conditional expressions, and a literal bound in the growth loop | only this shape triggers HotSpot C2's split-if optimization; `-XX:-SplitIfBlocks` removes the gain | 2114 → 1231 ms | low: one bound in code that runs ~9 times decided between 0.94 and 2.24 s; runs spread from 0.98 to 1.38 s; may change with any JDK |
| Python | buffers and lengths in local variables instead of `self.*` per digit | removes two attribute lookups per digit and operand | 33.1 → 27.5 s | high: a well-known CPython cost |
| JavaScript | locals instead of `this.*` per digit, and the carry as a number (`carry = (value >= 10) \| 0; total[i] = value - 10 * carry`, as C writes it) instead of `if`/`else` | V8 compiled the `if`/`else` to a branch, and whether a digit sum reaches 10 is close to random, so it was often mispredicted (probable; V8's code was not inspected). Locals alone gave 7%, conditional expressions nothing | 2350 → 724 ms; warmed kernel 2383 → 542 ms, level with C | medium-high: the form matches C's and removes the branch; depends on V8 keeping it branch-free |
| Cython | the same with typed local memoryviews | the C code no longer reloads the memoryview fields on every digit (probable; the generated C was not inspected) | 1945 → 1638 ms | medium-high |

Before/after pairs come from consecutive runs of the same session type; the
README's results table compares the current run with the first single-session
run of all eleven, before any tuning.

## Shaped by these lessons from the start

The optional entries were written after the above, and their first committed
versions already follow the lessons:

- **Fortran** sums digits in 32 bits from the start. An 8-bit experiment was
  1.42x slower (GCC sign-extends after each add).
- **Ruby** runs its digit loop in a block executed once per addition. Both
  YJIT and ZJIT compile only code that runs repeatedly; a plain loop inside a
  method called once was never compiled, and a separate method made ZJIT 1.6x
  slower. The shape was chosen by experiment before the first commit.
- **Lua, LuaJIT, Numba** were not tuned.
- **PyPy** runs `src/python/fib.py`, so it picked up the Python change (about
  7% faster at F(10,000)); it was not tuned on its own.

## Tried and not adopted

| Idea | Result | Why not |
| --- | --- | --- |
| Rust without bounds checks (`get_unchecked`) | no measurable gain (242 vs 243 ms at F(30,000)) | not allowed, and pointless: the checks are predictable branches off the carry chain |
| Swift `-Ounchecked` | brought the 32-bit Swift CLI to C's speed (1.00x) | not allowed (switches off default checks); the real cause was the carry mask |
| Swift wrapping `&+`/`&-`, unsafe buffer pointers | at most ~6% | the first is cosmetic, the second unsafe; the 32-bit sum fixed the cause |
| "Split loop" using B ≥ A (one length check per digit) | not measured | not allowed: removes work the algorithm defines; would be a separate, labelled entry. GCC does a version of this on its own (see below) |
| Python: explicit branch or arithmetic carry instead of locals only | smaller gains than locals alone | kept the simplest change |
| Ruby `Array` instead of byte strings | about 10% faster in the interpreter and with YJIT | changes the representation (one Ruby object per digit) |
| Ruby `--disable-gems` | saves about 40 ms per run | Ruby's default startup is part of the CLI, as CPython's `site` import is |
| Java `-XX:+UseCMoveUnconditionally` | no effect | non-default flag; also not the cause |
| C compiled with GCC instead of Clang | 3% faster (524 vs 539 ms), level with assembly | the C entry uses the platform's standard compiler; reported as a finding |
| Fortran `-fcheck=bounds` | no measurable cost | Fortran's default (off) kept, as for C |
| Assembly: digit loop tested at the bottom (one loop branch per digit instead of two) | +0.3% (523.9 vs 522.3 ms, 15 interleaved runs) | no gain; the carry chain, not branches, limits the loop |
| C and Objective-C: digit loop in a helper with `restrict` pointers | +0.1% each | no gain; Clang already treats the buffers as independent |

## Not tuned

- **Assembly, C, Objective-C:** the reference group. They used 32-bit sums
  from the start; a bottom-tested assembly loop and `restrict` helpers for C
  and Objective-C were tried and gained nothing, so they are unchanged. They
  moved by at most 0.6% between the first and the current run, which also
  shows how reproducible the measurements are. Objective-C trails C by about
  1.5%; loading Foundation explains part of that (about 3 ms of the roughly
  8 ms gap at F(50,000)).
- **WebAssembly and Go** beyond the 32-bit sum, **Lua, LuaJIT, Numba**: not
  examined further. The branch-free carry that helped JavaScript may help
  the Lua or Ruby interpreters too; nobody has tried.

## Compilers do their own "tuning"

The contract governs the source code and the build flags, not what the
optimizer does with them. Some optimizers do things the contract forbids in
source code: GCC emits the C digit loop twice, one copy per order of the two
operand lengths, so each copy checks only one length per digit, the "split
loop" that is not allowed by hand. Java's C2 does something similar only when
the code has the right shape. These are reported as findings about the
compilers, not counted as tuning.

## How to read the results

- Rows marked † in the README were tuned; compare them with their
  first-version times to see how much of their position is due to tuning.
- Gains with a clear mechanism (8-bit masks, attribute lookups) are likely to
  hold on other machines and versions. Java's is not: treat its row as "Java
  when C2 cooperates".
- Untuned entries may have room left. A large gap for an untuned entry says
  less than the same gap for a tuned one.
