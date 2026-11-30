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
func run(n int, x [3][]byte) (int, int) {
	ai, bi, si, al, bl := 0, 1, 2, 1, 1
	x[0][0] = 0
	x[1][0] = 1
	for step := 0; step < n; step++ {
		l := al
		if bl > l {
			l = bl
		}
		carry := uint32(0)
		for i := 0; i < l; i++ {
			v := carry
			if i < al {
				v += uint32(x[ai][i])
			}
			if i < bl {
				v += uint32(x[bi][i])
			}
			carry = 0
			if v >= 10 {
				v -= 10
				carry = 1
			}
			x[si][i] = byte(v)
		}
		if carry != 0 {
			if l >= len(x[0]) {
				return -1, ai
			}
			x[si][l] = 1
			l++
		}
		ai, bi, si = bi, si, ai
		al, bl = bl, l
	}
	return al, ai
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
		start := time.Now()
		length, ai := run(n, x)
		elapsed := time.Since(start).Nanoseconds()
		if length < 0 {
			fail(errors.New("insufficient capacity"))
		}
		result = text(x[ai], length)
		if result != want {
			fail(errors.New("oracle mismatch"))
		}
		if k >= w {
			samples = append(samples, elapsed)
		}
	}
	json.NewEncoder(os.Stdout).Encode(report{samples, result, c, r + w, 0, "Go time.Now monotonic clock"})
}
