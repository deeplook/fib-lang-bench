#!/usr/bin/env python3
"""Pure-Python iterative Fibonacci with explicit decimal-digit arithmetic.

No native big-integer addition is used for the Fibonacci values: numbers live
in three rotating bytearrays, starting at 32 bytes and doubling as needed.
"""
import errno
import os
import sys

INPUT_ERROR = "error: expected a non-negative integer"
INDEX_ERROR = "error: integer index is too large"
UINT64_MAX = (1 << 64) - 1


def parse_index(text):
    if not text:
        raise ValueError(INPUT_ERROR)
    n = 0
    for character in text:
        digit = ord(character) - 48
        if not 0 <= digit <= 9:
            raise ValueError(INPUT_ERROR)
        if n > UINT64_MAX // 10 or (n == UINT64_MAX // 10 and digit > UINT64_MAX % 10):
            raise ValueError(INDEX_ERROR)
        n = n * 10 + digit
    return n


def fibonacci(n):
    state = DigitFibonacci(32)
    for _ in range(n):
        state.step()
    return state.result(newline=True)


class DigitFibonacci:
    """Reusable little-endian digit kernel shared by the CLI and benchmark."""
    def __init__(self, capacity, grow=True):
        self.capacity = capacity
        self.grow = grow
        self.buffer_growths = 0
        self.a, self.b, self.total = (bytearray(capacity) for _ in range(3))
        self.reset()

    def reset(self):
        self.a[:] = b'\0' * self.capacity
        self.b[:] = b'\0' * self.capacity
        self.total[:] = b'\0' * self.capacity
        self.a[0], self.b[0] = 0, 1
        self.a_length = self.b_length = 1

    def step(self):
        length = max(self.a_length, self.b_length)
        if length >= self.capacity:
            if not self.grow:
                raise OverflowError("insufficient digit buffer capacity")
            padding = bytes(self.capacity)
            self.a.extend(padding); self.b.extend(padding); self.total.extend(padding)
            self.capacity *= 2
            self.buffer_growths += 1
        # Local names instead of self.* lookups on every digit: same work per
        # digit, ~20% faster on CPython (see docs/TUNING.md).
        a, b, total = self.a, self.b, self.total
        a_length, b_length = self.a_length, self.b_length
        carry = 0
        for i in range(length):
            value = carry
            if i < a_length: value += a[i]
            if i < b_length: value += b[i]
            if value >= 10: total[i], carry = value - 10, 1
            else: total[i], carry = value, 0
        if carry:
            total[length] = carry
            length += 1
        self.a, self.b, self.total = self.b, self.total, self.a
        self.a_length, self.b_length = self.b_length, length

    def result(self, newline=False):
        output = bytearray(self.a_length + int(newline))
        for i in range(self.a_length):
            output[i] = self.a[self.a_length - i - 1] + 48
        if newline: output[-1] = 10
        return output

    def run(self, n):
        for _ in range(n):
            self.step()

    def ascii(self):
        return self.result()


DigitState = DigitFibonacci


def write_all(fd, data, writer=os.write):
    view = memoryview(data)
    while view:
        try:
            written = writer(fd, view)
        except InterruptedError:
            continue
        if written <= 0:
            raise OSError(errno.EIO, "zero-length write")
        view = view[written:]


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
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


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
