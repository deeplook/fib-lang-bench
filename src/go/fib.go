// Go counterpart to fib.s: iterative little-endian base-10 arithmetic,
// three rotating buffers, 32-byte initial capacity, and doubling growth.
// No big-integer library or fixed result digit limit. Allocation failures
// are handled by the Go runtime, not as recoverable CLI errors.
package main

import (
	"errors"
	"io"
	"os"
	"syscall"
)

func parseIndex(input string) (uint64, error) {
	if len(input) == 0 {
		return 0, errors.New("error: expected a non-negative integer")
	}
	var n uint64
	const maximum = ^uint64(0)
	for i := 0; i < len(input); i++ {
		if input[i] < '0' || input[i] > '9' {
			return 0, errors.New("error: expected a non-negative integer")
		}
		digit := uint64(input[i] - '0')
		if n > maximum/10 || (n == maximum/10 && digit > maximum%10) {
			return 0, errors.New("error: integer index is too large")
		}
		n = n*10 + digit
	}
	return n, nil
}

func fibonacci(n uint64) []byte {
	capacity := 32
	a, b, sum := make([]byte, capacity), make([]byte, capacity), make([]byte, capacity)
	aLength, bLength := 1, 1
	b[0] = 1
	// After k steps: a = F(k), b = F(k+1).
	for ; n != 0; n-- {
		length := aLength
		if bLength > length {
			length = bLength
		}
		if length == capacity {
			capacity *= 2
			grownA, grownB, grownSum := make([]byte, capacity), make([]byte, capacity), make([]byte, capacity)
			copy(grownA, a[:aLength])
			copy(grownB, b[:bLength])
			a, b, sum = grownA, grownB, grownSum
		}
		// Sum in uint32 like C's `unsigned`: a byte sum adds a wrap-around
		// mask to the loop-carried carry chain and costs ~20% (see docs/TUNING.md).
		var carry uint32
		for i := 0; i < length; i++ {
			value := carry
			if i < aLength {
				value += uint32(a[i])
			}
			if i < bLength {
				value += uint32(b[i])
			}
			carry = 0
			if value >= 10 {
				value -= 10
				carry = 1
			}
			sum[i] = byte(value)
		}
		if carry != 0 {
			sum[length] = 1
			length++
		}
		a, b, sum = b, sum, a
		aLength, bLength = bLength, length
	}
	output := make([]byte, aLength+1)
	for i := 0; i < aLength; i++ {
		output[i] = a[aLength-i-1] + '0'
	}
	output[aLength] = '\n'
	return output
}

func writeAll(writer io.Writer, output []byte) error {
	for len(output) != 0 {
		n, err := writer.Write(output)
		if n < 0 || n > len(output) {
			return io.ErrShortWrite
		}
		output = output[n:]
		if err != nil {
			if errors.Is(err, syscall.EINTR) {
				continue
			}
			return err
		}
		if n == 0 {
			return io.ErrShortWrite
		}
	}
	return nil
}

func main() {
	var diagnostic string
	if len(os.Args) != 2 {
		diagnostic = "Usage: fib INTEGER (non-negative)"
	} else if n, err := parseIndex(os.Args[1]); err != nil {
		diagnostic = err.Error()
	} else if err := writeAll(os.Stdout, fibonacci(n)); err != nil {
		diagnostic = "error: could not write output"
	}
	if diagnostic != "" {
		_ = writeAll(os.Stderr, []byte(diagnostic+"\n"))
		os.Exit(1)
	}
}
