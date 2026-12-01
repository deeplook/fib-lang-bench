# Optional entries

Fortran, Lua, LuaJIT and Ruby (interpreter, YJIT, ZJIT) are optional: they are
built and tested only when their compiler or interpreter is installed, and
they are not part of the default eleven-entry benchmark. Each was measured in
its own session next to a few default entries for reference, so compare rows
only within one table. The [README](../README.md#results) has the default
results; the full chart there includes these entries.

These sessions ran before the Python, Cython and JavaScript changes described
in [docs/TUNING.md](../docs/TUNING.md), so their CPython rows use the earlier,
slower Python kernel.

## Fortran

Optional entry, built when gfortran is installed, measured in its own session
next to assembly, C and Rust ([`fortran.json`](fortran.json),
[`fortran-arithmetic.json`](fortran-arithmetic.json)). It stores
one byte per digit like C and is the only entry compiled by GCC (gfortran
16.2.0) rather than LLVM or Go's compiler. Milliseconds, medians of 11 runs:

| Implementation | CLI F(1,000) | CLI F(50,000) | Warmed kernel F(50,000) | CLI vs ASM at 50,000 |
| --- | ---: | ---: | ---: | ---: |
| Assembly | 4.552 | 521.457 | 515.900 | 1.00x |
| Rust | 4.892 | 537.466 | 537.576 | 1.03x |
| C | 4.484 | 537.778 | 538.369 | 1.03x |
| Fortran | 5.152 | 552.922 | 546.001 | 1.06x |

## Lua and LuaJIT

Optional entries, measured in their own session next to C, CPython and PyPy
([`lua.json`](lua.json),
[`lua-arithmetic.json`](lua-arithmetic.json)). Both runtimes run the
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

## Ruby: interpreter, YJIT and ZJIT

Optional entries: one `src/ruby/fib.rb` run by Ruby 4.0.10 as the
interpreter, with YJIT and with ZJIT, measured in one session with C and the
other interpreter/JIT pairs ([`ruby.json`](ruby.json),
[`ruby-arithmetic.json`](ruby-arithmetic.json)). Digits are one byte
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
