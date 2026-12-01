# Findings

What the measurements show, with the evidence. Numbers are fresh-process CLI
medians at F(50,000) on an Apple M4 unless stated otherwise; the
[README](../README.md#results) has the tables, [TUNING.md](TUNING.md) the
tuning steps behind several of these results, and the
[CHANGELOG](../CHANGELOG.md) the full measurements.

## The direct assembly source is a reference, not a ceiling

It is 3% faster than C at F(50,000) (522.0 ms vs 539.4 ms), and 4–5% in the
[warmed-kernel benchmark](../README.md#warmed-kernel-benchmark). Clang's
output for the C loop is nearly as good as the assembly source's loop.

## All compiled languages finish within 8% of assembly

C, Rust, Objective-C, Swift and Go land between 1.03x and 1.08x, with Rust and
Swift keeping all their bounds and overflow checks.

## The type of the digit sum mattered more than bounds checks

Objective-C used to beat safe Rust (1.05x vs 1.28x) and Swift (1.53x).
Removing Rust's bounds checks with `unsafe` made no difference: the checks are
branches that are always predicted correctly and sit outside the critical
path. The cause was that Rust, Go and Swift added digits in 8-bit types, which
makes the compiler mask the sum with `and #0xff`. That puts a fifth dependent
instruction into the four-instruction carry chain every digit waits on, and
5/4 matches the ~1.25x gap. Computing the sum in 32 bits, as C does, brought
Rust and Go within 8% of assembly. In the [warmed-kernel
benchmark](../README.md#warmed-kernel-benchmark), the 32-bit Rust kernel now
takes the same time as C's (537.5 vs 539.2 ms), down from 654.8 ms with 8-bit
sums. Details in the
[CHANGELOG](../CHANGELOG.md#32-bit-digit-sums-in-rust-go-swift-and-wasm).

## GCC pays for 8-bit sums too, and more

Built with gfortran, an experimental 8-bit-sum variant of the Fortran kernel
ran 1.42x slower than the 32-bit production kernel: GCC sign-extends (`sxtb`)
after each 8-bit add, six steps in the carry chain instead of four, where LLVM
added one mask. The same GCC version compiles the C file 3% faster than Clang
(524 vs 539 ms), level with the direct assembly source. It emits the digit
loop twice, one copy per order of the two operand lengths, so each copy checks
only one length per digit. Details in the
[CHANGELOG](../CHANGELOG.md#optional-fortran-entry).

## Swift hit the same problem a second time, through inlining

After the 32-bit change Swift still took 1.23x, while its warmed kernel ran at
1.04x C. The checks were not the cause: they compile to the same instructions
in both. When the digit loop is inlined into `fibonacci()`, LLVM keeps the
carry as a 1-bit boolean and re-masks it (`and #0x1`) on every digit, again a
fifth step in the carry chain. Moving the loop into an `@inline(never)`
function removes the mask and brought the CLI from 644.7 to 550.6 ms (1.05x),
checks still on. Details in the
[CHANGELOG](../CHANGELOG.md#swift-cli-digit-loop-in-a-non-inlined-function).

## Java's speed hinges on how HotSpot compiles one loop, and on unrelated code

The original Java loop (three swapped arrays, `if` statements) took about 1.5
s even once warmed. Rewritten with the three buffers in one array rotated by
index and conditional expressions, the same work runs at 661 ms (1.23x C):
only that shape triggers C2's split-if optimization. The CLI dropped from 2114
to 1202 ms (2.23x C), though its runs spread from 0.97 to 1.37 s. Even code
outside the digit loop decides: with `k < buffers.length` instead of `k < 3`
in the buffer-growth loop, which runs about nine times per call, the CLI took
2.24 s instead of 0.94 s. About half of Java's CLI time at F(50,000) is the
arithmetic, the rest startup and JIT warmup. Details in the
[CHANGELOG](../CHANGELOG.md#java-c2-split-if-and-python-locals).

## JavaScript was losing to one branch, not to V8

Its digit step was written as `if (value >= 10) { value -= 10; carry = 1; }
else carry = 0;`. Whether a digit sum reaches 10 is close to random, so V8's
branch for it was probably mispredicted often. Writing the same compare and
select the way C does, `carry = (value >= 10) | 0; total[i] = value - 10 *
carry;`, made the CLI 3.2x faster (2360 → 739 ms, 1.42x assembly), and the
warmed V8 kernel now runs level with C (541.8 vs 539.5 ms). The remaining CLI
gap is Node startup and JIT warmup.

## For Wasm, startup costs more than the arithmetic

Wasm's warmed kernel is 1.15x native Rust, but its CLI takes 2.82x as long:
about 60% of the CLI time is Node startup and module compilation.

## Small changes to how Python code is written still matter

Binding the three buffers and their lengths to local variables instead of
reading `self.a[i]` on every digit made pure Python 17% faster (33.1 → 27.6 s)
and Cython 16% faster (1.95 → 1.64 s), with the same work per digit and
Cython's bounds checks still on.

## Cython is 17x faster than pure Python on 3.15

At F(50,000) Cython takes 1.64 s and pure Python 27.6 s. An earlier README
showed Cython 22% slower on 3.15 than on 3.9.6; that was not a CPython
regression. The same Cython source ran at 1.94 s on every CPython from 3.9 to
3.15 (before the local-variable change). The old number came from a different
`.pyx` file and a different interpreter build. Pure Python itself is 1.59x
faster on 3.15 than on 3.9 (and fastest on 3.11 and 3.12).

## Plain Lua is 3.1x faster than CPython; LuaJIT is 1.6x faster than PyPy

Measured before the Python change above, so against the slower Python kernel.
Both Lua runtimes run one source file. PUC Lua 5.5 takes 10.5 s at F(50,000),
against CPython's 32.9 s. LuaJIT gains another 4.5x over plain Lua, a smaller
step than PyPy's 9.0x over CPython because the Lua interpreter starts out
faster, and lands at 2.32 s: 4.3x C, close to Node.js and Java. It also starts
quickly: 6.1 ms at F(1,000) against PyPy's 43.7 ms.

## Three interpreter/JIT pairs, three different gains

In one session at F(50,000), before the Python change above, PyPy runs the
unchanged Python 9.0x faster than CPython, YJIT makes Ruby 5.0x faster than
its interpreter, and LuaJIT is 4.5x faster than plain Lua. Plain Ruby is the
slowest entry (1.30x CPython's time); with YJIT it lands between PyPy and
plain Lua. The fastest JIT, LuaJIT, has the smallest gain over its interpreter
because plain Lua starts out 3.2x faster than CPython.

## Ruby's established JIT beats its new one

YJIT compiles small blocks lazily; ZJIT, newer and described by Ruby's own
docs as a prototype, compiles whole methods. On this loop ZJIT is 3.8x faster
than the interpreter but still 31% slower than YJIT (34% once warmed). Both
only compile code that runs repeatedly: with the digit loop as a plain `while`
inside a method called once, neither compiled it at all, and moving the loop
into its own method made ZJIT 1.6x slower. Details in the
[CHANGELOG](../CHANGELOG.md#optional-ruby-entries-interpreter-yjit-zjit).

## PyPy runs the unchanged Python 9.4x faster than CPython 3.15

Warmed, PyPy takes 3.54 s against CPython's 33.2 s (measured before the Python
change above). It is still about 1.8–1.9x slower than Cython or Numba.
