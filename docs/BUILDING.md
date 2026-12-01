# Building and testing

## Requirements

- macOS on ARM64 or Intel x86-64 (the assembly implementation is macOS-only)
- Xcode Command Line Tools: `clang`, `swiftc`, assembler/linker, `lipo`,
  `make`, Python headers; the Foundation framework for Objective-C
- Rust (`rustc`) with the `wasm32-unknown-unknown` target, and Go (`go`).
  No Cargo or Go module setup is needed.
- Node.js (tested with v26.13.1)
- A JDK (`java`, `javac`; tested with Temurin 21)
- Python 3.15 and [`uv`](https://docs.astral.sh/uv/)
- Optional: Ruby 3.1 or newer (`brew install ruby`; tested with Ruby 4.0.10)
  for the Ruby entries; ZJIT needs a Ruby that has it (4.0 does)
- Optional: gfortran (`brew install gcc`; tested with GCC 16.2.0) for the
  Fortran entry
- Optional: Lua 5.1 or newer and LuaJIT 2.1 (`brew install lua luajit`) for
  the Lua entries; tested with Lua 5.5.1 and LuaJIT 2.1

### Python dependency groups

All groups are declared in `pyproject.toml` and locked in `uv.lock`. The plain
Python CLI needs no packages.

| Group | Contents | Installed by |
| --- | --- | --- |
| `build` | Cython, setuptools | `make setup` |
| `test` | pytest | `make setup` |
| `accelerators` | Numba, NumPy (optional) | `make setup-accelerators` |
| `docs` | matplotlib for the charts | `make charts` |

After changing a group, run `uv lock`; `make setup` enforces the committed
lock. `make setup` installs only `build` and `test` and removes anything else,
so run `make setup-accelerators` again afterwards if you use PyPy/Numba.

## Build

```sh
make setup                              # .venv with Python 3.15 + locked build tools
rustup target add wasm32-unknown-unknown
make                                    # everything
```

`make` builds both assembly slices and combines them into the universal
`bin/fib`, plus all other native executables, `bin/Fib.class`,
`bin/fib.wasm`, and the `_fib_cython` extension next to its source in
`src/python/`. Python and JavaScript need no compilation.

Individual targets, each writing to `bin/`:

```sh
make fib fib_c fib_rust fib_go fib_swift fib_objc
make fib-arm64 fib-x86_64  # either assembly slice on its own
make Fib.class
make cython
make fib.wasm
make arithmetic-workers    # warmed-kernel workers in bin/arithmetic/
```

### Flags and overrides

| Implementation | Default flags |
| --- | --- |
| C | `CFLAGS=-O3 -std=c11 -Wall -Wextra -Werror` |
| Rust | `RUSTFLAGS=--edition=2021 -O -D warnings` |
| Wasm | `WASM_RUSTFLAGS=--edition=2021 --target wasm32-unknown-unknown --crate-type cdylib -O -D warnings -C panic=abort` |
| Go | `GOFLAGS=-trimpath` |
| Swift | `SWIFTFLAGS=-parse-as-library -O -warnings-as-errors` |
| Objective-C | `OBJCFLAGS=-O3 -fobjc-arc -std=gnu11 -Wall -Wextra -Werror`, `OBJCLDFLAGS=-framework Foundation` |
| Java | `JAVACFLAGS=-Xlint:all -Werror`; default JVM settings |
| Cython | `-O3`, `boundscheck=True`, `wraparound=False` |
| Node.js | default V8 settings |

Override any tool or flag on the make command line: `CC`, `CFLAGS`,
`LDFLAGS`, `RUSTC`, `RUSTFLAGS`, `WASM_RUSTFLAGS`, `SWIFTC`, `SWIFTFLAGS`,
`OBJCFLAGS`, `OBJCLDFLAGS`, `GO`, `GOFLAGS`, `JAVA`, `JAVAC`, `JAVACFLAGS`,
`NODE`, `PYTHON`, `LUA`, `LUAJIT`, `RUBY`, `FC`, `FFLAGS`, `FORTRAN_LDFLAGS`.
`BOOTSTRAP_PYTHON` (default `python3.15`) selects the
interpreter that creates `.venv`; `PYTHON` defaults to `.venv/bin/python` for
tests, benchmarks and Cython builds.

Make does not track flag changes: run `make clean` before rebuilding with
different flags. Always build and run the Cython extension with the same
(ABI-compatible) Python.

### Toolchain checks

Before compiling, `tools/check_toolchain.py` checks that the needed tools
exist and names the missing Make variable and executable:

- `make` checks every compiler and the project Python.
- Individual targets check only their own tools.
- `make setup` checks the bootstrap Python and `uv`.
- `make test` and the benchmark targets also check the Java and Node.js
  runtimes.

Set a Make variable to a full path for tools outside `PATH`. The benchmark
scripts run the same check for the implementations you select.

### Assembly targets

`tools/asm_targets.py` normalizes OS/CPU names (`Darwin` + `arm64` becomes
`macos-arm64`) and maps them to assembly sources. Two targets are registered:
`macos-arm64` (`src/asm/fib_arm64.s`) and `macos-x86_64`
(`src/asm/fib_x86_64.s`). `make fib` assembles both and combines them with
`lipo`; macOS picks the matching slice at launch, and on Apple Silicon the
x86-64 slice can also run under Rosetta. Other OS/CPU pairs fail with a clear
"no hand-written assembly backend registered" message.

### Optional: PyPy and Numba

```sh
make setup-accelerators
```

Installs pinned Numba 0.68.1 and NumPy 2.5.5 into `.venv` and PyPy for
Python 3.11 through uv (measured: PyPy 8.0.1, Python 3.11.17). The
default eleven-entry benchmark does not use them.

```sh
uv run --no-project --python pypy@3.11 python src/python/fib.py 100
.venv/bin/python src/python/fib_numba.py 100
```

### Optional: Fortran

```sh
make setup-fortran
make fib_fortran
```

`make` builds `bin/fib_fortran` automatically when `FC` (default `gfortran`)
is installed and prints a skip notice otherwise. Defaults:
`FFLAGS=-O3 -std=f2018 -Wall -Wextra -Werror` and
`FORTRAN_LDFLAGS=-static-libgfortran -static-libgcc -static-libquadmath`, so the
binary needs no GCC installation. Homebrew gfortran cannot find the macOS SDK
on its own (`ld: library 'System' not found`); the Makefile sets `SDKROOT`
from `xcrun --show-sdk-path` when it is unset.

### Optional: Ruby

```sh
make setup-ruby
```

Checks that `ruby` (or the `RUBY` Make variable) is Ruby 3.1 or newer, the
first version with YJIT, and whether it has ZJIT. On macOS, Apple's
`/usr/bin/ruby` is 2.6; put Homebrew's Ruby first on `PATH` or set `RUBY`.
Nothing needs building:

```sh
ruby src/ruby/fib.rb 100
ruby --yjit src/ruby/fib.rb 100
ruby --zjit src/ruby/fib.rb 100
```

### Optional: Lua and LuaJIT

```sh
make setup-lua
```

Checks that `lua` and `luajit` (or the `LUA`/`LUAJIT` Make variables) are
installed; Make does not install them. Nothing needs building:

```sh
lua src/lua/fib.lua 100
luajit src/lua/fib.lua 100
```

## Test

```sh
make test
```

Builds every implementation and the warmed-kernel workers, then runs pytest
on `tests/`. The JUnit report goes to `build/test-results/pytest.xml`
(override with `TEST_REPORT`); pass pytest flags with `TEST_ARGS`:

```sh
make test TEST_ARGS='-k leading_zeroes'
make test TEST_REPORT=build/custom-report.xml
```

After a build, pytest can also run directly:

```sh
.venv/bin/python -m pytest tests/test_fib_cli.py -k 'pypy and unicode'
.venv/bin/python -m pytest -m fault
.venv/bin/python -m pytest --lf
```

What the suite covers:

- **Shared CLI contracts** (marker `cli`): every implementation, including
  Fortran, PyPy, Numba, Lua, LuaJIT and the three Ruby modes when installed,
  is run with named cases for base values,
  carries, buffer growth, random indices, malformed input, index overflow and
  unwritable output. Expected values come from Python integers.
- **libc fault adapters** (marker `fault`): ASM and C only, for allocation
  failure and cleanup, and interrupted or short writes.
- **Language-specific suites** (marker `native`): Rust, Go, Swift,
  Objective-C, Java, Node, Python, Cython, Numba, Lua, Fortran, Ruby and Wasm
  internals, in their own languages (Ruby in all three modes). Wasm also has Node tests that run the real module and grow
  its memory. Go's contract test is copied into a scratch package with
  `src/go/fib.go`, because Go test files must share the package directory.
- **Benchmark drivers**: mismatched output, failed commands, bad options and
  invalid worker reports are rejected.

Session fixtures build each test program once and isolate temporary files,
fault adapters and the Numba cache. `/dev/full` tests are skipped on macOS.
Fortran, PyPy, Numba, Lua, LuaJIT and Ruby suites are skipped when those
compilers or runtimes are not installed (Ruby also when older than 3.1).
Pytest durations describe the tests, not Fibonacci speed.

## Charts

```sh
make charts
```

Installs the `docs` group (keeping optional packages) and regenerates
`docs/images/` from the saved benchmark records.

## Clean

```sh
make clean
```

Removes `bin/` and the generated Cython C file and extension in
`src/python/`. Sources, `.venv`, `build/`, tests, docs and saved measurements
are kept.
