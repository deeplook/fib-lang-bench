import Darwin

// Explicit checks remain enabled under -O (unlike Swift's assert).
@main
struct SwiftContract {
    static var checks = 0

    static func check(_ condition: Bool, _ label: String) {
        checks += 1
        if !condition {
            fatalError("FAILED: \(label)")
        }
    }

    static func expectFailure(_ expected: FibFailure, _ label: String,
                              _ body: () throws -> Void) {
        do {
            try body()
            check(false, label + " did not throw")
        } catch let error as FibFailure {
            check(error == expected, label)
        } catch {
            check(false, label + " threw unexpected error")
        }
    }

    // Independent, most-significant-first string addition oracle.
    static func add(_ left: String, _ right: String) -> String {
        var a = left.map { Int(String($0))! }
        var b = right.map { Int(String($0))! }
        var result = ""
        var carry = 0
        while !a.isEmpty || !b.isEmpty || carry != 0 {
            let value = (a.popLast() ?? 0) + (b.popLast() ?? 0) + carry
            result = String(value % 10) + result
            carry = value / 10
        }
        return result
    }

    static func main() throws {
        var a = "0"
        var b = "1"
        for index in 0...1000 {
            let actual = try fibonacci(UInt64(index))
            check(actual == Array((a + "\n").utf8), "F(\(index)) carry/growth")
            (a, b) = (b, add(a, b))
        }
        for (input, expected): (String, UInt64) in [
            ("0", 0), ("1", 1), ("00000010", 10),
            ("18446744073709551615", UInt64.max),
            ("00018446744073709551615", UInt64.max),
            (String(repeating: "0", count: 1000), 0)
        ] {
            check(try parseIndex(input) == expected, "parse \(input)")
        }
        for input in ["", "-1", "+1", " 1", "1 ", "1\n", "1\t", "1a", "１２", "١", "1\0", "é"] {
            expectFailure(.input, "reject \(input.debugDescription)") {
                _ = try parseIndex(input)
            }
        }
        for input in ["18446744073709551616", "99999999999999999999", "184467440737095516150"] {
            expectFailure(.index, "overflow \(input)") { _ = try parseIndex(input) }
        }
        check(try doubledCapacity(32) == 64, "initial doubling")
        check(try doubledCapacity(64) == 128, "second doubling")
        expectFailure(.memory, "checked growth overflow") { _ = try doubledCapacity(Int.max) }

        let bytes = Array("12345\n".utf8)
        var received: [UInt8] = []
        var calls = 0
        try emit(bytes) { suffix in
            calls += 1
            let count = min(2, suffix.count)
            received.append(contentsOf: suffix.prefix(count))
            return count
        }
        check(received == bytes && calls == 3, "partial writes")
        calls = 0
        received = []
        try emit(bytes) { suffix in
            calls += 1
            if calls == 1 || calls == 3 { throw WriteFailure.interrupted }
            let count = min(3, suffix.count)
            received.append(contentsOf: suffix.prefix(count))
            return count
        }
        check(received == bytes && calls == 4, "interrupted writes retry at same offset")
        expectFailure(.output, "zero write") { try emit(bytes) { _ in 0 } }
        expectFailure(.output, "permanent write failure") {
            try emit(bytes) { _ in throw WriteFailure.failed }
        }
        expectFailure(.output, "negative writer result") { try emit(bytes) { _ in -1 } }
        expectFailure(.output, "oversized writer result") { try emit(bytes) { $0.count + 1 } }
        try emit([]) { _ in fatalError("empty output should not invoke writer") }
        check(true, "empty output")

        for args in [[], ["1", "2"]] {
            expectFailure(.usage, "argument count") {
                try runFib(arguments: args) { _ in fatalError("invalid arguments wrote output") }
            }
        }
        expectFailure(.input, "CLI invalid input") { try runFib(arguments: ["-1"]) { $0.count } }
        expectFailure(.index, "CLI index overflow") {
            try runFib(arguments: ["18446744073709551616"]) { $0.count }
        }
        expectFailure(.output, "CLI output failure") { try runFib(arguments: ["1"]) { _ in 0 } }
        received = []
        try runFib(arguments: ["00010"]) { suffix in
            received.append(contentsOf: suffix)
            return suffix.count
        }
        check(received == Array("55\n".utf8), "CLI success")
        for (error, expected) in [
            (FibFailure.usage, "Usage: fib INTEGER (non-negative)"),
            (.input, "error: expected a non-negative integer"),
            (.index, "error: integer index is too large"),
            (.memory, "error: could not allocate memory"),
            (.output, "error: could not write output")
        ] {
            check(error.message == expected, "exact diagnostic")
        }
        print("Swift contract: \(checks) checks passed")
    }
}
