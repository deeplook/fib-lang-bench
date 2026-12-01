package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"strconv"
	"time"
)

type report struct {
	Samples  []int64 `json:"samples_ns"`
	Result   string  `json:"result"`
	Capacity int     `json:"capacity"`
	Verified int     `json:"verified_iterations"`
	Growths  int     `json:"buffer_growths"`
	Clock    string  `json:"clock"`
}

func fail(err error) { fmt.Fprintln(os.Stderr, err); os.Exit(1) }
func digits(s string) []byte {
	b := make([]byte, len(s))
	for i := range s {
		b[i] = s[len(s)-1-i] - '0'
	}
	return b
}

// run mirrors fibonacci() in src/go/fib.go: three separate slices rotated by
// assignment, uint32 sum and carry. Buffers are preallocated, so the capacity
// check replaces the CLI's growth; the caller sets b = 1 before timing. It
// returns the result slice and its length, or length -1 when the capacity is
// too small.
func run(n int, a, b, sum []byte) ([]byte, int) {
	capacity := len(a)
	aLength, bLength := 1, 1
	for ; n != 0; n-- {
		length := aLength
		if bLength > length {
			length = bLength
		}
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
			if length >= capacity {
				return a, -1
			}
			sum[length] = 1
			length++
		}
		a, b, sum = b, sum, a
		aLength, bLength = bLength, length
	}
	return a, aLength
}
func text(a []byte, n int) string {
	out := make([]byte, n)
	for i := range out {
		out[i] = '0' + a[n-1-i]
	}
	return string(out)
}
func main() {
	if len(os.Args) != 6 {
		fail(errors.New("usage: WORKER INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE"))
	}
	vals := make([]int, 4)
	for i := range vals {
		v, e := strconv.Atoi(os.Args[i+1])
		if e != nil || v < 0 {
			fail(errors.New("invalid parameter"))
		}
		vals[i] = v
	}
	n, c, r, w := vals[0], vals[1], vals[2], vals[3]
	if c < 32 || c&(c-1) != 0 || r < 1 {
		fail(errors.New("invalid parameter"))
	}
	oracle, e := os.ReadFile(os.Args[5])
	if e != nil {
		fail(e)
	}
	want := string(oracle)
	x := [3][]byte{make([]byte, c), make([]byte, c), make([]byte, c)}
	samples := make([]int64, 0, r)
	result := ""
	for k := 0; k < r+w; k++ {
		for j := range x {
			clear(x[j])
		}
		x[1][0] = 1
		start := time.Now()
		res, length := run(n, x[0], x[1], x[2])
		elapsed := time.Since(start).Nanoseconds()
		if length < 0 {
			fail(errors.New("insufficient capacity"))
		}
		result = text(res, length)
		if result != want {
			fail(errors.New("oracle mismatch"))
		}
		if k >= w {
			samples = append(samples, elapsed)
		}
	}
	json.NewEncoder(os.Stdout).Encode(report{samples, result, c, r + w, 0, "Go time.Now monotonic clock"})
}
