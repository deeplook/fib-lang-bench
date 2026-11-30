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
HOST_ARCH ?= $(shell uname -m)
ifeq ($(HOST_ARCH),arm64)
ARITH_ASM_KERNEL_SOURCE = arithmetic/asm_worker.s
ARITH_ASM_KERNEL_DEFINE = -DUSE_ARM64_KERNEL
else ifeq ($(HOST_ARCH),x86_64)
ARITH_ASM_KERNEL_SOURCE = arithmetic/asm_worker_x86_64.s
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

all-products: fib fib_c fib_rust fib_go fib_swift fib_objc Fib.class cython fib.wasm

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

release: setup
	$(PYTHON) tools/package_release.py $(RELEASE_ARGS)

fib: check-toolchain-universal check-asm-host
	+$(MAKE) --no-print-directory fib-arm64 fib-x86_64
	$(LIPO) -create -output $@ fib-arm64 fib-x86_64

fib-arm64: fib.s | check-toolchain-asm check-asm-host
	$(AS) $(ARM64_ASFLAGS) -o $@ $<

fib-x86_64: fib_x86_64.s | check-toolchain-asm check-asm-host
	$(AS) $(X86_64_ASFLAGS) -o $@ $<

fib_c: fib.c | check-toolchain-c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<

fib_rust: fib.rs | check-toolchain-rust
	$(RUSTC) $(RUSTFLAGS) -o $@ $<

fib_swift: fib.swift | check-toolchain-swift
	$(SWIFTC) $(SWIFTFLAGS) -o $@ $<

fib_objc: fib_objc.m $(wildcard fib_objc.h) | check-toolchain-objc
	$(CC) $(OBJCFLAGS) $(LDFLAGS) $(OBJCLDFLAGS) -o $@ $<

fib.wasm: fib_wasm.rs | check-toolchain-wasm
	$(RUSTC) $(WASM_RUSTFLAGS) -o $@ $<

fib_go: fib.go | check-toolchain-go
	$(GO) build $(GOFLAGS) -o $@ $<

Fib.class: Fib.java | check-toolchain-java
	$(JAVAC) $(JAVACFLAGS) $<

# Send setuptools/Cython build messages to stderr so --json stays valid stdout.
cython: | check-toolchain-cython
	$(PYTHON) setup_cython.py build_ext --inplace >&2

test: check-runtime-toolchain all
	$(PYTHON) -m pytest --durations=10 --junitxml="$(TEST_REPORT)" $(TEST_ARGS)

arithmetic-workers: check-runtime-toolchain check-asm-host fib.wasm fib_rust fib_go fib_swift Fib.class cython
	mkdir -p arithmetic/bin/java arithmetic/bin/cython arithmetic/bin
	$(CC) $(CFLAGS) $(LDFLAGS) -o arithmetic/bin/c arithmetic/c_worker.c
	$(CC) $(CFLAGS) $(LDFLAGS) -DUSE_ASM_KERNEL $(ARITH_ASM_KERNEL_DEFINE) -o arithmetic/bin/asm arithmetic/c_worker.c $(ARITH_ASM_KERNEL_SOURCE)
	$(CC) $(OBJCFLAGS) $(LDFLAGS) $(OBJCLDFLAGS) -o arithmetic/bin/objc arithmetic/objc_worker.m
	$(RUSTC) $(RUSTFLAGS) -o arithmetic/bin/rust arithmetic/rust_worker.rs
	$(GO) build $(GOFLAGS) -o arithmetic/bin/go arithmetic/go_worker.go
	$(SWIFTC) -O -warnings-as-errors -o arithmetic/bin/swift arithmetic/swift_worker.swift
	$(JAVAC) $(JAVACFLAGS) -d arithmetic/bin/java arithmetic/java_worker.java
	$(RUSTC) $(WASM_RUSTFLAGS) -o arithmetic/bin/fib.wasm fib_wasm.rs
	$(PYTHON) setup_cython.py build_ext --build-lib arithmetic/bin/cython --build-temp arithmetic/bin/cython-build >&2

arithmetic-benchmark: check-runtime-toolchain arithmetic-workers
	$(PYTHON) arithmetic_benchmark.py $(BENCH_ARGS)

benchmark: check-runtime-toolchain all
	BENCH_CC="$(CC)" BENCH_CFLAGS="$(CFLAGS)" BENCH_RUSTC="$(RUSTC)" BENCH_RUSTFLAGS="$(RUSTFLAGS)" BENCH_SWIFTC="$(SWIFTC)" BENCH_SWIFTFLAGS="$(SWIFTFLAGS)" BENCH_OBJCFLAGS="$(OBJCFLAGS)" BENCH_OBJCLDFLAGS="$(OBJCLDFLAGS)" BENCH_WASM_RUSTFLAGS="$(WASM_RUSTFLAGS)" BENCH_GO="$(GO)" BENCH_GOFLAGS="$(GOFLAGS)" BENCH_NODE="$(NODE)" BENCH_JAVA="$(JAVA)" BENCH_JAVAC="$(JAVAC)" BENCH_JAVACFLAGS="$(JAVACFLAGS)" BENCH_CYTHON_VERSION="$$($(PYTHON) -c 'import Cython; print(Cython.__version__)')" $(PYTHON) benchmark.py $(BENCH_ARGS)

clean:
	rm -f fib fib-arm64 fib-x86_64 fib_c fib_rust fib_go fib_swift fib_objc fib.wasm Fib.class _fib_cython.c _fib_cython*.so _fib_cython*.pyd
