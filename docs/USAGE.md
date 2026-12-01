# Using the programs

Every implementation takes exactly one non-negative decimal index and prints
`F(index)` followed by a newline. Build first (see [BUILDING.md](BUILDING.md)),
then from the repository root:

```sh
./bin/fib 10                                 # assembly
./bin/fib_c 10
./bin/fib_rust 10
./bin/fib_go 10
./bin/fib_swift 10
./bin/fib_objc 10
java -cp bin Fib 10
node src/js/fib.js 10
node src/wasm/fib_wasm.js 10
.venv/bin/python src/python/fib.py 10
.venv/bin/python src/python/fib_cython.py 10
./bin/fib_fortran 10                         # optional
lua src/lua/fib.lua 10                       # optional
ruby src/ruby/fib.rb 10                      # optional; also --yjit or --zjit
luajit src/lua/fib.lua 10                    # optional
```

Each prints `55`. `F(0) = 0`, `F(1) = 1`. Leading zeroes are accepted; signs,
whitespace, fractions and non-ASCII digits are rejected.

Results are not limited to machine integer widths, so outputs can be compared
directly:

```sh
./bin/fib 100      # 354224848179261915075
./bin/fib 50000 > asm.txt
node src/js/fib.js 50000 > node.txt
cmp asm.txt node.txt   # silent, exit status 0 when they match
```

## Limits

Results have no fixed digit cap; memory, address space and time are the
limits. The **index** must fit in uint64 (`0` to `18446744073709551615`).
Java stores it as an unsigned bit pattern in a `long`. This is the parsing
range, not a promise that huge indices are practical: work grows with the
square of the index. Ctrl-C stops a long run.

For scale: `F(2**64 - 1)` has about 3.86 × 10¹⁸ decimal digits, so printing
it would take 3.86 exabytes, and the three doubling buffers would need about
13.84 exabytes. Extrapolating the measured F(50,000) assembly time
quadratically gives roughly 2.3 × 10²¹ years. If you only need the last
digits, fast doubling modulo `10**100` would take about 64 steps; these CLIs
do not implement that.

## Exit status and errors

- Success returns 0.
- Invalid arguments, index overflow and detected output failures print a
  diagnostic and the shared `Usage: fib ...` line on stderr and return 1.
- Partial and interrupted writes are handled through each runtime's I/O
  contract. Java writes through a throwing stream instead of `System.out`,
  which silently drops errors.

Running out of memory is handled differently per runtime:

- ASM, C and Rust (fallible reservations) have explicit failure paths.
- Python and Cython handle recoverable allocation errors; Node handles
  recoverable typed-array size errors.
- Swift and Objective-C allocation failures are handled by their runtimes and
  are not guaranteed to be recoverable.
- The JVM, Go, V8, Python, Swift, Foundation or the OS can still end the
  process without the shared diagnostic. Unrecoverable out-of-memory is not
  fault-injected in tests.

## WebAssembly host

`src/wasm/fib_wasm.js` loads `bin/fib.wasm`, which is Rust compiled to the
freestanding `wasm32-unknown-unknown` target (no Emscripten, WASI or
wasm-bindgen). The module owns its digit buffers and result in linear memory.
Node only parses the index, instantiates the module, reads the result after
the computation (so memory growth cannot leave a stale view) and writes it to
stdout. Wasm32 address-space limits apply on top of the usual ones.

Missing or invalid modules and execution traps get separate diagnostics.
`FIB_WASM_MODULE` selects another module path.

## Numba cache

`src/python/fib_numba.py` disables Numba's disk cache by default, so every
run compiles. Set `FIB_NUMBA_CACHE=1` to use the cache.
