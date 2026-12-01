// CPU-only Swift counterpart: little-endian decimal digits, three rotating
// safe arrays, 32-byte initial logical capacity, and checked doubling.
import Darwin

enum FibFailure: Error, Equatable {
    case usage, input, index, memory, output

    var message: String {
        switch self {
        case .usage: return "Usage: fib INTEGER (non-negative)"
        case .input: return "error: expected a non-negative integer"
        case .index: return "error: integer index is too large"
        case .memory: return "error: could not allocate memory"
        case .output: return "error: could not write output"
        }
    }
}

func parseIndex(_ input: String) throws -> UInt64 {
    guard !input.isEmpty else { throw FibFailure.input }
    var index: UInt64 = 0
    for byte in input.utf8 {
        guard byte >= 48 && byte <= 57 else { throw FibFailure.input }
        let (product, multipliedOverflow) = index.multipliedReportingOverflow(by: 10)
        let (next, addedOverflow) = product.addingReportingOverflow(UInt64(byte - 48))
        guard !multipliedOverflow && !addedOverflow else { throw FibFailure.index }
        index = next
    }
    return index
}

func doubledCapacity(_ capacity: Int) throws -> Int {
    let (next, overflow) = capacity.multipliedReportingOverflow(by: 2)
    guard !overflow else { throw FibFailure.memory }
    return next
}

// One addition, digit by digit: sum = a + b over `length` digits; returns the
// final carry. Sum in UInt32 like C's `unsigned`: a UInt8 sum adds a
// wrap-around mask to the loop-carried carry chain and costs ~20%.
// @inline(never) is deliberate: inlined into fibonacci(), LLVM keeps the carry
// as a 1-bit boolean and re-masks it (`and #0x1`) on every digit, which costs
// another ~19%. All bounds and overflow checks stay on either way.
// See docs/TUNING.md.
@inline(never)
func addDigits(_ a: [UInt8], _ b: [UInt8], _ sum: inout [UInt8],
               _ aLength: Int, _ bLength: Int, _ length: Int) -> UInt32 {
    var carry: UInt32 = 0
    for i in 0..<length {
        let value = carry + (i < aLength ? UInt32(a[i]) : 0) + (i < bLength ? UInt32(b[i]) : 0)
        carry = value >= 10 ? 1 : 0
        sum[i] = UInt8(truncatingIfNeeded: value - (carry != 0 ? 10 : 0))
    }
    return carry
}

// Swift Array allocation exhaustion is fatal, not recoverable. The memory
// diagnostic covers detected integer growth overflow, not actual allocator OOM.
func fibonacci(_ index: UInt64) throws -> [UInt8] {
    var capacity = 32
    var a = [UInt8](repeating: 0, count: capacity)
    var b = [UInt8](repeating: 0, count: capacity)
    var sum = [UInt8](repeating: 0, count: capacity)
    b[0] = 1
    var aLength = 1
    var bLength = 1
    var remaining = index

    // After k iterations: a = F(k), b = F(k+1).
    while remaining != 0 {
        var length = max(aLength, bLength)
        if length == capacity {
            let next = try doubledCapacity(capacity)
            a.append(contentsOf: repeatElement(0, count: next - capacity))
            b.append(contentsOf: repeatElement(0, count: next - capacity))
            sum.append(contentsOf: repeatElement(0, count: next - capacity))
            capacity = next
        }
        let carry = addDigits(a, b, &sum, aLength, bLength, length)
        if carry != 0 {
            sum[length] = 1
            length += 1
        }
        swap(&a, &b)
        swap(&b, &sum)
        aLength = bLength
        bLength = length
        remaining -= 1
    }

    let (outputLength, overflow) = aLength.addingReportingOverflow(1)
    guard !overflow else { throw FibFailure.memory }
    var output = [UInt8](repeating: 0, count: outputLength)
    for i in 0..<aLength {
        output[i] = a[aLength - i - 1] + 48
    }
    output[aLength] = 10
    return output
}

enum WriteFailure: Error {
    case interrupted, failed
}

// Injectable throwing writer returns the count consumed from its given suffix.
// Only interrupted writes are retried; all other failures become .output.
func emit(_ output: [UInt8], writer: (ArraySlice<UInt8>) throws -> Int) throws {
    var offset = 0
    while offset < output.count {
        let written: Int
        do {
            written = try writer(output[offset...])
        } catch WriteFailure.interrupted {
            continue
        } catch {
            throw FibFailure.output
        }
        guard written > 0 && written <= output.count - offset else {
            throw FibFailure.output
        }
        offset += written
    }
}

func runFib(arguments: [String], writer: (ArraySlice<UInt8>) throws -> Int) throws {
    guard arguments.count == 1 else { throw FibFailure.usage }
    try emit(fibonacci(parseIndex(arguments[0])), writer: writer)
}

// Unsafe buffer access is restricted to this POSIX I/O bridge, never arithmetic.
func writeDescriptor(_ descriptor: Int32, bytes: ArraySlice<UInt8>) throws -> Int {
    let written = bytes.withUnsafeBytes { buffer in
        Darwin.write(descriptor, buffer.baseAddress, buffer.count)
    }
    if written < 0 {
        if errno == EINTR { throw WriteFailure.interrupted }
        throw WriteFailure.failed
    }
    return written
}

#if !FIB_TESTING
@main
struct FibCLI {
    static func main() {
        do {
            try runFib(arguments: Array(CommandLine.arguments.dropFirst())) {
                try writeDescriptor(STDOUT_FILENO, bytes: $0)
            }
        } catch {
            let failure = (error as? FibFailure) ?? .output
            try? emit(Array((failure.message + "\n").utf8)) {
                try writeDescriptor(STDERR_FILENO, bytes: $0)
            }
            Darwin.exit(1)
        }
    }
}
#endif
