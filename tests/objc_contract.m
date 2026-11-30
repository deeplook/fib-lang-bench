/* Native contract tests; include implementation to keep the CLI single-file. */
#define FIB_TESTING 1
#include "../src/objc/fib_objc.m"
#include <stdio.h>
#include <stdlib.h>

static unsigned checks;
#define CHECK(condition) do { ++checks; if (!(condition)) { \
    fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #condition); exit(1); \
} } while (0)

/* Independent most-significant-first string oracle, not rotating byte buffers. */
static NSString *decimalAdd(NSString *a, NSString *b) {
    NSInteger i = (NSInteger)a.length - 1, j = (NSInteger)b.length - 1;
    unsigned carry = 0;
    NSMutableString *result = [NSMutableString string];
    while (i >= 0 || j >= 0 || carry) {
        unsigned value = carry;
        if (i >= 0) value += [a characterAtIndex:(NSUInteger)i--] - '0';
        if (j >= 0) value += [b characterAtIndex:(NSUInteger)j--] - '0';
        [result insertString:[NSString stringWithFormat:@"%u", value % 10] atIndex:0];
        carry = value / 10;
    }
    return result;
}

static void testArithmetic(void) {
    NSString *a = @"0", *b = @"1";
    for (uint64_t n = 0; n <= 1000; ++n) {
        @autoreleasepool {
            NSString *error = nil;
            NSData *data = [FibCalculator decimalDataForIndex:n error:&error];
            CHECK(error == nil);
            NSString *actual = [[NSString alloc] initWithData:data encoding:NSASCIIStringEncoding];
            CHECK([actual isEqualToString:[a stringByAppendingString:@"\n"]]);
            NSString *next = decimalAdd(a, b);
            a = b; b = next;
        }
    }
    NSUInteger grown = 0;
    CHECK(fib_next_capacity(32, &grown) && grown == 64);
    CHECK(!fib_next_capacity(NSUIntegerMax / 2 + 1, &grown));
}

static void testParsing(void) {
    uint64_t index = 999;
    CHECK([FibCalculator parseUTF8:"0" index:&index] == FibParseOK && index == 0);
    CHECK([FibCalculator parseUTF8:"00000100" index:&index] == FibParseOK && index == 100);
    CHECK([FibCalculator parseUTF8:"18446744073709551615" index:&index] == FibParseOK && index == UINT64_MAX);
    CHECK([FibCalculator parseUTF8:"18446744073709551616" index:&index] == FibParseOverflow);
    CHECK([FibCalculator parseUTF8:"9999999999999999999999999" index:&index] == FibParseOverflow);
    const char *invalid[] = {"", "-1", "+1", " 1", "1 ", "1\n", "1.0", "1e2", "１２", "١", "💻", "\xff", "\xc3\x28"};
    for (size_t i = 0; i < sizeof invalid / sizeof invalid[0]; ++i)
        CHECK([FibCalculator parseUTF8:invalid[i] index:&index] == FibParseInvalid);
}

typedef struct {
    void *out;
    void *err;
    int mode;
    unsigned calls;
} Capture;

static ssize_t captureWrite(int fd, const void *bytes, size_t length, void *context) {
    Capture *capture = context;
    ++capture->calls;
    if (fd == STDOUT_FILENO) {
        if (capture->mode == 1 && capture->calls == 1) { errno = EINTR; return -1; }
        if (capture->mode == 2) return 0;
        if (capture->mode == 3) { errno = EBADF; return -1; }
        if (capture->mode == 1 && length > 2) length = 2;
    }
    NSMutableData *target = (__bridge NSMutableData *)(fd == STDOUT_FILENO ? capture->out : capture->err);
    [target appendBytes:bytes length:length];
    return (ssize_t)length;
}

static void runCase(int argc, const char **argv, int mode, int status,
                    NSString *expectedOut, NSString *expectedErr) {
    NSMutableData *out = [NSMutableData data], *err = [NSMutableData data];
    Capture capture = {(__bridge void *)out, (__bridge void *)err, mode, 0};
    CHECK(fib_run(argc, argv, captureWrite, &capture) == status);
    CHECK([out isEqualToData:[expectedOut dataUsingEncoding:NSUTF8StringEncoding]]);
    CHECK([err isEqualToData:[expectedErr dataUsingEncoding:NSUTF8StringEncoding]]);
    if (mode == 1) CHECK(capture.calls > 2);
}

static void testIOAndCLI(void) {
    const char *valid[] = {"fib_objc", "100"};
    NSString *answer = @"354224848179261915075\n";
    runCase(2, valid, 0, 0, answer, @"");
    runCase(2, valid, 1, 0, answer, @"");
    runCase(2, valid, 2, 1, @"", @"error: could not write output\n");
    runCase(2, valid, 3, 1, @"", @"error: could not write output\n");
    runCase(1, valid, 0, 1, @"", @"Usage: fib INTEGER (non-negative)\n");
    const char *extra[] = {"fib_objc", "1", "2"};
    runCase(3, extra, 0, 1, @"", @"Usage: fib INTEGER (non-negative)\n");
    const char *bad[] = {"fib_objc", "+1"};
    runCase(2, bad, 0, 1, @"", @"error: expected a non-negative integer\n");
    const char *unicode[] = {"fib_objc", "１２"};
    runCase(2, unicode, 0, 1, @"", @"error: expected a non-negative integer\n");
    const char *invalidUTF8[] = {"fib_objc", "\xff"};
    runCase(2, invalidUTF8, 0, 1, @"", @"error: expected a non-negative integer\n");
    const char *overflow[] = {"fib_objc", "18446744073709551616"};
    runCase(2, overflow, 0, 1, @"", @"error: integer index is too large\n");
    NSMutableData *out = [NSMutableData data], *err = [NSMutableData data];
    Capture capture = {(__bridge void *)out, (__bridge void *)err, 0, 0};
    CHECK(fib_write_all(STDOUT_FILENO, NULL, 0, captureWrite, &capture) == 0);
    CHECK(capture.calls == 0);
}

int main(void) {
    @autoreleasepool {
        testArithmetic();
        testParsing();
        testIOAndCLI();
        printf("objc_contract: %u checks passed\n", checks);
    }
    return 0;
}
