/* Test-only libc boundary adapters. The production executable never links this.
 * Wrap allocation to inject failures and check cleanup; force short/EINTR writes.
 */
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static unsigned allocation_calls;
static unsigned live_allocations;
static unsigned output_calls;

static int fail_allocation(void) {
    const char *setting = getenv("TEST_ALLOC_FAIL_AT");
    ++allocation_calls;
    return setting && allocation_calls == strtoul(setting, NULL, 10);
}

void *test_malloc(size_t size) {
    if (fail_allocation()) return NULL;
    void *p = malloc(size);
    if (p) ++live_allocations;
    return p;
}

void *test_realloc(void *p, size_t size) {
    if (fail_allocation()) return NULL;
    return realloc(p, size);
}

void test_free(void *p) {
    if (p) --live_allocations;
    free(p);
}

ssize_t test_write(int fd, const void *buffer, size_t size) {
    const char *mode = getenv("TEST_WRITE_MODE");
    if (fd == STDOUT_FILENO && mode) {
        if (strcmp(mode, "zero") == 0) return 0;
        if (strcmp(mode, "partial") == 0) {
            if (++output_calls % 5 == 1) {
                errno = EINTR;
                return -1;
            }
            if (size > 7) size = 7;
        }
    }
    return write(fd, buffer, size);
}

__attribute__((destructor)) static void check_cleanup(void) {
    if (live_allocations != 0) _Exit(86);
}
