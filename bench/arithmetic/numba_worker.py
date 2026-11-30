#!/usr/bin/env python3
"""Warm the production Numba kernel before timing preallocated iterations."""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "python"))
from fib_numba_kernel import DigitFibonacci, run_steps


def run(n, capacity, runs, warmups, oracle_path):
    if n < 0 or n > (1 << 64) - 1 or runs <= 0 or warmups < 0:
        raise ValueError("invalid parameters")
    expected = Path(oracle_path).read_bytes()
    if not expected or any(byte < 48 or byte > 57 for byte in expected):
        raise ValueError("invalid oracle")
    state = DigitFibonacci(capacity, grow=False)
    # Compile the exact signature outside timing, even with --warmups 0.
    state.run(0)
    if not run_steps.nopython_signatures:
        raise RuntimeError("Numba kernel is not compiled in nopython mode")
    samples = []
    for measured in [False] * warmups + [True] * runs:
        state.reset()
        start = time.perf_counter_ns()
        state.run(n)
        elapsed = time.perf_counter_ns() - start
        actual = state.result()
        if actual != expected:
            raise ValueError("oracle mismatch")
        if measured:
            samples.append(elapsed)
    return {"samples_ns": samples, "result": actual.decode("ascii"),
            "capacity": state.capacity, "verified_iterations": runs + warmups,
            "buffer_growths": state.buffer_growths, "clock": "time.perf_counter_ns"}


if __name__ == "__main__":
    try:
        if len(sys.argv) != 6:
            raise ValueError("expected INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE")
        print(json.dumps(run(*map(int, sys.argv[1:5]), sys.argv[5])))
    except Exception as error:
        print("error: " + str(error), file=sys.stderr)
        sys.exit(1)
