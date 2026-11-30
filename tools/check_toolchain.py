#!/usr/bin/env python3
"""Fail early with a concise list of missing build/runtime tools."""
import os
import shlex
import shutil
import sys
from pathlib import Path

PROFILES = {
    "setup": ("BOOTSTRAP_PYTHON", "UV"),
    "asm": ("AS",),
    "universal": ("AS", "LIPO"),
    "c": ("CC",),
    "rust": ("RUSTC",),
    "go": ("GO",),
    "swift": ("SWIFTC",),
    "objc": ("CC",),
    "wasm": ("RUSTC",),
    "java": ("JAVAC",),
    "cython": ("CC", "PYTHON"),
    "build": ("AS", "LIPO", "CC", "RUSTC", "GO", "SWIFTC", "JAVAC", "PYTHON"),
    "runtime": ("AS", "LIPO", "CC", "RUSTC", "GO", "SWIFTC", "JAVAC", "PYTHON", "JAVA", "NODE"),
}


def missing_tools(profile, environ=None):
    environ = os.environ if environ is None else environ
    if profile not in PROFILES:
        raise ValueError("unknown toolchain profile: " + profile)
    missing = []
    for name in PROFILES[profile]:
        specification = environ.get("CHECK_TOOLCHAIN_" + name, "").strip()
        try:
            words = shlex.split(specification)
        except ValueError:
            words = []
        if not words:
            missing.append((name, specification or "<empty>"))
            continue
        executable = words[0]
        if os.path.dirname(executable):
            path = Path(executable)
            present = path.is_file() and os.access(path, os.X_OK)
        else:
            present = shutil.which(executable, path=environ.get("PATH")) is not None
        if not present:
            missing.append((name, executable))
    return missing


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in PROFILES:
        print("usage: check_toolchain.py {setup|asm|universal|build|runtime}", file=sys.stderr)
        return 2
    profile = argv[0]
    missing = missing_tools(profile)
    if missing:
        print("Toolchain preflight failed ({}):".format(profile), file=sys.stderr)
        for name, executable in missing:
            print("  {}={!r}: executable not found".format(name, executable), file=sys.stderr)
        print("Install the missing tool(s) or set the matching Make variable to an executable path.",
              file=sys.stderr)
        if "PYTHON" in {name for name, _ in missing}:
            print("For PYTHON, run `make setup` to create the project environment first.", file=sys.stderr)
        return 1
    print("Toolchain preflight passed ({}).".format(profile), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
