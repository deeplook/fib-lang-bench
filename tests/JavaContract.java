import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.io.OutputStream;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/** Dependency-free contract checks; BigInteger is only an independent test oracle. */
public final class JavaContract {
    private static final String INVALID = "error: expected a non-negative integer";
    private static final String OVERFLOW = "error: integer index is too large";
    private static int checks;

    private JavaContract() { }

    private static void check(boolean condition, String message) {
        checks++;
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static byte[] ascii(String text) {
        return text.getBytes(StandardCharsets.US_ASCII);
    }

    private static void rejected(String input, String diagnostic) {
        try {
            Fib.parseIndex(input);
            throw new AssertionError("accepted invalid input: " + input);
        } catch (IllegalArgumentException exception) {
            check(diagnostic.equals(exception.getMessage()), "parse diagnostic: " + input);
        }
    }

    private static void parsing() {
        check(Fib.parseIndex("0") == 0, "zero index");
        check(Fib.parseIndex("00012") == 12, "leading zeros");
        check(Fib.parseIndex("9223372036854775807") == Long.MAX_VALUE, "signed maximum");
        check(Fib.parseIndex("9223372036854775808") == Long.MIN_VALUE, "unsigned high bit");
        check(Fib.parseIndex("18446744073709551615") == -1L, "uint64 maximum");
        check(Fib.parseIndex("00018446744073709551615") == -1L, "padded maximum");
        check(Fib.parseIndex("0".repeat(1000) + "1") == 1, "long leading zeros");
        for (String input : new String[] {"", "-1", "+1", " 1", "1 ", "1\n", "1.0",
                "1e2", "0x10", "1_0", "\u0661", "\uff11", "1\u0000", "18446744073709551616x"}) {
            rejected(input, INVALID);
        }
        rejected("18446744073709551616", OVERFLOW);
        rejected("999999999999999999999999999999999999999999", OVERFLOW);
    }

    private static void arithmetic() {
        BigInteger a = BigInteger.ZERO;
        BigInteger b = BigInteger.ONE;
        for (int index = 0; index <= 1000; index++) {
            check(Arrays.equals(Fib.fibonacci(index), ascii(a.toString() + "\n")),
                    "Fibonacci base/carry/growth at " + index);
            BigInteger sum = a.add(b);
            a = b;
            b = sum;
        }
        byte[] first = Fib.fibonacci(12);
        first[0] = 'X';
        check(Arrays.equals(Fib.fibonacci(12), ascii("144\n")), "independent result buffers");
    }

    private static void cli(String[] arguments, int status, String stdout, String stderr) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ByteArrayOutputStream err = new ByteArrayOutputStream();
        check(Fib.run(arguments, out, err) == status, "CLI status");
        check(Arrays.equals(out.toByteArray(), ascii(stdout)), "CLI stdout");
        check(Arrays.equals(err.toByteArray(), ascii(stderr)), "CLI stderr");
    }

    private static final class BrokenOutput extends OutputStream {
        @Override
        public void write(int value) throws IOException {
            throw new IOException("injected write failure");
        }
    }

    private static final class InterruptedOutput extends OutputStream {
        private final ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        private final int[] transferred;
        private int calls;

        InterruptedOutput(int... transferred) {
            this.transferred = transferred;
        }

        @Override
        public void write(int value) {
            bytes.write(value);
        }

        @Override
        public void write(byte[] data, int offset, int length) throws IOException {
            if (calls < transferred.length) {
                int count = transferred[calls++];
                if (count >= 0 && count <= length) {
                    bytes.write(data, offset, count);
                }
                InterruptedIOException failure = new InterruptedIOException("injected interruption");
                failure.bytesTransferred = count;
                throw failure;
            }
            calls++;
            bytes.write(data, offset, length);
        }
    }

    private static void writes() throws IOException {
        byte[] expected = ascii("123456\n");
        ByteArrayOutputStream plain = new ByteArrayOutputStream();
        Fib.writeAll(plain, expected);
        check(Arrays.equals(plain.toByteArray(), expected), "ordinary OutputStream write");
        for (int[] counts : new int[][] {{0, 2, 1}, {7}, {1, 0, 6}}) {
            InterruptedOutput out = new InterruptedOutput(counts);
            Fib.writeAll(out, expected);
            check(Arrays.equals(out.bytes.toByteArray(), expected), "retry without lost/duplicate bytes");
        }
        InterruptedOutput empty = new InterruptedOutput();
        Fib.writeAll(empty, new byte[0]);
        check(empty.calls == 0, "empty output makes no write");
        for (int impossible : new int[] {-1, 8}) {
            try {
                Fib.writeAll(new InterruptedOutput(impossible), expected);
                throw new AssertionError("accepted impossible interrupted byte count");
            } catch (IOException expectedFailure) {
                check(true, "impossible byte count rejected");
            }
        }
        try {
            Fib.writeAll(new BrokenOutput(), expected);
            throw new AssertionError("ignored output failure");
        } catch (IOException expectedFailure) {
            check(true, "ordinary IOException propagates");
        }
    }

    private static void cliErrors() {
        cli(new String[0], 1, "", "Usage: fib INTEGER (non-negative)\n");
        cli(new String[] {"1", "2"}, 1, "", "Usage: fib INTEGER (non-negative)\n");
        cli(new String[] {"-1"}, 1, "", INVALID + "\n");
        cli(new String[] {"18446744073709551616"}, 1, "", OVERFLOW + "\n");
        cli(new String[] {"0"}, 0, "0\n", "");
        cli(new String[] {"1"}, 0, "1\n", "");
        cli(new String[] {"2"}, 0, "1\n", "");
        cli(new String[] {"0012"}, 0, "144\n", "");
        ByteArrayOutputStream err = new ByteArrayOutputStream();
        check(Fib.run(new String[] {"10"}, new BrokenOutput(), err) == 1, "write failure status");
        check(Arrays.equals(err.toByteArray(), ascii("error: could not write output\n")),
                "write failure diagnostic");
        check(Fib.run(new String[0], new BrokenOutput(), new BrokenOutput()) == 1,
                "failed diagnostic still returns failure");
        check(Fib.run(new String[] {"10"}, new BrokenOutput(), new BrokenOutput()) == 1,
                "both streams broken still returns failure");
        InterruptedOutput out = new InterruptedOutput(1, 0);
        InterruptedOutput interruptedErr = new InterruptedOutput(0, 2);
        check(Fib.run(new String[] {"12"}, out, interruptedErr) == 0, "CLI interrupted stdout");
        check(Arrays.equals(out.bytes.toByteArray(), ascii("144\n")), "CLI resumed stdout");
        check(Fib.run(new String[] {"x"}, new ByteArrayOutputStream(), interruptedErr) == 1,
                "CLI interrupted stderr");
        check(Arrays.equals(interruptedErr.bytes.toByteArray(), ascii(INVALID + "\n")),
                "CLI resumed diagnostic");
    }

    private static void process(String[] arguments, int status, String stdout, String stderr)
            throws IOException, InterruptedException {
        String[] command = new String[arguments.length + 4];
        command[0] = System.getProperty("java.home") + "/bin/java";
        command[1] = "-cp";
        command[2] = System.getProperty("java.class.path");
        command[3] = "Fib";
        System.arraycopy(arguments, 0, command, 4, arguments.length);
        Process child = new ProcessBuilder(command).start();
        byte[] actualOut = child.getInputStream().readAllBytes();
        byte[] actualErr = child.getErrorStream().readAllBytes();
        check(child.waitFor() == status, "main process status");
        check(Arrays.equals(actualOut, ascii(stdout)), "main process stdout");
        check(Arrays.equals(actualErr, ascii(stderr)), "main process stderr");
    }

    public static void main(String[] arguments) throws IOException, InterruptedException {
        parsing();
        arithmetic();
        writes();
        cliErrors();
        process(new String[] {"100"}, 0, "354224848179261915075\n", "");
        process(new String[0], 1, "", "Usage: fib INTEGER (non-negative)\n");
        process(new String[] {"-1"}, 1, "", INVALID + "\n");
        process(new String[] {"18446744073709551616"}, 1, "", OVERFLOW + "\n");
        System.out.println("JavaContract: " + checks + " checks passed");
    }
}
