// macOS ARM64 Fibonacci CLI. All parsing, arithmetic and formatting are assembly.
// libc supplies only heap allocation, deallocation, write and errno access.
// Persistent registers: x19=A, x20=B, x21=sum, x22=len(A), x23=len(B),
// x24=remaining steps, x25=capacity, x26=max length, x27=status, x28=output.
// A and B are little-endian base-10 digit arrays. At step k: A=F(k), B=F(k+1).
.section __TEXT,__text,regular,pure_instructions
.p2align 2
.globl _main
_main:
    stp x29, x30, [sp, #-96]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    stp x25, x26, [sp, #64]
    stp x27, x28, [sp, #80]
    mov x19, #0
    mov x20, #0
    mov x21, #0
    mov x28, #0
    mov w27, #1
    cmp w0, #2
    b.ne Lusage
    ldr x9, [x1, #8]
    ldrb w10, [x9]
    cbz w10, Linvalid
    mov x24, #0
    // floor(UINT64_MAX/10) = 0x1999999999999999, final digit at most 5.
    movz x11, #0x9999
    movk x11, #0x9999, lsl #16
    movk x11, #0x9999, lsl #32
    movk x11, #0x1999, lsl #48
    mov x12, #10
Lparse:
    sub w10, w10, #'0'
    cmp w10, #9
    b.hi Linvalid
    cmp x24, x11
    b.hi Lindex_range
    b.lo Laccumulate
    cmp w10, #5
    b.hi Lindex_range
Laccumulate:
    madd x24, x24, x12, x10
    ldrb w10, [x9, #1]!
    cbnz w10, Lparse

    mov x25, #32
    mov x0, x25
    bl _malloc
    cbz x0, Lmemory
    mov x19, x0
    mov x0, x25
    bl _malloc
    cbz x0, Lmemory
    mov x20, x0
    mov x0, x25
    bl _malloc
    cbz x0, Lmemory
    mov x21, x0
    strb wzr, [x19]
    mov w9, #1
    strb w9, [x20]
    mov x22, #1
    mov x23, #1

Lfib:
    cbz x24, Lformat
    cmp x22, x23
    csel x26, x22, x23, hs
    // Reserve one extra digit for a carry before writing the next sum.
    cmp x26, x25
    b.lo Ladd
    adds x25, x25, x25
    b.cs Lmemory
    mov x0, x19
    mov x1, x25
    bl _realloc
    cbz x0, Lmemory
    mov x19, x0
    mov x0, x20
    mov x1, x25
    bl _realloc
    cbz x0, Lmemory
    mov x20, x0
    mov x0, x21
    mov x1, x25
    bl _realloc
    cbz x0, Lmemory
    mov x21, x0
Ladd:
    mov x9, #0                 // digit index
    mov w10, #0                // carry
Ldigit:
    cmp x9, x26
    b.hs Lcarry
    mov w11, #0
    cmp x9, x22
    b.hs Lread_b
    ldrb w11, [x19, x9]
Lread_b:
    mov w12, #0
    cmp x9, x23
    b.hs Lsum
    ldrb w12, [x20, x9]
Lsum:
    add w10, w10, w11
    add w10, w10, w12
    cmp w10, #10
    sub w11, w10, #10
    csel w11, w11, w10, hs
    cset w10, hs
    strb w11, [x21, x9]
    add x9, x9, #1
    b Ldigit
Lcarry:
    cbz w10, Lrotate
    strb w10, [x21, x9]
    add x9, x9, #1
Lrotate:
    mov x11, x19
    mov x19, x20
    mov x20, x21
    mov x21, x11
    mov x22, x23
    mov x23, x9
    sub x24, x24, #1
    b Lfib

Lformat:
    // A holds exactly F(n). Use independent storage for ASCII plus newline.
    adds x0, x22, #1
    b.cs Lmemory
    bl _malloc
    cbz x0, Lmemory
    mov x28, x0
    mov x9, #0
Lformat_digit:
    sub x10, x22, x9
    sub x10, x10, #1
    ldrb w11, [x19, x10]
    add w11, w11, #'0'
    strb w11, [x28, x9]
    add x9, x9, #1
    cmp x9, x22
    b.lo Lformat_digit
    mov w11, #10
    strb w11, [x28, x22]
    mov w0, #1
    mov x1, x28
    add x2, x22, #1
    bl Lwrite_all
    cbnz w0, Loutput_error
    mov w27, #0
    b Lcleanup

Lusage:
    adrp x1, Lusage_msg@PAGE
    add x1, x1, Lusage_msg@PAGEOFF
    mov x2, #(Lusage_end-Lusage_msg)
    b Lerror
Linvalid:
    adrp x1, Linvalid_msg@PAGE
    add x1, x1, Linvalid_msg@PAGEOFF
    mov x2, #(Linvalid_end-Linvalid_msg)
    b Lerror
Lindex_range:
    adrp x1, Lrange_msg@PAGE
    add x1, x1, Lrange_msg@PAGEOFF
    mov x2, #(Lrange_end-Lrange_msg)
    b Lerror
Lmemory:
    adrp x1, Lmemory_msg@PAGE
    add x1, x1, Lmemory_msg@PAGEOFF
    mov x2, #(Lmemory_end-Lmemory_msg)
    b Lerror
Loutput_error:
    adrp x1, Loutput_msg@PAGE
    add x1, x1, Loutput_msg@PAGEOFF
    mov x2, #(Loutput_end-Loutput_msg)
Lerror:
    mov w0, #2
    bl Lwrite_all
Lcleanup:
    mov x0, x19
    bl _free
    mov x0, x20
    bl _free
    mov x0, x21
    bl _free
    mov x0, x28
    bl _free
    mov w0, w27
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldp x25, x26, [sp, #64]
    ldp x27, x28, [sp, #80]
    ldp x29, x30, [sp], #96
    ret

// write_all(fd, buffer, length): return 0 on success, 1 on failure.
// Handle partial writes and retry EINTR. Preserve all callee-saved registers.
.p2align 2
Lwrite_all:
    stp x29, x30, [sp, #-48]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    mov w19, w0
    mov x20, x1
    mov x21, x2
Lwrite_loop:
    cbz x21, Lwrite_ok
    mov w0, w19
    mov x1, x20
    mov x2, x21
    bl _write
    cmp x0, #0
    b.lt Lwrite_errno
    b.eq Lwrite_fail
    add x20, x20, x0
    sub x21, x21, x0
    b Lwrite_loop
Lwrite_errno:
    bl ___error
    ldr w9, [x0]
    cmp w9, #4                 // Darwin EINTR
    b.eq Lwrite_loop
Lwrite_fail:
    mov w0, #1
    b Lwrite_return
Lwrite_ok:
    mov w0, #0
Lwrite_return:
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x29, x30, [sp], #48
    ret

.section __TEXT,__const
Lusage_msg:
    .ascii "Usage: fib INTEGER (non-negative)\n"
Lusage_end:
Linvalid_msg:
    .ascii "error: expected a non-negative integer\n"
Linvalid_end:
Lrange_msg:
    .ascii "error: integer index is too large\n"
Lrange_end:
Lmemory_msg:
    .ascii "error: could not allocate memory\n"
Lmemory_end:
Loutput_msg:
    .ascii "error: could not write output\n"
Loutput_end:
