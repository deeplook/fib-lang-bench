"""Host and backend registry for native hand-written assembly targets."""

from __future__ import annotations

import argparse
import platform
import sys

_ASSEMBLY_SOURCES = {
    "macos-arm64": "src/asm/fib_arm64.s",
    "macos-x86_64": "src/asm/fib_x86_64.s",
}


def normalize_architecture(machine: str) -> str:
    value = machine.strip().lower()
    if value in {"arm64", "aarch64"}:
        return "arm64"
    if value in {"x86_64", "amd64", "x64"}:
        return "x86_64"
    raise RuntimeError(f"unsupported CPU architecture: {machine}")


def normalize_system(system: str) -> str:
    value = system.strip().lower()
    if value in {"darwin", "macos", "mac os x"}:
        return "macos"
    if value == "linux":
        return "linux"
    if value in {"windows", "win32", "cygwin", "msys"}:
        return "windows"
    raise RuntimeError(f"unsupported operating system: {system}")


def detect_target(system: str, machine: str) -> str:
    """Return a normalized OS/CPU identifier, including future backend targets."""
    return f"{normalize_system(system)}-{normalize_architecture(machine)}"


def assembly_source_for(target: str) -> str:
    try:
        return _ASSEMBLY_SOURCES[target]
    except KeyError as exc:
        raise RuntimeError(
            f"no hand-written assembly backend registered for {target}; "
            "add its source and build rule to the target registry"
        ) from exc


def require_supported_host(system: str, machine: str) -> str:
    target = detect_target(system, machine)
    assembly_source_for(target)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-host", action="store_true", help="validate this host's assembly backend")
    mode.add_argument("--host-architecture", action="store_true", help="print the normalized host CPU architecture")
    args = parser.parse_args(argv)
    if args.host_architecture:
        try:
            print(normalize_architecture(platform.machine()))
        except RuntimeError as exc:
            print(f"Assembly target error: {exc}", file=sys.stderr)
            return 2
        return 0
    try:
        target = require_supported_host(platform.system(), platform.machine())
    except RuntimeError as exc:
        print(f"Assembly target error: {exc}", file=sys.stderr)
        return 2
    print(f"Assembly target supported: {target} (universal macOS binary)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
