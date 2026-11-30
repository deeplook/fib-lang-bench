// macOS x86-64 Fibonacci CLI. All parsing, arithmetic and formatting are assembly.
// libc supplies only heap allocation, deallocation, write and errno access.
// Persistent registers: r12=A, r13=B, r14=sum, rbx=digit index, r15=carry.
// A and B are little-endian base-10 digit arrays. At step k: A=F(k), B=F(k+1).
.section __TEXT,__text,regular,pure_instructions
.p2align 4, 0x90
.globl _main
_main:
    pushq %rbp
    movq %rsp, %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $104, %rsp

    xorq %r12, %r12
    xorq %r13, %r13
    xorq %r14, %r14
    movq $0, -104(%rbp)
    movl $1, -96(%rbp)

    cmpl $2, %edi
    jne .Lusage
    movq 8(%rsi), %r8
    cmpb $0, (%r8)
    je .Linvalid
    xorq %rax, %rax
    movabsq $0x1999999999999999, %r9
.Lparse:
    movzbl (%r8), %ecx
    testl %ecx, %ecx
    je .Lparsed
    subl $'0', %ecx
    cmpl $9, %ecx
    ja .Linvalid
    cmpq %r9, %rax
    ja .Lrange
    jb .Laccumulate
    cmpl $5, %ecx
    ja .Lrange
.Laccumulate:
    imulq $10, %rax, %rax
    addq %rcx, %rax
    incq %r8
    jmp .Lparse
.Lparsed:
    movq %rax, -72(%rbp)

    movq $32, -80(%rbp)
    movq $32, %rdi
    callq _malloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, %r12
    movq $32, %rdi
    callq _malloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, %r13
    movq $32, %rdi
    callq _malloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, %r14
    movb $0, (%r12)
    movb $1, (%r13)
    movq $1, -56(%rbp)
    movq $1, -64(%rbp)

.Lfib:
    cmpq $0, -72(%rbp)
    je .Lformat
    movq -56(%rbp), %rax
    movq -64(%rbp), %rcx
    cmpq %rcx, %rax
    cmovbq %rcx, %rax
    movq %rax, -88(%rbp)
    cmpq -80(%rbp), %rax
    jb .Ladd

    movq -80(%rbp), %rax
    addq %rax, %rax
    jc .Lmemory
    movq %rax, -80(%rbp)
    movq %r12, %rdi
    movq %rax, %rsi
    callq _realloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, %r12
    movq %r13, %rdi
    movq -80(%rbp), %rsi
    callq _realloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, %r13
    movq %r14, %rdi
    movq -80(%rbp), %rsi
    callq _realloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, %r14

.Ladd:
    xorq %rbx, %rbx
    xorl %r15d, %r15d
.Ldigit:
    cmpq -88(%rbp), %rbx
    jae .Lcarry
    movl %r15d, %r11d
    cmpq -56(%rbp), %rbx
    jae .Lread_b
    movzbl (%r12,%rbx), %r10d
    addl %r10d, %r11d
.Lread_b:
    cmpq -64(%rbp), %rbx
    jae .Lsum
    movzbl (%r13,%rbx), %r10d
    addl %r10d, %r11d
.Lsum:
    cmpl $10, %r11d
    jb .Lno_carry
    subl $10, %r11d
    movl $1, %r15d
    jmp .Lstore_digit
.Lno_carry:
    xorl %r15d, %r15d
.Lstore_digit:
    movb %r11b, (%r14,%rbx)
    incq %rbx
    jmp .Ldigit
.Lcarry:
    testl %r15d, %r15d
    je .Lrotate
    movb %r15b, (%r14,%rbx)
    incq %rbx
.Lrotate:
    movq %r12, %rax
    movq %r13, %r12
    movq %r14, %r13
    movq %rax, %r14
    movq -64(%rbp), %rax
    movq %rax, -56(%rbp)
    movq %rbx, -64(%rbp)
    decq -72(%rbp)
    jmp .Lfib

.Lformat:
    movq -56(%rbp), %rdi
    incq %rdi
    jc .Lmemory
    callq _malloc
    testq %rax, %rax
    je .Lmemory
    movq %rax, -104(%rbp)
    xorq %rbx, %rbx
    movq -56(%rbp), %rcx
.Lformat_digit:
    cmpq %rcx, %rbx
    jae .Lformat_newline
    movq %rcx, %rax
    subq %rbx, %rax
    decq %rax
    movzbl (%r12,%rax), %edx
    addl $'0', %edx
    movq -104(%rbp), %r8
    movb %dl, (%r8,%rbx)
    incq %rbx
    jmp .Lformat_digit
.Lformat_newline:
    movq -104(%rbp), %r8
    movb $10, (%r8,%rcx)
    movl $1, %edi
    movq %r8, %rsi
    leaq 1(%rcx), %rdx
    callq .Lwrite_all
    testl %eax, %eax
    jne .Loutput_error
    movl $0, -96(%rbp)
    jmp .Lcleanup

.Lusage:
    leaq .Lusage_msg(%rip), %rsi
    movl $(.Lusage_end-.Lusage_msg), %edx
    jmp .Lerror_write
.Linvalid:
    leaq .Linvalid_msg(%rip), %rsi
    movl $(.Linvalid_end-.Linvalid_msg), %edx
    jmp .Lerror_write
.Lrange:
    leaq .Lrange_msg(%rip), %rsi
    movl $(.Lrange_end-.Lrange_msg), %edx
    jmp .Lerror_write
.Lmemory:
    leaq .Lmemory_msg(%rip), %rsi
    movl $(.Lmemory_end-.Lmemory_msg), %edx
    jmp .Lerror_write
.Loutput_error:
    leaq .Loutput_msg(%rip), %rsi
    movl $(.Loutput_end-.Loutput_msg), %edx
.Lerror_write:
    movl $2, %edi
    callq .Lwrite_all
.Lcleanup:
    movq %r12, %rdi
    callq _free
    movq %r13, %rdi
    callq _free
    movq %r14, %rdi
    callq _free
    movq -104(%rbp), %rdi
    callq _free
    movl -96(%rbp), %eax
    addq $104, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    retq

// write_all(fd, buffer, length): return 0 on success, 1 on failure.
// Retry Darwin EINTR and handle partial writes.
.p2align 4, 0x90
.Lwrite_all:
    pushq %rbp
    movq %rsp, %rbp
    subq $32, %rsp
    movq %rdi, -8(%rbp)
    movq %rsi, -16(%rbp)
    movq %rdx, -24(%rbp)
.Lwrite_loop:
    cmpq $0, -24(%rbp)
    je .Lwrite_ok
    movq -8(%rbp), %rdi
    movq -16(%rbp), %rsi
    movq -24(%rbp), %rdx
    callq _write
    testq %rax, %rax
    js .Lwrite_errno
    je .Lwrite_fail
    addq %rax, -16(%rbp)
    subq %rax, -24(%rbp)
    jmp .Lwrite_loop
.Lwrite_errno:
    callq ___error
    cmpl $4, (%rax)
    je .Lwrite_loop
.Lwrite_fail:
    movl $1, %eax
    jmp .Lwrite_return
.Lwrite_ok:
    xorl %eax, %eax
.Lwrite_return:
    leave
    retq

.section __TEXT,__const
.Lusage_msg:
    .ascii "Usage: fib INTEGER (non-negative)\n"
.Lusage_end:
.Linvalid_msg:
    .ascii "error: expected a non-negative integer\n"
.Linvalid_end:
.Lrange_msg:
    .ascii "error: integer index is too large\n"
.Lrange_end:
.Lmemory_msg:
    .ascii "error: could not allocate memory\n"
.Lmemory_end:
.Loutput_msg:
    .ascii "error: could not write output\n"
.Loutput_end:
