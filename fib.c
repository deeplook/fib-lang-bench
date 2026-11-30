/* C counterpart to fib.s: same iterative, little-endian base-10 algorithm,
 * three rotating buffers, 32-byte initial capacity, and doubling growth.
 * No big-integer library and no fixed result digit limit.
 */
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int write_all(int fd, const unsigned char *buffer, size_t length) {
    while (length != 0) {
        ssize_t written = write(fd, buffer, length);
        if (written < 0) {
            if (errno == EINTR) continue;
            return 1;
        }
        if (written == 0) return 1;
        buffer += (size_t)written;
        length -= (size_t)written;
    }
    return 0;
}

int main(int argc, char **argv) {
    unsigned char *a = NULL, *b = NULL, *sum = NULL, *output = NULL;
    const char *error = NULL;
    uint64_t remaining = 0;
    int status = 1;
    size_t capacity = 32, a_length = 1, b_length = 1;

    if (argc != 2) {
        error = "Usage: fib INTEGER (non-negative)\n";
        goto cleanup;
    }
    const unsigned char *input = (const unsigned char *)argv[1];
    if (*input == '\0') {
        error = "error: expected a non-negative integer\n";
        goto cleanup;
    }
    for (; *input != '\0'; ++input) {
        if (*input < '0' || *input > '9') {
            error = "error: expected a non-negative integer\n";
            goto cleanup;
        }
        unsigned digit = (unsigned)(*input - '0');
        if (remaining > UINT64_MAX / 10 ||
            (remaining == UINT64_MAX / 10 && digit > UINT64_MAX % 10)) {
            error = "error: integer index is too large\n";
            goto cleanup;
        }
        remaining = remaining * 10 + digit;
    }

    a = malloc(capacity);
    if (!a) goto memory_error;
    b = malloc(capacity);
    if (!b) goto memory_error;
    sum = malloc(capacity);
    if (!sum) goto memory_error;
    a[0] = 0;
    b[0] = 1;

    /* After k steps: a = F(k), b = F(k+1). */
    while (remaining != 0) {
        size_t length = a_length > b_length ? a_length : b_length;
        if (length == capacity) {
            if (capacity > SIZE_MAX / 2) goto memory_error;
            capacity *= 2;
            unsigned char *grown = realloc(a, capacity);
            if (!grown) goto memory_error;
            a = grown;
            grown = realloc(b, capacity);
            if (!grown) goto memory_error;
            b = grown;
            grown = realloc(sum, capacity);
            if (!grown) goto memory_error;
            sum = grown;
        }
        unsigned carry = 0;
        for (size_t i = 0; i < length; ++i) {
            unsigned value = carry;
            if (i < a_length) value += a[i];
            if (i < b_length) value += b[i];
            carry = value >= 10;
            sum[i] = (unsigned char)(value - (carry ? 10 : 0));
        }
        if (carry) sum[length++] = (unsigned char)carry;
        unsigned char *old_a = a;
        a = b;
        b = sum;
        sum = old_a;
        a_length = b_length;
        b_length = length;
        --remaining;
    }

    if (a_length == SIZE_MAX) goto memory_error;
    output = malloc(a_length + 1);
    if (!output) goto memory_error;
    for (size_t i = 0; i < a_length; ++i)
        output[i] = (unsigned char)(a[a_length - i - 1] + '0');
    output[a_length] = '\n';
    if (write_all(STDOUT_FILENO, output, a_length + 1)) {
        error = "error: could not write output\n";
        goto cleanup;
    }
    status = 0;
    goto cleanup;

memory_error:
    error = "error: could not allocate memory\n";
cleanup:
    if (error)
        (void)write_all(STDERR_FILENO, (const unsigned char *)error, strlen(error));
    free(a);
    free(b);
    free(sum);
    free(output);
    return status;
}
