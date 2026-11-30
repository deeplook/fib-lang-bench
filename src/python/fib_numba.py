#!/usr/bin/env python3
"""Numba CLI; first-call JIT compilation is included, disk caching is opt-in."""
import sys

from fib import parse_index, write_all


def main(args=None):
    args = sys.argv[1:] if args is None else args
    try:
        if len(args) != 1:
            raise ValueError("Usage: fib INTEGER (non-negative)")
        n = parse_index(args[0])
        # Validate input before importing optional numerical dependencies.
        from fib_numba_kernel import fibonacci
        write_all(1, fibonacci(n))
        return 0
    except ValueError as error:
        message = str(error)
    except (MemoryError, OverflowError):
        message = "error: could not allocate memory"
    except OSError:
        message = "error: could not write output"
    try:
        write_all(2, (message + "\n").encode("ascii"))
    except OSError:
        pass
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
