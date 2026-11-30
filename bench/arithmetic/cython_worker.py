#!/usr/bin/env python3
"""Arithmetic-only worker using the compiled production Cython kernel."""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bin" / "arithmetic" / "cython"))
sys.path.append(str(ROOT / "src" / "python"))
from _fib_cython import DigitFibonacci  # noqa: E402


def run(n, capacity, runs, warmups, oracle_path):
    if n < 0 or capacity < 32 or capacity & (capacity - 1) or runs <= 0 or warmups < 0:
        raise ValueError("invalid parameters")
    expected = Path(oracle_path).read_bytes()
    if not expected or any(byte < 48 or byte > 57 for byte in expected):
        raise ValueError("invalid oracle")
    state = DigitFibonacci(capacity, False)
    samples = []
    verified = 0
    result = b""
    for measured in [False] * warmups + [True] * runs:
        state.reset()
        start = time.perf_counter_ns()
        state.run_steps(n)
        elapsed = time.perf_counter_ns() - start
        result = bytes(state.result())
        if result != expected:
            raise ValueError("oracle mismatch")
        verified += 1
        if measured:
            samples.append(elapsed)
    return {"samples_ns": samples, "result": result.decode("ascii"), "capacity": capacity,
            "verified_iterations": verified, "buffer_growths": 0, "clock": "time.perf_counter_ns"}


def main():
    try:
        if len(sys.argv) != 6:
            raise ValueError("expected INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE")
        n, capacity, runs, warmups = map(int, sys.argv[1:5])
        print(json.dumps(run(n, capacity, runs, warmups, sys.argv[5]), separators=(",", ":")))
    except Exception as error:
        print("error: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
