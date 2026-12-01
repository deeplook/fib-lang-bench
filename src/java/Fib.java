import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/** Iterative little-endian base-10 arithmetic with three rotating byte buffers.
 * Allocation failures remain managed by the JVM; they are not recoverable CLI errors.
 */
public final class Fib {
    private static final String INVALID = "error: expected a non-negative integer";
    private static final String OVERFLOW = "error: integer index is too large";

    private Fib() { }

    /** Parse strict ASCII decimal uint64; the returned long holds its unsigned bits. */
    public static long parseIndex(String input) {
        if (input.isEmpty()) {
            throw new IllegalArgumentException(INVALID);
        }
        for (int i = 0; i < input.length(); i++) {
            char digit = input.charAt(i);
            if (digit < '0' || digit > '9') {
                throw new IllegalArgumentException(INVALID);
            }
        }
        try {
            return Long.parseUnsignedLong(input);
        } catch (NumberFormatException exception) {
            throw new IllegalArgumentException(OVERFLOW);
        }
    }

    /** Return F(index) as ASCII decimal followed by newline; index is unsigned. */
    public static byte[] fibonacci(long index) {
        int capacity = 32;
        // The three buffers live in one array and rotate by index; the digit
        // step uses conditional expressions. HotSpot's C2 compiles this exact
        // shape about 2x faster than three swapped arrays with if-statements
        // (its split-if optimization only applies here). Same work per digit,
        // bounds checks still on. See docs/TUNING.md.
        byte[][] buffers = {new byte[capacity], new byte[capacity], new byte[capacity]};
        int ai = 0, bi = 1, si = 2;
        int aLength = 1;
        int bLength = 1;
        buffers[bi][0] = 1;
        // After k steps, A = F(k), B = F(k+1). Decrement unsigned bits to zero.
        for (long remaining = index; remaining != 0; remaining--) {
            int length = Math.max(aLength, bLength);
            if (length == capacity) {
                capacity = Math.multiplyExact(capacity, 2);
                // Keep the literal bound: with `k < buffers.length` here, outside
                // the digit loop, C2 compiled the digit loop 2.4x slower.
                for (int k = 0; k < 3; k++) {
                    buffers[k] = Arrays.copyOf(buffers[k], capacity);
                }
            }
            int carry = 0;
            for (int i = 0; i < length; i++) {
                int value = carry + (i < aLength ? buffers[ai][i] : 0) + (i < bLength ? buffers[bi][i] : 0);
                carry = value >= 10 ? 1 : 0;
                buffers[si][i] = (byte) (value - (carry == 1 ? 10 : 0));
            }
            if (carry != 0) {
                buffers[si][length++] = (byte) carry;
            }
            int oldA = ai;
            ai = bi;
            bi = si;
            si = oldA;
            aLength = bLength;
            bLength = length;
        }
        byte[] a = buffers[ai];
        byte[] output = new byte[aLength + 1];
        for (int i = 0; i < aLength; i++) {
            output[i] = (byte) (a[aLength - i - 1] + '0');
        }
        output[aLength] = '\n';
        return output;
    }

    /** Retry interrupted writes using their reported progress; other I/O errors propagate. */
    public static void writeAll(OutputStream stream, byte[] output) throws IOException {
        int offset = 0;
        while (offset < output.length) {
            int remaining = output.length - offset;
            try {
                // OutputStream.write returns void: ordinary success writes the whole range.
                stream.write(output, offset, remaining);
                return;
            } catch (InterruptedIOException exception) {
                int transferred = exception.bytesTransferred;
                if (transferred < 0 || transferred > remaining) {
                    throw new IOException("invalid interrupted write byte count", exception);
                }
                offset += transferred;
            }
        }
    }

    /** CLI seam: return 0 on success or 1 after a best-effort diagnostic. */
    public static int run(String[] arguments, OutputStream stdout, OutputStream stderr) {
        String diagnostic;
        if (arguments.length != 1) {
            diagnostic = "Usage: fib INTEGER (non-negative)";
        } else {
            long index;
            try {
                index = parseIndex(arguments[0]);
            } catch (IllegalArgumentException exception) {
                return report(stderr, exception.getMessage());
            }
            try {
                writeAll(stdout, fibonacci(index));
                return 0;
            } catch (IOException exception) {
                diagnostic = "error: could not write output";
            }
        }
        return report(stderr, diagnostic);
    }

    private static int report(OutputStream stderr, String diagnostic) {
        try {
            writeAll(stderr, (diagnostic + "\n").getBytes(StandardCharsets.US_ASCII));
        } catch (IOException exception) {
            // No further diagnostic channel is available. The failure status is retained.
        }
        return 1;
    }

    public static void main(String[] arguments) {
        // PrintStream suppresses IOExceptions; use the raw descriptors to detect failure.
        System.exit(run(arguments, new FileOutputStream(FileDescriptor.out),
                new FileOutputStream(FileDescriptor.err)));
    }
}
