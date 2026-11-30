/* CPU-only Objective-C/Foundation counterpart to fib.c: little-endian base-10
 * digits, three rotating NSMutableData buffers, initially 32 bytes, doubling.
 * No native big-integer library. Foundation allocation failures retain normal
 * runtime behavior; only checked size overflow is reported as a memory error.
 */
#import <Foundation/Foundation.h>
#include <errno.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

typedef NS_ENUM(NSUInteger, FibParseStatus) {
    FibParseOK,
    FibParseInvalid,
    FibParseOverflow
};

typedef ssize_t (*FibWriter)(int fd, const void *bytes, size_t length, void *context);

static int fib_write_all(int fd, const void *bytes, size_t length,
                         FibWriter writer, void *context) {
    const uint8_t *cursor = bytes;
    while (length != 0) {
        ssize_t written = writer(fd, cursor, length, context);
        if (written < 0) {
            if (errno == EINTR) continue;
            return 1;
        }
        if (written == 0) return 1;
        cursor += (size_t)written;
        length -= (size_t)written;
    }
    return 0;
}

static BOOL fib_next_capacity(NSUInteger capacity, NSUInteger *grown) {
    if (capacity > NSUIntegerMax / 2) return NO;
    *grown = capacity * 2;
    return YES;
}

@interface FibCalculator : NSObject
+ (FibParseStatus)parseUTF8:(const char *)input index:(uint64_t *)index;
+ (NSData *)decimalDataForIndex:(uint64_t)index error:(NSString **)error;
@end

@implementation FibCalculator
+ (FibParseStatus)parseUTF8:(const char *)input index:(uint64_t *)index {
    NSString *text = [[NSString alloc] initWithUTF8String:input];
    if (text == nil || text.length == 0) return FibParseInvalid;
    NSData *data = [text dataUsingEncoding:NSUTF8StringEncoding];
    const uint8_t *bytes = data.bytes;
    uint64_t value = 0;
    for (NSUInteger i = 0; i < data.length; ++i) {
        if (bytes[i] < '0' || bytes[i] > '9') return FibParseInvalid;
        unsigned digit = bytes[i] - '0';
        if (value > UINT64_MAX / 10 ||
            (value == UINT64_MAX / 10 && digit > UINT64_MAX % 10))
            return FibParseOverflow;
        value = value * 10 + digit;
    }
    *index = value;
    return FibParseOK;
}

+ (NSData *)decimalDataForIndex:(uint64_t)index error:(NSString **)error {
    if (error != NULL) *error = nil;
    NSUInteger capacity = 32, aLength = 1, bLength = 1;
    NSMutableData *a = [NSMutableData dataWithLength:capacity];
    NSMutableData *b = [NSMutableData dataWithLength:capacity];
    NSMutableData *sum = [NSMutableData dataWithLength:capacity];
    ((uint8_t *)a.mutableBytes)[0] = 0;
    ((uint8_t *)b.mutableBytes)[0] = 1;

    /* After k steps: a = F(k), b = F(k+1). */
    while (index != 0) {
        NSUInteger length = MAX(aLength, bLength);
        if (length == capacity) {
            NSUInteger grown;
            if (!fib_next_capacity(capacity, &grown)) {
                if (error != NULL) *error = @"error: could not allocate memory\n";
                return nil;
            }
            capacity = grown;
            [a setLength:capacity];
            [b setLength:capacity];
            [sum setLength:capacity];
        }
        /* setLength may relocate storage: acquire all pointers after growth. */
        const uint8_t *aBytes = a.bytes, *bBytes = b.bytes;
        uint8_t *sumBytes = sum.mutableBytes;
        unsigned carry = 0;
        for (NSUInteger i = 0; i < length; ++i) {
            unsigned value = carry;
            if (i < aLength) value += aBytes[i];
            if (i < bLength) value += bBytes[i];
            carry = value >= 10;
            sumBytes[i] = (uint8_t)(value - (carry ? 10 : 0));
        }
        if (carry != 0) sumBytes[length++] = (uint8_t)carry;
        NSMutableData *oldA = a;
        a = b;
        b = sum;
        sum = oldA;
        aLength = bLength;
        bLength = length;
        --index;
    }
    if (aLength == NSUIntegerMax) {
        if (error != NULL) *error = @"error: could not allocate memory\n";
        return nil;
    }
    NSMutableData *output = [NSMutableData dataWithLength:aLength + 1];
    uint8_t *outputBytes = output.mutableBytes;
    const uint8_t *digits = a.bytes;
    for (NSUInteger i = 0; i < aLength; ++i)
        outputBytes[i] = digits[aLength - i - 1] + '0';
    outputBytes[aLength] = '\n';
    return output;
}
@end

static int fib_run(int argc, const char *const *argv, FibWriter writer, void *context) {
    NSString *error = nil;
    if (argc != 2) {
        error = @"Usage: fib INTEGER (non-negative)\n";
    } else {
        uint64_t index;
        FibParseStatus parsed = [FibCalculator parseUTF8:argv[1] index:&index];
        if (parsed == FibParseInvalid) {
            error = @"error: expected a non-negative integer\n";
        } else if (parsed == FibParseOverflow) {
            error = @"error: integer index is too large\n";
        } else {
            NSData *output = [FibCalculator decimalDataForIndex:index error:&error];
            if (output != nil &&
                fib_write_all(STDOUT_FILENO, output.bytes, output.length, writer, context) != 0)
                error = @"error: could not write output\n";
        }
    }
    if (error != nil) {
        NSData *message = [error dataUsingEncoding:NSUTF8StringEncoding];
        (void)fib_write_all(STDERR_FILENO, message.bytes, message.length, writer, context);
        return 1;
    }
    return 0;
}

#ifndef FIB_TESTING
static ssize_t fib_posix_write(int fd, const void *bytes, size_t length, void *context) {
    (void)context;
    return write(fd, bytes, length);
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        return fib_run(argc, argv, fib_posix_write, NULL);
    }
}
#endif
