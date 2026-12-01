# cython: language_level=3, boundscheck=True, wraparound=False
"""Iterative Fibonacci using rotating little-endian base-10 digit buffers."""
import sys


cdef class DigitFibonacci:
    cdef public Py_ssize_t capacity, a_length, b_length, buffer_growths
    cdef public bint grow
    cdef object a_storage, b_storage, total_storage
    cdef unsigned char[::1] a, b, total

    def __cinit__(self, Py_ssize_t capacity, bint grow=True):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self.buffer_growths = 0
        self.grow = grow
        self.a_storage = bytearray(capacity)
        self.b_storage = bytearray(capacity)
        self.total_storage = bytearray(capacity)
        self.a = self.a_storage
        self.b = self.b_storage
        self.total = self.total_storage
        self.reset()

    cpdef reset(self):
        cdef Py_ssize_t i
        for i in range(self.capacity):
            self.a[i] = 0
            self.b[i] = 0
            self.total[i] = 0
        self.a[0] = 0
        self.b[0] = 1
        self.a_length = self.b_length = 1

    cpdef step(self):
        cdef Py_ssize_t length = self.a_length if self.a_length > self.b_length else self.b_length
        cdef Py_ssize_t i
        cdef unsigned int carry = 0, value
        cdef object old_storage, new_a_storage, new_b_storage, new_total_storage
        cdef unsigned char[::1] new_a, new_b, new_total
        cdef unsigned char[::1] a, b, total
        cdef Py_ssize_t a_length, b_length
        if length >= self.capacity:
            if not self.grow:
                raise OverflowError("insufficient digit buffer capacity")
            if self.capacity > sys.maxsize // 2:
                raise OverflowError("digit buffer capacity is too large")
            self.capacity *= 2
            self.buffer_growths += 1
            new_a_storage = bytearray(self.capacity)
            new_b_storage = bytearray(self.capacity)
            new_total_storage = bytearray(self.capacity)
            new_a = new_a_storage
            new_b = new_b_storage
            new_total = new_total_storage
            for i in range(self.a_length): new_a[i] = self.a[i]
            for i in range(self.b_length): new_b[i] = self.b[i]
            self.a_storage, self.b_storage, self.total_storage = new_a_storage, new_b_storage, new_total_storage
            self.a, self.b, self.total = new_a, new_b, new_total
        # Local memoryviews and lengths instead of self.* on every digit: same
        # work and bounds checks, ~16% faster (see docs/TUNING.md).
        a = self.a
        b = self.b
        total = self.total
        a_length = self.a_length
        b_length = self.b_length
        for i in range(length):
            value = carry
            if i < a_length: value += a[i]
            if i < b_length: value += b[i]
            if value >= 10:
                total[i] = value - 10
                carry = 1
            else:
                total[i] = value
                carry = 0
        if carry:
            total[length] = carry
            length += 1
        old_storage = self.a_storage
        self.a_storage, self.b_storage, self.total_storage = self.b_storage, self.total_storage, old_storage
        self.a, self.b, self.total = self.b, self.total, self.a
        self.a_length, self.b_length = self.b_length, length

    cpdef run_steps(self, unsigned long long n):
        while n:
            self.step()
            n -= 1

    cpdef run(self, unsigned long long n):
        self.run_steps(n)

    def result(self, bint newline=False):
        cdef bytearray output = bytearray(self.a_length + newline)
        cdef unsigned char[::1] view = output
        cdef Py_ssize_t i
        for i in range(self.a_length): view[i] = self.a[self.a_length - i - 1] + 48
        if newline: view[self.a_length] = 10
        return output

    def ascii(self):
        return self.result()


def fibonacci(unsigned long long n) -> bytearray:
    """Return F(n) as ASCII decimal followed by newline, without bigint sums."""
    cdef DigitFibonacci state = DigitFibonacci(32)
    state.run_steps(n)
    return state.result(True)


DigitState = DigitFibonacci
