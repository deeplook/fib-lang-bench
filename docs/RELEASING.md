# Local release bundles

Release assets are built locally; no CI is required.

```sh
make release
```

1. Syncs the locked `build` and `test` groups without removing optional
   packages, so installed Numba/NumPy contracts are tested too.
2. Rebuilds every implementation and runs `make test`.
3. Writes versioned assets to `dist/fib-lang-bench-<version>/`, using the
   version in `pyproject.toml`.

The packager builds from the `HEAD` commit and refuses to run with
uncommitted or untracked files, so commit first. It also aborts if sources or
`HEAD` change during the build.

## Assets

- **macOS binary archive** for the build machine's architecture, in the
  repository layout: compiled programs, the Java class and the Wasm module in
  `bin/`, scripts and the Cython extension in `src/`, plus `benchmarks/`,
  `test-results/` and `docs/`. It also contains `RUNNING.md`, runtime and
  build details in `RELEASE.json`, and fresh `BUILD.log`, `TESTS.log` and
  `TESTS.xml`.
- **Source archive** of the `HEAD` commit, including benchmark records and
  saved test results.
- `SHA256SUMS` and `VERIFICATION.json`.

## Verification

Before publishing to the output directory, the packager extracts the binary
archive into a separate directory, checks file hashes, runs all eleven
programs at six indices against an independent Fibonacci reference, and
checks that negative input is rejected. Existing release directories are
never overwritten.

## Runtime requirements of the bundle

Only the assembly `bin/fib` is universal (ARM64 + x86-64); other native
programs match the build host. No compilers are needed. Python and Cython
need CPython 3.15, Java needs a Java 21+ runtime, and JavaScript and Wasm need
Node.js. The optional `src/lua/fib.lua` runs on Lua or LuaJIT, and `src/ruby/fib.rb`
on Ruby 3.1+ (interpreter, YJIT or ZJIT). When gfortran
is installed, the bundle also contains `bin/fib_fortran`, verified like the
other programs and checked to depend only on system libraries. Interpreters
are not bundled, and the bundle is not signed with a Developer ID or
notarized.

## Options

```sh
make release RELEASE_ARGS='--version 0.1.1 --output-dir dist'
```

Archives are ignored by Git. Building them does not create a commit, tag or
GitHub release; upload them as release assets separately.
