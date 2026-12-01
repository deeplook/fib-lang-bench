#!/usr/bin/env python3
"""Compare identical pure-Python and Cython CLIs across pinned CPython releases."""
import argparse
import json
import os
import platform
import random
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from benchmark import artifact, index_value, portable, positive_count, nonnegative_count, positive_timeout, summarize

ROOT = Path(__file__).resolve().parents[1]
PY_SRC = ROOT / "src/python"
VERSIONS = ("3.9.25", "3.10.22", "3.11.18", "3.12.16", "3.13.18", "3.14.10", "3.15.2")
CYTHON = "3.3.2"
SETUPTOOLS = "82.0.1"
SOURCES = ("fib.py", "fib_cython.py", "_fib_cython.pyx", "setup_cython.py")


def checked(command, cwd, timeout=300, **kwargs):
    return subprocess.run(command, cwd=cwd, timeout=timeout, check=True, **kwargs)


def oracle(n):
    # Independent native-bigint reference, outside all timed regions.
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return (str(a) + "\n").encode("ascii")


def atomic_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(portable(data), indent=2) + "\n")
    temporary.replace(path)


def prepare(version, cython, workspace, uv):
    directory = workspace / version
    directory.mkdir(parents=True, exist_ok=True)
    python = directory / ".venv/bin/python"
    checked([uv, "venv", "--no-project", "--allow-existing", "--managed-python", "--python", version,
             str(directory / ".venv")], ROOT)
    checked([uv, "pip", "install", "--python", str(python),
             "Cython==" + cython, "setuptools==" + SETUPTOOLS], directory)
    for name in SOURCES:
        shutil.copy2(PY_SRC / name, directory / name)
    # Regenerate C even when rerunning with a different Cython compiler version.
    (directory / "_fib_cython.c").unlink(missing_ok=True)
    # Never import a different ABI's extension or overwrite the project build.
    checked([str(python), "setup_cython.py", "build_ext", "--inplace", "--force"], directory,
            stdout=sys.stderr)
    probe = checked([str(python), "-c", """
import Cython, _fib_cython, json, platform, sys, sysconfig
print(json.dumps({
    'version': platform.python_version(), 'cython_version': Cython.__version__,
    'extension': _fib_cython.__file__, 'executable': sys.executable,
    'base_executable': sys._base_executable, 'implementation': platform.python_implementation(),
    'machine': platform.machine(), 'compiler': platform.python_compiler(),
    'build': platform.python_build(), 'config_args': sysconfig.get_config_var('CONFIG_ARGS'),
    'py_gil_disabled': sysconfig.get_config_var('Py_GIL_DISABLED'),
    'py_debug': sysconfig.get_config_var('Py_DEBUG'),
    'jit_enabled': bool(getattr(sys, '_jit', None) and sys._jit.is_enabled()),
    'cc': sysconfig.get_config_var('CC'), 'cflags': sysconfig.get_config_var('CFLAGS'),
    'ldflags': sysconfig.get_config_var('LDFLAGS'),
}))
"""], directory, text=True, capture_output=True)
    metadata = json.loads(probe.stdout)
    if metadata["version"] != version or metadata["cython_version"] != cython:
        raise ValueError("unexpected interpreter/Cython version: " + probe.stdout)
    if metadata["machine"] != platform.machine() or metadata["py_gil_disabled"] or metadata["py_debug"]:
        raise ValueError("comparison requires native, GIL-enabled release interpreters")
    metadata["interpreter"] = artifact(Path(metadata["base_executable"]))
    metadata["extension"] = artifact(Path(metadata["extension"]))
    metadata["sources"] = {name: artifact(directory / name) for name in SOURCES}
    commands = {name: [str(python), str(directory / filename)]
                for name, filename in (("python", "fib.py"), ("cython", "fib_cython.py"))}
    metadata["commands"] = commands
    return metadata, commands


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--versions", nargs="+", default=list(VERSIONS))
    parser.add_argument("--cython-version", default=CYTHON)
    parser.add_argument("--indices", nargs="+", type=index_value, default=[1000, 10000, 50000])
    parser.add_argument("--runs", type=positive_count, default=5)
    parser.add_argument("--warmups", type=nonnegative_count, default=1)
    parser.add_argument("--timeout", type=positive_timeout, default=120)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks/python-versions.json")
    args = parser.parse_args()
    if len(set(args.versions)) != len(args.versions) or len(set(args.indices)) != len(args.indices):
        parser.error("versions and indices must not contain duplicates")
    output = args.output.absolute()
    if output.exists():
        parser.error("output already exists; choose a new file to preserve previous results")
    uv = shutil.which("uv")
    if uv is None:
        parser.error("uv is required")
    # Independent oracle conversion can exceed CPython's default decimal limit.
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    workspace = ROOT / "build/python-versions"
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(), "status": "preparing",
        "method": "End-to-end subprocess wall time; stdout to /dev/null; seeded shuffled order",
        "scope": "Same source snapshots; separate native GIL-enabled uv-managed CPython builds; "
                 "ABI-specific Cython extensions; compilation excluded; startup and formatting included",
        "system": {"platform": platform.platform(), "machine": platform.machine()},
        "release_selection": {"verified_on": "2026-11-30", "python_versions": args.versions,
                              "cython_version": args.cython_version,
                              "sources": ["https://www.python.org/ftp/python/", "https://pypi.org/pypi/Cython/json"]},
        "build": {"cython_version": args.cython_version, "setuptools_version": SETUPTOOLS,
                  "cython_flags": "-O3; boundscheck=True; wraparound=False",
                  "cc": checked(["cc", "--version"], ROOT, text=True, capture_output=True).stdout.strip(),
                  "uv": checked([uv, "--version"], ROOT, text=True, capture_output=True).stdout.strip()},
        "runs": args.runs, "warmups": args.warmups, "seed": args.seed,
        "environment": {key: os.environ.get(key) for key in
                        ("CC", "CFLAGS", "LDFLAGS", "PYTHONHASHSEED", "PYTHON_JIT", "PYTHON_GIL")},
        "source_hashes": {name: artifact(PY_SRC / name)["sha256"] for name in SOURCES},
        "interpreters": {}, "results": [], "execution_order": [],
    }
    if sys.platform == "darwin":
        report["system"]["cpu"] = checked(["sysctl", "-n", "machdep.cpu.brand_string"], ROOT,
                                                text=True, capture_output=True).stdout.strip()
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_suffix(".partial.json")
    commands = {}
    for version in args.versions:
        print("Preparing CPython " + version, flush=True)
        metadata, variant_commands = prepare(version, args.cython_version, workspace, uv)
        for name in SOURCES:
            if metadata["sources"][name]["sha256"] != report["source_hashes"][name]:
                raise ValueError("source changed while preparing environments")
        report["interpreters"][version] = metadata
        for name, command in variant_commands.items():
            commands[version + "/" + name] = command
    report["timing_start_utc"] = datetime.now(timezone.utc).isoformat()
    report["status"] = "running"
    atomic_json(partial, report)
    rng = random.Random(args.seed)
    with open(os.devnull, "wb") as sink:
        for n in args.indices:
            expected = oracle(n)
            for name, command in commands.items():
                actual = checked(command + [str(n)], ROOT, timeout=args.timeout,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
                if actual != expected:
                    raise ValueError("independent oracle mismatch: {} at {}".format(name, n))
                print("Verified {} F({})".format(name, n), flush=True)
            for warmup in range(args.warmups):
                order = list(commands)
                rng.shuffle(order)
                for name in order:
                    checked(commands[name] + [str(n)], ROOT, timeout=args.timeout,
                            stdout=sink, stderr=subprocess.PIPE)
                    print("Warmup {}/{} {} F({})".format(warmup + 1, args.warmups, name, n), flush=True)
            row = {"n": n, "digits": len(expected) - 1, "implementations": {}}
            samples = {name: [] for name in commands}
            report["results"].append(row)
            for trial in range(args.runs):
                order = list(commands)
                rng.shuffle(order)
                report["execution_order"].append({"n": n, "trial": trial + 1, "order": order})
                for name in order:
                    start = time.perf_counter_ns()
                    checked(commands[name] + [str(n)], ROOT, timeout=args.timeout,
                            stdout=sink, stderr=subprocess.PIPE)
                    elapsed = (time.perf_counter_ns() - start) / 1_000_000
                    samples[name].append(elapsed)
                    row["implementations"][name] = summarize(samples[name])
                    atomic_json(partial, report)
                    print("Trial {}/{} {} F({}): {:.3f} ms".format(trial + 1, args.runs, name, n, elapsed), flush=True)
    report["status"] = "complete"
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    atomic_json(output, report)
    partial.unlink()
    print("Saved " + str(output), flush=True)


if __name__ == "__main__":
    main()
