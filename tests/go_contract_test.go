package main

import (
	"bytes"
	"errors"
	"io"
	"os"
	"os/exec"
	"syscall"
	"testing"
)

func TestParseIndex(t *testing.T) {
	for _, tc := range []struct {
		input string
		want  uint64
	}{
		{"0", 0}, {"0000", 0}, {"00042", 42}, {"1000", 1000},
		{"18446744073709551615", ^uint64(0)},
		{"00018446744073709551615", ^uint64(0)},
	} {
		t.Run(tc.input, func(t *testing.T) {
			got, err := parseIndex(tc.input)
			if err != nil || got != tc.want {
				t.Fatalf("parseIndex(%q) = %d, %v; want %d, nil", tc.input, got, err, tc.want)
			}
		})
	}
	for _, input := range []string{"", "-1", "+1", " 1", "1 ", "1\n", "1\t", "1.0", "1e2", "１２", "١", "1a", "\x001"} {
		_, err := parseIndex(input)
		if err == nil || err.Error() != "error: expected a non-negative integer" {
			t.Errorf("parseIndex(%q) error = %v", input, err)
		}
	}
	for _, input := range []string{"18446744073709551616", "999999999999999999999999999999999999"} {
		_, err := parseIndex(input)
		if err == nil || err.Error() != "error: integer index is too large" {
			t.Errorf("parseIndex(%q) error = %v", input, err)
		}
	}
}

func TestFibonacci(t *testing.T) {
	for _, tc := range []struct {
		n    uint64
		want string
	}{
		{0, "0\n"}, {1, "1\n"}, {2, "1\n"}, {3, "2\n"},
		{6, "8\n"}, {7, "13\n"}, {12, "144\n"}, {20, "6765\n"},
		{93, "12200160415121876738\n"},
		{100, "354224848179261915075\n"},
		{1000, "43466557686937456435688527675040625802564660517371780402481729089536555417949051890403879840079255169295922593080322634775209689623239873322471161642996440906533187938298969649928516003704476137795166849228875\n"},
	} {
		if got := string(fibonacci(tc.n)); got != tc.want {
			t.Errorf("F(%d) = %q; want %q", tc.n, got, tc.want)
		}
	}
}

// This independent decimal-string reference also exercises each growth boundary.
func TestFibonacciGrowth(t *testing.T) {
	a, b := "0", "1"
	for n := uint64(0); n <= 1100; n++ {
		got := string(fibonacci(n))
		if got != a+"\n" {
			t.Fatalf("F(%d) = %q; want %q", n, got, a+"\n")
		}
		carry := 0
		var reversed []byte
		for i, j := len(a)-1, len(b)-1; i >= 0 || j >= 0 || carry != 0; i, j = i-1, j-1 {
			value := carry
			if i >= 0 {
				value += int(a[i] - '0')
			}
			if j >= 0 {
				value += int(b[j] - '0')
			}
			reversed = append(reversed, byte(value%10)+'0')
			carry = value / 10
		}
		for i, j := 0, len(reversed)-1; i < j; i, j = i+1, j-1 {
			reversed[i], reversed[j] = reversed[j], reversed[i]
		}
		a, b = b, string(reversed)
	}
}

type writeStep struct {
	n   int
	err error
}
type scriptedWriter struct {
	steps []writeStep
	bytes.Buffer
	calls int
}

func (w *scriptedWriter) Write(p []byte) (int, error) {
	w.calls++
	if len(w.steps) == 0 {
		return w.Buffer.Write(p)
	}
	step := w.steps[0]
	w.steps = w.steps[1:]
	if step.n > 0 && step.n <= len(p) {
		_, _ = w.Buffer.Write(p[:step.n])
	}
	return step.n, step.err
}

func TestWriteAll(t *testing.T) {
	failure := errors.New("write failed")
	for _, tc := range []struct {
		name  string
		steps []writeStep
		want  string
		err   error
	}{
		{"full", nil, "hello\n", nil},
		{"partial", []writeStep{{1, nil}, {2, nil}}, "hello\n", nil},
		{"interrupted", []writeStep{{0, syscall.EINTR}, {0, syscall.EINTR}}, "hello\n", nil},
		{"partialInterrupted", []writeStep{{2, syscall.EINTR}, {1, nil}}, "hello\n", nil},
		{"wrappedInterrupted", []writeStep{{0, &os.PathError{Op: "write", Path: "stdout", Err: syscall.EINTR}}}, "hello\n", nil},
		{"zero", []writeStep{{0, nil}}, "", io.ErrShortWrite},
		{"error", []writeStep{{0, failure}}, "", failure},
		{"partialError", []writeStep{{2, failure}}, "he", failure},
	} {
		t.Run(tc.name, func(t *testing.T) {
			w := &scriptedWriter{steps: tc.steps}
			err := writeAll(w, []byte("hello\n"))
			if !errors.Is(err, tc.err) || w.String() != tc.want {
				t.Fatalf("writeAll = %v, %q; want %v, %q", err, w.String(), tc.err, tc.want)
			}
		})
	}
	w := &scriptedWriter{}
	if err := writeAll(w, nil); err != nil || w.calls != 0 {
		t.Fatalf("empty write = %v, %d calls", err, w.calls)
	}
}

func TestCLIHelper(t *testing.T) {
	if os.Getenv("FIB_GO_HELPER") != "1" {
		return
	}
	for i, arg := range os.Args {
		if arg == "--" {
			os.Args = append([]string{"fib"}, os.Args[i+1:]...)
			break
		}
	}
	if os.Getenv("FIB_GO_CLOSE_STDOUT") == "1" {
		_ = os.Stdout.Close()
	}
	main()
	os.Exit(0)
}

func TestCLI(t *testing.T) {
	executable, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct {
		name           string
		args           []string
		closeStdout    bool
		status         int
		stdout, stderr string
	}{
		{"zero", []string{"0"}, false, 0, "0\n", ""},
		{"one", []string{"1"}, false, 0, "1\n", ""},
		{"two", []string{"2"}, false, 0, "1\n", ""},
		{"leadingZero", []string{"0007"}, false, 0, "13\n", ""},
		{"large", []string{"100"}, false, 0, "354224848179261915075\n", ""},
		{"missing", nil, false, 1, "", "Usage: fib INTEGER (non-negative)\n"},
		{"extra", []string{"1", "2"}, false, 1, "", "Usage: fib INTEGER (non-negative)\n"},
		{"empty", []string{""}, false, 1, "", "error: expected a non-negative integer\n"},
		{"negative", []string{"-1"}, false, 1, "", "error: expected a non-negative integer\n"},
		{"positiveSign", []string{"+1"}, false, 1, "", "error: expected a non-negative integer\n"},
		{"whitespace", []string{" 1"}, false, 1, "", "error: expected a non-negative integer\n"},
		{"unicode", []string{"１２"}, false, 1, "", "error: expected a non-negative integer\n"},
		{"overflow", []string{"18446744073709551616"}, false, 1, "", "error: integer index is too large\n"},
		{"writeError", []string{"7"}, true, 1, "", "error: could not write output\n"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			args := append([]string{"-test.run=^TestCLIHelper$", "--"}, tc.args...)
			cmd := exec.Command(executable, args...)
			cmd.Env = append(os.Environ(), "FIB_GO_HELPER=1")
			if tc.closeStdout {
				cmd.Env = append(cmd.Env, "FIB_GO_CLOSE_STDOUT=1")
			}
			var stdout, stderr bytes.Buffer
			cmd.Stdout, cmd.Stderr = &stdout, &stderr
			err := cmd.Run()
			status := 0
			if err != nil {
				var exit *exec.ExitError
				if !errors.As(err, &exit) {
					t.Fatal(err)
				}
				status = exit.ExitCode()
			}
			if status != tc.status || stdout.String() != tc.stdout || stderr.String() != tc.stderr {
				t.Fatalf("status=%d stdout=%q stderr=%q; want %d %q %q", status, stdout.String(), stderr.String(), tc.status, tc.stdout, tc.stderr)
			}
		})
	}
}
