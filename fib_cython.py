#!/usr/bin/env python3
"""CLI for the Cython decimal-digit Fibonacci implementation.

Reports recoverable Python allocation exceptions; fatal OS OOM termination is
not generally recoverable.
"""
import sys

from fib import parse_index, write_all
from _fib_cython import fibonacci


def main(args=None):
    args = sys.argv[1:] if args is None else args
    try:
        if len(args) != 1:
            raise ValueError("Usage: fib INTEGER (non-negative)")
        result = fibonacci(parse_index(args[0]))
        write_all(1, result)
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


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
