#!/usr/bin/env python3
"""Compare decimal-digit Fibonacci CLIs, including Swift, Objective-C and WebAssembly, for latency after checking identical output."""
import argparse
import hashlib
import json
import math
import os
import platform
import shutil
import shlex
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin"
SRC = ROOT / "src"
PY_SRC = SRC / "python"
IMPLEMENTATIONS = ("asm", "c", "rust", "go", "swift", "objc", "python", "node", "java", "cython", "wasm")

OPTIONAL_IMPLEMENTATIONS = ("pypy", "numba", "lua", "luajit", "fortran", "ruby", "ruby-yjit", "ruby-zjit")
# One Ruby source, three modes: interpreter, YJIT and ZJIT.
RUBY_MODES = {"ruby": [], "ruby-yjit": ["--yjit"], "ruby-zjit": ["--zjit"]}


def default_pypy():
    executable = shutil.which("pypy3.11") or shutil.which("pypy3")
    if executable:
        return Path(executable)
    if shutil.which("uv"):
        found = subprocess.run(["uv", "python", "find", "--no-project", "pypy@3.11"],
                               capture_output=True, text=True, timeout=20)
        if found.returncode == 0:
            return Path(found.stdout.strip())
    return Path("pypy3.11")


def default_lua(name):
    """Interpreter for the optional `lua` or `luajit` entry: BENCH_LUA /
    BENCH_LUAJIT (set by make), else the executable of that name on PATH."""
    configured = os.environ.get("BENCH_" + name.upper(), name)
    return Path(shutil.which(configured) or configured)


def default_ruby():
    """Ruby interpreter: BENCH_RUBY (set by make), else ruby on PATH."""
    configured = os.environ.get("BENCH_RUBY", "ruby")
    return Path(shutil.which(configured) or configured)


def ruby_mode_available(interpreter, mode):
    """True when `interpreter` is Ruby 3.1+ (first with YJIT) and accepts the mode's flag."""
    check = 'exit((RUBY_VERSION.split(".").map(&:to_i) <=> [3, 1]) >= 0)'
    try:
        probe = subprocess.run([str(interpreter), *RUBY_MODES[mode], "--disable-gems", "-e", check],
                               capture_output=True, timeout=20)
    except OSError:
        return False
    return probe.returncode == 0


def index_value(text):
    if not text.isascii() or not text.isdecimal():
        raise argparse.ArgumentTypeError("index must be a non-negative decimal integer")
    value = int(text)
    if value > 2**64 - 1:
        raise argparse.ArgumentTypeError("index must fit in an unsigned 64-bit integer")
    return value


def positive_count(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def nonnegative_count(text):
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return value


def positive_timeout(text):
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("timeout must be finite and positive")
    return value


def run(command, n, timeout, output, environment=None):
    return subprocess.run(
        [*command, str(n)], stdout=output, stderr=subprocess.PIPE,
        check=True, timeout=timeout, env=environment,
    )


def summarize(samples):
    return {
        "median_ms": statistics.median(samples),
        "min_ms": min(samples),
        "max_ms": max(samples),
        "samples_ms": samples,
    }


def portable(value, root=ROOT, home=None):
    """Return `value` with machine-specific paths removed, for saved records.

    Strings under the repository become relative to it (the repository itself
    becomes "."), and other paths under the home directory start with "~", so
    records and release files do not carry a user name or checkout location.
    Dicts and lists are converted recursively; other values are unchanged.
    """
    home = str(Path.home()) if home is None else str(home)
    root = str(root)
    if isinstance(value, dict):
        return {key: portable(item, root, home) for key, item in value.items()}
    if isinstance(value, list):
        return [portable(item, root, home) for item in value]
    if isinstance(value, str):
        value = value.replace(root + "/", "").replace(root, ".")
        return value.replace(home + "/", "~/").replace(home, "~")
    return value


def artifact(path):
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def executable_available(command):
    executable = command[0]
    if os.path.dirname(executable):
        path = Path(executable)
        return path.is_file() and os.access(path, os.X_OK)
    return shutil.which(executable) is not None


def benchmark(args):
    paths = {"asm": args.asm.resolve(), "c": args.c.resolve(), "rust": args.rust.resolve(),
             "go": args.go.resolve(), "swift": args.swift.resolve(), "objc": args.objc.resolve(),
             "python": args.python_script.resolve(),
             "node": args.node_script.resolve(),
             "java": args.java_class_dir.resolve() / "Fib.class",
             "cython": args.cython_script.resolve(), "wasm": args.wasm_script.resolve(),
             "pypy": args.python_script.resolve(), "numba": args.numba_script.resolve(),
             "lua": args.lua_script.resolve(), "luajit": args.lua_script.resolve(),
             "fortran": args.fortran.resolve(),
             **{mode: args.ruby_script.resolve() for mode in RUBY_MODES}}
    interpreter = args.python.absolute()
    node_interpreter = args.node.resolve()
    java_interpreter = args.java.absolute()
    commands = {name: [str(path)] for name, path in paths.items()}
    for name in ("python", "cython"):
        commands[name] = [str(interpreter), str(paths[name])]
    for name in ("node", "wasm"):
        commands[name] = [str(node_interpreter), str(paths[name])]
    commands["java"] = [str(java_interpreter), "-cp", str(args.java_class_dir.resolve()), "Fib"]
    commands["pypy"] = [str(args.pypy.absolute()), str(paths["pypy"])]
    commands["numba"] = [str(interpreter), str(paths["numba"])]
    commands["lua"] = [str(args.lua.absolute()), str(paths["lua"])]
    commands["luajit"] = [str(args.luajit.absolute()), str(paths["luajit"])]
    for mode, flags in RUBY_MODES.items():
        commands[mode] = [str(args.ruby.absolute()), *flags, str(paths[mode])]
    names = args.implementations or list(IMPLEMENTATIONS)
    if len(names) != len(set(names)):
        raise ValueError("implementations must not contain duplicates")
    commands = {name: commands[name] for name in names}
    labels = {"python": "Python interpreter", "cython": "Python interpreter",
              "node": "Node.js interpreter", "wasm": "Node.js interpreter",
              "java": "Java runtime", "pypy": "PyPy interpreter", "numba": "Numba Python interpreter",
              "lua": "Lua interpreter", "luajit": "LuaJIT interpreter",
              **{mode: "Ruby interpreter" for mode in RUBY_MODES}}
    for name, command in commands.items():
        if not executable_available(command):
            label = labels.get(name, "executable")
            raise ValueError("{} for selected implementation {!r} not found: {}".format(
                label, name, command[0]))
        if name in RUBY_MODES and not ruby_mode_available(args.ruby.absolute(), name):
            raise ValueError("Ruby for selected implementation {!r} must be 3.1 or newer and accept {}: {}".format(
                name, " ".join(RUBY_MODES[name]) or "no JIT flag", command[0]))
    artifacts: dict[str, dict] = {
        name: dict(artifact(paths[name]), command=commands[name]) for name in names
    }
    environments = {}
    for name in names:
        artifacts[name]["representation"] = "decimal-digit-buffers"
        if name in ("python", "cython", "numba"):
            artifacts[name]["interpreter"] = artifact(interpreter)
        elif name == "pypy":
            artifacts[name]["interpreter"] = artifact(args.pypy.absolute())
        elif name in ("node", "wasm"):
            artifacts[name]["interpreter"] = artifact(node_interpreter)
        elif name == "java":
            artifacts[name]["interpreter"] = artifact(java_interpreter)
        elif name in RUBY_MODES:
            artifacts[name]["interpreter"] = artifact(args.ruby.absolute().resolve())
            artifacts[name]["jit_flags"] = RUBY_MODES[name]
        elif name in ("lua", "luajit"):
            artifacts[name]["interpreter"] = artifact(getattr(args, name).absolute().resolve())
            artifacts[name]["representation"] = "decimal-digit-tables"
    if "numba" in names:
        settings = {"FIB_NUMBA_CACHE": "0", "NUMBA_DISABLE_JIT": "0", "NUMBA_BOUNDSCHECK": "1"}
        artifacts["numba"]["environment"] = settings
        artifacts["numba"]["dependencies"] = [artifact(PY_SRC / "fib_numba_kernel.py"), artifact(PY_SRC / "fib.py")]
        environments["numba"] = dict(os.environ, **settings)
    if "cython" in names and paths["cython"] == PY_SRC / "fib_cython.py":
        artifacts["cython"]["dependencies"] = [artifact(PY_SRC / "fib.py")]
    if "wasm" in names:
        module = args.wasm_module.resolve()
        artifacts["wasm"]["module"] = artifact(module)
        artifacts["wasm"]["sources"] = [artifact(SRC / "wasm/fib_wasm.rs")]
        artifacts["wasm"]["environment"] = {"FIB_WASM_MODULE": str(module)}
        environments["wasm"] = dict(os.environ, FIB_WASM_MODULE=str(module))
        if paths["wasm"] == SRC / "wasm/fib_wasm.js":
            artifacts["wasm"]["dependencies"] = [artifact(SRC / "js/fib.js")]
    if "cython" in names:
        probe = subprocess.run(
            [str(interpreter), "-c", "import _fib_cython; print(_fib_cython.__file__)"],
            cwd=PY_SRC, text=True, capture_output=True, check=True, timeout=args.timeout,
        )
        artifacts["cython"]["extension"] = artifact(Path(probe.stdout.strip()).resolve())
        artifacts["cython"]["sources"] = [artifact(PY_SRC / "_fib_cython.pyx"),
                                            artifact(PY_SRC / "setup_cython.py")]

    def version(command):
        probe = subprocess.run(command, text=True, capture_output=True,
                               check=True, timeout=args.timeout)
        return (probe.stdout + probe.stderr).strip()

    python_version = version([str(interpreter), "--version"]) if any(
        name in names for name in ("python", "cython", "numba")) else None
    node_version = version([str(node_interpreter), "--version"]) if any(
        name in names for name in ("node", "wasm")) else None
    java_version = version([str(java_interpreter), "--version"]) if "java" in names else None
    pypy_version = version([str(args.pypy.absolute()), "--version"]) if "pypy" in names else None
    numba_version = version([str(interpreter), "-c", "import numba; print(numba.__version__)"]) if "numba" in names else None
    lua_version = version([str(args.lua.absolute()), "-v"]) if "lua" in names else None
    luajit_version = version([str(args.luajit.absolute()), "-v"]) if "luajit" in names else None
    ruby_version = version([str(args.ruby.absolute()), "-v"]) if any(name in RUBY_MODES for name in names) else None
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "method": "End-to-end subprocess wall time; stdout to /dev/null; rotating order",
        "system": {"platform": platform.platform(), "machine": platform.machine()},
        "comparison_note": "All selected implementations use explicit decimal-digit buffers. Timings include fresh-process startup/JIT and, for Wasm, Node startup, module loading, compilation and instantiation.",
        "build": {"cc": os.environ.get("BENCH_CC"),
                  "cflags": os.environ.get("BENCH_CFLAGS"),
                  "rustc": os.environ.get("BENCH_RUSTC"),
                  "rustflags": os.environ.get("BENCH_RUSTFLAGS"),
                  "swiftc": os.environ.get("BENCH_SWIFTC"),
                  "swiftflags": os.environ.get("BENCH_SWIFTFLAGS"),
                  "objcflags": os.environ.get("BENCH_OBJCFLAGS"),
                  "objcldflags": os.environ.get("BENCH_OBJCLDFLAGS"),
                  "wasm_rustflags": os.environ.get("BENCH_WASM_RUSTFLAGS"),
                  "go": os.environ.get("BENCH_GO"),
                  "goflags": os.environ.get("BENCH_GOFLAGS"),
                  "fc": os.environ.get("BENCH_FC") if "fortran" in names else None,
                  "fflags": os.environ.get("BENCH_FFLAGS") if "fortran" in names else None,
                  "python_version": python_version, "pypy_version": pypy_version,
                  "numba_version": numba_version, "lua_version": lua_version,
                  "luajit_version": luajit_version, "ruby_version": ruby_version, "numba_mode": "cold JIT; cache disabled" if "numba" in names else None,
                  "node_version": node_version,
                  "java_version": java_version,
                  "javac": os.environ.get("BENCH_JAVAC"),
                  "javacflags": os.environ.get("BENCH_JAVACFLAGS"),
                  "cython_version": os.environ.get("BENCH_CYTHON_VERSION"),
                  "cython_flags": "-O3; boundscheck=True; wraparound=False"},
        "runs": args.runs, "warmups": args.warmups,
        "binaries": artifacts, "results": [],
    }
    versions = {}
    for name, variable, switch in (("clang", "BENCH_CC", "--version"),
                                   ("rust", "BENCH_RUSTC", "--version"),
                                   ("swift", "BENCH_SWIFTC", "--version"),
                                   ("go", "BENCH_GO", "version"),
                                   ("javac", "BENCH_JAVAC", "-version")):
        tool = os.environ.get(variable)
        if tool:
            versions[name] = version(shlex.split(tool) + [switch])
    if "fortran" in names and os.environ.get("BENCH_FC"):
        versions["gfortran"] = version(shlex.split(os.environ["BENCH_FC"]) + ["--version"]).splitlines()[0]
    report["toolchain_versions"] = versions
    if sys.platform == "darwin":
        report["system"]["cpu"] = version(["sysctl", "-n", "machdep.cpu.brand_string"])

    def run_named(name, n, output):
        return run(commands[name], n, args.timeout, output, environments.get(name))

    with open(os.devnull, "wb") as sink:
        for n in args.indices:
            expected = run_named(names[0], n, subprocess.PIPE).stdout
            for name in names[1:]:
                actual = run_named(name, n, subprocess.PIPE).stdout
                if expected != actual:
                    raise ValueError(f"output mismatch for {name} at index {n}; no report produced")
            if not expected.endswith(b"\n") or not expected[:-1].isdigit():
                raise ValueError(f"invalid Fibonacci output at index {n}")
            digits = len(expected) - 1
            for _ in range(args.warmups):
                for name in names:
                    run_named(name, n, sink)
            samples = {name: [] for name in names}
            for trial in range(args.runs):
                offset = trial % len(names)
                order = names[offset:] + names[:offset]
                for name in order:
                    start = time.perf_counter_ns()
                    run_named(name, n, sink)
                    samples[name].append((time.perf_counter_ns() - start) / 1_000_000)
            row = {"n": n, "digits": digits}
            row.update({name: summarize(samples[name]) for name in names})
            for left, right in combinations(names, 2):
                row[f"{left}_over_{right}"] = row[left]["median_ms"] / row[right]["median_ms"]
            report["results"].append(row)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, filename in (("asm", "fib"), ("c", "fib_c"), ("rust", "fib_rust"), ("go", "fib_go"),
                           ("swift", "fib_swift"), ("objc", "fib_objc"), ("fortran", "fib_fortran")):
        parser.add_argument(f"--{name}", type=Path, default=BIN / filename,
                            help=f"{name} executable (default: bin/{filename})")
    parser.add_argument("--python", type=Path, default=Path(sys.executable),
                        help="Python interpreter path (default: this script's interpreter)")
    parser.add_argument("--python-script", type=Path, default=PY_SRC / "fib.py",
                        help="pure-Python Fibonacci script (default: src/python/fib.py)")
    configured_node = os.environ.get("BENCH_NODE", "node")
    parser.add_argument("--node", type=Path,
                        default=Path(shutil.which(configured_node) or configured_node),
                        help="Node.js interpreter path (default: NODE from make, or node on PATH)")
    parser.add_argument("--node-script", type=Path, default=SRC / "js/fib.js",
                        help="JavaScript Fibonacci source (default: src/js/fib.js)")
    configured_java = os.environ.get("BENCH_JAVA", "java")
    parser.add_argument("--java", type=Path,
                        default=Path(shutil.which(configured_java) or configured_java),
                        help="Java launcher path (default: JAVA from make, or java on PATH)")
    parser.add_argument("--java-class-dir", type=Path, default=BIN,
                        help="directory containing precompiled Fib.class")
    parser.add_argument("--cython-script", type=Path, default=PY_SRC / "fib_cython.py")
    parser.add_argument("--wasm-script", type=Path, default=SRC / "wasm/fib_wasm.js")
    parser.add_argument("--wasm-module", type=Path, default=BIN / "fib.wasm")
    parser.add_argument("--pypy", type=Path, default=default_pypy(), help="PyPy interpreter for the unchanged Python CLI")
    parser.add_argument("--numba-script", type=Path, default=PY_SRC / "fib_numba.py")
    parser.add_argument("--lua", type=Path, default=default_lua("lua"),
                        help="PUC Lua interpreter (default: LUA from make, or lua on PATH)")
    parser.add_argument("--luajit", type=Path, default=default_lua("luajit"),
                        help="LuaJIT interpreter (default: LUAJIT from make, or luajit on PATH)")
    parser.add_argument("--ruby", type=Path, default=default_ruby(),
                        help="Ruby 3.1+ interpreter for the ruby, ruby-yjit and ruby-zjit entries")
    parser.add_argument("--ruby-script", type=Path, default=SRC / "ruby/fib.rb",
                        help="Ruby Fibonacci source for all Ruby entries (default: src/ruby/fib.rb)")
    parser.add_argument("--lua-script", type=Path, default=SRC / "lua/fib.lua",
                        help="Lua Fibonacci source for both Lua entries (default: src/lua/fib.lua)")
    parser.add_argument("--implementations", nargs="+", choices=IMPLEMENTATIONS + OPTIONAL_IMPLEMENTATIONS,
                        help="benchmark only selected implementations (default: all eleven)")
    parser.add_argument("--indices", nargs="+", type=index_value,
                        default=[1000, 10000, 50000], help="indices (default: 1000 10000 50000)")
    parser.add_argument("--runs", type=positive_count, default=11,
                        help="measured runs per implementation/index (default: 11)")
    parser.add_argument("--warmups", type=nonnegative_count, default=1,
                        help="unmeasured warmups per implementation/index (default: 1)")
    parser.add_argument("--timeout", type=positive_timeout, default=120.0,
                        help="timeout per invocation in seconds (default: 120)")
    parser.add_argument("--json", action="store_true", help="emit JSON including raw samples")
    args = parser.parse_args()
    try:
        report = benchmark(args)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(portable(report), indent=2))
    else:
        print(report["method"])
        print(report["comparison_note"])
        print(f"Measured runs: {args.runs}; warmups: {args.warmups} per implementation/index")
        print("Output equality checked before timing. Small inputs include substantial startup overhead.")
        for row in report["results"]:
            timings = "; ".join(f"{name} {row[name]['median_ms']:.3f} ms"
                                for name in report["binaries"])
            print(f"n={row['n']} ({row['digits']} digits): {timings}")
        print("Lower median time is faster; raw samples and ratios are available with --json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
