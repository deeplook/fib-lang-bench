AS = clang
ARM64_ASFLAGS = -arch arm64
X86_64_ASFLAGS = -arch x86_64
LIPO = lipo
CC = clang
CFLAGS = -O3 -std=c11 -Wall -Wextra -Werror
LDFLAGS =
RUSTC = rustc
RUSTFLAGS = --edition=2021 -O -D warnings
WASM_RUSTFLAGS = --edition=2021 --target wasm32-unknown-unknown --crate-type cdylib -O -D warnings -C panic=abort
SWIFTC = swiftc
SWIFTFLAGS = -parse-as-library -O -warnings-as-errors
OBJCFLAGS = -O3 -fobjc-arc -std=gnu11 -Wall -Wextra -Werror
OBJCLDFLAGS = -framework Foundation
GO = go
GOFLAGS = -trimpath
JAVA = java
JAVAC = javac
JAVACFLAGS = -Xlint:all -Werror
PYTHON = $(CURDIR)/.venv/bin/python
BOOTSTRAP_PYTHON = python3.15
UV = uv
NODE = node
LUA = lua
RUBY = ruby
# Optional Fortran entry: built only when $(FC) is installed. Homebrew gfortran
# needs the macOS SDK path to link; the static flags keep the binary free of
# Homebrew's libgfortran/libquadmath dylibs.
FC = gfortran
FFLAGS = -O3 -std=f2018 -Wall -Wextra -Werror
FORTRAN_LDFLAGS = -static-libgfortran -static-libgcc -static-libquadmath
FORTRAN_AVAILABLE := $(shell command -v $(FC) 2>/dev/null)
FORTRAN_ENV = SDKROOT="$${SDKROOT:-$$(xcrun --show-sdk-path)}"
LUAJIT = luajit
HOST_ARCH ?= $(shell uname -m)
ifeq ($(HOST_ARCH),arm64)
ARITH_ASM_KERNEL_SOURCE = bench/arithmetic/asm_worker.s
ARITH_ASM_KERNEL_DEFINE = -DUSE_ARM64_KERNEL
else ifeq ($(HOST_ARCH),x86_64)
ARITH_ASM_KERNEL_SOURCE = bench/arithmetic/asm_worker_x86_64.s
ARITH_ASM_KERNEL_DEFINE = -DUSE_X86_64_KERNEL
endif
BENCH_ARGS ?=
RELEASE_ARGS ?=
TEST_ARGS ?=
TEST_REPORT ?= $(CURDIR)/build/test-results/pytest.xml
CHECK_TOOLCHAIN_ENV = CHECK_TOOLCHAIN_AS="$(AS)" CHECK_TOOLCHAIN_LIPO="$(LIPO)" CHECK_TOOLCHAIN_CC="$(CC)" CHECK_TOOLCHAIN_RUSTC="$(RUSTC)" CHECK_TOOLCHAIN_GO="$(GO)" CHECK_TOOLCHAIN_SWIFTC="$(SWIFTC)" CHECK_TOOLCHAIN_JAVAC="$(JAVAC)" CHECK_TOOLCHAIN_PYTHON="$(PYTHON)" CHECK_TOOLCHAIN_JAVA="$(JAVA)" CHECK_TOOLCHAIN_NODE="$(NODE)" CHECK_TOOLCHAIN_BOOTSTRAP_PYTHON="$(BOOTSTRAP_PYTHON)" CHECK_TOOLCHAIN_UV="$(UV)"

.PHONY: all all-products setup cython clean test benchmark release arithmetic-workers arithmetic-benchmark check-checker-python check-asm-host check-setup-toolchain check-build-toolchain check-runtime-toolchain check-toolchain-asm check-toolchain-universal check-toolchain-c check-toolchain-rust check-toolchain-go check-toolchain-swift check-toolchain-objc check-toolchain-wasm check-toolchain-java check-toolchain-cython

all: check-build-toolchain
	+$(MAKE) --no-print-directory all-products

BIN = bin
ARITH_BIN = $(BIN)/arithmetic
CYTHON_DIR = src/python
CYTHON_BUILD_TEMP = $(CURDIR)/build/cython

all-products: fib fib_c fib_rust fib_go fib_swift fib_objc Fib.class cython fib.wasm optional-fortran

# Fortran is optional: build it when $(FC) exists, otherwise say it was skipped.
.PHONY: optional-fortran
optional-fortran:
ifneq ($(FORTRAN_AVAILABLE),)
	+$(MAKE) --no-print-directory fib_fortran
else
	@echo "Skipping optional Fortran entry: $(FC) not found (make setup-fortran)" >&2
endif

check-checker-python:
	@command -v "$(firstword $(BOOTSTRAP_PYTHON))" >/dev/null 2>&1 || { printf 'Toolchain preflight failed: checker Python %s is not available.\n' "$(BOOTSTRAP_PYTHON)" >&2; exit 1; }

check-asm-host: check-checker-python
	@$(BOOTSTRAP_PYTHON) tools/asm_targets.py --check-host

check-setup-toolchain: check-checker-python
	@$(CHECK_TOOLCHAIN_ENV) $(BOOTSTRAP_PYTHON) tools/check_toolchain.py setup

check-build-toolchain: check-checker-python
	@$(CHECK_TOOLCHAIN_ENV) $(BOOTSTRAP_PYTHON) tools/check_toolchain.py build

check-runtime-toolchain: check-checker-python
	@$(CHECK_TOOLCHAIN_ENV) $(BOOTSTRAP_PYTHON) tools/check_toolchain.py runtime

check-toolchain-asm check-toolchain-universal check-toolchain-c check-toolchain-rust check-toolchain-go check-toolchain-swift check-toolchain-objc check-toolchain-wasm check-toolchain-java check-toolchain-cython: check-checker-python
	@$(CHECK_TOOLCHAIN_ENV) $(BOOTSTRAP_PYTHON) tools/check_toolchain.py $(@:check-toolchain-%=%)

setup: check-setup-toolchain
	$(UV) sync --project . --locked --group build --group test --python "$(BOOTSTRAP_PYTHON)"

.PHONY: setup-accelerators
setup-accelerators: check-setup-toolchain
	$(UV) sync --project . --locked --group build --group test --group accelerators --python "$(BOOTSTRAP_PYTHON)"
	$(UV) python install pypy@3.11

# Optional Lua entries use system interpreters; Make does not install them.
.PHONY: setup-fortran
setup-fortran:
	@command -v $(FC) >/dev/null || { echo "Optional Fortran compiler not found (FC=$(FC)). On macOS: brew install gcc" >&2; exit 1; }
	@echo "Found $$($(FC) --version | head -1)"

.PHONY: setup-ruby
setup-ruby:
	@command -v $(RUBY) >/dev/null || { echo "Optional Ruby not found (RUBY=$(RUBY)). On macOS: brew install ruby" >&2; exit 1; }
	@$(RUBY) --disable-gems -e 'exit((RUBY_VERSION.split(".").map(&:to_i) <=> [3, 1]) >= 0)' || \
		{ echo "$$($(RUBY) -v) is older than 3.1 (no YJIT). Put Homebrew's Ruby before /usr/bin/ruby on PATH or set RUBY=" >&2; exit 1; }
	@echo "Found $$($(RUBY) -v)"
	@$(RUBY) --zjit --disable-gems -e '' 2>/dev/null && echo "ZJIT available" || echo "ZJIT not available: the ruby-zjit entry will be skipped"

.PHONY: setup-lua
setup-lua:
	@command -v $(LUA) >/dev/null && command -v $(LUAJIT) >/dev/null || \
		{ echo "Optional Lua runtimes not found (LUA=$(LUA), LUAJIT=$(LUAJIT)). On macOS: brew install lua luajit" >&2; exit 1; }
	@echo "Found $$($(LUA) -v 2>&1) and $$($(LUAJIT) -v 2>&1)"

# Render docs/images/*.svg|png from the saved benchmark records.
# --inexact keeps optional packages (e.g. the accelerators group) installed.
.PHONY: charts
charts: check-setup-toolchain
	$(UV) sync --project . --locked --inexact --group build --group test --group docs --python "$(BOOTSTRAP_PYTHON)"
	$(PYTHON) tools/render_benchmark_chart.py

# Like setup, but --inexact keeps optional packages (e.g. the accelerators group).
.PHONY: release-env
release-env: check-setup-toolchain
	$(UV) sync --project . --locked --inexact --group build --group test --python "$(BOOTSTRAP_PYTHON)"

release: release-env
	$(PYTHON) tools/package_release.py $(RELEASE_ARGS)

# Short target names build into $(BIN)/; e.g. `make fib_c` writes bin/fib_c.
.PHONY: fib fib-arm64 fib-x86_64 fib_c fib_rust fib_go fib_swift fib_objc fib.wasm Fib.class
fib-arm64: $(BIN)/fib-arm64
fib-x86_64: $(BIN)/fib-x86_64
fib_c: $(BIN)/fib_c
fib_rust: $(BIN)/fib_rust
fib_go: $(BIN)/fib_go
fib_swift: $(BIN)/fib_swift
fib_objc: $(BIN)/fib_objc
fib.wasm: $(BIN)/fib.wasm
Fib.class: $(BIN)/Fib.class
.PHONY: fib_fortran
fib_fortran: $(BIN)/fib_fortran

$(BIN):
	mkdir -p $@

# Check every tool (including lipo) before either architecture slice compiles.
fib: check-toolchain-universal check-asm-host
	+$(MAKE) --no-print-directory $(BIN)/fib-arm64 $(BIN)/fib-x86_64
	$(LIPO) -create -output $(BIN)/fib $(BIN)/fib-arm64 $(BIN)/fib-x86_64

$(BIN)/fib-arm64: src/asm/fib_arm64.s | $(BIN) check-toolchain-asm check-asm-host
	$(AS) $(ARM64_ASFLAGS) -o $@ $<

$(BIN)/fib-x86_64: src/asm/fib_x86_64.s | $(BIN) check-toolchain-asm check-asm-host
	$(AS) $(X86_64_ASFLAGS) -o $@ $<

$(BIN)/fib_c: src/c/fib.c | $(BIN) check-toolchain-c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<

$(BIN)/fib_rust: src/rust/fib.rs | $(BIN) check-toolchain-rust
	$(RUSTC) $(RUSTFLAGS) -o $@ $<

$(BIN)/fib_swift: src/swift/fib.swift | $(BIN) check-toolchain-swift
	$(SWIFTC) $(SWIFTFLAGS) -o $@ $<

$(BIN)/fib_objc: src/objc/fib_objc.m | $(BIN) check-toolchain-objc
	$(CC) $(OBJCFLAGS) $(LDFLAGS) $(OBJCLDFLAGS) -o $@ $<

$(BIN)/fib.wasm: src/wasm/fib_wasm.rs | $(BIN) check-toolchain-wasm
	$(RUSTC) $(WASM_RUSTFLAGS) -o $@ $<

$(BIN)/fib_go: src/go/fib.go | $(BIN) check-toolchain-go
	$(GO) build $(GOFLAGS) -o $@ $<

$(BIN)/Fib.class: src/java/Fib.java | $(BIN) check-toolchain-java
	$(JAVAC) $(JAVACFLAGS) -d $(BIN) $<

FORTRAN_MODULE_DIR = build/fortran
$(BIN)/fib_fortran: src/fortran/fib_digits.f90 src/fortran/fib.f90 | $(BIN)
	mkdir -p $(FORTRAN_MODULE_DIR)
	$(FORTRAN_ENV) $(FC) $(FFLAGS) $(FORTRAN_LDFLAGS) -J $(FORTRAN_MODULE_DIR) -o $@ src/fortran/fib_digits.f90 src/fortran/fib.f90

# Send setuptools/Cython build messages to stderr so --json stays valid stdout.
# The extension is built next to its .pyx so src/python/fib_cython.py can import it.
cython: | check-toolchain-cython
	cd $(CYTHON_DIR) && $(PYTHON) setup_cython.py build_ext --inplace --build-temp "$(CYTHON_BUILD_TEMP)" --build-lib "$(CYTHON_BUILD_TEMP)/lib" >&2

test: check-runtime-toolchain all arithmetic-workers
	BENCH_LUA="$(LUA)" BENCH_LUAJIT="$(LUAJIT)" BENCH_FC="$(FC)" BENCH_RUBY="$(RUBY)" $(PYTHON) -m pytest --durations=10 --junitxml="$(TEST_REPORT)" $(TEST_ARGS)

arithmetic-workers: check-runtime-toolchain check-asm-host fib.wasm fib_rust fib_go fib_swift Fib.class cython
	mkdir -p $(ARITH_BIN)/java $(ARITH_BIN)/cython
	$(CC) $(CFLAGS) $(LDFLAGS) -o $(ARITH_BIN)/c bench/arithmetic/c_worker.c
	$(CC) $(CFLAGS) $(LDFLAGS) -DUSE_ASM_KERNEL $(ARITH_ASM_KERNEL_DEFINE) -o $(ARITH_BIN)/asm bench/arithmetic/c_worker.c $(ARITH_ASM_KERNEL_SOURCE)
	$(CC) $(OBJCFLAGS) $(LDFLAGS) $(OBJCLDFLAGS) -o $(ARITH_BIN)/objc bench/arithmetic/objc_worker.m
	$(RUSTC) $(RUSTFLAGS) -o $(ARITH_BIN)/rust bench/arithmetic/rust_worker.rs
	$(GO) build $(GOFLAGS) -o $(ARITH_BIN)/go bench/arithmetic/go_worker.go
	$(SWIFTC) -O -warnings-as-errors -o $(ARITH_BIN)/swift bench/arithmetic/swift_worker.swift
	$(JAVAC) $(JAVACFLAGS) -d $(ARITH_BIN)/java bench/arithmetic/java_worker.java
	$(RUSTC) $(WASM_RUSTFLAGS) -o $(ARITH_BIN)/fib.wasm src/wasm/fib_wasm.rs
	cd $(CYTHON_DIR) && $(PYTHON) setup_cython.py build_ext --build-lib "$(CURDIR)/$(ARITH_BIN)/cython" --build-temp "$(CURDIR)/build/arithmetic-cython" >&2
ifneq ($(FORTRAN_AVAILABLE),)
	mkdir -p $(FORTRAN_MODULE_DIR)/worker
	$(FORTRAN_ENV) $(FC) $(FFLAGS) $(FORTRAN_LDFLAGS) -J $(FORTRAN_MODULE_DIR)/worker -o $(ARITH_BIN)/fortran src/fortran/fib_digits.f90 bench/arithmetic/fortran_worker.f90
endif

arithmetic-benchmark: check-runtime-toolchain arithmetic-workers
	BENCH_LUA="$(LUA)" BENCH_LUAJIT="$(LUAJIT)" BENCH_RUBY="$(RUBY)" $(PYTHON) bench/arithmetic_benchmark.py $(BENCH_ARGS)

benchmark: check-runtime-toolchain all
	BENCH_CC="$(CC)" BENCH_CFLAGS="$(CFLAGS)" BENCH_RUSTC="$(RUSTC)" BENCH_RUSTFLAGS="$(RUSTFLAGS)" BENCH_SWIFTC="$(SWIFTC)" BENCH_SWIFTFLAGS="$(SWIFTFLAGS)" BENCH_OBJCFLAGS="$(OBJCFLAGS)" BENCH_OBJCLDFLAGS="$(OBJCLDFLAGS)" BENCH_WASM_RUSTFLAGS="$(WASM_RUSTFLAGS)" BENCH_GO="$(GO)" BENCH_GOFLAGS="$(GOFLAGS)" BENCH_NODE="$(NODE)" BENCH_LUA="$(LUA)" BENCH_LUAJIT="$(LUAJIT)" BENCH_RUBY="$(RUBY)" BENCH_FC="$(FC)" BENCH_FFLAGS="$(FFLAGS) $(FORTRAN_LDFLAGS)" BENCH_JAVA="$(JAVA)" BENCH_JAVAC="$(JAVAC)" BENCH_JAVACFLAGS="$(JAVACFLAGS)" BENCH_CYTHON_VERSION="$$($(PYTHON) -c 'import Cython; print(Cython.__version__)')" $(PYTHON) bench/benchmark.py $(BENCH_ARGS)

clean:
	rm -rf $(BIN)
	rm -f $(CYTHON_DIR)/_fib_cython.c $(CYTHON_DIR)/_fib_cython*.so $(CYTHON_DIR)/_fib_cython*.pyd
