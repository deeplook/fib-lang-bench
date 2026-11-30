"""CPU-only decimal-digit Fibonacci, shared by the Numba CLI and worker."""
import os

import numpy as np
from numba import njit


@njit(boundscheck=True, cache=os.environ.get("FIB_NUMBA_CACHE") == "1")
def run_steps(n, a, b, total, a_length, b_length, grow):
    growths = 0
    while n > 0:
        length = max(a_length, b_length)
        capacity = len(a)
        if length >= capacity:
            if not grow:
                raise OverflowError("insufficient digit buffer capacity")
            next_a = np.zeros(capacity * 2, dtype=np.uint8)
            next_b = np.zeros(capacity * 2, dtype=np.uint8)
            next_total = np.zeros(capacity * 2, dtype=np.uint8)
            next_a[:capacity] = a
            next_b[:capacity] = b
            next_total[:capacity] = total
            a, b, total = next_a, next_b, next_total
            growths += 1
        carry = 0
        for i in range(length):
            value = carry
            if i < a_length:
                value += a[i]
            if i < b_length:
                value += b[i]
            if value >= 10:
                total[i], carry = value - 10, 1
            else:
                total[i], carry = value, 0
        if carry:
            total[length] = carry
            length += 1
        a, b, total = b, total, a
        a_length, b_length = b_length, length
        n -= np.uint64(1)
    return a, b, total, a_length, b_length, growths


class DigitFibonacci:
    def __init__(self, capacity=32, grow=True):
        if capacity < 32 or capacity & (capacity - 1):
            raise ValueError("capacity must be a power of two, at least 32")
        self.capacity, self.grow = capacity, grow
        self.a, self.b, self.total = (np.zeros(capacity, dtype=np.uint8) for _ in range(3))
        self.buffer_growths = 0
        self.reset()

    def reset(self):
        self.a.fill(0)
        self.b.fill(0)
        self.total.fill(0)
        self.a[0], self.b[0] = 0, 1
        self.a_length = self.b_length = 1

    def run(self, n):
        if n < 0 or n > (1 << 64) - 1:
            raise ValueError("index must fit in uint64")
        result = run_steps(np.uint64(n), self.a, self.b, self.total,
                           self.a_length, self.b_length, self.grow)
        self.a, self.b, self.total, self.a_length, self.b_length, growths = result
        self.capacity = len(self.a)
        self.buffer_growths += growths

    def result(self, newline=False):
        digits = bytes(int(value) + 48 for value in self.a[:self.a_length][::-1])
        return digits + (b"\n" if newline else b"")

    def ascii(self):
        return self.result()


def fibonacci(n):
    state = DigitFibonacci()
    state.run(n)
    return state.result(newline=True)
